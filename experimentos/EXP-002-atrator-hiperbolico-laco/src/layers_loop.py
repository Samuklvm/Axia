"""Camadas do EXP-002: Hyp-T3-Loop (atrator ternario diadico) e ablacoes FP32."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import torch
import torch.nn as nn
import torch.nn.functional as F

from .exp001_bridge import (
    DyadicShiftSTE,
    HyperbolicTernaryShiftLayer,
    TernaryGatesMonotonicSTE,
    exp0,
    hyperbolic_radius,
    poincare_dist_matrix,
    poincare_dist_pairs,
    quantize_ternary,
)

PACKED_TRIT_BITS = 1.67
FP32_BITS = 32.0
EXPONENT_BITS = 5.0


def _ldexp_neg(diff: torch.Tensor, p: int) -> torch.Tensor:
    """Multiplicacao exata por 2^{-p} via deslocamento de expoente (ZERO MUL)."""
    exp = torch.tensor(-int(p), dtype=torch.int32, device=diff.device)
    return torch.ldexp(diff, exp)


class TangentTernaryShiftLayer(HyperbolicTernaryShiftLayer):
    """Camada Hyp-T3-Shift operando no espaco tangente (sem log0/exp0 internos).

    Reutiliza por heranca os parametros, inicializacao e metodos de quantizacao
    de HyperbolicTernaryShiftLayer do EXP-001.
    """

    def __init__(
        self,
        in_features: int,
        out_features: int,
        c: float,
        apply_relu: bool = False,
    ):
        super().__init__(
            in_features, out_features, c, apply_relu=apply_relu, rms_norm=False
        )

    def forward_tangent(
        self, v: torch.Tensor, hard: bool = False, tau: float = 0.05
    ) -> torch.Tensor:
        if hard:
            W_hat, _ = quantize_ternary(self.weight)
            P_bool = W_hat == 1.0
            N_bool = W_hat == -1.0
            v_exp = v.unsqueeze(1)
            pos_sum = torch.where(
                P_bool.unsqueeze(0), v_exp, torch.zeros_like(v_exp)
            ).sum(dim=-1)
            neg_sum = torch.where(
                N_bool.unsqueeze(0), v_exp, torch.zeros_like(v_exp)
            ).sum(dim=-1)
            signed = pos_sum - neg_sum
            k = torch.clamp(
                torch.round(self.log2_scale.detach()), self.k_min, self.k_max
            ).to(torch.int32)
            u = torch.ldexp(signed, k.unsqueeze(0)) + self.bias
        else:
            P, N = TernaryGatesMonotonicSTE.apply(self.weight)
            signed = F.linear(v, P - N)
            u = (
                DyadicShiftSTE.apply(
                    signed, self.log2_scale, self.k_min, self.k_max
                )
                + self.bias
            )
        if self.apply_relu:
            u = F.relu(u)
        return u

    def forward(self, x: torch.Tensor, hard: bool = False, tau: float = 0.05) -> torch.Tensor:
        return exp0(self.forward_tangent(x, hard=hard, tau=tau), self.c)


class HypT3LoopModel(nn.Module):
    """Atrator Hiperbolico Ternario em Laco (Hyp-T3-Loop).

    h0 = clip(HypT3Shift_in(x), -Lambda, +Lambda)
    u_t = HypT3Shift_core(h_{t-1}) + h0
    h_t = h_{t-1} + 2^{-p} * (clip(u_t, -Lambda, +Lambda) - h_{t-1})
    y = exp0^c(h_R)
    """

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 16,
        c: float = 0.25,
        n_iters: int = 4,
        damping_p: int = 2,
        lam: float = 4.0,
        model_name: Optional[str] = None,
    ):
        super().__init__()
        self.in_dim = int(in_dim)
        self.hidden_dim = int(hidden_dim)
        self.c = float(c)
        self.n_iters = int(n_iters)
        self.damping_p = int(damping_p)
        self.lam = float(lam)
        self.is_hyperbolic = True
        self.model_name = model_name or f"Hyp-T3-Loop-R{n_iters}"
        self.shift_in = TangentTernaryShiftLayer(
            self.in_dim, self.hidden_dim, self.c, apply_relu=False
        )
        self.shift_core = TangentTernaryShiftLayer(
            self.hidden_dim, self.hidden_dim, self.c, apply_relu=False
        )

    def _clip_lambda(self, h: torch.Tensor) -> torch.Tensor:
        return torch.clamp(h, -self.lam, self.lam)

    def forward_trajectory(
        self,
        x: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        collect_states: bool = False,
    ) -> Dict[str, Any]:
        T = self.n_iters if n_iters is None else int(n_iters)
        h0 = self._clip_lambda(
            self.shift_in.forward_tangent(x, hard=hard, tau=tau)
        )
        h = h0
        states: List[torch.Tensor] = []
        if collect_states:
            states.append(h)
        delta_l1: List[torch.Tensor] = []
        norm_inf: List[torch.Tensor] = []
        for _ in range(T):
            u = self.shift_core.forward_tangent(h, hard=hard, tau=tau) + h0
            u_clip = self._clip_lambda(u)
            diff = u_clip - h
            h_new = h + _ldexp_neg(diff, self.damping_p)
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
    def infer_adaptive(
        self,
        x: torch.Tensor,
        eps: float,
        max_steps: Optional[int] = None,
        cache: Optional[Dict[str, torch.Tensor]] = None,
        return_details: bool = False,
    ) -> Dict[str, Any]:
        """Inferencia dura com parada adaptativa por delta L1 e cache Zero-Delta."""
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
                "steps": torch.zeros(B, dtype=torch.long),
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

        h0 = self._clip_lambda(self.shift_in.forward_tangent(x, hard=True))
        h = h0
        steps = torch.full((B,), T, dtype=torch.long, device=x.device)
        active = torch.ones(B, dtype=torch.bool, device=x.device)
        core_calls = 0
        deltas_hist: List[torch.Tensor] = []
        for t in range(1, T + 1):
            if not bool(active.any()):
                break
            core_calls += 1
            u = self.shift_core.forward_tangent(h, hard=True) + h0
            u_clip = self._clip_lambda(u)
            diff = u_clip - h
            h_new = h + _ldexp_neg(diff, self.damping_p)
            dh = h_new - h
            denom = h.abs().sum(dim=-1) + 1e-6
            delta = dh.abs().sum(dim=-1) / denom
            deltas_hist.append(delta)
            converged = active & (delta < float(eps))
            steps = torch.where(converged, torch.full_like(steps, t), steps)
            h = torch.where(active.unsqueeze(-1), h_new, h)
            active = active & (~converged)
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

    def dist_pairs(self, y_u: torch.Tensor, y_v: torch.Tensor) -> torch.Tensor:
        return poincare_dist_pairs(y_u, y_v, self.c)

    def dist_matrix(self, y: torch.Tensor) -> torch.Tensor:
        return poincare_dist_matrix(y, self.c)

    def radius(self, y: torch.Tensor) -> torch.Tensor:
        return hyperbolic_radius(y, self.c)


class EucFP32LoopR4(nn.Module):
    """Ablacao euclidiana FP32 do laco amortecido (d=16, R=4, p=2, Lambda=4)."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 16,
        n_iters: int = 4,
        damping_p: int = 2,
        lam: float = 4.0,
    ):
        super().__init__()
        self.in_dim = int(in_dim)
        self.hidden_dim = int(hidden_dim)
        self.n_iters = int(n_iters)
        self.damping_p = int(damping_p)
        self.lam = float(lam)
        self.c = 0.0
        self.is_hyperbolic = False
        self.model_name = f"Euc-FP32-Loop-R{n_iters}"
        self.layer_in = nn.Linear(self.in_dim, self.hidden_dim)
        self.layer_core = nn.Linear(self.hidden_dim, self.hidden_dim)

    def forward_trajectory(
        self,
        x: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        collect_states: bool = False,
    ) -> Dict[str, Any]:
        T = self.n_iters if n_iters is None else int(n_iters)
        h0 = torch.clamp(self.layer_in(x), -self.lam, self.lam)
        h = h0
        states: List[torch.Tensor] = [h] if collect_states else []
        delta_l1: List[torch.Tensor] = []
        norm_inf: List[torch.Tensor] = []
        for _ in range(T):
            u = self.layer_core(h) + h0
            u_clip = torch.clamp(u, -self.lam, self.lam)
            dh = u_clip - h
            h_new = h + _ldexp_neg(dh, self.damping_p)
            step_dh = h_new - h
            delta_l1.append(step_dh.abs().sum(dim=-1).mean())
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
        return self.forward_trajectory(
            x, hard=hard, tau=tau, n_iters=n_iters, collect_states=False
        )["h"]

    def dist_pairs(self, y_u: torch.Tensor, y_v: torch.Tensor) -> torch.Tensor:
        diff_sq = ((y_u - y_v) ** 2).sum(dim=-1)
        return torch.sqrt(diff_sq.clamp(min=1e-12))

    def dist_matrix(self, y: torch.Tensor) -> torch.Tensor:
        dmat = torch.cdist(y, y, p=2.0)
        dmat.fill_diagonal_(0.0)
        return dmat

    def radius(self, y: torch.Tensor) -> torch.Tensor:
        return torch.sqrt((y * y).sum(dim=-1).clamp(min=1e-12))


def build_competitor(
    model_name: str,
    hidden_dim: int,
    c: float,
    in_dim: int = 32,
) -> nn.Module:
    """Fabrica os competidores do EXP-002."""
    if model_name == "Hyp-T3-Loop-R2":
        return HypT3LoopModel(in_dim, hidden_dim, c, n_iters=2, damping_p=2)
    if model_name == "Hyp-T3-Loop-R4":
        return HypT3LoopModel(in_dim, hidden_dim, c, n_iters=4, damping_p=2)
    if model_name == "Hyp-T3-Loop-R8":
        return HypT3LoopModel(in_dim, hidden_dim, c, n_iters=8, damping_p=2)
    if model_name == "Hyp-T3-Shift-Static":
        from .exp001_bridge import TwoLayerCompetitor

        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = "Hyp-T3-Shift-Static"
        return model
    if model_name == "Euc-FP32-Loop-R4":
        return EucFP32LoopR4(in_dim, hidden_dim, n_iters=4, damping_p=2)
    if model_name == "Euc-FP32-Static":
        from .exp001_bridge import TwoLayerCompetitor

        model = TwoLayerCompetitor("Euc-FP32", in_dim, hidden_dim, c=0.0)
        model.competitor_name = "Euc-FP32-Static"
        return model
    if model_name in ("Hyp-T3-Banach-R4", "Hyp-T3-Banach-R8", "Hyp-T3-Eq-R4", "Hyp-T3-Eq-R8"):
        from .layers_run02 import build_competitor_run02

        return build_competitor_run02(model_name, hidden_dim, c, in_dim=in_dim)
    raise ValueError(f"Modelo desconhecido no EXP-002: {model_name}")


def audit_loop_ops_and_memory(model: HypT3LoopModel, n_iters: Optional[int] = None) -> Dict[str, Any]:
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
    return {
        "model": "Hyp-T3-Loop",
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
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
        },
    }


def audit_euc_loop_ops_and_memory(model: EucFP32LoopR4) -> Dict[str, Any]:
    d_in, d, T = model.in_dim, model.hidden_dim, model.n_iters
    n_weights = d_in * d + d * d
    weight_bits = n_weights * FP32_BITS
    bias_bits = (d + d) * FP32_BITS
    effective_bits = weight_bits + bias_bits
    return {
        "model": model.model_name,
        "n_iters_audit": T,
        "in_dim": d_in,
        "hidden_dim": d,
        "n_weights": int(n_weights),
        "theoretical_weight_bits": float(weight_bits),
        "effective_bits": float(effective_bits),
        "effective_kb": float(effective_bits / (8.0 * 1024.0)),
        "bias_bits": float(bias_bits),
        "exponent_bits": 0.0,
        "matrix_muls": int(d_in * d + T * d * d),
        "scalar_muls": 0,
        "total_layer_muls": int(d_in * d + T * d * d),
        "shifts_projection": 0,
        "shifts_core": 0,
        "shifts_damping": int(d * T),
        "shifts": 0,
        "rms_shifts": 0,
        "total_shifts": int(d * T),
        "adds_subs": int(n_weights + d * (1 + 4 * T)),
        "max_cmps": int(2 * d * (1 + T)),
        "weight_zero_fraction": 0.0,
        "iso_memory_R_independent": False,
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
        },
    }


def audit_competitor_ops_and_memory(model: nn.Module) -> Dict[str, Any]:
    if isinstance(model, HypT3LoopModel):
        return audit_loop_ops_and_memory(model)
    if isinstance(model, EucFP32LoopR4):
        return audit_euc_loop_ops_and_memory(model)
    from .exp001_bridge import audit_model_ops_and_memory

    audit = audit_model_ops_and_memory(model)
    audit = dict(audit)
    audit["model"] = getattr(model, "competitor_name", model.model_name)
    return audit
