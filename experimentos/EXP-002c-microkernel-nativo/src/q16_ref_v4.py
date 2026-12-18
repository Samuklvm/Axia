"""Referencia Q16.16 v4 (int32) do micro-kernel DualSparse-AnisoCSD2 (run_04).

Emulacao NumPy bit-a-bit do kernel C ``kernel_axia_q16_v4.c``:
  - DualSparse: W_in Top-K_in (10/12) + W_core Top-K_core (5/7);
  - amortecimento diadico por coordenada p_i in {1,2}: diff >> p_i (MUL=0);
  - readout anisotropico por coordenada (e1, e2, s2): no maximo 2 termos CSD,
    no maximo 1 ADD/SUB por coordenada (AnisoCSD2-16); para AnisoShift-8,
    s2=0 em todas as coordenadas (1 shift puro, 0 ADDs);
  - tau0 = 4.0 na parada adaptativa Delta L1 (Q16: 4 << 16);
  - CoordFreeze por coordenada e Zero-Delta por cache de bloco (memcmp).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import torch

ONE = 1 << 16
FOUR = 4 * ONE
TAU0_Q = 4 * ONE
INT32_MIN = -(1 << 31)
INT32_MAX = (1 << 31) - 1


def _wrap32(a: np.ndarray) -> np.ndarray:
    a = np.asarray(a, dtype=np.int64)
    return ((a + (1 << 31)) & 0xFFFFFFFF) - (1 << 31)


def _clip32(a: np.ndarray) -> np.ndarray:
    return np.clip(a, INT32_MIN, INT32_MAX).astype(np.int64)


def f2q(x: np.ndarray) -> np.ndarray:
    return _clip32(np.rint(np.asarray(x, dtype=np.float64) * ONE).astype(np.int64))


def q2f(q: np.ndarray) -> np.ndarray:
    return np.asarray(q, dtype=np.float64) / float(ONE)


def _shift(v: np.ndarray, k: int) -> np.ndarray:
    v = np.asarray(v, dtype=np.int64)
    if k == 0:
        return v
    if k > 0:
        return _wrap32(v << int(k))
    return v >> int(-k)


def _shift_sat(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.int64)
    c = np.clip(v, -ONE, ONE)
    return _clip32(c + ((v - c) >> 2))


def export_params_v4(model: Any) -> Dict[str, Any]:
    model.eval()
    W_in = model.shift_in.get_ternary_weights().detach().cpu().numpy().astype(np.int64)
    k_in = torch.clamp(
        torch.round(model.shift_in.log2_scale.detach()), model.shift_in.k_min, model.shift_in.k_max
    ).to(torch.int32).cpu().numpy().astype(np.int64)
    bias_in = f2q(model.shift_in.bias.detach().cpu().numpy())
    P_b, N_b, W_hat = model.core.hard_gates()
    W_core = (P_b.float() - N_b.float()).detach().cpu().numpy().astype(np.int64)
    n_int = (W_hat.abs() > 0.5).sum(dim=1).to(torch.long)
    m_int = model.core.m_hard()
    k1, k2, sign, active = model.core._lookup(n_int, m_int)
    summary = model.readout.summary()
    p_damp = model.p_hard_int().detach().cpu().numpy().astype(np.int64)
    if hasattr(model.readout, "e2_tab"):
        _idx, e1_t, s2_t, e2_t = model.readout.hard_params()
        e1 = e1_t.detach().cpu().numpy().astype(np.int64)
        e2 = e2_t.detach().cpu().numpy().astype(np.int64)
        s2 = s2_t.detach().cpu().numpy().astype(np.int64)
    else:
        _idx, exps = model.readout.hard_params()
        e1 = exps.detach().cpu().numpy().astype(np.int64)
        e2 = np.zeros(int(model.hidden_dim), dtype=np.int64)
        s2 = np.zeros(int(model.hidden_dim), dtype=np.int64)
    return {
        "dim": int(model.hidden_dim), "in_dim": int(model.in_dim), "n_iters": int(model.n_iters),
        "W_in": W_in, "k_in": k_in, "bias_in": bias_in,
        "W_core": W_core, "bias_core": f2q(model.core.bias.detach().cpu().numpy()),
        "k1": k1.detach().cpu().numpy().astype(np.int64),
        "k2": k2.detach().cpu().numpy().astype(np.int64),
        "sign": sign.detach().cpu().numpy().astype(np.int64),
        "active": (active.detach().cpu().numpy() > 0.5).astype(np.int64),
        "p_damp": p_damp,
        "e1": e1, "e2": e2, "s2": s2,
        "readout_table_version": summary.get("table_version"),
        "readout_bits_total": float(summary.get("bits_total", 0.0)),
        "alpha_hard": list(summary.get("alpha_hard", [])),
        "effective_bits": float(model_effective_bits(model)),
    }


def model_effective_bits(model: Any) -> float:
    from src.layers_run09 import audit_dualsparse_aniso_ops_and_memory

    return float(audit_dualsparse_aniso_ops_and_memory(model)["effective_bits"])


def _input_project(p: Dict[str, Any], xq: np.ndarray) -> np.ndarray:
    B = xq.shape[0]
    W_in = p["W_in"]
    out = np.empty((B, W_in.shape[0]), dtype=np.int64)
    for i in range(W_in.shape[0]):
        acc = np.zeros(B, dtype=np.int64)
        pos = np.where(W_in[i] > 0)[0]
        neg = np.where(W_in[i] < 0)[0]
        if pos.size:
            acc += xq[:, pos].sum(axis=1)
        if neg.size:
            acc -= xq[:, neg].sum(axis=1)
        acc = _shift(acc, int(p["k_in"][i])) + int(p["bias_in"][i])
        out[:, i] = _shift_sat(acc)
    return out


def _core_rows(p: Dict[str, Any], z: np.ndarray, rows: np.ndarray) -> np.ndarray:
    B = z.shape[0]
    W = p["W_core"]
    out = np.zeros((B, len(rows)), dtype=np.int64)
    for k, i in enumerate(rows):
        i = int(i)
        if int(p["active"][i]) == 0:
            continue
        row = W[i]
        acc = np.zeros(B, dtype=np.int64)
        pos = np.where(row > 0)[0]
        neg = np.where(row < 0)[0]
        if pos.size:
            acc += z[:, pos].sum(axis=1)
        if neg.size:
            acc -= z[:, neg].sum(axis=1)
        t1 = _shift(acc, int(p["k1"][i]))
        t2 = _shift(acc, int(p["k2"][i]))
        sg = int(p["sign"][i])
        if sg > 0:
            phi = t1 + t2
        elif sg < 0:
            phi = t1 - t2
        else:
            phi = t1
        out[:, k] = _clip32(phi)
    return out


def _iso_out(p: Dict[str, Any], h: np.ndarray) -> np.ndarray:
    d = h.shape[1]
    out = np.zeros_like(h, dtype=np.int64)
    e1, e2, s2 = p["e1"], p["e2"], p["s2"]
    for i in range(d):
        t1 = _shift(h[:, i], int(e1[i]))
        sg = int(s2[i])
        if sg > 0:
            out[:, i] = t1 + _shift(h[:, i], int(e2[i]))
        elif sg < 0:
            out[:, i] = t1 - _shift(h[:, i], int(e2[i]))
        else:
            out[:, i] = t1
    return _clip32(out)


def q16_forward_fixed(p: Dict[str, Any], xq: np.ndarray, n_iters: Optional[int] = None) -> Dict[str, np.ndarray]:
    T = 8 if n_iters is None else int(n_iters)
    xt = _input_project(p, xq)
    h = np.clip(xt, -FOUR, FOUR)
    rows = np.arange(p["dim"], dtype=np.int64)
    p_damp = p["p_damp"].astype(np.int64)
    for _ in range(T):
        z = _shift_sat(h)
        phi = _core_rows(p, z, rows)
        u = phi + xt + p["bias_core"][None, :]
        uc = np.clip(u, -FOUR, FOUR)
        h = _clip32(h + ((uc - h) >> p_damp[None, :]))
    v = _iso_out(p, h)
    return {"h": h, "tangent_q": v, "tangent": q2f(v)}


def q16_infer_adaptive(
    p: Dict[str, Any], xq: np.ndarray, eps_q: int, eta_q: Optional[int] = None,
    max_steps: int = 8, use_freeze: bool = False,
) -> Dict[str, np.ndarray]:
    """Referencia que espelha o C v3: para quando delta_q < eps_q (tau0=4.0)."""
    B = xq.shape[0]
    d = int(p["dim"])
    xt = _input_project(p, xq)
    p_damp = p["p_damp"].astype(np.int64)
    steps_out = np.full(B, max_steps, dtype=np.int64)
    y_out = np.zeros((B, d), dtype=np.int64)
    rf_tot = 0
    re_tot = 0
    for q in range(B):
        h = np.clip(xt[q], -FOUR, FOUR)
        hp = h.copy()
        frozen = np.zeros(d, dtype=bool)
        steps = max_steps
        rf = 0
        re = 0
        for t in range(1, max_steps + 1):
            if use_freeze and t >= 2:
                dc = np.abs(h - hp)
                frozen |= (dc < int(eta_q))
            if use_freeze and not np.any(~frozen):
                hn = h.copy()
                rf += d
                steps = t
                hp = h.copy()
                h = hn
                break
            z = _shift_sat(h[None, :])
            hn = h.copy()
            if use_freeze:
                needed = np.where(~frozen)[0]
                rf += d
                re += int(needed.size)
                if needed.size:
                    phi = _core_rows(p, z, needed)[0]
                    u = phi + xt[q, needed] + p["bias_core"][needed]
                    uc = np.clip(u, -FOUR, FOUR)
                    hn[needed] = _clip32(h[needed] + ((uc - h[needed]) >> p_damp[needed]))
            else:
                rf += d
                re += d
                phi = _core_rows(p, z, np.arange(d))[0]
                u = phi + xt[q] + p["bias_core"]
                uc = np.clip(u, -FOUR, FOUR)
                hn = _clip32(h + ((uc - h) >> p_damp))
            num = int(np.abs(hn - h).sum())
            den = max(int(np.abs(h).sum()), TAU0_Q)
            delta_q = (num << 16) // den
            hp = h.copy()
            h = hn
            if delta_q < int(eps_q):
                steps = t
                break
        steps_out[q] = steps
        rf_tot += rf
        re_tot += re
        v = _iso_out(p, h[None, :])[0]
        y_out[q] = v
    return {"tangent_q": y_out, "tangent": q2f(y_out), "steps": steps_out,
            "rows_full": rf_tot, "rows_eff": re_tot}


def pytorch_reference_v4(model: Any, x: torch.Tensor, n_iters: int = 8) -> Dict[str, np.ndarray]:
    model.eval()
    with torch.no_grad():
        traj = model.forward_trajectory(x, hard=True, n_iters=n_iters)
        h = traj["h"].cpu().numpy().astype(np.float64)
        v = model.readout.scale_hard(traj["h"]).cpu().numpy().astype(np.float64)
    return {"h": h, "tangent": v}
