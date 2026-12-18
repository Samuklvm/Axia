"""Camadas/modelos da EXP-002 run_03: Hyp-T3-Banach-NL e Hyp-T3-Banach-NL-Rad.

- Shift-LeakyReLU diádico: sigma(z) = max(z, 2^-2 z) = z (z>=0) / ldexp(z,-2)
  (z<0). 1 comparacao + 1 bit-shift; Lipschitz exatamente 1; MUL=0.
- Hyp-T3-Banach-NL: mesmo nucleo Banach (popcount + ldexp), p=1, com
  sigma_shift(h_{t-1}) antes do nucleo. Contracao rho <= (1+L_max)/2 < 1
  preservada pelo Teorema de Banach.
- Hyp-T3-Banach-NL-Rad: idem + 1 expoente inteiro global k_out in [-2,2]
  (5 bits) na saida final: y = exp0^c(2^{k_out} h_R). No treino usa-se
  relaxacao continua 2^{s_out}; na inferencia dura arredonda-se para k_out
  via ldexp (MUL=0).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import torch
import torch.nn as nn

from .exp001_bridge import (
    exp0,
    hyperbolic_radius,
    poincare_dist_matrix,
    poincare_dist_pairs,
)
from .layers_loop import (
    EXPONENT_BITS,
    FP32_BITS,
    PACKED_TRIT_BITS,
    TangentTernaryShiftLayer,
    _ldexp_neg,
)
from .layers_run02 import (
    TAU0_DEFAULT,
    TangentTernaryShiftLayerV2,
    _apply_hard_shift,
    _apply_soft_shift,
    _prepare_hard_shift,
    _prepare_soft_shift,
    corrected_relative_delta_l1,
)

# Exponencial inteiro global da saida radial: [-2,-1,0,1,2] -> 5 valores (5 bits)
RADIAL_K_MIN = -2
RADIAL_K_MAX = 2
RADIAL_BITS = 5.0


class ShiftLeakyReLU(torch.autograd.Function):
    """sigma_shift(z) = max(z, 2^-2 z): 1 comparacao + 1 bit-shift, MUL=0."""

    @staticmethod
    def forward(ctx, z: torch.Tensor) -> torch.Tensor:
        pos = z >= 0
        neg_scaled = torch.ldexp(z, torch.tensor(-2, dtype=torch.int32, device=z.device))
        out = torch.where(pos, z, neg_scaled)
        ctx.save_for_backward(pos)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        (pos,) = ctx.saved_tensors
        neg_grad = torch.ldexp(grad_out, torch.tensor(-2, dtype=torch.int32, device=grad_out.device))
        grad = torch.where(pos, grad_out, neg_grad)
        return grad


def shift_leaky_relu(z: torch.Tensor) -> torch.Tensor:
    return ShiftLeakyReLU.apply(z)


class _RadialDyadicShiftSTE(torch.autograd.Function):
    """y = ldexp(h, k), k = clamp(round(s), kmin, kmax), com STE para s.

    s pode ser escalar (expoente global) ou vetor (expoente por coordenada).
    Forward usa exatamente o shift diadico inteiro (MUL=0), identico entre
    treino e inferencia; backward propaga para h via ldexp e para s via STE
    dL/ds = ln(2) * sum(grad_out * out).
    """

    @staticmethod
    def forward(ctx, h: torch.Tensor, s: torch.Tensor, k_min: int, k_max: int) -> torch.Tensor:
        k = torch.clamp(torch.round(s.detach()), int(k_min), int(k_max)).to(torch.int32)
        out = torch.ldexp(h, k)
        ctx.save_for_backward(out)
        ctx.k_int = k
        ctx.vector_scale = bool(s.dim() > 0)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        (out,) = ctx.saved_tensors
        k = ctx.k_int
        grad_h = torch.ldexp(grad_out, k)
        prod = grad_out * out
        if ctx.vector_scale:
            grad_s = math.log(2.0) * prod.sum(dim=0)
        else:
            grad_s = math.log(2.0) * prod.sum()
        return grad_h, grad_s, None, None


class RadialDyadicScale(nn.Module):
    """Expoente diadico k_out in [-2,2] na saida: y = exp0^c(ldexp(h, k_out)).

    - per_coord=False: 1 expoente global (5 bits).
    - per_coord=True: 1 expoente por coordenada (5 bits cada; +5*d bits).
    k_out = clip(round(s_out), -2, 2) e aplicado por ldexp (MUL=0) no treino
    (com STE) e na inferencia dura.
    """

    def __init__(self, init_scale: float = 1.0, dim: int = 1, per_coord: bool = False) -> None:
        super().__init__()
        self.k_min = int(RADIAL_K_MIN)
        self.k_max = int(RADIAL_K_MAX)
        self.dim = int(dim)
        self.per_coord = bool(per_coord)
        if self.per_coord:
            self.soft_scale = nn.Parameter(torch.full((self.dim,), float(init_scale), dtype=torch.float32))
        else:
            self.soft_scale = nn.Parameter(torch.tensor(float(init_scale), dtype=torch.float32))

    def k_tensor(self) -> torch.Tensor:
        k = torch.round(self.soft_scale.detach())
        return torch.clamp(k, self.k_min, self.k_max)

    def current_k(self):
        if self.per_coord:
            return [int(v) for v in self.k_tensor().to(torch.int32).tolist()]
        return int(self.k_tensor().to(torch.int32).item())

    def forward_soft(self, h: torch.Tensor) -> torch.Tensor:
        # Relaxacao continua 2^{s_out} * h no treino (gradiente forte e estavel);
        # na inferencia dura aplica-se o shift inteiro k_out = clip(round(s_out)).
        return torch.exp2(self.soft_scale) * h

    def forward_hard(self, h: torch.Tensor) -> torch.Tensor:
        k = self.k_tensor().to(torch.int32)
        return torch.ldexp(h, k)

    def forward(self, h: torch.Tensor, hard: bool = True) -> torch.Tensor:
        if hard:
            return self.forward_hard(h)
        return self.forward_soft(h)


class HypT3BanachNLModel(nn.Module):
    """Atrator Banach nao-linear (NL) ou com calibracao radial diadica (NL-Rad)."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 16,
        c: float = 0.25,
        n_iters: int = 8,
        variant: str = "nl",
        damping_p: int = 1,
        lam: float = 4.0,
        model_name: Optional[str] = None,
        radial_init: float = 1.0,
        radial_per_coord: bool = False,
    ) -> None:
        super().__init__()
        variant = str(variant).lower()
        if variant not in ("nl", "rad"):
            raise ValueError(f"variante desconhecida: {variant}")
        self.in_dim = int(in_dim)
        self.hidden_dim = int(hidden_dim)
        self.c = float(c)
        self.n_iters = int(n_iters)
        self.damping_p = int(damping_p)
        self.lam = float(lam)
        self.variant = variant
        self.is_hyperbolic = True
        if model_name is None:
            base = "Hyp-T3-Banach-NL" if variant == "nl" else "Hyp-T3-Banach-NL-Rad"
            model_name = f"{base}-R{n_iters}"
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
            banach_lock=True,
            apply_relu=False,
        )
        self.radial = (
            RadialDyadicScale(init_scale=radial_init, dim=self.hidden_dim, per_coord=radial_per_coord)
            if variant == "rad"
            else None
        )

    # ------------------------------------------------------------------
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

    def _initial_h0(self, x: torch.Tensor, ctx: Dict[str, Any], hard: bool) -> torch.Tensor:
        return self._clip_lambda(self._apply_layer(self.shift_in, x, ctx["in_prep"], hard))

    def _step_with_context(
        self, h: torch.Tensor, h0: torch.Tensor, ctx: Dict[str, Any], hard: bool
    ) -> torch.Tensor:
        z = shift_leaky_relu(h)
        phi = self._apply_layer(self.shift_core, z, ctx["core_prep"], hard)
        u_clip = self._clip_lambda(phi + h0)
        diff = u_clip - h
        return h + _ldexp_neg(diff, self.damping_p)

    def step_from_state(
        self, h: torch.Tensor, h0: torch.Tensor, hard: bool = True, tau: float = 0.05
    ) -> torch.Tensor:
        ctx = self._prepare_context(hard=hard)
        return self._step_with_context(h, h0, ctx, hard=hard)

    # ------------------------------------------------------------------
    def decode(self, h_state: torch.Tensor, hard: bool = True) -> torch.Tensor:
        if self.radial is None:
            return exp0(h_state, self.c)
        scaled = self.radial(h_state, hard=hard)
        return exp0(scaled, self.c)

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
        h0 = self._initial_h0(x, ctx, hard=hard)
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
        out = self.forward_trajectory(x, hard=hard, tau=tau, n_iters=n_iters, collect_states=False)
        return self.decode(out["h"], hard=hard)

    # ------------------------------------------------------------------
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
        h0 = self._initial_h0(x, ctx, hard=True)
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
            z_act = shift_leaky_relu(h_act)
            phi = _apply_hard_shift(z_act, ctx["core_prep"])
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
        y = self.decode(h, hard=True)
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
        T = self.n_iters if n_iters is None else int(n_iters)
        ctx = self._prepare_context(hard=True)
        h0 = self._initial_h0(x, ctx, hard=True)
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
        t_star = torch.minimum(first_hit, torch.full_like(first_hit, T))
        return {
            "y": self.decode(h, hard=True),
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

    # ------------------------------------------------------------------
    def radial_k(self):
        return None if self.radial is None else self.radial.current_k()

    def radial_soft_scale(self):
        if self.radial is None:
            return None
        if self.radial.per_coord:
            return [float(v) for v in self.radial.soft_scale.detach().tolist()]
        return float(self.radial.soft_scale.detach().item())

    def radial_per_coord(self) -> bool:
        return bool(self.radial is not None and self.radial.per_coord)


def build_competitor_run03(
    model_name: str,
    hidden_dim: int,
    c: float,
    in_dim: int = 32,
    radial_per_coord: bool = False,
) -> nn.Module:
    if model_name in ("Hyp-T3-Banach-NL-R4", "Hyp-T3-Banach-NL-R8"):
        n_iters = 4 if model_name.endswith("R4") else 8
        return HypT3BanachNLModel(
            in_dim, hidden_dim, c, n_iters=n_iters, variant="nl",
            damping_p=1, model_name=model_name,
        )
    if model_name == "Hyp-T3-Banach-NL-Rad-R8":
        return HypT3BanachNLModel(
            in_dim, hidden_dim, c, n_iters=8, variant="rad",
            damping_p=1, model_name=model_name, radial_per_coord=radial_per_coord,
        )
    raise ValueError(f"Modelo run_03 desconhecido: {model_name}")


def audit_banach_nl_ops_and_memory(model: HypT3BanachNLModel, n_iters: Optional[int] = None) -> Dict[str, Any]:
    T = model.n_iters if n_iters is None else int(n_iters)
    d_in = model.in_dim
    d = model.hidden_dim
    n_weights = d_in * d + d * d
    W_in = model.shift_in.get_ternary_weights().detach()
    W_core = model.shift_core.get_ternary_weights().detach()
    nnz = int((W_in != 0).sum().item()) + int((W_core != 0).sum().item())

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    exponent_bits = (d + d) * EXPONENT_BITS
    per_coord = bool(model.radial is not None and model.radial.per_coord)
    radial_bits = (RADIAL_BITS * (d if per_coord else 1)) if model.variant == "rad" else 0.0
    effective_bits = packed_weight_bits + bias_bits + exponent_bits + radial_bits

    shifts_projection = d
    shifts_core = d * T
    shifts_damping = d * T
    shifts_activation = d * T  # ldexp no ramo negativo de sigma_shift
    shifts_output = ((d if per_coord else 1) if model.variant == "rad" else 0)
    total_shifts = shifts_projection + shifts_core + shifts_damping + shifts_activation + shifts_output
    adds_subs = nnz + d * (1 + 4 * T)
    clip_cmps = 2 * d * (1 + T)
    sigma_cmps = d * T

    cert = model.shift_core.banach_certificate()
    return {
        "model": model.model_name,
        "variant": model.variant,
        "banach_lock": True,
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
        "radial_bits": float(radial_bits),
        "matrix_muls": 0,
        "scalar_muls": 0,
        "total_layer_muls": 0,
        "shifts_projection": int(shifts_projection),
        "shifts_core": int(shifts_core),
        "shifts_damping": int(shifts_damping),
        "shifts_activation": int(shifts_activation),
        "shifts_output_scale": int(shifts_output),
        "shifts": int(shifts_projection + shifts_core),
        "rms_shifts": 0,
        "total_shifts": int(total_shifts),
        "adds_subs": int(adds_subs),
        "max_cmps": int(clip_cmps),
        "sigma_shift_cmps": int(sigma_cmps),
        "weight_zero_fraction": float(1.0 - nnz / float(n_weights)),
        "iso_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]),
        "banach_rho": float(cert["rho_banach"]),
        "banach_cert_ok": bool(cert["all_strictly_lt_1"]),
        "radial_k_out": model.radial_k(),
        "radial_soft_scale": model.radial_soft_scale(),
        "radial_per_coord": bool(per_coord),
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
            "denominator": "max(||h_{t-1}||_1, tau0=1.0)",
        },
    }
