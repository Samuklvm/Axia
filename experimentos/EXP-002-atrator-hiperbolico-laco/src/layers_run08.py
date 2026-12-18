"""Camadas/modelos da EXP-002 run_08: DualSparse + IsoCSD-16 v8 + damping p_i.

Refino de elite sobre a run_07 (atrator autônomo no tempo):
  - IsoCSD-16 v8 unimodular: alpha_soft = 0.25 + 1.25 * sigmoid(u), init 0.50,
    wd=0; quantização STE para o vizinho mais próximo da tabela T16_v8 já a
    partir do passo 80 (max |alpha_hard - alpha_soft| <= 0.0625).
  - Projeção esparsa dupla: W_in Top-K_in (10 ou 12) ternário por linha + W_core
    Top-K_core (5 ou 7); fixed_adds cai para 480-544.
  - Amortecimento diádico por coordenada p_i in {1,2} (1 bit/coord = 32 bits,
    STE), aplicado via >> p_i (MUL=0).
  - Parada adaptativa com tau0 = 4.0 (potência de 2 exata) e peso extra de
    equilíbrio para a raiz.

Memória d=32 (d_in=32): pesos 2048*1.67=3420.16 + biases 2048 + k_in 160 +
m_i 64 + IsoCSD-16 4 + p_i 32 = 5728.16 bits = 0.6992 KB = 2.854% de Euc-FP32 d=64.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

from .exp001_bridge import TwoLayerCompetitor, exp0
from .layers_run04 import HypT3SparseBanachModel, shift_sat
from .layers_run05 import audit_static_v5_ops_and_memory
from .layers_run07 import ISO16_V7_MAX_ADDS, ISO16_V7_MAX_SHIFTS, _apply_terms
from .layers_run02 import (
    DyadicShiftCapSTE,
    TAU0_DEFAULT,
    _prepare_hard_shift,
    _prepare_soft_shift,
    corrected_relative_delta_l1,
)
from .layers_loop import EXPONENT_BITS, FP32_BITS, PACKED_TRIT_BITS

S5D10 = "Hyp-T3-SB5-Dual10-Iso16-R8"
S5D12 = "Hyp-T3-SB5-Dual12-Iso16-R8"
S7D12 = "Hyp-T3-SB7-Dual12-Iso16-R8"
STATIC_V8 = "Hyp-T3-Shift-Static-v8"
RUN08_MODELS = [S5D10, S5D12, S7D12]

ISO16_BITS = 4.0
P_BITS_TOTAL = 32.0  # 1 bit por coordenada
# Tabela IsoCSD-16 v8: 16 escalas em [0.25, 1.5] com gap maximo 0.125
# (logo |alpha_hard - alpha_soft| <= 0.0625 sempre), todas em CSD-2/3 exato.
ISO16_TABLE: List[float] = [
    0.25, 0.3125, 0.34375, 0.375, 0.40625, 0.4375, 0.5, 0.5625,
    0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.375, 1.5,
]
ISO16_TERMS: List[List[Tuple[int, int]]] = [
    [(1, -2)],
    [(1, -2), (1, -4)],
    [(1, -2), (1, -4), (1, -5)],
    [(1, -1), (-1, -3)],
    [(1, -1), (-1, -3), (1, -5)],
    [(1, -1), (-1, -4)],
    [(1, -1)],
    [(1, -1), (1, -4)],
    [(1, -1), (1, -3)],
    [(1, -1), (1, -2)],
    [(1, 0), (-1, -3)],
    [(1, 0)],
    [(1, 0), (1, -3)],
    [(1, 0), (1, -2)],
    [(1, 0), (1, -2), (1, -3)],
    [(1, 0), (1, -1)],
]


def _check_table_v8() -> None:
    assert len(ISO16_TABLE) == 16 and len(ISO16_TERMS) == 16
    for val, terms in zip(ISO16_TABLE, ISO16_TERMS):
        assert 1 <= len(terms) <= 3
        assert abs(sum(s * 2.0 ** e for s, e in terms) - val) < 1e-12
    gaps = [ISO16_TABLE[i + 1] - ISO16_TABLE[i] for i in range(15)]
    assert max(gaps) <= 0.125 + 1e-12, f"gap maximo {max(gaps)} > 0.125"


_check_table_v8()
TAU0_V8 = 4.0
ALPHA_MIN = 0.25
ALPHA_MAX = 1.50
ALPHA_SPAN = 1.25


def _alpha_init_logit(alpha_init: float = 0.50) -> float:
    p = (float(alpha_init) - ALPHA_MIN) / ALPHA_SPAN
    p = min(max(p, 1e-6), 1.0 - 1e-6)
    return float(math.log(p / (1.0 - p)))


class IsoCSD16ReadoutV8(nn.Module):
    """Escala global única alpha_soft = 0.25 + 1.25*sigmoid(u) em T16_v8."""

    def __init__(self, dim: int, c: float, alpha_init: float = 0.50) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        self.u = nn.Parameter(torch.tensor(_alpha_init_logit(alpha_init), dtype=torch.float32))
        self.register_buffer("table", torch.tensor(ISO16_TABLE, dtype=torch.float32), persistent=False)

    @property
    def alpha_soft(self) -> torch.Tensor:
        return ALPHA_MIN + ALPHA_SPAN * torch.sigmoid(self.u)

    def _clamped_alpha(self) -> torch.Tensor:
        return self.alpha_soft

    def hard_index_for(self, a: float) -> int:
        dists = [abs(float(a) - v) for v in ISO16_TABLE]
        return int(min(range(len(dists)), key=lambda i: dists[i]))

    def hard_index(self) -> int:
        return self.hard_index_for(float(self._clamped_alpha().detach().item()))

    def hard_alpha_value(self) -> float:
        return float(ISO16_TABLE[self.hard_index()])

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        idx = self.hard_index()
        return _apply_terms(h, ISO16_TERMS[idx], h.device)

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        return self.alpha_soft * h

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        idx = self.hard_index()
        alpha_h = float(ISO16_TABLE[idx])
        a_cur = self.alpha_soft
        alpha = a_cur + (alpha_h - a_cur).detach()
        return alpha * h

    def summary(self) -> Dict[str, Any]:
        idx = self.hard_index()
        terms = ISO16_TERMS[idx]
        a = float(self._clamped_alpha().detach().item())
        return {
            "index": int(idx),
            "alpha": float(ISO16_TABLE[idx]),
            "alpha_soft": float(a),
            "u": float(self.u.detach().item()),
            "abs_quant_err": float(abs(float(ISO16_TABLE[idx]) - a)),
            "max_quant_err_bound": 0.0625,
            "bits": float(ISO16_BITS),
            "table_size": len(ISO16_TABLE),
            "n_terms": int(len(terms)),
            "terms": [[int(s), int(e)] for s, e in terms],
            "shifts": int(len(terms)),
            "adds_subs": int(max(0, len(terms) - 1)),
            "table_version": "v8",
        }


class _TopKGatesExactSTE(torch.autograd.Function):
    """Top-K ternário exato por linha (popcount == K sempre) com STE."""

    @staticmethod
    def forward(ctx, W: torch.Tensor, K: int):
        with torch.no_grad():
            k = min(int(K), W.shape[1])
            idx = torch.topk(W.abs(), k=k, dim=1, largest=True, sorted=False).indices
            zeros = torch.zeros_like(W)
            sgn = torch.where(W >= 0, torch.ones_like(W), -torch.ones_like(W))
            W_hat = zeros.scatter(1, idx, torch.gather(sgn, 1, idx))
            P = (W_hat > 0.5).to(W.dtype)
            N = (W_hat < -0.5).to(W.dtype)
        return P, N

    @staticmethod
    def backward(ctx, grad_P: torch.Tensor, grad_N: torch.Tensor):
        return grad_P - grad_N, None


class DualSparseTernaryShiftLayer(nn.Module):
    """Projeção de entrada ternária Top-K_in por linha + bit-shift diádico."""

    def __init__(
        self,
        in_features: int,
        out_features: int,
        c: float,
        K_in: int = 10,
        apply_relu: bool = False,
        shift_in_log2_init: float = 1.0,
    ) -> None:
        super().__init__()
        self.in_features = int(in_features)
        self.out_features = int(out_features)
        self.c = float(c)
        self.K = int(K_in)
        self.apply_relu = bool(apply_relu)
        self.k_min = -12
        self.k_max = 4
        self.weight = nn.Parameter(torch.empty(self.out_features, self.in_features))
        nn.init.xavier_uniform_(self.weight)
        self.log2_scale = nn.Parameter(torch.full((self.out_features,), float(shift_in_log2_init)))
        self.bias = nn.Parameter(torch.zeros(self.out_features))

    def get_ternary_weights(self) -> torch.Tensor:
        with torch.no_grad():
            k = min(self.K, self.in_features)
            idx = torch.topk(self.weight.abs(), k=k, dim=1, largest=True, sorted=False).indices
            zeros = torch.zeros_like(self.weight)
            sgn = torch.where(self.weight >= 0, torch.ones_like(self.weight), -torch.ones_like(self.weight))
            return zeros.scatter(1, idx, torch.gather(sgn, 1, idx))

    def prepare_hard(self) -> Dict[str, Any]:
        W_hat = self.get_ternary_weights()
        return {"W": W_hat.to(self.weight.dtype), "P": W_hat == 1.0, "N": W_hat == -1.0}

    def prepare_soft(self, quant_warmup: float = 1.0) -> Dict[str, Any]:
        w = float(min(max(quant_warmup, 0.0), 1.0))
        P, N = _TopKGatesExactSTE.apply(self.weight, self.K)
        PN = P - N
        if w >= 1.0 - 1e-12:
            W_use = PN
        else:
            denom = self.weight.abs().mean().detach() + 1e-8
            W_cont = self.weight / denom * math.sqrt(float(self.K) / float(self.in_features))
            W_use = (1.0 - w) * W_cont + w * PN
        return {"W": W_use}

    def apply_hard(self, v: torch.Tensor, prep: Dict[str, Any]) -> torch.Tensor:
        k = torch.clamp(torch.round(self.log2_scale.detach()), self.k_min, self.k_max).to(torch.int32)
        signed = F.linear(v, prep["W"])
        u = torch.ldexp(signed, k.unsqueeze(0)) + self.bias
        return F.relu(u) if self.apply_relu else u

    def apply_soft(self, v: torch.Tensor, prep: Dict[str, Any]) -> torch.Tensor:
        signed = F.linear(v, prep["W"])
        u = DyadicShiftCapSTE.apply(signed, self.log2_scale, self.k_min, self.k_max, None) + self.bias
        return F.relu(u) if self.apply_relu else u


class HypT3DualSparseIso16Model(HypT3SparseBanachModel):
    """Sparse-CSD-Banach autônomo + W_in esparsa + IsoCSD-16 v8 + damping p_i."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 32,
        c: float = 0.25,
        n_iters: int = 8,
        K_core: int = 5,
        K_in: int = 10,
        damping_p: int = 1,
        lam: float = 4.0,
        model_name: Optional[str] = None,
        shift_in_log2_init: float = 1.0,
        alpha_init: float = 0.50,
        p_logit_init: float = -0.5,
    ) -> None:
        super().__init__(
            in_dim=in_dim, hidden_dim=hidden_dim, c=c, n_iters=n_iters, K=K_core,
            damping_p=damping_p, lam=lam, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
        self.K_in = int(K_in)
        self.K_core = int(K_core)
        self.shift_in = DualSparseTernaryShiftLayer(
            in_dim, hidden_dim, c, K_in=K_in, apply_relu=False, shift_in_log2_init=shift_in_log2_init
        )
        self.p_logits = nn.Parameter(torch.full((self.hidden_dim,), float(p_logit_init), dtype=torch.float32))
        self.readout = IsoCSD16ReadoutV8(self.hidden_dim, self.c, alpha_init=alpha_init)
        self.variant = f"sb{K_core}_dual{K_in}_iso16_v8"
        self.readout_quantized = False
        self.damping_p = 1  # legado; p_i por coordenada e a fonte efetiva

    def set_readout_quantized(self, quantized: bool) -> None:
        self.readout_quantized = bool(quantized)

    def decode(self, h_state: torch.Tensor, hard: bool = True) -> torch.Tensor:
        if hard:
            scaled = self.readout.scale_hard(h_state)
        elif bool(self.readout_quantized):
            scaled = self.readout.scale_ste(h_state)
        else:
            scaled = self.readout.scale_soft(h_state)
        return exp0(scaled, self.c)

    def p_hard_int(self) -> torch.Tensor:
        p_soft = 1.0 + torch.sigmoid(self.p_logits)
        return torch.where(p_soft >= 1.5, torch.full_like(p_soft, 2.0), torch.full_like(p_soft, 1.0)).to(torch.int32)

    def _prepare_context(self, hard: bool, quant_warmup: float = 1.0) -> Dict[str, Any]:
        if hard:
            in_prep = self.shift_in.prepare_hard()
            core_prep = self.core.prepare_hard()
        else:
            in_prep = self.shift_in.prepare_soft(quant_warmup)
            core_prep = self.core.prepare_soft()
        p_soft = 1.0 + torch.sigmoid(self.p_logits)
        p_hard = torch.where(p_soft >= 1.5, torch.full_like(p_soft, 2.0), torch.full_like(p_soft, 1.0))
        # STE: valor forward = p_hard; gradiente = d/dp_logits (via p_soft)
        p_used = p_soft + (p_hard - p_soft).detach()
        return {
            "hard": bool(hard), "in_prep": in_prep, "core_prep": core_prep,
            "quant_warmup": float(quant_warmup),
            "p_hard": p_hard.to(torch.int32), "p_used": p_used,
        }

    def _apply_input(self, x: torch.Tensor, ctx: Dict[str, Any]) -> torch.Tensor:
        if ctx["hard"]:
            raw = self.shift_in.apply_hard(x, ctx["in_prep"])
        else:
            raw = self.shift_in.apply_soft(x, ctx["in_prep"])
        return shift_sat(raw)

    def _step_with_context(self, h: torch.Tensor, x_tilde: torch.Tensor, ctx: Dict[str, Any]) -> torch.Tensor:
        z = shift_sat(h)
        if ctx["hard"]:
            phi = self.core.apply_hard(z, ctx["core_prep"], with_bias=True)
            u_clip = self._clip_lambda(phi + x_tilde)
            diff = u_clip - h
            return h + torch.ldexp(diff, -ctx["p_hard"].unsqueeze(0))
        phi = self.core.apply_soft(
            z, ctx["core_prep"], quant_warmup=ctx.get("quant_warmup", 1.0), with_bias=True
        )
        u_clip = self._clip_lambda(phi + x_tilde)
        factor = torch.exp2(-ctx["p_used"]).unsqueeze(0)
        return h + factor * (u_clip - h)

    # ------------------------------------------------------------------
    @torch.no_grad()
    def infer_adaptive_corrected(
        self, x: torch.Tensor, eps: float, max_steps: Optional[int] = None,
        cache: Optional[Dict[str, torch.Tensor]] = None, tau0: float = TAU0_V8,
        return_details: bool = False,
    ) -> Dict[str, Any]:
        B = x.shape[0]
        T = self.n_iters if max_steps is None else int(max_steps)
        if (
            cache is not None and "x" in cache and tuple(cache["x"].shape) == tuple(x.shape)
            and torch.equal(x, cache["x"])
        ):
            result: Dict[str, Any] = {
                "y": cache["y"].clone(), "h": cache["h"].clone(),
                "steps": torch.zeros(B, dtype=torch.long, device=x.device),
                "mean_steps": 0.0, "steps_sum": 0, "core_calls": 0, "core_ops": 0,
                "delta_x_zero": True, "all_converged": True,
            }
            if return_details:
                result["deltas"] = []
            return result
        ctx = self._prepare_context(hard=True)
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0.clone()
        steps = torch.full((B,), T, dtype=torch.long, device=x.device)
        active = torch.ones(B, dtype=torch.bool, device=x.device)
        p = ctx["p_hard"].unsqueeze(0)
        core_calls = 0
        deltas_hist: List[torch.Tensor] = []
        for t in range(1, T + 1):
            idx = torch.nonzero(active, as_tuple=False).squeeze(-1)
            if idx.numel() == 0:
                break
            core_calls += 1
            h_act = h[idx]
            z_act = shift_sat(h_act)
            phi = self.core.apply_hard(z_act, ctx["core_prep"], with_bias=True)
            u_clip = self._clip_lambda(phi + x_tilde[idx])
            h_new = h_act + torch.ldexp(u_clip - h_act, -p)
            delta = corrected_relative_delta_l1(h_act, h_new, tau0=float(tau0))
            if return_details:
                df = torch.zeros(B, dtype=delta.dtype, device=x.device)
                df[idx] = delta.detach()
                deltas_hist.append(df)
            conv_idx = idx[delta < float(eps)]
            if conv_idx.numel() > 0:
                steps[conv_idx] = t
            h[idx] = h_new
            active[conv_idx] = False
        y = self.decode(h, hard=True)
        steps_sum = int(steps.sum().item())
        result = {
            "y": y, "h": h, "steps": steps, "mean_steps": float(steps.float().mean().item()),
            "steps_sum": steps_sum, "core_calls": int(core_calls),
            "core_ops": int(steps_sum * self.hidden_dim), "delta_x_zero": False,
            "all_converged": bool(not active.any()),
        }
        if return_details:
            result["deltas"] = deltas_hist
        return result

    @torch.no_grad()
    def infer_adaptive_coord_freeze(
        self, x: torch.Tensor, eps: float, eta: float, max_steps: Optional[int] = None,
        cache: Optional[Dict[str, torch.Tensor]] = None, tau0: float = TAU0_V8,
    ) -> Dict[str, Any]:
        B = x.shape[0]
        T = self.n_iters if max_steps is None else int(max_steps)
        if (
            cache is not None and "x" in cache and tuple(cache["x"].shape) == tuple(x.shape)
            and torch.equal(x, cache["x"])
        ):
            return {
                "y": cache["y"].clone(), "h": cache["h"].clone(),
                "steps": torch.zeros(B, dtype=torch.long, device=x.device),
                "mean_steps": 0.0, "steps_sum": 0, "core_calls": 0, "core_ops": 0,
                "delta_x_zero": True, "all_converged": True,
                "mean_frozen_fraction_final": 0.0, "frozen_fraction_steps_mean": 0.0,
                "core_rows_full": 0, "core_rows_effective": 0,
                "core_rows_union_computed": 0, "core_rows_saved_fraction": 0.0,
            }
        ctx = self._prepare_context(hard=True)
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0.clone()
        h_prev = h0.clone()
        frozen = torch.zeros(B, self.hidden_dim, dtype=torch.bool, device=x.device)
        frozen_final = torch.zeros(B, dtype=torch.float32, device=x.device)
        steps = torch.full((B,), T, dtype=torch.long, device=x.device)
        active = torch.ones(B, dtype=torch.bool, device=x.device)
        p = ctx["p_hard"].unsqueeze(0)
        core_calls = 0
        rows_full = rows_eff = rows_union = 0
        frozen_steps_sum = 0.0
        active_steps_count = 0
        for t in range(1, T + 1):
            idx = torch.nonzero(active, as_tuple=False).squeeze(-1)
            if idx.numel() == 0:
                break
            core_calls += 1
            h_act = h[idx]
            n_act = int(idx.numel())
            if t >= 2:
                delta_c = (h_act - h_prev[idx]).abs()
                newly = (~frozen[idx]) & (delta_c < float(eta))
                frozen[idx] = frozen[idx] | newly
            frz = frozen[idx]
            rows_needed = torch.nonzero((~frz).any(dim=0), as_tuple=False).squeeze(-1)
            if rows_needed.numel() == 0:
                h_new = h_act.clone()
            else:
                z = shift_sat(h_act)
                prep = ctx["core_prep"]
                sub = {
                    "P": prep["P"][rows_needed], "N": prep["N"][rows_needed],
                    "k1": prep["k1"][rows_needed], "k2": prep["k2"][rows_needed],
                    "sign": prep["sign"][rows_needed], "active": prep["active"][rows_needed],
                    "bias": self.core.bias,
                }
                phi_sub = self.core.apply_hard(z, sub, with_bias=False)
                phi_full = torch.zeros_like(h_act)
                phi_full[:, rows_needed] = phi_sub
                u_clip = self._clip_lambda(phi_full + x_tilde[idx] + self.core.bias)
                h_cand = h_act + torch.ldexp(u_clip - h_act, -p)
                h_new = torch.where(frz, h_act, h_cand)
            rows_full += n_act * self.hidden_dim
            rows_union += n_act * int(rows_needed.numel())
            nonfrz = (~frz).sum(dim=1)
            rows_eff += int(nonfrz.sum().item())
            frozen_steps_sum += float(frz.float().mean(dim=1).sum().item())
            active_steps_count += n_act
            delta = corrected_relative_delta_l1(h_act, h_new, tau0=float(tau0))
            conv_idx = idx[delta < float(eps)]
            if conv_idx.numel() > 0:
                steps[conv_idx] = t
                frozen_final[conv_idx] = frozen[conv_idx].float().mean(dim=1)
            h[idx] = h_new
            h_prev[idx] = h_act
            active[conv_idx] = False
        still = torch.nonzero(active, as_tuple=False).squeeze(-1)
        if still.numel() > 0:
            frozen_final[still] = frozen[still].float().mean(dim=1)
        y = self.decode(h, hard=True)
        steps_sum = int(steps.sum().item())
        saved = 1.0 - float(rows_eff) / float(max(rows_full, 1))
        return {
            "y": y, "h": h, "steps": steps, "mean_steps": float(steps.float().mean().item()),
            "steps_sum": steps_sum, "core_calls": int(core_calls),
            "core_ops": int(steps_sum * self.hidden_dim), "delta_x_zero": False,
            "all_converged": bool(not active.any()),
            "mean_frozen_fraction_final": float(frozen_final.mean().item()),
            "frozen_fraction_steps_mean": float(frozen_steps_sum / max(active_steps_count, 1)),
            "core_rows_full": int(rows_full), "core_rows_effective": int(rows_eff),
            "core_rows_union_computed": int(rows_union),
            "core_rows_saved_fraction": float(saved),
        }


def build_competitor_run08(
    model_name: str, hidden_dim: int = 32, c: float = 0.25, in_dim: int = 32,
    shift_in_log2_init: float = 1.0,
) -> nn.Module:
    spec = {
        S5D10: (5, 10), S5D12: (5, 12), S7D12: (7, 12),
    }
    if model_name in spec:
        k_core, k_in = spec[model_name]
        return HypT3DualSparseIso16Model(
            in_dim, hidden_dim, c, n_iters=8, K_core=k_core, K_in=k_in, damping_p=1,
            model_name=model_name, shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == STATIC_V8:
        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = STATIC_V8
        return model
    if model_name == "Euc-FP32-Static":
        from .layers_loop import build_competitor
        model = build_competitor("Euc-FP32-Static", hidden_dim=hidden_dim, c=0.0, in_dim=in_dim)
        model.competitor_name = "Euc-FP32-Static"
        return model
    raise ValueError(f"Modelo run_08 desconhecido: {model_name}")


# ---------------------------------------------------------------------------
# Auditoria
# ---------------------------------------------------------------------------


def audit_static_v8_ops_and_memory(model: nn.Module) -> Dict[str, Any]:
    raw = dict(audit_static_v5_ops_and_memory(model))
    raw["model"] = getattr(model, "competitor_name", STATIC_V8)
    raw["variant"] = "static_v8"
    raw["fwht_used"] = False
    raw["g_spec"] = None
    raw["banach_sigma_max_l2"] = None
    raw["banach_rho_l2"] = None
    return raw


def audit_dualsparse_iso16_ops_and_memory(model: nn.Module, n_iters: Optional[int] = None) -> Dict[str, Any]:
    if not isinstance(model, HypT3DualSparseIso16Model):
        return audit_static_v8_ops_and_memory(model)
    T = model.n_iters if n_iters is None else int(n_iters)
    d_in, d, K_core, K_in = model.in_dim, model.hidden_dim, model.K_core, model.K_in
    n_weights = d_in * d + d * d
    W_in = model.shift_in.get_ternary_weights().detach()
    in_counts = (W_in.abs() > 0.5).sum(dim=1)
    nnz_in = int(in_counts.sum().item())
    pop_in_max = int(in_counts.max().item())
    pop_in_min = int(in_counts.min().item())
    _P, _N, W_hat = model.core.hard_gates()
    n_rows = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
    nnz_core = int(n_rows.sum().item())
    cert = model.core.banach_certificate()

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    k_in_bits = d * EXPONENT_BITS
    m_bits = d * 2.0
    iso_bits = float(ISO16_BITS)
    p_bits = float(P_BITS_TOTAL)
    effective_bits = packed_weight_bits + bias_bits + k_in_bits + m_bits + iso_bits + p_bits
    effective_kb = effective_bits / (8.0 * 1024.0)
    pct_bits = 100.0 * effective_kb / 24.5

    shifts_projection = d
    shifts_input_sat = d
    shifts_core = 2 * d * T
    shifts_core_sat = d * T
    shifts_damping = d * T
    shifts_output_scale = ISO16_V7_MAX_SHIFTS * d
    fixed_shifts = shifts_projection + shifts_input_sat + shifts_output_scale
    per_step_shifts = 4 * d
    total_shifts = fixed_shifts + T * per_step_shifts

    fixed_adds = (nnz_in + d) + 2 * d + ISO16_V7_MAX_ADDS * d
    per_step_adds = nnz_core + 7 * d
    adds_subs = fixed_adds + T * per_step_adds
    max_cmps = 2 * d + 2 * d + T * (2 * d + 2 * d)

    readout = model.readout.summary()
    p_hard = model.p_hard_int().cpu().tolist()
    k_in_q = torch.clamp(
        torch.round(model.shift_in.log2_scale.detach()), model.shift_in.k_min, model.shift_in.k_max
    )
    return {
        "model": model.model_name, "variant": model.variant, "is_loop": True,
        "K": int(K_core), "K_core": int(K_core), "K_in": int(K_in),
        "damping_p": int(TAU0_V8), "tau0_parada": float(TAU0_V8),
        "banach_lock": True, "n_iters_audit": T,
        "in_dim": d_in, "hidden_dim": d, "n_weights": int(n_weights),
        "theoretical_weight_bits": float(theoretical_weight_bits),
        "effective_bits": float(effective_bits), "effective_kb": float(effective_kb),
        "bits_pct_vs_euc64": float(pct_bits),
        "bias_bits": float(bias_bits), "exponent_bits": float(k_in_bits), "k_in_bits": float(k_in_bits),
        "m_bits": float(m_bits), "iso16_bits": float(iso_bits), "iso_bits": float(iso_bits),
        "p_bits": float(p_bits), "csd2_bits": 0.0, "radial_bits": 0.0,
        "matrix_muls": 0, "scalar_muls": 0, "total_layer_muls": 0,
        "fwht_used": False, "g_spec": None, "banach_sigma_max_l2": None, "banach_rho_l2": None,
        "shifts_projection": int(shifts_projection), "shifts_input_sat": int(shifts_input_sat),
        "shifts_core": int(shifts_core), "shifts_core_sat": int(shifts_core_sat),
        "shifts_damping": int(shifts_damping), "shifts_output_scale": int(shifts_output_scale),
        "shifts": int(shifts_projection + shifts_core), "rms_shifts": 0,
        "total_shifts": int(total_shifts),
        "adds_subs": int(adds_subs), "fixed_adds": int(fixed_adds),
        "per_step_adds": int(per_step_adds),
        "fixed_shifts": int(fixed_shifts), "per_step_shifts": int(per_step_shifts),
        "adds_subs_R8": int(fixed_adds + 8 * per_step_adds),
        "shifts_R8": int(fixed_shifts + 8 * per_step_shifts),
        "max_cmps": int(max_cmps),
        "sigma_sat_ops_note": "clip(2 cmp)+sub+bit-shift(>>2)+add por coordenada",
        "weight_zero_fraction": float(1.0 - (nnz_in + nnz_core) / float(n_weights)),
        "iso_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]), "banach_rho": float(cert["rho_banach"]),
        "banach_cert_ok": bool(cert["all_strictly_lt_1"]),
        "popcount_max": int(cert["popcount_max"]), "popcount_mean": float(cert["popcount_mean"]),
        "popcount_in_min": int(pop_in_min), "popcount_in_max": int(pop_in_max),
        "nnz_in": int(nnz_in), "core_nnz": int(nnz_core),
        "m_i": cert["m_i"], "k_in": [int(v) for v in k_in_q.to(torch.int32).cpu().tolist()],
        "p_i": [int(v) for v in p_hard],
        "p_i_n2": int(sum(1 for v in p_hard if int(v) == 2)),
        "readout_summary": readout,
        "readout_iso16_ops": {
            "shifts": int(ISO16_V7_MAX_SHIFTS * d), "adds_subs": int(ISO16_V7_MAX_ADDS * d),
            "muls": 0,
            "per_coordinate_max": {"shifts": int(ISO16_V7_MAX_SHIFTS), "adds_subs": int(ISO16_V7_MAX_ADDS), "muls": 0},
            "bits_total": float(ISO16_BITS), "table_size": 16, "isotropic": True,
        },
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1), "divisions": 1, "comparisons": 1, "multiplications": 0,
            "denominator": f"max(||h_{{t-1}}||_1, tau0={TAU0_V8})",
        },
    }
