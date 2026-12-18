"""Referencia Q16.16 (int32) do kernel FWHT-16 + SparseCSD-Banach + IsoCSD-16.

Implementacao NumPy vetorizada bit-a-bit com as mesmas regras do kernel C:
  - todo shift e aritmetico (>> k) ou esquerda (<< k) em inteiros;
  - nenhuma multiplicacao no caminho de inferencia (apenas add/sub/shift/cmp);
  - Q16.16: 1.0 = 1 << 16; saturacao em int32 nas conversoes.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

import numpy as np
import torch

ONE = 1 << 16
Q = 16
INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1


def _clip32(a: np.ndarray) -> np.ndarray:
    return np.clip(a, INT32_MIN, INT32_MAX).astype(np.int64)


def f2q(x: np.ndarray) -> np.ndarray:
    return _clip32(np.rint(np.asarray(x, dtype=np.float64) * ONE).astype(np.int64))


def q2f(q: np.ndarray) -> np.ndarray:
    return np.asarray(q, dtype=np.float64) / float(ONE)


def shl(x: np.ndarray, k: int) -> np.ndarray:
    if k == 0:
        return x
    if k > 0:
        return _clip32(x << int(k))
    return x >> int(-k)


def shift_sat_q(z: np.ndarray) -> np.ndarray:
    zc = np.clip(z, -ONE, ONE)
    delta = z - zc
    out = zc + (delta >> 2)
    return _clip32(out)


def fwht16_q(x: np.ndarray) -> np.ndarray:
    """x: (B, 16) int64 Q16 -> FWHT normalizada (4 estagios + >>2)."""
    y = x.reshape(-1, 16)
    for s in (1, 2, 4, 8):
        t = y.reshape(-1, 16 // (2 * s), 2, s)
        a = t[:, :, 0, :]
        b = t[:, :, 1, :]
        y = np.concatenate([a + b, a - b], axis=-1).reshape(-1, 16)
    y = y >> 2
    return y.reshape(x.shape)


def fwht_permute_q(x: np.ndarray, n_blocks: int, permute: bool) -> np.ndarray:
    B, d = x.shape
    blocks = x.reshape(B, n_blocks, 16)
    if permute and n_blocks == 2:
        inter = np.stack([blocks[:, 0, :], blocks[:, 1, :]], axis=-1).reshape(B, d)
        blocks = inter.reshape(B, n_blocks, 16)
    elif permute and n_blocks > 2:
        blocks = np.roll(blocks, shift=1, axis=1)
    out = fwht16_q(blocks.reshape(B * n_blocks, 16)).reshape(B, n_blocks, 16)
    return out.reshape(B, d)


def export_params(model: Any, g_spec: Optional[int] = None) -> Dict[str, Any]:
    """Exporta um modelo HypT3FWHTBanachIso16Model para arrays Q16/int."""
    model.eval()
    W_in = model.shift_in.get_ternary_weights().detach().cpu().numpy()
    k_in = torch.clamp(
        torch.round(model.shift_in.log2_scale.detach()), model.shift_in.k_min, model.shift_in.k_max
    ).to(torch.int32).cpu().numpy()
    bias_in = f2q(model.shift_in.bias.detach().cpu().numpy())
    P_b, N_b, W_hat = model.core.hard_gates()
    W_core = (P_b.float() - N_b.float()).detach().cpu().numpy().astype(np.int64)
    n_int = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
    m_int = model.core.m_hard()
    k1, k2, sign, active = model.core._lookup(n_int, m_int)
    cert = model.l2_certificate()
    g = int(cert["g_spec"] if g_spec is None else g_spec)
    idx = model.readout.hard_index()
    from src.layers_run06 import ISO16_REPR

    return {
        "dim": int(model.hidden_dim), "in_dim": int(model.in_dim), "n_iters": int(model.n_iters),
        "n_blocks": int(model.hidden_dim // 16),
        "W_in": W_in.astype(np.int64), "k_in": k_in.astype(np.int64), "bias_in": bias_in.astype(np.int64),
        "W_core": W_core, "bias_core": f2q(model.core.bias.detach().cpu().numpy()).astype(np.int64),
        "k1_eff": k1.detach().cpu().numpy().astype(np.int64),
        "k2_eff": k2.detach().cpu().numpy().astype(np.int64),
        "sign": sign.detach().cpu().numpy().astype(np.int64),
        "active": (active.detach().cpu().numpy() > 0.5).astype(np.int64),
        "g_spec": g,
        "iso_idx": int(idx), "iso_repr": tuple(int(v) for v in ISO16_REPR[idx]),
        "sigma_max_l2": float(cert["sigma_max_l2"]), "banach_rho_l2": float(cert["banach_rho_l2"]),
    }


def _apply_shift_layer_q(v: np.ndarray, W: np.ndarray, k: np.ndarray, bias: np.ndarray) -> np.ndarray:
    # signed_i = sum_j W[i,j] * v_j  (apenas add/sub em trits)
    B = v.shape[0]
    out = np.empty((B, W.shape[0]), dtype=np.int64)
    pos = np.where(W > 0)
    neg = np.where(W < 0)
    rows = W.shape[0]
    for i in range(rows):
        acc = np.zeros(B, dtype=np.int64)
        pj = pos[1][pos[0] == i]
        nj = neg[1][neg[0] == i]
        for j in pj:
            acc = acc + v[:, j]
        for j in nj:
            acc = acc - v[:, j]
        acc = shl(acc, int(k[i])) + int(bias[i])
        out[:, i] = _clip32(acc)
    return out


def _apply_core_q(z: np.ndarray, p: Dict[str, Any], rows: Optional[np.ndarray] = None) -> np.ndarray:
    W = p["W_core"]
    B = z.shape[0]
    d = W.shape[0]
    row_ids = np.arange(d) if rows is None else np.asarray(rows, dtype=np.int64)
    out = np.zeros((B, d if rows is None else len(row_ids)), dtype=np.int64)
    for k_out, i in enumerate(row_ids):
        acc = np.zeros(B, dtype=np.int64)
        row = W[i]
        for j in np.where(row > 0)[0]:
            acc = acc + z[:, j]
        for j in np.where(row < 0)[0]:
            acc = acc - z[:, j]
        if int(p["active"][i]) == 0:
            out[:, k_out] = 0
            continue
        t1 = shl(acc, int(p["k1_eff"][i]))
        t2 = shl(acc, int(p["k2_eff"][i]))
        sg = int(p["sign"][i])
        if sg > 0:
            phi = t1 + t2
        elif sg < 0:
            phi = t1 - t2
        else:
            phi = t1
        if int(p["g_spec"]) > 0:
            phi = phi >> int(p["g_spec"])
        out[:, k_out] = _clip32(phi)
    return out


def _iso_scale_q(h: np.ndarray, p: Dict[str, Any]) -> np.ndarray:
    e1, s2, e2 = p["iso_repr"]
    t1 = shl(h, int(e1))
    if int(s2) == 0:
        return _clip32(t1)
    t2 = shl(h, int(e2))
    return _clip32(t1 + t2 if int(s2) > 0 else t1 - t2)


def q16_forward_fixed(
    p: Dict[str, Any], xq: np.ndarray, n_iters: Optional[int] = None
) -> Dict[str, np.ndarray]:
    """Forward duro fixo R passos: retorna h, tangente escalada e passos."""
    T = int(p["n_iters"] if n_iters is None else n_iters)
    B = xq.shape[0]
    raw = _apply_shift_layer_q(xq, p["W_in"], p["k_in"], p["bias_in"])
    x_tilde = shift_sat_q(raw)
    h = np.clip(x_tilde, -4 * ONE, 4 * ONE)
    for t in range(1, T + 1):
        z = fwht_permute_q(shift_sat_q(h), p["n_blocks"], permute=(t % 2 == 0))
        phi = _apply_core_q(z, p)
        u = np.clip(phi + x_tilde + p["bias_core"][None, :], -4 * ONE, 4 * ONE)
        diff = u - h
        h = h + (diff >> 1)
    v = _iso_scale_q(h, p)
    return {"h": h, "tangent_q": v, "tangent": q2f(v)}


def q16_infer_adaptive(
    p: Dict[str, Any], xq: np.ndarray, eps: float = 0.05, eta: Optional[float] = None,
    max_steps: Optional[int] = None, cache: Optional[Dict[str, Any]] = None,
) -> Dict[str, np.ndarray]:
    """Inferencia adaptativa Q16 com parada global eps e CoordFreeze opcional eta."""
    B = xq.shape[0]
    T = int(p["n_iters"] if max_steps is None else max_steps)
    if cache is not None and cache.get("x") is not None and np.array_equal(cache["x"], xq):
        return {
            "h": cache["h"].copy(), "tangent_q": cache["tangent_q"].copy(),
            "steps": np.zeros(B, dtype=np.int64), "delta_x_zero": True,
            "steps_sum": 0, "rows_full": 0, "rows_effective": 0, "rows_union": 0,
            "frozen_final": 0.0, "frozen_steps": 0.0,
        }
    eps_q = int(round(float(eps) * ONE))
    eta_q = int(round(float(eta) * ONE)) if eta is not None else None
    raw = _apply_shift_layer_q(xq, p["W_in"], p["k_in"], p["bias_in"])
    x_tilde = shift_sat_q(raw)
    h = np.clip(x_tilde, -4 * ONE, 4 * ONE)
    h_prev = h.copy()
    steps = np.full(B, T, dtype=np.int64)
    active = np.ones(B, dtype=bool)
    frozen = np.zeros((B, p["dim"]), dtype=bool)
    frozen_final = np.zeros(B, dtype=np.int64)
    rows_full = rows_eff = rows_union = 0
    frozen_steps_sum = 0.0
    active_steps = 0
    for t in range(1, T + 1):
        idx = np.where(active)[0]
        if idx.size == 0:
            break
        h_act = h[idx]
        if eta_q is not None and t >= 2:
            delta_c = np.abs(h_act - h_prev[idx])
            newly = (~frozen[idx]) & (delta_c < eta_q)
            frozen[idx] |= newly
        frz = frozen[idx]
        if eta_q is not None:
            rows_needed = np.where((~frz).any(axis=0))[0]
        else:
            rows_needed = np.arange(p["dim"], dtype=np.int64)
        if rows_needed.size == 0:
            h_new = h_act.copy()
        else:
            z = fwht_permute_q(shift_sat_q(h_act), p["n_blocks"], permute=(t % 2 == 0))
            phi_sub = _apply_core_q(z, p, rows=rows_needed)
            phi_full = np.zeros_like(h_act)
            phi_full[:, rows_needed] = phi_sub
            u = np.clip(phi_full + x_tilde[idx] + p["bias_core"][None, :], -4 * ONE, 4 * ONE)
            h_cand = h_act + ((u - h_act) >> 1)
            if eta_q is not None:
                h_new = np.where(frz, h_act, h_cand)
            else:
                h_new = h_cand
        n_act = idx.size
        rows_full += n_act * p["dim"]
        rows_union += n_act * int(rows_needed.size)
        if eta_q is not None:
            nonfrz = (~frz).sum(axis=1)
        else:
            nonfrz = np.full(n_act, p["dim"], dtype=np.int64)
        rows_eff += int(nonfrz.sum())
        frozen_steps_sum += float(frz.mean(axis=1).sum()) if eta_q is not None else 0.0
        active_steps += n_act
        num = np.abs(h_new - h_act).sum(axis=1)
        den = np.maximum(np.abs(h_act).sum(axis=1), ONE)  # tau0=1.0 em Q16
        delta_q = (num << 16) // den
        conv = delta_q < eps_q
        conv_idx = idx[conv]
        if conv_idx.size > 0:
            steps[conv_idx] = t
            frozen_final[conv_idx] = frozen[conv_idx].sum(axis=1)
        h[idx] = h_new
        h_prev[idx] = h_act
        active[conv_idx] = False
    still = np.where(active)[0]
    if still.size > 0:
        frozen_final[still] = frozen[still].sum(axis=1)
    v = _iso_scale_q(h, p)
    return {
        "h": h, "tangent_q": v, "tangent": q2f(v), "steps": steps,
        "delta_x_zero": False, "steps_sum": int(steps.sum()),
        "rows_full": int(rows_full), "rows_effective": int(rows_eff),
        "rows_union": int(rows_union),
        "frozen_final": float(frozen_final.mean() / p["dim"]),
        "frozen_steps": float(frozen_steps_sum / max(active_steps, 1)),
    }


def pytorch_reference(model: Any, x: torch.Tensor, n_iters: int = 8) -> Dict[str, np.ndarray]:
    model.eval()
    with torch.no_grad():
        traj = model.forward_trajectory(x, hard=True, n_iters=n_iters)
        h = traj["h"].cpu().numpy().astype(np.float64)
        v = model.readout.scale_hard(traj["h"]).cpu().numpy().astype(np.float64)
    return {"h": h, "tangent": v}
