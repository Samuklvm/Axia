"""Camadas/modelos da EXP-002 run_09: DualSparse + readout anisotrópico CSD-2/Shift.

Refino de elite sobre a run_08:
  - AnisoCSD2-16: escala alpha_i independente por coordenada em tabela de 16
    escalas [0.125..1.5] (4 bits/coord = 128 bits em d=32), TODAS com <= 2
    termos CSD exatos (no máximo 1 ADD/SUB e 2 shifts por coordenada, MUL=0).
    Parametrização unimodular por coordenada:
    alpha_soft_i = 0.125 + 1.375 * sigmoid(u_i), init 0.50, wd=0, STE desde o
    passo 80 para o valor mais próximo da tabela.
  - AnisoShift-8: escala alpha_i em potências de 2 puras por coordenada
    [0.125, 0.25, 0.5, 1.0, 2.0] codificadas em 3 bits/coord = 96 bits em d=32
    (0 ADDs/SUBs no readout; 1 shift por coordenada; MUL=0).
  - DualSparse W_in Top-K_in (10/12) + W_core Top-K_core (5/7); amortecimento
    diádico p_i in {1,2} (STE, 32 bits); tau0=4.0.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn

from .exp001_bridge import TwoLayerCompetitor, exp0
from .layers_run04 import HypT3SparseBanachModel, shift_sat
from .layers_run05 import audit_static_v5_ops_and_memory
from .layers_run08 import (
    DualSparseTernaryShiftLayer,
    HypT3DualSparseIso16Model,
    TAU0_V8,
)
from .layers_loop import EXPONENT_BITS, FP32_BITS, PACKED_TRIT_BITS

S5D10_A2 = "Hyp-T3-SB5-Dual10-AnisoCSD2-R8"
S5D12_AS = "Hyp-T3-SB5-Dual12-AnisoShift-R8"
S7D12_A2 = "Hyp-T3-SB7-Dual12-AnisoCSD2-R8"
STATIC_V9 = "Hyp-T3-Shift-Static-v9"
RUN09_MODELS = [S5D10_A2, S5D12_AS, S7D12_A2]
TAU0_RUN09 = 4.0

# Tabela AnisoCSD2-16: 16 escalas em [0.125, 1.5], todas com <= 2 termos CSD.
ANISO_CSD2_TABLE: List[float] = [
    0.125, 0.15625, 0.1875, 0.21875, 0.25, 0.3125, 0.375, 0.4375,
    0.5, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.5,
]
ANISO_CSD2_TERMS: List[List[Tuple[int, int]]] = [
    [(1, -3)],
    [(1, -3), (1, -5)],
    [(1, -3), (1, -4)],
    [(1, -2), (-1, -5)],
    [(1, -2)],
    [(1, -2), (1, -4)],
    [(1, -1), (-1, -3)],
    [(1, -1), (-1, -4)],
    [(1, -1)],
    [(1, -1), (1, -3)],
    [(1, -1), (1, -2)],
    [(1, 0), (-1, -3)],
    [(1, 0)],
    [(1, 0), (1, -3)],
    [(1, 0), (1, -2)],
    [(1, 0), (1, -1)],
]
# AnisoShift-8: potências de 2 puras (5 níveis utilizados, 3 bits/coord).
ANISO_SHIFT_TABLE: List[float] = [0.125, 0.25, 0.5, 1.0, 2.0]
ANISO_SHIFT_EXPS: List[int] = [-3, -2, -1, 0, 1]

ANISO_CSD2_ALPHA_MIN = 0.125
ANISO_CSD2_ALPHA_MAX = 1.50
ANISO_CSD2_ALPHA_SPAN = ANISO_CSD2_ALPHA_MAX - ANISO_CSD2_ALPHA_MIN
ANISO_SHIFT_ALPHA_MIN = 0.125
ANISO_SHIFT_ALPHA_MAX = 2.0
ANISO_SHIFT_ALPHA_SPAN = ANISO_SHIFT_ALPHA_MAX - ANISO_SHIFT_ALPHA_MIN


def _check_tables_run09() -> None:
    assert len(ANISO_CSD2_TABLE) == 16 and len(ANISO_CSD2_TERMS) == 16
    for val, terms in zip(ANISO_CSD2_TABLE, ANISO_CSD2_TERMS):
        assert 1 <= len(terms) <= 2, f"termos > 2 em {val}"
        assert terms[0][0] == 1
        assert abs(sum(s * 2.0 ** e for s, e in terms) - val) < 1e-12
    # erro relativo máximo de quantização <= 11.12%
    max_rel = 0.0
    for a in [0.125 + 1.375 * (k / 4000.0) for k in range(1, 4000)]:
        near = min(ANISO_CSD2_TABLE, key=lambda v: abs(v - a))
        max_rel = max(max_rel, abs(near - a) / a)
    assert max_rel <= 0.1112, f"erro relativo maximo {max_rel}"
    for val, e in zip(ANISO_SHIFT_TABLE, ANISO_SHIFT_EXPS):
        assert abs(2.0 ** e - val) < 1e-12


_check_tables_run09()


def _init_logit(alpha_init: float, lo: float, span: float) -> float:
    p = (float(alpha_init) - lo) / span
    p = min(max(p, 1e-6), 1.0 - 1e-6)
    return float(math.log(p / (1.0 - p)))


class AnisoCSD2Readout(nn.Module):
    """Escala anisotrópica por coordenada em T_16^{aniso} (<=2 termos CSD)."""

    def __init__(self, dim: int, c: float, alpha_init: float = 0.50) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        self.u = nn.Parameter(
            torch.full((self.dim,), _init_logit(alpha_init, ANISO_CSD2_ALPHA_MIN, ANISO_CSD2_ALPHA_SPAN), dtype=torch.float32)
        )
        self.register_buffer("table", torch.tensor(ANISO_CSD2_TABLE, dtype=torch.float32), persistent=False)
        e1 = [t[0][1] for t in ANISO_CSD2_TERMS]
        s2 = [t[1][0] if len(t) > 1 else 0 for t in ANISO_CSD2_TERMS]
        e2 = [t[1][1] if len(t) > 1 else 0 for t in ANISO_CSD2_TERMS]
        self.register_buffer("e1_tab", torch.tensor(e1, dtype=torch.int32), persistent=False)
        self.register_buffer("s2_tab", torch.tensor(s2, dtype=torch.int32), persistent=False)
        self.register_buffer("e2_tab", torch.tensor(e2, dtype=torch.int32), persistent=False)

    @property
    def alpha_soft(self) -> torch.Tensor:
        return ANISO_CSD2_ALPHA_MIN + ANISO_CSD2_ALPHA_SPAN * torch.sigmoid(self.u)

    def hard_indices(self) -> torch.Tensor:
        a = self.alpha_soft.detach()
        dists = (a.unsqueeze(1) - self.table.unsqueeze(0)).abs()
        return dists.argmin(dim=1)

    def hard_params(self) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        idx = self.hard_indices()
        return idx, self.e1_tab[idx], self.s2_tab[idx], self.e2_tab[idx]

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        _idx, e1, s2, e2 = self.hard_params()
        t1 = torch.ldexp(h, e1.unsqueeze(0))
        t2 = torch.ldexp(h, e2.unsqueeze(0))
        su = s2.unsqueeze(0)
        t2s = torch.where(su > 0, t2, torch.where(su < 0, -t2, torch.zeros_like(t2)))
        return t1 + t2s

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        return self.alpha_soft.unsqueeze(0) * h

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        idx, _e1, _s2, _e2 = self.hard_params()
        a_hard = self.table[idx]
        a_soft = self.alpha_soft
        alpha = a_soft + (a_hard - a_soft).detach()
        return alpha.unsqueeze(0) * h

    def summary(self) -> Dict[str, Any]:
        idx, _e1, s2, _e2 = self.hard_params()
        idx_l = idx.detach().cpu().tolist()
        a_hard = self.table[idx].detach().cpu()
        a_soft = self.alpha_soft.detach().cpu()
        abs_err = (a_hard - a_soft).abs()
        rel_err = abs_err / a_soft.clamp(min=1e-12)
        has2 = (s2 != 0)
        n_terms = 1 + has2.to(torch.int32)
        n_adds = int(has2.sum().item())
        return {
            "table_version": "aniso_csd2_16",
            "iteration": "run_09",
            "dim": self.dim,
            "bits": 4.0,
            "bits_per_coord": 4.0,
            "bits_total": float(4 * self.dim),
            "table_size": 16,
            "isotropic": False,
            "max_terms": 2,
            "max_shifts_per_coord": 2,
            "max_adds_per_coord": 1,
            "mean_terms_per_coord": float(n_terms.float().mean().item()),
            "mean_adds_per_coord": float(has2.float().mean().item()),
            "total_adds_subs": n_adds,
            "total_shifts": int(n_terms.sum().item()),
            "indices": [int(v) for v in idx_l],
            "alpha_hard": [float(v) for v in a_hard.tolist()],
            "alpha_soft": [float(v) for v in a_soft.tolist()],
            "alpha": float(a_hard.mean().item()),
            "alpha_soft_mean": float(a_soft.mean().item()),
            "alpha_hard_mean": float(a_hard.mean().item()),
            "alpha_hard_min": float(a_hard.min().item()),
            "alpha_hard_max": float(a_hard.max().item()),
            "alpha_soft_min": float(a_soft.min().item()),
            "alpha_soft_max": float(a_soft.max().item()),
            "abs_quant_err_mean": float(abs_err.mean().item()),
            "abs_quant_err_max": float(abs_err.max().item()),
            "rel_quant_err_mean": float(rel_err.mean().item()),
            "rel_quant_err_max": float(rel_err.max().item()),
            "max_rel_quant_err_bound": 0.1112,
        }


class AnisoShiftReadout(nn.Module):
    """Escala anisotrópica por coordenada em potências de 2 puras (0 ADDs)."""

    def __init__(self, dim: int, c: float, alpha_init: float = 0.50) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        self.u = nn.Parameter(
            torch.full((self.dim,), _init_logit(alpha_init, ANISO_SHIFT_ALPHA_MIN, ANISO_SHIFT_ALPHA_SPAN), dtype=torch.float32)
        )
        self.register_buffer("table", torch.tensor(ANISO_SHIFT_TABLE, dtype=torch.float32), persistent=False)
        self.register_buffer("exp_tab", torch.tensor(ANISO_SHIFT_EXPS, dtype=torch.int32), persistent=False)

    @property
    def alpha_soft(self) -> torch.Tensor:
        return ANISO_SHIFT_ALPHA_MIN + ANISO_SHIFT_ALPHA_SPAN * torch.sigmoid(self.u)

    def hard_indices(self) -> torch.Tensor:
        a = self.alpha_soft.detach()
        dists = (a.unsqueeze(1) - self.table.unsqueeze(0)).abs()
        return dists.argmin(dim=1)

    def hard_params(self) -> Tuple[torch.Tensor, torch.Tensor]:
        idx = self.hard_indices()
        return idx, self.exp_tab[idx]

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        _idx, exps = self.hard_params()
        return torch.ldexp(h, exps.unsqueeze(0))

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        return self.alpha_soft.unsqueeze(0) * h

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        idx, _exp = self.hard_params()
        a_hard = self.table[idx]
        a_soft = self.alpha_soft
        alpha = a_soft + (a_hard - a_soft).detach()
        return alpha.unsqueeze(0) * h

    def summary(self) -> Dict[str, Any]:
        idx, exps = self.hard_params()
        idx_l = idx.detach().cpu().tolist()
        a_hard = self.table[idx].detach().cpu()
        a_soft = self.alpha_soft.detach().cpu()
        abs_err = (a_hard - a_soft).abs()
        rel_err = abs_err / a_soft.clamp(min=1e-12)
        return {
            "table_version": "aniso_shift_8",
            "iteration": "run_09",
            "dim": self.dim,
            "bits": 3.0,
            "bits_per_coord": 3.0,
            "bits_total": float(3 * self.dim),
            "table_size": len(ANISO_SHIFT_TABLE),
            "levels_used": len(ANISO_SHIFT_TABLE),
            "isotropic": False,
            "max_terms": 1,
            "max_shifts_per_coord": 1,
            "max_adds_per_coord": 0,
            "mean_terms_per_coord": 1.0,
            "mean_adds_per_coord": 0.0,
            "total_adds_subs": 0,
            "total_shifts": self.dim,
            "indices": [int(v) for v in idx_l],
            "exps": [int(v) for v in exps.detach().cpu().tolist()],
            "alpha_hard": [float(v) for v in a_hard.tolist()],
            "alpha_soft": [float(v) for v in a_soft.tolist()],
            "alpha": float(a_hard.mean().item()),
            "alpha_soft_mean": float(a_soft.mean().item()),
            "alpha_hard_mean": float(a_hard.mean().item()),
            "alpha_hard_min": float(a_hard.min().item()),
            "alpha_hard_max": float(a_hard.max().item()),
            "alpha_soft_min": float(a_soft.min().item()),
            "alpha_soft_max": float(a_soft.max().item()),
            "abs_quant_err_mean": float(abs_err.mean().item()),
            "abs_quant_err_max": float(abs_err.max().item()),
            "rel_quant_err_mean": float(rel_err.mean().item()),
            "rel_quant_err_max": float(rel_err.max().item()),
            "max_rel_quant_err_bound": 0.6667,
        }


class HypT3DualSparseAnisoModel(HypT3DualSparseIso16Model):
    """DualSparse-Banach autônomo + readout anisotrópico por coordenada."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 32,
        c: float = 0.25,
        n_iters: int = 8,
        K_core: int = 5,
        K_in: int = 10,
        readout_kind: str = "aniso_csd2",
        lam: float = 4.0,
        model_name: Optional[str] = None,
        shift_in_log2_init: float = 1.0,
        p_logit_init: float = -0.5,
    ) -> None:
        super().__init__(
            in_dim=in_dim, hidden_dim=hidden_dim, c=c, n_iters=n_iters,
            K_core=K_core, K_in=K_in, damping_p=1, lam=lam,
            model_name=model_name, shift_in_log2_init=shift_in_log2_init,
            alpha_init=0.50, p_logit_init=p_logit_init,
        )
        if readout_kind == "aniso_csd2":
            self.readout = AnisoCSD2Readout(self.hidden_dim, self.c)
        elif readout_kind == "aniso_shift":
            self.readout = AnisoShiftReadout(self.hidden_dim, self.c)
        else:
            raise ValueError(f"readout_kind invalido: {readout_kind}")
        self.readout_kind = str(readout_kind)
        self.variant = f"sb{K_core}_dual{K_in}_{readout_kind}"

    def decode(self, h_state: torch.Tensor, hard: bool = True) -> torch.Tensor:
        if hard:
            scaled = self.readout.scale_hard(h_state)
        elif bool(self.readout_quantized):
            scaled = self.readout.scale_ste(h_state)
        else:
            scaled = self.readout.scale_soft(h_state)
        return exp0(scaled, self.c)


def build_competitor_run09(
    model_name: str, hidden_dim: int = 32, c: float = 0.25, in_dim: int = 32,
    shift_in_log2_init: float = 1.0,
) -> nn.Module:
    spec = {
        S5D10_A2: (5, 10, "aniso_csd2"),
        S5D12_AS: (5, 12, "aniso_shift"),
        S7D12_A2: (7, 12, "aniso_csd2"),
    }
    if model_name in spec:
        k_core, k_in, kind = spec[model_name]
        return HypT3DualSparseAnisoModel(
            in_dim, hidden_dim, c, n_iters=8, K_core=k_core, K_in=k_in,
            readout_kind=kind, model_name=model_name, shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == STATIC_V9:
        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = STATIC_V9
        return model
    if model_name == "Euc-FP32-Static":
        from .layers_loop import build_competitor
        model = build_competitor("Euc-FP32-Static", hidden_dim=hidden_dim, c=0.0, in_dim=in_dim)
        model.competitor_name = "Euc-FP32-Static"
        return model
    raise ValueError(f"Modelo run_09 desconhecido: {model_name}")


# ---------------------------------------------------------------------------
# Auditoria de operações e memória
# ---------------------------------------------------------------------------


def audit_static_v9_ops_and_memory(model: nn.Module) -> Dict[str, Any]:
    raw = dict(audit_static_v5_ops_and_memory(model))
    raw["model"] = getattr(model, "competitor_name", STATIC_V9)
    raw["variant"] = "static_v9"
    raw["fwht_used"] = False
    raw["g_spec"] = None
    raw["banach_sigma_max_l2"] = None
    raw["banach_rho_l2"] = None
    return raw


def audit_dualsparse_aniso_ops_and_memory(model: nn.Module, n_iters: Optional[int] = None) -> Dict[str, Any]:
    if not isinstance(model, HypT3DualSparseAnisoModel):
        return audit_static_v9_ops_and_memory(model)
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
    p_bits = 32.0
    rd = model.readout.summary()
    readout_bits = float(rd["bits_total"])
    effective_bits = packed_weight_bits + bias_bits + k_in_bits + m_bits + readout_bits + p_bits
    effective_kb = effective_bits / (8.0 * 1024.0)
    pct_bits = 100.0 * effective_kb / 24.5

    rd_shifts_max = int(rd["max_shifts_per_coord"]) * d
    rd_adds_max = int(rd["max_adds_per_coord"]) * d
    shifts_projection = d
    shifts_input_sat = d
    shifts_core = 2 * d * T
    shifts_core_sat = d * T
    shifts_damping = d * T
    fixed_shifts = shifts_projection + shifts_input_sat + rd_shifts_max
    per_step_shifts = 4 * d
    total_shifts = fixed_shifts + T * per_step_shifts

    fixed_adds = (nnz_in + d) + 2 * d + rd_adds_max
    per_step_adds = nnz_core + 7 * d
    adds_subs = fixed_adds + T * per_step_adds
    max_cmps = 2 * d + 2 * d + T * (2 * d + 2 * d)

    p_hard = model.p_hard_int().cpu().tolist()
    k_in_q = torch.clamp(
        torch.round(model.shift_in.log2_scale.detach()), model.shift_in.k_min, model.shift_in.k_max
    )
    return {
        "model": model.model_name, "variant": model.variant, "is_loop": True,
        "K": int(K_core), "K_core": int(K_core), "K_in": int(K_in),
        "damping_p": int(TAU0_RUN09), "tau0_parada": float(TAU0_RUN09),
        "banach_lock": True, "n_iters_audit": T,
        "in_dim": d_in, "hidden_dim": d, "n_weights": int(n_weights),
        "theoretical_weight_bits": float(theoretical_weight_bits),
        "effective_bits": float(effective_bits), "effective_kb": float(effective_kb),
        "bits_pct_vs_euc64": float(pct_bits),
        "bias_bits": float(bias_bits), "exponent_bits": float(k_in_bits), "k_in_bits": float(k_in_bits),
        "m_bits": float(m_bits), "readout_bits": float(readout_bits), "iso16_bits": float(readout_bits),
        "p_bits": float(p_bits), "csd2_bits": 0.0, "radial_bits": float(readout_bits),
        "matrix_muls": 0, "scalar_muls": 0, "total_layer_muls": 0,
        "fwht_used": False, "g_spec": None, "banach_sigma_max_l2": None, "banach_rho_l2": None,
        "shifts_projection": int(shifts_projection), "shifts_input_sat": int(shifts_input_sat),
        "shifts_core": int(shifts_core), "shifts_core_sat": int(shifts_core_sat),
        "shifts_damping": int(shifts_damping), "shifts_output_scale": int(rd_shifts_max),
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
        "readout_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]), "banach_rho": float(cert["rho_banach"]),
        "banach_cert_ok": bool(cert["all_strictly_lt_1"]),
        "popcount_max": int(cert["popcount_max"]), "popcount_mean": float(cert["popcount_mean"]),
        "popcount_in_min": int(pop_in_min), "popcount_in_max": int(pop_in_max),
        "nnz_in": int(nnz_in), "core_nnz": int(nnz_core),
        "m_i": cert["m_i"], "k_in": [int(v) for v in k_in_q.to(torch.int32).cpu().tolist()],
        "p_i": [int(v) for v in p_hard],
        "p_i_n2": int(sum(1 for v in p_hard if int(v) == 2)),
        "readout_summary": rd,
        "readout_iso16_ops": {
            "shifts": int(rd_shifts_max), "adds_subs": int(rd_adds_max),
            "muls": 0,
            "per_coordinate_max": {
                "shifts": int(rd["max_shifts_per_coord"]),
                "adds_subs": int(rd["max_adds_per_coord"]), "muls": 0,
            },
            "bits_total": float(readout_bits), "table_size": int(rd["table_size"]),
            "isotropic": False, "table_version": rd["table_version"],
        },
        "readout_ops": {
            "shifts": int(rd_shifts_max), "adds_subs": int(rd_adds_max), "muls": 0,
            "bits_total": float(readout_bits), "table_version": rd["table_version"],
            "mean_adds_per_coord": float(rd["mean_adds_per_coord"]),
        },
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1), "divisions": 1, "comparisons": 1, "multiplications": 0,
            "denominator": f"max(||h_{{t-1}}||_1, tau0={TAU0_RUN09})",
        },
    }
