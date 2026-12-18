"""Camadas/modelos da EXP-002 run_05: SparseBanach-IsoCSD (fusao isotropica).

Combina o nucleo vencedor da run_04 (Sparse-CSD-Banach K em {5,7} +
Shift-Sat impar 1-Lipschitz) com leitura radial GLOBAL 3-termos CSD:

  alpha_iso = 2^{k1} + s1 * 2^{k1-d1} + s2 * 2^{k1-d1-2}
  k1 in {-2..2}, d1 in {1,2}, s1,s2 in {-1,0,1}
  y = exp0^c(alpha_iso * h_{t*})

alpha_iso >= (3/8) * 2^{k1} > 0 => escala escalar positiva: isotropia exata
(preserva cossenos/angulos em R^d), 3 bit-shifts + 2 add/sub por coordenada,
MUL=0, 10 bits totais, resolucao minima ~6.25%.

Memoria em d=32 (d_in=32):
  pesos 2048*1.67 = 3420.16 bits
  biases FP32      = 2048 bits
  k_in 5 bits/out  = 160 bits
  m_i 2 bits/row   = 64 bits
  IsoCSD global    = 10 bits
  total            = 5702.16 bits = 0.6961 KB = 2.841% de Euc-FP32 d=64.
Em d=16: 2428.56 bits = 0.2965 KB.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

from .exp001_bridge import TwoLayerCompetitor, exp0
from .layers_run04 import (
    SparseCSDBanachCore,
    HypT3SparseBanachModel,
    _topk_mask,
    _sparse_ternary_from_W,
    audit_static_v4_ops_and_memory,
    shift_sat,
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
    _apply_hard_shift,
    _apply_soft_shift,
    _prepare_hard_shift,
    _prepare_soft_shift,
    corrected_relative_delta_l1,
)

S5 = "Hyp-T3-SparseBanach5-IsoCSD-R8"
S7 = "Hyp-T3-SparseBanach7-IsoCSD-R8"
STATIC_V5 = "Hyp-T3-Shift-Static-v5"
SPARSE_MODELS_V5 = [S5, S7]
RUN05_MODELS = [S5, S7]

ISO_CSD_BITS = 10.0
ISO_K1_MIN = -2
ISO_K1_MAX = 2
ISO_D1_MIN = 1
ISO_D1_MAX = 2


# ---------------------------------------------------------------------------
# Leitura global IsoCSD (3 termos diadicos, 100% isotropica)
# ---------------------------------------------------------------------------


def _scalar_sign_term(term: torch.Tensor, s: torch.Tensor) -> torch.Tensor:
    return torch.where(s > 0, term, torch.where(s < 0, -term, torch.zeros_like(term)))


class _IsoCSDReadoutSTE(torch.autograd.Function):
    """Forward duro IsoCSD (3 shifts + 2 add/sub por coordenada) com STE nos 4 parametros."""

    @staticmethod
    def forward(
        ctx,
        h: torch.Tensor,
        k1_soft: torch.Tensor,
        d1_soft: torch.Tensor,
        s1_soft: torch.Tensor,
        s2_soft: torch.Tensor,
        k1_min: int,
        k1_max: int,
        d1_min: int,
        d1_max: int,
    ) -> torch.Tensor:
        k1 = torch.clamp(torch.round(k1_soft.detach()), int(k1_min), int(k1_max)).to(torch.int32)
        d1 = torch.clamp(torch.round(d1_soft.detach()), int(d1_min), int(d1_max)).to(torch.int32)
        d2 = d1 + 2
        s1 = torch.clamp(torch.round(s1_soft.detach()), -1, 1).to(torch.int32)
        s2 = torch.clamp(torch.round(s2_soft.detach()), -1, 1).to(torch.int32)
        term1 = torch.ldexp(h, k1)
        term2 = torch.ldexp(h, k1 - d1)
        term3 = torch.ldexp(h, k1 - d2)
        t2 = _scalar_sign_term(term2, s1)
        t3 = _scalar_sign_term(term3, s2)
        out = term1 + t2 + t3
        ctx.save_for_backward(k1, d1, d2, s1, s2, out, term2, term3)
        return out

    @staticmethod
    def backward(ctx, grad_out: torch.Tensor):
        k1, d1, d2, s1, s2, out, term2, term3 = ctx.saved_tensors
        g1 = torch.ldexp(grad_out, k1)
        g2 = _scalar_sign_term(torch.ldexp(grad_out, k1 - d1), s1)
        g3 = _scalar_sign_term(torch.ldexp(grad_out, k1 - d2), s2)
        grad_h = g1 + g2 + g3
        ln2 = math.log(2.0)
        grad_k1 = ln2 * (grad_out * out).sum()
        st2 = _scalar_sign_term(term2, s1)
        st3 = _scalar_sign_term(term3, s2)
        grad_d1 = -ln2 * (grad_out * (st2 + st3)).sum()
        grad_s1 = (grad_out * term2).sum()
        grad_s2 = (grad_out * term3).sum()
        return grad_h, grad_k1, grad_d1, grad_s1, grad_s2, None, None, None, None


class IsoCSDScalarReadout(nn.Module):
    """Escala global unica alpha_iso aplicada a todas as coordenadas."""

    def __init__(
        self,
        dim: int,
        c: float,
        k1_init: float = 0.0,
        d1_init: float = 1.0,
        s1_init: float = 0.0,
        s2_init: float = 0.0,
    ) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        self.k1_min = int(ISO_K1_MIN)
        self.k1_max = int(ISO_K1_MAX)
        self.d1_min = int(ISO_D1_MIN)
        self.d1_max = int(ISO_D1_MAX)
        self.k1_soft = nn.Parameter(torch.tensor(float(k1_init), dtype=torch.float32))
        self.d1_soft = nn.Parameter(torch.tensor(float(d1_init), dtype=torch.float32))
        self.s1_soft = nn.Parameter(torch.tensor(float(s1_init), dtype=torch.float32))
        self.s2_soft = nn.Parameter(torch.tensor(float(s2_init), dtype=torch.float32))

    def hard_params(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        k1 = torch.clamp(torch.round(self.k1_soft.detach()), self.k1_min, self.k1_max).to(torch.int32)
        d1 = torch.clamp(torch.round(self.d1_soft.detach()), self.d1_min, self.d1_max).to(torch.int32)
        s1 = torch.clamp(torch.round(self.s1_soft.detach()), -1, 1).to(torch.int32)
        s2 = torch.clamp(torch.round(self.s2_soft.detach()), -1, 1).to(torch.int32)
        return k1, d1, s1, s2

    def hard_alpha_value(self) -> float:
        k1, d1, s1, s2 = self.hard_params()
        k1f, d1f, s1f, s2f = float(k1.item()), float(d1.item()), float(s1.item()), float(s2.item())
        return float(2.0 ** k1f + s1f * 2.0 ** (k1f - d1f) + s2f * 2.0 ** (k1f - d1f - 2.0))

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        k1, d1, s1, s2 = self.hard_params()
        d2 = d1 + 2
        term1 = torch.ldexp(h, k1)
        term2 = torch.ldexp(h, k1 - d1)
        term3 = torch.ldexp(h, k1 - d2)
        return term1 + _scalar_sign_term(term2, s1) + _scalar_sign_term(term3, s2)

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        k1 = torch.clamp(self.k1_soft, float(self.k1_min), float(self.k1_max))
        d1 = torch.clamp(self.d1_soft, float(self.d1_min), float(self.d1_max))
        s1 = torch.clamp(self.s1_soft, -1.0, 1.0)
        s2 = torch.clamp(self.s2_soft, -1.0, 1.0)
        alpha = torch.exp2(k1) + s1 * torch.exp2(k1 - d1) + s2 * torch.exp2(k1 - d1 - 2.0)
        return alpha * h

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        return _IsoCSDReadoutSTE.apply(
            h, self.k1_soft, self.d1_soft, self.s1_soft, self.s2_soft,
            self.k1_min, self.k1_max, self.d1_min, self.d1_max,
        )

    def summary(self) -> Dict[str, Any]:
        k1, d1, s1, s2 = self.hard_params()
        alpha = self.hard_alpha_value()
        return {
            "k1": int(k1.item()),
            "d1": int(d1.item()),
            "d2": int(d1.item() + 2),
            "s1": int(s1.item()),
            "s2": int(s2.item()),
            "alpha": float(alpha),
            "k1_soft": float(self.k1_soft.detach().item()),
            "d1_soft": float(self.d1_soft.detach().item()),
            "s1_soft": float(self.s1_soft.detach().item()),
            "s2_soft": float(self.s2_soft.detach().item()),
            "bits": float(ISO_CSD_BITS),
        }


# ---------------------------------------------------------------------------
# Modelo SparseBanach-IsoCSD
# ---------------------------------------------------------------------------


class HypT3SparseBanachIsoCSDModel(HypT3SparseBanachModel):
    """Sparse-CSD-Banach + Shift-Sat + leitura global IsoCSD (MUL=0)."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 16,
        c: float = 0.25,
        n_iters: int = 8,
        K: int = 5,
        damping_p: int = 1,
        lam: float = 4.0,
        model_name: Optional[str] = None,
        shift_in_log2_init: float = 1.0,
    ) -> None:
        super().__init__(
            in_dim=in_dim,
            hidden_dim=hidden_dim,
            c=c,
            n_iters=n_iters,
            K=K,
            damping_p=damping_p,
            lam=lam,
            model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
        self.readout = IsoCSDScalarReadout(
            self.hidden_dim, self.c, k1_init=0.0, d1_init=1.0, s1_init=0.0, s2_init=0.0
        )
        self.variant = f"sparse_banach{K}_isocsd"
        self.readout_quant_beta = 0.0


def build_competitor_run05(
    model_name: str,
    hidden_dim: int,
    c: float,
    in_dim: int = 32,
    shift_in_log2_init: float = 1.0,
) -> nn.Module:
    if model_name == S5:
        return HypT3SparseBanachIsoCSDModel(
            in_dim, hidden_dim, c, n_iters=8, K=5, damping_p=1, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == S7:
        return HypT3SparseBanachIsoCSDModel(
            in_dim, hidden_dim, c, n_iters=8, K=7, damping_p=1, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == STATIC_V5:
        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = STATIC_V5
        return model
    raise ValueError(f"Modelo run_05 desconhecido: {model_name}")


# ---------------------------------------------------------------------------
# Auditoria de ops/memoria
# ---------------------------------------------------------------------------


def audit_static_v5_ops_and_memory(model: TwoLayerCompetitor) -> Dict[str, Any]:
    raw = dict(audit_static_v4_ops_and_memory(model))
    raw["model"] = getattr(model, "competitor_name", STATIC_V5)
    raw["variant"] = "static_v5"
    return raw


def audit_isocsd_ops_and_memory(
    model: nn.Module, n_iters: Optional[int] = None
) -> Dict[str, Any]:
    if not isinstance(model, HypT3SparseBanachIsoCSDModel):
        return audit_static_v5_ops_and_memory(model)

    T = model.n_iters if n_iters is None else int(n_iters)
    d_in = model.in_dim
    d = model.hidden_dim
    K = model.K
    n_weights = d_in * d + d * d

    W_in = model.shift_in.get_ternary_weights().detach()
    nnz_in = int((W_in != 0).sum().item())
    P_b, N_b, W_hat = model.core.hard_gates()
    n_rows = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
    nnz_core = int(n_rows.sum().item())

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    k_in_bits = d * EXPONENT_BITS
    m_bits = d * 2.0
    iso_bits = float(ISO_CSD_BITS)
    effective_bits = packed_weight_bits + bias_bits + k_in_bits + m_bits + iso_bits
    effective_kb = effective_bits / (8.0 * 1024.0)
    pct_bits = 100.0 * effective_kb / 24.5

    shifts_projection = d
    shifts_input_sat = d
    shifts_core = 2 * d * T
    shifts_core_sat = d * T
    shifts_damping = d * T
    shifts_output_scale = 3 * d
    fixed_shifts = shifts_projection + shifts_input_sat + shifts_output_scale
    per_step_shifts = 4 * d
    total_shifts = fixed_shifts + T * per_step_shifts

    # ADDs/SUBs: proj signed+bias (nnz_in+d) + sat entrada (2d) + leitura
    # IsoCSD (2d: 2 add/sub por coordenada) + por passo [sat(h) 2d + signed
    # nnz_core + CSD combine d + bias d + +x_tilde d + diff d + update d].
    fixed_adds = (nnz_in + d) + 2 * d + 2 * d
    per_step_adds = nnz_core + 7 * d
    adds_subs = fixed_adds + T * per_step_adds
    max_cmps = 2 * d + 2 * d + T * (2 * d + 2 * d)

    cert = model.core.banach_certificate()
    readout = model.readout.summary()
    k_in_q = torch.clamp(
        torch.round(model.shift_in.log2_scale.detach()), model.shift_in.k_min, model.shift_in.k_max
    )
    return {
        "model": model.model_name,
        "variant": model.variant,
        "is_loop": True,
        "K": int(K),
        "banach_lock": True,
        "damping_p": int(model.damping_p),
        "n_iters_audit": T,
        "in_dim": d_in,
        "hidden_dim": d,
        "n_weights": int(n_weights),
        "theoretical_weight_bits": float(theoretical_weight_bits),
        "effective_bits": float(effective_bits),
        "effective_kb": float(effective_kb),
        "bits_pct_vs_euc64": float(pct_bits),
        "bias_bits": float(bias_bits),
        "exponent_bits": float(k_in_bits),
        "k_in_bits": float(k_in_bits),
        "m_bits": float(m_bits),
        "iso_bits": float(iso_bits),
        "csd2_bits": 0.0,
        "radial_bits": 0.0,
        "matrix_muls": 0,
        "scalar_muls": 0,
        "total_layer_muls": 0,
        "shifts_projection": int(shifts_projection),
        "shifts_input_sat": int(shifts_input_sat),
        "shifts_core": int(shifts_core),
        "shifts_core_sat": int(shifts_core_sat),
        "shifts_damping": int(shifts_damping),
        "shifts_output_scale": int(shifts_output_scale),
        "shifts": int(shifts_projection + shifts_core),
        "rms_shifts": 0,
        "total_shifts": int(total_shifts),
        "adds_subs": int(adds_subs),
        "fixed_adds": int(fixed_adds),
        "per_step_adds": int(per_step_adds),
        "fixed_shifts": int(fixed_shifts),
        "per_step_shifts": int(per_step_shifts),
        "adds_subs_R8": int(fixed_adds + 8 * per_step_adds),
        "shifts_R8": int(fixed_shifts + 8 * per_step_shifts),
        "max_cmps": int(max_cmps),
        "sigma_sat_ops_note": "clip(2 cmp)+sub+bit-shift+add por coordenada",
        "weight_zero_fraction": float(1.0 - (nnz_in + nnz_core) / float(n_weights)),
        "iso_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]),
        "banach_rho": float(cert["rho_banach"]),
        "banach_cert_ok": bool(cert["all_strictly_lt_1"]),
        "popcount_max": int(cert["popcount_max"]),
        "popcount_mean": float(cert["popcount_mean"]),
        "nnz_in": int(nnz_in),
        "core_nnz": int(nnz_core),
        "m_i": cert["m_i"],
        "k_in": [int(v) for v in k_in_q.to(torch.int32).cpu().tolist()],
        "readout_summary": readout,
        "readout_isocsd_ops": {
            "shifts": int(3 * d),
            "adds_subs": int(2 * d),
            "muls": 0,
            "per_coordinate": {"shifts": 3, "adds_subs": 2, "muls": 0},
            "bits_total": float(ISO_CSD_BITS),
            "isotropic": True,
        },
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
            "denominator": "max(||h_{t-1}||_1, tau0=1.0)",
        },
    }
