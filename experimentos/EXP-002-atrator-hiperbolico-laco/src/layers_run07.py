"""Camadas/modelos da EXP-002 run_07: atrator autônomo no tempo + IsoCSD-16 v7.

Arquitetura campeã limpa (sem FWHT-16 e sem g_spec; ciclo de período 2 eliminado):
  - Núcleo Sparse-CSD-Banach K em {5,7} + Shift-Sat (mesmo motor autônomo da
    run_05): h_t = F(h_{t-1}) é estritamente invariante no tempo; contração
    certificada por popcount + tabela CSD: L_i <= 15/16 < 1, rho <= 31/32.
  - Leitura IsoCSD-16 v7: tabela fixa de 16 escalas CSD-2/3 exatas com passo
    fino em [0.25, 0.625], 4 bits totais, escala escalar positiva (isotropia
    exata), MUL=0, no máximo 3 shifts + 2 add/sub por coordenada;
    alpha_soft init 0.50, wd=0, guarda [0.20, 1.60], projeção STE após passo 250.
  - CoordFreeze no ponto fixo real: congela coordenada i se |h_{t-1,i}-h_{t-2,i}|<eta
    (t>=2) e pula a linha i do núcleo.

Memória em d=32 (d_in=32):
  pesos 2048*1.67 = 3420.16 bits; biases FP32 2048; k_in 160; m_i 64;
  IsoCSD-16 v7 4 bits -> 5696.16 bits = 0.6953 KB = 2.838% de Euc-FP32 d=64.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn

from .exp001_bridge import TwoLayerCompetitor, exp0
from .layers_run04 import HypT3SparseBanachModel, shift_sat
from .layers_run05 import audit_static_v5_ops_and_memory
from .layers_loop import EXPONENT_BITS, FP32_BITS, PACKED_TRIT_BITS, _ldexp_neg
from .layers_run02 import TAU0_DEFAULT, corrected_relative_delta_l1

S5 = "Hyp-T3-SparseBanach5-Iso16-R8"
S7 = "Hyp-T3-SparseBanach7-Iso16-R8"
STATIC_V7 = "Hyp-T3-Shift-Static-v7"
RUN07_MODELS = [S5, S7]

ISO16_BITS = 4.0
ISO16_TABLE: List[float] = [
    0.25, 0.28125, 0.3125, 0.34375, 0.375, 0.40625, 0.4375, 0.5,
    0.5625, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.5,
]
# Cada valor = soma exata de <=3 termos diádicos (sign, exp): valor = sum sign*2^exp.
ISO16_TERMS: List[List[Tuple[int, int]]] = [
    [(1, -2)],                            # 0.25
    [(1, -2), (1, -5)],                   # 0.28125
    [(1, -2), (1, -4)],                   # 0.3125
    [(1, -2), (1, -4), (1, -5)],          # 0.34375
    [(1, -1), (-1, -3)],                  # 0.375
    [(1, -1), (-1, -3), (1, -5)],         # 0.40625
    [(1, -1), (-1, -4)],                  # 0.4375
    [(1, -1)],                            # 0.5
    [(1, -1), (1, -4)],                   # 0.5625
    [(1, -1), (1, -3)],                   # 0.625
    [(1, -1), (1, -2)],                   # 0.75
    [(1, 0), (-1, -3)],                   # 0.875
    [(1, 0)],                             # 1.0
    [(1, 0), (1, -3)],                    # 1.125
    [(1, 0), (1, -2)],                    # 1.25
    [(1, 0), (1, -1)],                    # 1.5
]


def _check_table() -> None:
    assert len(ISO16_TABLE) == 16 and len(ISO16_TERMS) == 16
    for val, terms in zip(ISO16_TABLE, ISO16_TERMS):
        assert 1 <= len(terms) <= 3, (val, terms)
        ref = sum(s * (2.0 ** e) for s, e in terms)
        if abs(ref - val) > 1e-12:
            raise AssertionError(f"tabela IsoCSD-16 v7 inconsistente: {val} != {ref} ({terms})")
    assert ISO16_TABLE == sorted(ISO16_TABLE)


_check_table()
ISO16_V7_MAX_TERMS = max(len(t) for t in ISO16_TERMS)  # 3
ISO16_V7_MAX_SHIFTS = ISO16_V7_MAX_TERMS
ISO16_V7_MAX_ADDS = max(0, ISO16_V7_MAX_TERMS - 1)
ALPHA_SOFT_MIN = 0.05
ALPHA_SOFT_MAX = 1.60


def _apply_terms(h: torch.Tensor, terms: List[Tuple[int, int]], device: torch.device) -> torch.Tensor:
    out = None
    for sign, exp in terms:
        term = torch.ldexp(h, torch.tensor(int(exp), dtype=torch.int32, device=device))
        if sign > 0:
            out = term if out is None else out + term
        else:
            out = -term if out is None else out - term
    return out


class IsoCSD16ReadoutV7(nn.Module):
    """Escala global única alpha em T_16^v7; alpha_soft contínuo + STE após passo 250."""

    def __init__(self, dim: int, c: float, alpha_init: float = 0.50) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        # Escala escalar positiva alpha = 2^k1 + s1*2^(k1-d1) + s2*2^(k1-d1-2),
        # parametrizacao CSD-3 suave (analoga a run_05) inicializada em
        # alpha_soft = 0.50 (k1=-1, d1=1, s1=s2=0), wd=0.
        k1_0 = math.log2(max(float(alpha_init), 1e-6))
        self.k1_soft = nn.Parameter(torch.tensor(float(k1_0), dtype=torch.float32))
        self.d1_soft = nn.Parameter(torch.tensor(1.0, dtype=torch.float32))
        self.s1_soft = nn.Parameter(torch.tensor(0.0, dtype=torch.float32))
        self.s2_soft = nn.Parameter(torch.tensor(0.0, dtype=torch.float32))
        self.register_buffer("table", torch.tensor(ISO16_TABLE, dtype=torch.float32), persistent=False)

    @property
    def alpha_soft(self) -> torch.Tensor:
        k1 = torch.clamp(self.k1_soft, -3.0, 0.6)
        d1 = torch.clamp(self.d1_soft, 1.0, 2.0)
        s1 = torch.clamp(self.s1_soft, -1.0, 1.0)
        s2 = torch.clamp(self.s2_soft, -1.0, 1.0)
        return torch.exp2(k1) + s1 * torch.exp2(k1 - d1) + s2 * torch.exp2(k1 - d1 - 2.0)

    def _clamped_alpha(self) -> torch.Tensor:
        return torch.clamp(self.alpha_soft, ALPHA_SOFT_MIN, ALPHA_SOFT_MAX)

    def hard_index(self) -> int:
        a = float(self._clamped_alpha().detach().item())
        dists = [abs(a - v) for v in ISO16_TABLE]
        return int(min(range(len(dists)), key=lambda i: dists[i]))

    def hard_alpha_value(self) -> float:
        return float(ISO16_TABLE[self.hard_index()])

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        idx = self.hard_index()
        return _apply_terms(h, ISO16_TERMS[idx], h.device)

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        return self._clamped_alpha() * h

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        idx = self.hard_index()
        alpha_h = float(ISO16_TABLE[idx])
        a_cur = self._clamped_alpha()
        alpha = a_cur + (alpha_h - a_cur).detach()
        return alpha * h

    def summary(self) -> Dict[str, Any]:
        idx = self.hard_index()
        terms = ISO16_TERMS[idx]
        return {
            "index": int(idx),
            "alpha": float(ISO16_TABLE[idx]),
            "alpha_soft": float(self._clamped_alpha().detach().item()),
            "k1_soft": float(self.k1_soft.detach().item()),
            "d1_soft": float(self.d1_soft.detach().item()),
            "s1_soft": float(self.s1_soft.detach().item()),
            "s2_soft": float(self.s2_soft.detach().item()),
            "bits": float(ISO16_BITS),
            "table_size": len(ISO16_TABLE),
            "n_terms": int(len(terms)),
            "terms": [[int(s), int(e)] for s, e in terms],
            "shifts": int(len(terms)),
            "adds_subs": int(max(0, len(terms) - 1)),
            "table_version": "v7",
        }


class HypT3SparseBanachIso16Model(HypT3SparseBanachModel):
    """Sparse-CSD-Banach autônomo no tempo + Shift-Sat + IsoCSD-16 v7 + CoordFreeze."""

    def __init__(
        self,
        in_dim: int = 32,
        hidden_dim: int = 32,
        c: float = 0.25,
        n_iters: int = 8,
        K: int = 5,
        damping_p: int = 1,
        lam: float = 4.0,
        model_name: Optional[str] = None,
        shift_in_log2_init: float = 1.0,
        alpha_init: float = 0.50,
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
        self.readout = IsoCSD16ReadoutV7(self.hidden_dim, self.c, alpha_init=alpha_init)
        self.variant = f"sparse_banach{K}_iso16_v7"
        self.readout_quantized = False
        self.readout_quant_beta = 0.0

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

    # ------------------------------------------------------------------
    @torch.no_grad()
    def infer_adaptive_coord_freeze(
        self,
        x: torch.Tensor,
        eps: float,
        eta: float,
        max_steps: Optional[int] = None,
        cache: Optional[Dict[str, torch.Tensor]] = None,
        tau0: float = TAU0_DEFAULT,
    ) -> Dict[str, Any]:
        """Parada global eps + congelamento por coordenada |delta_i|<eta (t>=2)."""
        B = x.shape[0]
        T = self.n_iters if max_steps is None else int(max_steps)
        if (
            cache is not None
            and "x" in cache
            and tuple(cache["x"].shape) == tuple(x.shape)
            and torch.equal(x, cache["x"])
        ):
            return {
                "y": cache["y"].clone(), "h": cache["h"].clone(),
                "steps": torch.zeros(B, dtype=torch.long, device=x.device),
                "mean_steps": 0.0, "steps_sum": 0, "core_calls": 0, "core_ops": 0,
                "delta_x_zero": True, "all_converged": True,
                "mean_frozen_fraction_final": 0.0,
                "frozen_fraction_steps_mean": 0.0,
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
        core_calls = 0
        rows_full = 0
        rows_eff = 0
        rows_union = 0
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
                    "P": prep["P"][rows_needed],
                    "N": prep["N"][rows_needed],
                    "k1": prep["k1"][rows_needed],
                    "k2": prep["k2"][rows_needed],
                    "sign": prep["sign"][rows_needed],
                    "active": prep["active"][rows_needed],
                    "bias": self.core.bias,
                }
                phi_sub = self.core.apply_hard(z, sub, with_bias=False)
                phi_full = torch.zeros_like(h_act)
                phi_full[:, rows_needed] = phi_sub
                u_clip = self._clip_lambda(phi_full + x_tilde[idx] + self.core.bias)
                h_cand = h_act + _ldexp_neg(u_clip - h_act, self.damping_p)
                h_new = torch.where(frz, h_act, h_cand)
            rows_full += n_act * self.hidden_dim
            rows_union += n_act * int(rows_needed.numel())
            nonfrz = (~frz).sum(dim=1)
            rows_eff += int(nonfrz.sum().item())
            frozen_steps_sum += float(frz.float().mean(dim=1).sum().item())
            active_steps_count += n_act
            delta = corrected_relative_delta_l1(h_act, h_new, tau0=tau0)
            converged = delta < float(eps)
            conv_idx = idx[converged]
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
            "y": y, "h": h, "steps": steps,
            "mean_steps": float(steps.float().mean().item()),
            "steps_sum": steps_sum, "core_calls": int(core_calls),
            "core_ops": int(steps_sum * self.hidden_dim),
            "delta_x_zero": False, "all_converged": bool(not active.any()),
            "mean_frozen_fraction_final": float(frozen_final.mean().item()),
            "frozen_fraction_steps_mean": float(frozen_steps_sum / max(active_steps_count, 1)),
            "core_rows_full": int(rows_full),
            "core_rows_effective": int(rows_eff),
            "core_rows_union_computed": int(rows_union),
            "core_rows_saved_fraction": float(saved),
        }


def build_competitor_run07(
    model_name: str,
    hidden_dim: int = 32,
    c: float = 0.25,
    in_dim: int = 32,
    shift_in_log2_init: float = 1.0,
) -> nn.Module:
    if model_name == S5:
        return HypT3SparseBanachIso16Model(
            in_dim, hidden_dim, c, n_iters=8, K=5, damping_p=1, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == S7:
        return HypT3SparseBanachIso16Model(
            in_dim, hidden_dim, c, n_iters=8, K=7, damping_p=1, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == STATIC_V7:
        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = STATIC_V7
        return model
    if model_name == "Euc-FP32-Static":
        from .layers_loop import build_competitor

        model = build_competitor("Euc-FP32-Static", hidden_dim=hidden_dim, c=0.0, in_dim=in_dim)
        model.competitor_name = "Euc-FP32-Static"
        return model
    raise ValueError(f"Modelo run_07 desconhecido: {model_name}")


# ---------------------------------------------------------------------------
# Auditoria de ops/memoria
# ---------------------------------------------------------------------------


def audit_static_v7_ops_and_memory(model: nn.Module) -> Dict[str, Any]:
    raw = dict(audit_static_v5_ops_and_memory(model))
    raw["model"] = getattr(model, "competitor_name", STATIC_V7)
    raw["variant"] = "static_v7"
    raw["fwht_used"] = False
    raw["g_spec"] = None
    raw["banach_sigma_max_l2"] = None
    raw["banach_rho_l2"] = None
    return raw


def audit_sparsebanach_iso16_ops_and_memory(
    model: nn.Module, n_iters: Optional[int] = None
) -> Dict[str, Any]:
    if not isinstance(model, HypT3SparseBanachIso16Model):
        return audit_static_v7_ops_and_memory(model)

    T = model.n_iters if n_iters is None else int(n_iters)
    d_in = model.in_dim
    d = model.hidden_dim
    K = model.K
    n_weights = d_in * d + d * d
    W_in = model.shift_in.get_ternary_weights().detach()
    nnz_in = int((W_in != 0).sum().item())
    _P_b, _N_b, W_hat = model.core.hard_gates()
    n_rows = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
    nnz_core = int(n_rows.sum().item())
    cert = model.core.banach_certificate()

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    k_in_bits = d * EXPONENT_BITS
    m_bits = d * 2.0
    iso_bits = float(ISO16_BITS)
    effective_bits = packed_weight_bits + bias_bits + k_in_bits + m_bits + iso_bits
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

    # ADDs/SUBs: proj signed+bias (nnz_in+d) + sat entrada (2d) + leitura
    # IsoCSD-16 v7 (pior caso 2 add/sub por coordenada) + por passo
    # [sat(h) 2d + signed nnz_core + CSD combine d + +x_tilde d + diff d + update d].
    fixed_adds = (nnz_in + d) + 2 * d + ISO16_V7_MAX_ADDS * d
    per_step_adds = nnz_core + 7 * d
    adds_subs = fixed_adds + T * per_step_adds
    max_cmps = 2 * d + 2 * d + T * (2 * d + 2 * d)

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
        "iso16_bits": float(iso_bits),
        "iso_bits": float(iso_bits),
        "csd2_bits": 0.0,
        "radial_bits": 0.0,
        "matrix_muls": 0,
        "scalar_muls": 0,
        "total_layer_muls": 0,
        "fwht_used": False,
        "g_spec": None,
        "banach_sigma_max_l2": None,
        "banach_rho_l2": None,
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
        "sigma_sat_ops_note": "clip(2 cmp)+sub+bit-shift(>>2)+add por coordenada",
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
        "readout_iso16_ops": {
            "shifts": int(ISO16_V7_MAX_SHIFTS * d),
            "adds_subs": int(ISO16_V7_MAX_ADDS * d),
            "muls": 0,
            "per_coordinate_max": {
                "shifts": int(ISO16_V7_MAX_SHIFTS),
                "adds_subs": int(ISO16_V7_MAX_ADDS),
                "muls": 0,
            },
            "bits_total": float(ISO16_BITS),
            "table_size": 16,
            "isotropic": True,
            "note": "tabela CSD-2/3 exata; 3/16 valores com 1 termo, 11/16 com 2 termos e 2/16 com 3 termos",
        },
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1),
            "divisions": 1,
            "comparisons": 1,
            "multiplications": 0,
            "denominator": "max(||h_{t-1}||_1, tau0=1.0)",
        },
    }
