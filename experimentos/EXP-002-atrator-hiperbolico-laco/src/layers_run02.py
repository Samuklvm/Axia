"""Camadas e modelos da EXP-002 run_02.

Implementa:
  - Hyp-T3-Banach: nucleo ternario com trava exata de Banach em norma l_inf
    (popcount/bit-shift, zero SVD, zero MUL), amortecimento p=1.
  - Hyp-T3-Eq: mesma arquitetura, sem trava dura, amortecimento p=1 e
    inicializacao log2_scale = -0.5*log2(d) - 1.
  - Criterio de parada por delta corrigido com denominador max(||h||_1, tau0).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

from .exp001_bridge import (
    DyadicShiftSTE,
    TernaryGatesMonotonicSTE,
    exp0,
    hyperbolic_radius,
    poincare_dist_matrix,
    poincare_dist_pairs,
    quantize_ternary,
)
from .layers_loop import (
    EXPONENT_BITS,
    FP32_BITS,
    PACKED_TRIT_BITS,
    TangentTernaryShiftLayer,
    _ldexp_neg,
    audit_competitor_ops_and_memory,
    build_competitor,
)

TAU0_DEFAULT = 1.0


def corrected_relative_delta_l1(
    h_prev: torch.Tensor, h_new: torch.Tensor, tau0: float = TAU0_DEFAULT
) -> torch.Tensor:
    """delta_t = ||h_t-h_{t-1}||_1 / max(||h_{t-1}||_1, tau0), sem MUL."""
    num = (h_new - h_prev).abs().sum(dim=-1)
    den = torch.clamp(h_prev.abs().sum(dim=-1), min=float(tau0))
    return num / den


class DyadicShiftCapSTE(torch.autograd.Function):
    """Bit-shift diadico 2^k com teto opcional por linha e STE para s_i.

    Forward: k = min(clamp(round(s), k_min, k_max), cap), out = ldexp(x, k).
    Backward: grad_x = ldexp(grad_out, k); grad_s via STE (fluxo vivo mesmo
    quando a trava de Banach esta ativa); cap e k_min/k_max sao constantes.
    """

    @staticmethod
    def forward(
        ctx,
        x: torch.Tensor,
        s: torch.Tensor,
        k_min: int,
        k_max: int,
        cap: Optional[torch.Tensor],
    ) -> torch.Tensor:
        k = torch.clamp(torch.round(s), k_min, k_max)
        if cap is not None:
            k = torch.minimum(k, cap.to(k.dtype))
        k_int = k.to(torch.int32)
        out = torch.ldexp(x, k_int.unsqueeze(0))
        ctx.save_for_backward(out, k_int)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        out, k_int = ctx.saved_tensors
        grad_x = torch.ldexp(grad_out, k_int.unsqueeze(0))
        grad_s = math.log(2.0) * (grad_out * out).sum(dim=0)
        return grad_x, grad_s, None, None, None


def _prepare_hard_shift(
    layer: TangentTernaryShiftLayer, cap: Optional[torch.Tensor] = None
) -> Dict[str, Any]:
    """Prepara mascaras ternarias e expoentes efetivos para inferencia dura (MUL=0)."""
    W_hat, _ = quantize_ternary(layer.weight.detach())
    P_bool = W_hat == 1.0
    N_bool = W_hat == -1.0
    k = torch.clamp(
        torch.round(layer.log2_scale.detach()), layer.k_min, layer.k_max
    )
    if cap is not None:
        k = torch.minimum(k, cap.to(k.dtype))
    return {
        "P": P_bool,
        "N": N_bool,
        "k": k.to(torch.int32),
        "bias": layer.bias,
        "apply_relu": bool(layer.apply_relu),
    }


def _apply_hard_shift(v: torch.Tensor, prep: Dict[str, Any]) -> torch.Tensor:
    """Aplica a camada ternaria dura por somas booleanas + ldexp (ZERO MUL)."""
    P = prep["P"]
    N = prep["N"]
    v_exp = v.unsqueeze(1)
    zeros = torch.zeros_like(v_exp)
    pos_sum = torch.where(P.unsqueeze(0), v_exp, zeros).sum(dim=-1)
    neg_sum = torch.where(N.unsqueeze(0), v_exp, zeros).sum(dim=-1)
    signed = pos_sum - neg_sum
    u = torch.ldexp(signed, prep["k"].unsqueeze(0)) + prep["bias"]
    if prep["apply_relu"]:
        u = F.relu(u)
    return u


def _prepare_soft_shift(
    layer: TangentTernaryShiftLayer, cap: Optional[torch.Tensor] = None
) -> Dict[str, Any]:
    """Prepara portoes ternarios (STE monotonico) uma vez por forward."""
    P, N = TernaryGatesMonotonicSTE.apply(layer.weight)
    return {
        "PN": P - N,
        "bias": layer.bias,
        "cap": cap,
        "apply_relu": bool(layer.apply_relu),
    }


def _apply_soft_shift(
    layer: TangentTernaryShiftLayer, v: torch.Tensor, prep: Dict[str, Any]
) -> torch.Tensor:
    signed = F.linear(v, prep["PN"])
    u = (
        DyadicShiftCapSTE.apply(
            signed, layer.log2_scale, layer.k_min, layer.k_max, prep["cap"]
        )
        + prep["bias"]
    )
    if prep["apply_relu"]:
        u = F.relu(u)
    return u


class TangentTernaryShiftLayerV2(TangentTernaryShiftLayer):
    """Camada Hyp-T3-Shift tangente com trava de Banach opcional e init configuravel."""

    def __init__(
        self,
        in_features: int,
        out_features: int,
        c: float,
        init_log2_scale: Optional[float] = None,
        banach_lock: bool = False,
        apply_relu: bool = False,
    ):
        super().__init__(in_features, out_features, c, apply_relu=apply_relu)
        self.banach_lock = bool(banach_lock)
        if init_log2_scale is not None:
            with torch.no_grad():
                self.log2_scale.fill_(float(init_log2_scale))
        # Tabela exata k_max(n) = -(floor(log2(max(n,1))) + 1) para n em [0, in_features].
        table = torch.empty(in_features + 1, dtype=torch.float32)
        for n_val in range(in_features + 1):
            m = max(n_val, 1)
            table[n_val] = -float((m.bit_length() - 1) + 1)
        self.register_buffer("_kmax_table", table, persistent=False)

    def row_nonzero_counts(self) -> torch.Tensor:
        W_hat = self.get_ternary_weights().detach()
        return (W_hat != 0).sum(dim=1).to(torch.float32)

    def banach_caps(self) -> tuple[torch.Tensor, torch.Tensor]:
        """Retorna (n_i, k_i^max) por linha, k_i^max = -(floor(log2(max(n_i,1)))+1)."""
        W_hat = self.get_ternary_weights().detach()
        n_int = (W_hat != 0).sum(dim=1).to(torch.long).clamp(0, self.in_features)
        n = n_int.to(torch.float32)
        kmax = self._kmax_table[n_int]
        return n, kmax

    def effective_exponents(self) -> torch.Tensor:
        k_free = torch.clamp(
            torch.round(self.log2_scale.detach()), self.k_min, self.k_max
        )
        if not self.banach_lock:
            return k_free
        _, kmax = self.banach_caps()
        return torch.minimum(k_free, kmax)

    def forward_tangent(
        self, v: torch.Tensor, hard: bool = False, tau: float = 0.05
    ) -> torch.Tensor:
        if hard:
            cap = None
            if self.banach_lock:
                _, kmax = self.banach_caps()
                cap = kmax
            prep = _prepare_hard_shift(self, cap=cap)
            return _apply_hard_shift(v, prep)
        cap = None
        if self.banach_lock:
            _, kmax = self.banach_caps()
            cap = kmax
        prep = _prepare_soft_shift(self, cap=cap)
        return _apply_soft_shift(self, v, prep)

    def banach_certificate(self) -> Dict[str, Any]:
        n, kmax = self.banach_caps()
        k_free = torch.clamp(
            torch.round(self.log2_scale.detach()), self.k_min, self.k_max
        )
        k_eff = torch.minimum(k_free, kmax) if self.banach_lock else k_free
        products = torch.ldexp(n, k_eff.to(torch.int32))
        max_product = float(products.max().item()) if products.numel() else 0.0
        return {
            "banach_lock": bool(self.banach_lock),
            "n_i": [int(round(v)) for v in n.detach().cpu().tolist()],
            "k_i_max": [float(v) for v in kmax.detach().cpu().tolist()],
            "k_i_free": [float(v) for v in k_free.detach().cpu().tolist()],
            "k_i_eff": [float(v) for v in k_eff.detach().cpu().tolist()],
            "row_products": [float(v) for v in products.detach().cpu().tolist()],
            "max_product": max_product,
            "L_max": max_product,
            "rho_banach": 0.5 * (1.0 + max_product),
            "all_strictly_lt_1": bool((products < 1.0 - 1e-12).all().item()),
        }

    def forward(
        self, x: torch.Tensor, hard: bool = False, tau: float = 0.05
    ) -> torch.Tensor:
        return exp0(self.forward_tangent(x, hard=hard, tau=tau), self.c)


class HypT3AttractorModel(nn.Module):
    """Atrator hiperbolico ternario em laco (Banach ou Eq) com p=1."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 16,
        c: float = 0.25,
        n_iters: int = 8,
        variant: str = "banach",
        damping_p: int = 1,
        lam: float = 4.0,
        model_name: Optional[str] = None,
    ):
        super().__init__()
        variant = str(variant).lower()
        if variant not in ("banach", "eq"):
            raise ValueError(f"Variante desconhecida: {variant}")
        self.in_dim = int(in_dim)
        self.hidden_dim = int(hidden_dim)
        self.c = float(c)
        self.n_iters = int(n_iters)
        self.damping_p = int(damping_p)
        self.lam = float(lam)
        self.variant = variant
        self.is_hyperbolic = True
        if model_name is None:
            label = "Banach" if variant == "banach" else "Eq"
            model_name = f"Hyp-T3-{label}-R{n_iters}"
        self.model_name = model_name
        self.shift_in = TangentTernaryShiftLayer(
            self.in_dim, self.hidden_dim, self.c, apply_relu=False
        )
        init_core = -0.5 * math.log2(float(max(self.hidden_dim, 1))) - 1.0
        self.shift_core = TangentTernaryShiftLayerV2(
            self.hidden_dim,
            self.hidden_dim,
            self.c,
            init_log2_scale=init_core,
            banach_lock=(variant == "banach"),
            apply_relu=False,
        )

    def _clip_lambda(self, h: torch.Tensor) -> torch.Tensor:
        return torch.clamp(h, -self.lam, self.lam)

    def _prepare_context(self, hard: bool) -> Dict[str, Any]:
        cap = None
        if self.shift_core.banach_lock:
            _, kmax = self.shift_core.banach_caps()
            cap = kmax
        if hard:
            return {
                "in_prep": _prepare_hard_shift(self.shift_in),
                "core_prep": _prepare_hard_shift(self.shift_core, cap=cap),
            }
        return {
            "in_prep": _prepare_soft_shift(self.shift_in),
            "core_prep": _prepare_soft_shift(self.shift_core, cap=cap),
        }

    def _apply_layer(
        self, layer: TangentTernaryShiftLayer, v: torch.Tensor, prep: Dict[str, Any], hard: bool
    ) -> torch.Tensor:
        if hard:
            return _apply_hard_shift(v, prep)
        return _apply_soft_shift(layer, v, prep)

    def _initial_h0_with_context(
        self, x: torch.Tensor, ctx: Dict[str, Any], hard: bool
    ) -> torch.Tensor:
        return self._clip_lambda(
            self._apply_layer(self.shift_in, x, ctx["in_prep"], hard)
        )

    def _step_with_context(
        self,
        h: torch.Tensor,
        h0: torch.Tensor,
        ctx: Dict[str, Any],
        hard: bool,
    ) -> torch.Tensor:
        phi = self._apply_layer(self.shift_core, h, ctx["core_prep"], hard)
        u_clip = self._clip_lambda(phi + h0)
        diff = u_clip - h
        return h + _ldexp_neg(diff, self.damping_p)

    def step_from_state(
        self,
        h: torch.Tensor,
        h0: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
    ) -> torch.Tensor:
        """Aplica um passo T_x(h) com h0 fixo (usado tambem no teste de contracao)."""
        ctx = self._prepare_context(hard=hard)
        return self._step_with_context(h, h0, ctx, hard=hard)

    def forward_trajectory(
        self,
        x: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        collect_states: bool = False,
        initial_state: Optional[torch.Tensor] = None,
    ) -> Dict[str, Any]:
        T = self.n_iters if n_iters is None else int(n_iters)
        ctx = self._prepare_context(hard=hard)
        h0 = self._initial_h0_with_context(x, ctx, hard=hard)
        h = h0 if initial_state is None else initial_state
        states: List[torch.Tensor] = []
        if collect_states:
            states.append(h)
        delta_l1: List[torch.Tensor] = []
        norm_inf: List[torch.Tensor] = []
        for _ in range(T):
            h_new = self._step_with_context(h, h0, ctx, hard=hard)
            dh = h_new - h
            delta_l1.append(dh.abs().sum(dim=-1).mean())
            norm_inf.append(h_new.abs().max())
            h = h_new
            if collect_states:
                states.append(h)
        return {
            "h": h,
            "h0": h0,
            "n_iters": T,
            "delta_l1": delta_l1,
            "norm_inf": norm_inf,
            "states": states,
        }

    def forward(
        self,
        x: torch.Tensor,
        hard: bool = False,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
    ) -> torch.Tensor:
        out = self.forward_trajectory(
            x, hard=hard, tau=tau, n_iters=n_iters, collect_states=False
        )
        return exp0(out["h"], self.c)

    @torch.no_grad()
    def infer_adaptive_corrected(
        self,
        x: torch.Tensor,
        eps: float,
        max_steps: Optional[int] = None,
        cache: Optional[Dict[str, torch.Tensor]] = None,
        tau0: float = TAU0_DEFAULT,
        return_details: bool = False,
    ) -> Dict[str, Any]:
        """Inferencia dura com parada adaptativa corrigida e cache Zero-Delta."""
        B = x.shape[0]
        T = self.n_iters if max_steps is None else int(max_steps)
        if (
            cache is not None
            and "x" in cache
            and tuple(cache["x"].shape) == tuple(x.shape)
            and torch.equal(x, cache["x"])
        ):
            result: Dict[str, Any] = {
                "y": cache["y"].clone(),
                "h": cache["h"].clone(),
                "steps": torch.zeros(B, dtype=torch.long, device=x.device),
                "mean_steps": 0.0,
                "steps_sum": 0,
                "core_calls": 0,
                "core_ops": 0,
                "delta_x_zero": True,
                "all_converged": True,
            }
            if return_details:
                result["deltas"] = []
            return result

        ctx = self._prepare_context(hard=True)
        h0 = self._initial_h0_with_context(x, ctx, hard=True)
        h = h0.clone()
        steps = torch.full((B,), T, dtype=torch.long, device=x.device)
        active = torch.ones(B, dtype=torch.bool, device=x.device)
        core_calls = 0
        deltas_hist: List[torch.Tensor] = []
        for t in range(1, T + 1):
            idx = torch.nonzero(active, as_tuple=False).squeeze(-1)
            if idx.numel() == 0:
                break
            core_calls += 1
            h_act = h[idx]
            h0_act = h0[idx]
            phi = _apply_hard_shift(h_act, ctx["core_prep"])
            u_clip = self._clip_lambda(phi + h0_act)
            diff = u_clip - h_act
            h_new = h_act + _ldexp_neg(diff, self.damping_p)
            delta = corrected_relative_delta_l1(h_act, h_new, tau0=tau0)
            if return_details:
                delta_full = torch.zeros(B, dtype=delta.dtype, device=x.device)
                delta_full[idx] = delta.detach()
                deltas_hist.append(delta_full)
            converged = delta < float(eps)
            conv_idx = idx[converged]
            if conv_idx.numel() > 0:
                steps[conv_idx] = t
            h[idx] = h_new
            active[conv_idx] = False
        y = exp0(h, self.c)
        steps_sum = int(steps.sum().item())
        result = {
            "y": y,
            "h": h,
            "steps": steps,
            "mean_steps": float(steps.float().mean().item()),
            "steps_sum": steps_sum,
            "core_calls": int(core_calls),
            "core_ops": int(steps_sum * self.hidden_dim),
            "delta_x_zero": False,
            "all_converged": bool(not active.any()),
        }
        if return_details:
            result["deltas"] = deltas_hist
        return result

    @torch.no_grad()
    def embed_with_gate_stats(
        self,
        x: torch.Tensor,
        eps_gate: float = 0.05,
        n_iters: Optional[int] = None,
        tau0: float = TAU0_DEFAULT,
    ) -> Dict[str, Any]:
        """Embedding hard em R passos + delta_R corrigido + t* (eps_gate).

        Executa a trajetoria completa (todos os nos atualizados em todo t) e
        registra o primeiro t em que delta_t < eps_gate (t*=R se nao ocorrer)
        e o delta corrigido no passo final. Usado pelo portao anti-alucinacao.
        """
        T = self.n_iters if n_iters is None else int(n_iters)
        ctx = self._prepare_context(hard=True)
        h0 = self._initial_h0_with_context(x, ctx, hard=True)
        h = h0
        B = x.shape[0]
        first_hit = torch.full((B,), T + 1, dtype=torch.long, device=x.device)
        delta_last = torch.zeros(B, dtype=h.dtype, device=x.device)
        for t in range(1, T + 1):
            h_new = self._step_with_context(h, h0, ctx, hard=True)
            delta = corrected_relative_delta_l1(h, h_new, tau0=tau0)
            newly = (first_hit == T + 1) & (delta < float(eps_gate))
            first_hit[newly] = t
            delta_last = delta
            h = h_new
        t_star = torch.minimum(
            first_hit, torch.full_like(first_hit, T)
        )
        return {
            "y": exp0(h, self.c),
            "h": h,
            "delta_R": delta_last,
            "t_star": t_star,
            "R": int(T),
        }

    def dist_pairs(self, y_u: torch.Tensor, y_v: torch.Tensor) -> torch.Tensor:
        return poincare_dist_pairs(y_u, y_v, self.c)

    def dist_matrix(self, y: torch.Tensor) -> torch.Tensor:
        return poincare_dist_matrix(y, self.c)

    def radius(self, y: torch.Tensor) -> torch.Tensor:
        return hyperbolic_radius(y, self.c)


def build_competitor_run02(
    model_name: str,
    hidden_dim: int,
    c: float,
    in_dim: int = 32,
) -> nn.Module:
    """Fabrica modelos da run_02 e delega baselines para o EXP-002 run_01."""
    if model_name in ("Hyp-T3-Banach-R4", "Hyp-T3-Banach-R8"):
        n_iters = 4 if model_name.endswith("R4") else 8
        return HypT3AttractorModel(
            in_dim,
            hidden_dim,
            c,
            n_iters=n_iters,
            variant="banach",
            damping_p=1,
            model_name=model_name,
        )
    if model_name in ("Hyp-T3-Eq-R4", "Hyp-T3-Eq-R8"):
        n_iters = 4 if model_name.endswith("R4") else 8
        return HypT3AttractorModel(
            in_dim,
            hidden_dim,
            c,
            n_iters=n_iters,
            variant="eq",
            damping_p=1,
            model_name=model_name,
        )
    return build_competitor(model_name, hidden_dim, c, in_dim=in_dim)


def audit_attractor_ops_and_memory(
    model: HypT3AttractorModel, n_iters: Optional[int] = None
) -> Dict[str, Any]:
    """Auditoria de memoria/bits e operacoes para 1 forward duro completo."""
    T = model.n_iters if n_iters is None else int(n_iters)
    d_in = model.in_dim
    d = model.hidden_dim
    n_weights = d_in * d + d * d
    W_in = model.shift_in.get_ternary_weights().detach()
    W_core = model.shift_core.get_ternary_weights().detach()
    nnz_in = int((W_in != 0).sum().item())
    nnz_core = int((W_core != 0).sum().item())
    nnz = nnz_in + nnz_core

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    exponent_bits = (d + d) * EXPONENT_BITS
    effective_bits = packed_weight_bits + bias_bits + exponent_bits

    shifts_projection = d
    shifts_core = d * T
    shifts_damping = d * T
    shifts_weight_layers = shifts_projection + shifts_core
    total_shifts = shifts_weight_layers + shifts_damping
    adds_subs = nnz + d * (1 + 4 * T)
    clip_cmps = 2 * d * (1 + T)

    cert = model.shift_core.banach_certificate()
    return {
        "model": model.model_name,
        "variant": model.variant,
        "banach_lock": bool(model.shift_core.banach_lock),
        "damping_p": int(model.damping_p),
        "n_iters_audit": T,
        "in_dim": d_in,
        "hidden_dim": d,
        "n_weights": int(n_weights),
        "theoretical_weight_bits": float(theoretical_weight_bits),
        "effective_bits": float(effective_bits),
        "effective_kb": float(effective_bits / (8.0 * 1024.0)),
        "bias_bits": float(bias_bits),
        "exponent_bits": float(exponent_bits),
        "matrix_muls": 0,
        "scalar_muls": 0,
        "total_layer_muls": 0,
        "shifts_projection": int(shifts_projection),
        "shifts_core": int(shifts_core),
        "shifts_damping": int(shifts_damping),
        "shifts": int(shifts_weight_layers),
        "rms_shifts": 0,
        "total_shifts": int(total_shifts),
        "adds_subs": int(adds_subs),
        "max_cmps": int(clip_cmps),
        "weight_zero_fraction": float(1.0 - nnz / float(n_weights)),
        "iso_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]),
        "banach_rho": float(cert["rho_banach"]),
        "banach_cert_ok": bool(
            cert["all_strictly_lt_1"] if model.shift_core.banach_lock else True
        ),
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
            "denominator": "max(||h_{t-1}||_1, tau0=1.0)",
        },
    }


def audit_competitor_ops_and_memory_run02(model: nn.Module) -> Dict[str, Any]:
    if isinstance(model, HypT3AttractorModel):
        return audit_attractor_ops_and_memory(model)
    audit = dict(audit_competitor_ops_and_memory(model))
    audit.setdefault("variant", "baseline")
    audit.setdefault("banach_lock", False)
    audit.setdefault("banach_L_max", None)
    audit.setdefault("banach_rho", None)
    audit.setdefault("banach_cert_ok", None)
    audit.setdefault(
        "stopping_l1_ops_per_step",
        {"adds": 0, "divisions": 0, "comparisons": 0, "multiplications": 0},
    )
    return audit


__all__ = [
    "TAU0_DEFAULT",
    "DyadicShiftCapSTE",
    "TangentTernaryShiftLayerV2",
    "HypT3AttractorModel",
    "build_competitor_run02",
    "audit_attractor_ops_and_memory",
    "audit_competitor_ops_and_memory_run02",
    "corrected_relative_delta_l1",
]
