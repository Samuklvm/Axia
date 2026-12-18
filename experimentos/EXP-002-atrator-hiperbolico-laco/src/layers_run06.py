"""Camadas/modelos da EXP-002 run_06: FWHT-16 + SparseBanach + IsoCSD-16 + CoordFreeze.

Para d=32 (dois blocos de 16):
  - FWHT-16 normalizada: 4 estagios borboleta (somas/subtracoes) + 1 bit-shift
    (>>2) por bloco, MUL=0, isometria l2 exata (H_hat^T H_hat = I).
  - Permutacao fixa interleave/bit-swap entre os dois blocos nos passos pares
    do laco (custo zero de enderecamento) => mistura global em 2 passos.
  - Passo: z = H_perm(sigma_sat(h)); u = 2^{-g_spec} Core(z) + x_tilde + b;
    h_new = h + 2^{-1}(clip(u)-h). g_spec>=0 e o menor inteiro tal que
    2^{-g_spec} ||Gamma W_hat_core||_2 <= 0.9375; contracao l2
    rho_2 <= (1 + 2^{-g_spec} sigma_max)/2 < 1.
  - Leitura IsoCSD-16: tabela monotona fixa de 16 escalas CSD-2 exatas
    (4 bits totais), alpha_soft unico projetado por STE apos o passo 250;
    avaliacao dura MUL=0, isotropia exata.
  - CoordFreeze: na inferencia adaptativa (t>=2) congela coordenadas com
    |h_{t-1,i}-h_{t-2,i}| < eta, pulando a linha i do nucleo.

Memoria d=32 (d_in=32):
  pesos 2048*1.67 = 3420.16 bits
  biases FP32      = 2048 bits
  k_in 5 bits/out  = 160 bits
  m_i 2 bits/row   = 64 bits
  IsoCSD-16        = 4 bits
  total            = 5696.16 bits = 0.6953 KB = 2.838% de Euc-FP32 d=64.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

from .exp001_bridge import TwoLayerCompetitor, exp0
from .layers_run04 import (
    HypT3SparseBanachModel,
    SparseCSDBanachCore,
)
from .layers_run05 import audit_static_v5_ops_and_memory
from .layers_loop import (
    EXPONENT_BITS,
    FP32_BITS,
    PACKED_TRIT_BITS,
    TangentTernaryShiftLayer,
    _ldexp_neg,
)
from .layers_run02 import (
    TAU0_DEFAULT,
    _prepare_hard_shift,
    _prepare_soft_shift,
    corrected_relative_delta_l1,
)

S5 = "Hyp-T3-FWHT-SparseBanach5-Iso16-R8"
S7 = "Hyp-T3-FWHT-SparseBanach7-Iso16-R8"
STATIC_V6 = "Hyp-T3-Shift-Static-v6"
SPARSE_MODELS_V6 = [S5, S7]
RUN06_MODELS = [S5, S7]

ISO16_BITS = 4.0
ISO16_TABLE = [
    0.1875, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.5625, 0.625,
    0.75, 0.875, 1.0, 1.125, 1.25, 1.5, 1.75, 2.0,
]
# (exp1, sign2, exp2): valor = 2^exp1 + sign2 * 2^exp2 (sign2=0 => termo unico)
ISO16_REPR = [
    (-2, -1, -4),   # 0.1875 = 1/4 - 1/16
    (-2, 0, -4),    # 0.25
    (-2, 1, -4),    # 0.3125
    (-1, -1, -3),   # 0.375
    (-1, -1, -4),   # 0.4375
    (-1, 0, -4),    # 0.5
    (-1, 1, -4),    # 0.5625
    (-1, 1, -3),    # 0.625
    (-1, 1, -2),    # 0.75
    (0, -1, -3),    # 0.875
    (0, 0, -3),     # 1.0
    (0, 1, -3),     # 1.125
    (0, 1, -2),     # 1.25
    (0, 1, -1),     # 1.5
    (1, -1, -2),    # 1.75
    (1, 0, -2),     # 2.0
]


def _check_repr() -> None:
    for val, (e1, s2, e2) in zip(ISO16_TABLE, ISO16_REPR):
        ref = 2.0 ** e1 + s2 * 2.0 ** e2
        if abs(ref - val) > 1e-12:
            raise AssertionError(f"tabela IsoCSD-16 inconsistente: {val} != {ref}")


_check_repr()


# ---------------------------------------------------------------------------
# FWHT-16 normalizada (MUL=0 exato)
# ---------------------------------------------------------------------------


def _fwht16_scaled(x: torch.Tensor) -> torch.Tensor:
    """FWHT-16 em ultima dimensao: 4 estagios + ldexp(>>2). MUL=0."""
    orig = x.shape
    y = x.reshape(-1, 16)
    for s in (1, 2, 4, 8):
        t = y.reshape(-1, 16 // (2 * s), 2, s)
        a = t[:, :, 0, :]
        b = t[:, :, 1, :]
        y = torch.cat([a + b, a - b], dim=-1).reshape(-1, 16)
    y = torch.ldexp(y, torch.tensor(-2, dtype=torch.int32, device=x.device))
    return y.reshape(orig)


def fwht_permute_blocks(x: torch.Tensor, n_blocks: int, permute: bool) -> torch.Tensor:
    """Aplica FWHT-16 por bloco e, se permute, permutacao interleave fixa."""
    B, d = x.shape
    blocks = x.reshape(B, n_blocks, 16)
    if permute and n_blocks == 2:
        inter = torch.stack([blocks[:, 0, :], blocks[:, 1, :]], dim=-1).reshape(B, d)
        blocks = inter.reshape(B, n_blocks, 16)
    elif permute and n_blocks > 2:
        blocks = torch.roll(blocks, shifts=1, dims=1)
    out = _fwht16_scaled(blocks.reshape(B * n_blocks, 16)).reshape(B, n_blocks, 16)
    return out.reshape(B, d)


# ---------------------------------------------------------------------------
# IsoCSD-16: tabela monotona de 16 escalas CSD-2 exatas (4 bits totais)
# ---------------------------------------------------------------------------


class IsoCSD16Readout(nn.Module):
    """Escala global unica alpha em T_16; alpha_soft continuo + STE apos passo 250."""

    def __init__(self, dim: int, c: float, alpha_init: float = 1.0) -> None:
        super().__init__()
        self.dim = int(dim)
        self.c = float(c)
        self.alpha_soft = nn.Parameter(torch.tensor(float(alpha_init), dtype=torch.float32))
        self.register_buffer("table", torch.tensor(ISO16_TABLE, dtype=torch.float32), persistent=False)

    def _clamped_alpha(self) -> torch.Tensor:
        return torch.clamp(self.alpha_soft, 0.05, 2.5)

    def hard_index(self) -> int:
        a = float(self._clamped_alpha().detach().item())
        dists = [abs(a - v) for v in ISO16_TABLE]
        return int(min(range(len(dists)), key=lambda i: dists[i]))

    def hard_alpha_value(self) -> float:
        return float(ISO16_TABLE[self.hard_index()])

    def scale_hard(self, h: torch.Tensor) -> torch.Tensor:
        idx = self.hard_index()
        e1, s2, e2 = ISO16_REPR[idx]
        t1 = torch.ldexp(h, torch.tensor(e1, dtype=torch.int32, device=h.device))
        if s2 == 0:
            return t1
        t2 = torch.ldexp(h, torch.tensor(e2, dtype=torch.int32, device=h.device))
        return t1 + t2 if s2 > 0 else t1 - t2

    def scale_soft(self, h: torch.Tensor) -> torch.Tensor:
        a = self._clamped_alpha()
        return a * h

    def scale_ste(self, h: torch.Tensor) -> torch.Tensor:
        idx = self.hard_index()
        alpha_h = float(ISO16_TABLE[idx])
        alpha = self.alpha_soft + (alpha_h - self.alpha_soft).detach()
        return alpha * h

    def summary(self) -> Dict[str, Any]:
        idx = self.hard_index()
        return {
            "index": int(idx),
            "alpha": float(ISO16_TABLE[idx]),
            "alpha_soft": float(self.alpha_soft.detach().item()),
            "bits": float(ISO16_BITS),
            "table_size": len(ISO16_TABLE),
            "repr": {
                "exp1": int(ISO16_REPR[idx][0]),
                "sign2": int(ISO16_REPR[idx][1]),
                "exp2": int(ISO16_REPR[idx][2]),
            },
        }


# ---------------------------------------------------------------------------
# Modelo FWHT-SparseBanach-Iso16
# ---------------------------------------------------------------------------


class HypT3FWHTBanachIso16Model(HypT3SparseBanachModel):
    """FWHT-16 + Sparse-CSD-Banach + IsoCSD-16 + CoordFreeze (d=32)."""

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
    ) -> None:
        if int(hidden_dim) % 16 != 0 or int(hidden_dim) < 16:
            raise ValueError("FWHT-16 exige hidden_dim multiplo de 16")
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
        self.n_blocks = int(hidden_dim) // 16
        self.readout = IsoCSD16Readout(self.hidden_dim, self.c, alpha_init=1.0)
        self.variant = f"fwht_sparse_banach{K}_iso16"
        self.readout_quantized = False
        self.readout_quant_beta = 0.0

    # ------------------------------------------------------------------
    def set_readout_quantized(self, quantized: bool) -> None:
        self.readout_quantized = bool(quantized)

    def l2_certificate(self) -> Dict[str, Any]:
        P_b, N_b, W_hat = self.core.hard_gates()
        n_int = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
        m_int = self.core.m_hard()
        k1, k2, sign, active = self.core._lookup(n_int, m_int)
        term1 = torch.exp2(k1.to(torch.float64))
        term2 = torch.exp2(k2.to(torch.float64))
        gamma = torch.where(active > 0.5, term1 + sign.to(torch.float64) * term2, torch.zeros_like(term1))
        A = torch.diag(gamma) @ W_hat.to(torch.float64)
        if A.numel() and float(A.abs().sum().item()) > 0.0:
            sigma = float(torch.linalg.svdvals(A)[0].item())
        else:
            sigma = 0.0
        g_spec = 0
        limit = 15.0 / 16.0
        while sigma * (2.0 ** (-g_spec)) > limit + 1e-12:
            g_spec += 1
        scaled = sigma * (2.0 ** (-g_spec))
        return {
            "sigma_max_l2": float(sigma),
            "g_spec": int(g_spec),
            "sigma_scaled_l2": float(scaled),
            "banach_rho_l2": float(0.5 * (1.0 + scaled)),
            "banach_cert_ok_l2": bool(scaled <= limit + 1e-9 and 0.5 * (1.0 + scaled) < 1.0),
        }

    def _prepare_context(self, hard: bool, quant_warmup: float = 1.0) -> Dict[str, Any]:
        if hard:
            in_prep = _prepare_hard_shift(self.shift_in, cap=None)
            core_prep = self.core.prepare_hard()
        else:
            in_prep = _prepare_soft_shift(self.shift_in, cap=None)
            core_prep = self.core.prepare_soft()
        cert = self.l2_certificate()
        return {
            "hard": bool(hard),
            "in_prep": in_prep,
            "core_prep": core_prep,
            "quant_warmup": float(quant_warmup),
            "g_spec": int(cert["g_spec"]),
            "sigma_max_l2": float(cert["sigma_max_l2"]),
            "banach_rho_l2": float(cert["banach_rho_l2"]),
        }

    def _apply_core_linear(
        self, z: torch.Tensor, ctx: Dict[str, Any], hard: bool, prep_override: Optional[Dict[str, Any]] = None
    ) -> torch.Tensor:
        prep = ctx["core_prep"] if prep_override is None else prep_override
        if hard:
            phi = self.core.apply_hard(z, prep, with_bias=False)
        else:
            phi = self.core.apply_soft(z, prep, quant_warmup=ctx.get("quant_warmup", 1.0), with_bias=False)
        g = int(ctx["g_spec"])
        if g > 0:
            phi = torch.ldexp(phi, torch.tensor(-g, dtype=torch.int32, device=phi.device))
        return phi

    def _step_with_context(
        self, h: torch.Tensor, x_tilde: torch.Tensor, ctx: Dict[str, Any], t: int
    ) -> torch.Tensor:
        z_sat = self.shift_sat(h)
        z = fwht_permute_blocks(z_sat, self.n_blocks, permute=(int(t) % 2 == 0))
        phi = self._apply_core_linear(z, ctx, ctx["hard"])
        u = phi + x_tilde + self.core.bias
        u_clip = self._clip_lambda(u)
        return h + _ldexp_neg(u_clip - h, self.damping_p)

    @staticmethod
    def shift_sat(z: torch.Tensor) -> torch.Tensor:
        from .layers_run04 import shift_sat as _ss

        return _ss(z)

    def decode(self, h_state: torch.Tensor, hard: bool = True) -> torch.Tensor:
        if hard:
            scaled = self.readout.scale_hard(h_state)
        elif bool(self.readout_quantized):
            scaled = self.readout.scale_ste(h_state)
        else:
            scaled = self.readout.scale_soft(h_state)
        return exp0(scaled, self.c)

    # ------------------------------------------------------------------
    def step_from_state(
        self,
        h: torch.Tensor,
        h0: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        x_tilde: Optional[torch.Tensor] = None,
        quant_warmup: float = 1.0,
        t: int = 1,
    ) -> torch.Tensor:
        ctx = self._prepare_context(hard=hard, quant_warmup=quant_warmup)
        xt = h0 if x_tilde is None else x_tilde
        return self._step_with_context(h, xt, ctx, t=t)

    def forward_trajectory(
        self,
        x: torch.Tensor,
        hard: bool = True,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        collect_states: bool = False,
        initial_state: Optional[torch.Tensor] = None,
        quant_warmup: float = 1.0,
    ) -> Dict[str, Any]:
        T = self.n_iters if n_iters is None else int(n_iters)
        ctx = self._prepare_context(hard=hard, quant_warmup=quant_warmup)
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0 if initial_state is None else initial_state
        states: List[torch.Tensor] = []
        if collect_states:
            states.append(h)
        delta_l1: List[torch.Tensor] = []
        norm_inf: List[torch.Tensor] = []
        for t in range(1, T + 1):
            h_new = self._step_with_context(h, x_tilde, ctx, t=t)
            dh = h_new - h
            delta_l1.append(dh.abs().sum(dim=-1).mean())
            norm_inf.append(h_new.abs().max())
            h = h_new
            if collect_states:
                states.append(h)
        return {
            "h": h, "h0": h0, "x_tilde": x_tilde, "n_iters": T,
            "delta_l1": delta_l1, "norm_inf": norm_inf, "states": states,
            "g_spec": int(ctx["g_spec"]),
            "sigma_max_l2": float(ctx["sigma_max_l2"]),
            "banach_rho_l2": float(ctx["banach_rho_l2"]),
        }

    def forward(
        self,
        x: torch.Tensor,
        hard: bool = False,
        tau: float = 0.05,
        n_iters: Optional[int] = None,
        quant_warmup: float = 1.0,
    ) -> torch.Tensor:
        out = self.forward_trajectory(
            x, hard=hard, tau=tau, n_iters=n_iters, collect_states=False,
            quant_warmup=quant_warmup,
        )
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
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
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
            z = fwht_permute_blocks(self.shift_sat(h_act), self.n_blocks, permute=(t % 2 == 0))
            phi = self._apply_core_linear(z, ctx, hard=True)
            u_clip = self._clip_lambda(phi + x_tilde[idx] + self.core.bias)
            h_new = h_act + _ldexp_neg(u_clip - h_act, self.damping_p)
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
            "y": y, "h": h, "steps": steps,
            "mean_steps": float(steps.float().mean().item()),
            "steps_sum": steps_sum, "core_calls": int(core_calls),
            "core_ops": int(steps_sum * self.hidden_dim),
            "delta_x_zero": False, "all_converged": bool(not active.any()),
        }
        if return_details:
            result["deltas"] = deltas_hist
        return result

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
                z = fwht_permute_blocks(self.shift_sat(h_act), self.n_blocks, permute=(t % 2 == 0))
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
                phi_sub = self._apply_core_linear(z, ctx, hard=True, prep_override=sub)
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
        x_tilde = self._apply_input(x, ctx)
        h0 = self._clip_lambda(x_tilde)
        h = h0
        B = x.shape[0]
        first_hit = torch.full((B,), T + 1, dtype=torch.long, device=x.device)
        delta_last = torch.zeros(B, dtype=h.dtype, device=x.device)
        for t in range(1, T + 1):
            h_new = self._step_with_context(h, x_tilde, ctx, t=t)
            delta = corrected_relative_delta_l1(h, h_new, tau0=tau0)
            newly = (first_hit == T + 1) & (delta < float(eps_gate))
            first_hit[newly] = t
            delta_last = delta
            h = h_new
        t_star = torch.minimum(first_hit, torch.full_like(first_hit, T))
        return {
            "y": self.decode(h, hard=True), "h": h,
            "delta_R": delta_last, "t_star": t_star, "R": int(T),
        }


def build_competitor_run06(
    model_name: str,
    hidden_dim: int = 32,
    c: float = 0.25,
    in_dim: int = 32,
    shift_in_log2_init: float = 1.0,
) -> nn.Module:
    if model_name == S5:
        return HypT3FWHTBanachIso16Model(
            in_dim, hidden_dim, c, n_iters=8, K=5, damping_p=1, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == S7:
        return HypT3FWHTBanachIso16Model(
            in_dim, hidden_dim, c, n_iters=8, K=7, damping_p=1, model_name=model_name,
            shift_in_log2_init=shift_in_log2_init,
        )
    if model_name == STATIC_V6:
        model = TwoLayerCompetitor("Hyp-T3-Shift", in_dim, hidden_dim, c=c)
        model.competitor_name = STATIC_V6
        return model
    if model_name == "Euc-FP32-Static":
        from .layers_loop import build_competitor

        model = build_competitor("Euc-FP32-Static", hidden_dim=hidden_dim, c=0.0, in_dim=in_dim)
        model.competitor_name = "Euc-FP32-Static"
        return model
    raise ValueError(f"Modelo run_06 desconhecido: {model_name}")


# ---------------------------------------------------------------------------
# Auditoria
# ---------------------------------------------------------------------------


def audit_static_v6_ops_and_memory(model: nn.Module) -> Dict[str, Any]:
    raw = dict(audit_static_v5_ops_and_memory(model))
    raw["model"] = getattr(model, "competitor_name", STATIC_V6)
    raw["variant"] = "static_v6"
    return raw


def audit_fwht_isocsd16_ops_and_memory(
    model: nn.Module, n_iters: Optional[int] = None
) -> Dict[str, Any]:
    if not isinstance(model, HypT3FWHTBanachIso16Model):
        return audit_static_v6_ops_and_memory(model)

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
    cert = model.core.banach_certificate()
    cert_l2 = model.l2_certificate()
    g_spec = int(cert_l2["g_spec"])

    theoretical_weight_bits = n_weights * math.log2(3.0)
    packed_weight_bits = n_weights * PACKED_TRIT_BITS
    bias_bits = (d + d) * FP32_BITS
    k_in_bits = d * EXPONENT_BITS
    m_bits = d * 2.0
    iso_bits = float(ISO16_BITS)
    effective_bits = packed_weight_bits + bias_bits + k_in_bits + m_bits + iso_bits
    effective_kb = effective_bits / (8.0 * 1024.0)
    pct_bits = 100.0 * effective_kb / 24.5

    n_blocks = d // 16
    shifts_projection = d
    shifts_input_sat = d
    shifts_fwht = d * T  # 1 bit-shift por elemento/bloco apos 4 estagios
    shifts_core = 2 * d * T
    shifts_core_sat = d * T
    shifts_g_spec = (d * T) if g_spec > 0 else 0
    shifts_damping = d * T
    shifts_output_scale = 2 * d  # IsoCSD-16 max 2 shifts/coord
    fixed_shifts = shifts_projection + shifts_input_sat + shifts_output_scale
    per_step_shifts = (d + 2 * d + d + d + d) + ((d) if g_spec > 0 else 0)
    total_shifts = fixed_shifts + T * per_step_shifts

    # ADDs/SUBs: entrada (nnz_in+d) + sat entrada 2d + leitura 1 add max/coord (d)
    # + por passo [sat 2d + FWHT 4d (4 estagios * d) + core CSD combine d +
    # + bias d + add x d + diff d + update d] = nnz_core + 11d.
    fixed_adds = (nnz_in + d) + 2 * d + d
    per_step_adds = nnz_core + 11 * d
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
        "shifts_projection": int(shifts_projection),
        "shifts_input_sat": int(shifts_input_sat),
        "shifts_fwht": int(shifts_fwht),
        "shifts_core": int(shifts_core),
        "shifts_core_sat": int(shifts_core_sat),
        "shifts_g_spec": int(shifts_g_spec),
        "shifts_damping": int(shifts_damping),
        "shifts_output_scale": int(shifts_output_scale),
        "shifts": int(shifts_projection + shifts_core + shifts_fwht),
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
        "fwht_ops": {
            "blocks": int(n_blocks),
            "stages": 4,
            "adds_subs_per_application": int(4 * d),
            "shifts_per_application": int(d),
            "muls": 0,
            "orthogonal_l2": True,
            "permutation_cost": 0,
        },
        "weight_zero_fraction": float(1.0 - (nnz_in + nnz_core) / float(n_weights)),
        "iso_memory_R_independent": True,
        "banach_L_max": float(cert["max_product"]),
        "banach_rho": float(cert["rho_banach"]),
        "banach_sigma_max_l2": float(cert_l2["sigma_max_l2"]),
        "g_spec": int(g_spec),
        "banach_sigma_scaled_l2": float(cert_l2["sigma_scaled_l2"]),
        "banach_rho_l2": float(cert_l2["banach_rho_l2"]),
        "banach_cert_ok": bool(cert["all_strictly_lt_1"] and cert_l2["banach_cert_ok_l2"]),
        "popcount_max": int(cert["popcount_max"]),
        "popcount_mean": float(cert["popcount_mean"]),
        "nnz_in": int(nnz_in),
        "core_nnz": int(nnz_core),
        "m_i": cert["m_i"],
        "k_in": [int(v) for v in k_in_q.to(torch.int32).cpu().tolist()],
        "readout_summary": readout,
        "readout_iso16_ops": {
            "shifts": int(2 * d),
            "adds_subs": int(d),
            "muls": 0,
            "per_coordinate_max": {"shifts": 2, "adds_subs": 1, "muls": 0},
            "bits_total": float(ISO16_BITS),
            "table_size": 16,
            "isotropic": True,
        },
        "stopping_l1_ops_per_step": {
            "adds": int(2 * (d - 1) + 1), "divisions": 1, "comparisons": 1, "multiplications": 0,
            "denominator": "max(||h_{t-1}||_1, tau0=1.0)",
        },
    }
