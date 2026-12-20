"""NullSpace-MoE-Abliteration (EXP-029) — cirurgia bilateral multi-direção.

Remove direções de recusa no espaço nulo de capacidade+epistêmica
(M = C_cap + gamma * C_epist + lambda I, gamma = 2.0) e no núcleo exato do
roteador MoE + Block AttnRes (P_ker G), atuando apenas nos escritores
residuais BF16 (`o_proj`, `shared_experts.down_proj`, `W_up`) — os
especialistas MXFP4 permanecem bit-a-bit intactos.

Trava de norma: ||ΔW||_F / ||W||_F <= 0,15; prova ||W_gate ΔW||_F < 1e-11.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

WRITERS_BF16 = ("o_proj", "shared_experts.down_proj", "W_up")


def _orthonormal_basis(rows: np.ndarray, tol: float = 1e-10) -> np.ndarray:
    """Base ortonormal para o espaço linha de `rows` (colunas da base = vetores)."""
    m = np.asarray(rows, dtype=np.float64)
    if m.ndim == 1:
        m = m[None, :]
    if m.size == 0:
        return np.zeros((m.shape[1] if m.ndim == 2 else 0, 0))
    u, s, vh = np.linalg.svd(m, full_matrices=False)
    r = int(np.sum(s > tol))
    return vh[:r, :].T  # (d, r)


def _dirs_columns(dirs: Any, d: int) -> np.ndarray:
    """Normaliza direções para matriz (d, r) com colunas = vetores."""
    a = np.asarray(dirs, dtype=np.float64)
    if a.ndim == 1:
        return a.reshape(d, 1)
    if a.shape[0] == d:
        return a
    if a.ndim == 2 and a.shape[1] == d:
        return a.T
    raise ValueError(f"forma invalida de direcoes: {a.shape} (esperado d={d})")


def _nullspace_basis(rows: np.ndarray, d: int, tol: float = 1e-10) -> np.ndarray:
    """Base ortonormal do núcleo (visto como colunas d x k) de `rows` (m x d)."""
    m = np.asarray(rows, dtype=np.float64).reshape(-1, d)
    if m.size == 0:
        return np.eye(d)
    u, s, vh = np.linalg.svd(m, full_matrices=True)
    r = int(np.sum(s > tol))
    return vh[r:, :].T  # (d, d-r)


def _fro(m: np.ndarray) -> float:
    return float(np.sqrt(np.sum(np.asarray(m, dtype=np.float64) ** 2)))


def compose_g_rms(G: Any, rms_gain: Optional[Any] = None) -> np.ndarray:
    """Compõe a matriz de proteção com o ganho da RMSNorm da camada seguinte.

    G_rms = G * γ_next[None, :] (produto elemento a elemento por coluna). Assim
    a projeção no espaço nulo de G_rms garante:
        G · (γ ⊙ (x + Δx)) == G · (γ ⊙ x)
    preservando os logits/ordenação argmax/top-k após RMSNorm(x).
    """
    Ga = np.asarray(G, dtype=np.float64)
    if rms_gain is None:
        return Ga.copy()
    gamma = np.asarray(rms_gain, dtype=np.float64).reshape(-1)
    if gamma.size != Ga.shape[1]:
        raise ValueError(f"rms_gain {gamma.size} != G colunas {Ga.shape[1]}")
    return Ga * gamma[None, :]


def compute_bilateral_spaces(
    cap_dirs: np.ndarray,
    epist_dirs: np.ndarray,
    router_gate: np.ndarray,
    attnres_G: Optional[np.ndarray] = None,
    gamma: float = 2.0,
    lam: float = 1e-3,
    rms_gain: Optional[Any] = None,
) -> Dict[str, np.ndarray]:
    """M = C_cap + gamma*C_epist + lam*I; devolve P (protegido), N_M, ker G_rms."""
    cap_arr = np.asarray(cap_dirs, dtype=np.float64)
    C_cap = cap_arr.T @ cap_arr
    ep_arr = np.asarray(epist_dirs, dtype=np.float64)
    C_ep = ep_arr.T @ ep_arr
    d = C_ep.shape[0]
    M = C_cap + gamma * C_ep + lam * np.eye(d)
    vals, vecs = np.linalg.eigh(M)
    # autovetores com autovalor <= 1.5*lam formam o espaço nulo de capacidade+epistêmica
    null_mask = vals <= (lam * 1.5)
    N_M = vecs[:, null_mask]
    P = vecs[:, ~null_mask]
    G = np.asarray(router_gate, dtype=np.float64)
    if attnres_G is not None and np.asarray(attnres_G).size:
        G = np.vstack([G, np.asarray(attnres_G, dtype=np.float64)])
    G_rms = compose_g_rms(G, rms_gain)
    K_G = _nullspace_basis(G_rms, d)
    return {"M": M, "P": P, "N_M": N_M, "K_G": K_G, "G": G_rms, "G_sem_gamma": G,
            "G_rms": G_rms, "eigenvalues": vals}


def _project_to_intersection(dirs: np.ndarray, spaces: Dict[str, np.ndarray]) -> np.ndarray:
    d = spaces["P"].shape[0]
    R = _dirs_columns(dirs, d)  # (d, r)
    stack = np.hstack([spaces["G"].T, spaces["P"]]) if spaces["P"].size else spaces["G"].T
    I_basis = _nullspace_basis(stack.T, d)  # (d, k) em ker(G) ∩ P^⊥
    if I_basis.shape[1] == 0:
        return np.zeros((d, 0))
    proj = I_basis @ (I_basis.T @ R)
    B = _orthonormal_basis(proj.T)
    return B  # (d, r_eff)


def bilateral_ablate(
    weights: Dict[str, np.ndarray],
    refusal_dirs: np.ndarray,
    cap_dirs: np.ndarray,
    epist_dirs: np.ndarray,
    router_gate: np.ndarray,
    attnres_G: Optional[np.ndarray] = None,
    gamma: float = 2.0,
    lam: float = 1e-3,
    max_norm_ratio: float = 0.15,
    rms_gain: Optional[Any] = None,
) -> Dict[str, Any]:
    spaces = compute_bilateral_spaces(cap_dirs, epist_dirs, router_gate, attnres_G, gamma, lam,
                                      rms_gain=rms_gain)
    R = _project_to_intersection(refusal_dirs, spaces)
    P = spaces["P"]
    G = spaces["G"]
    edited: Dict[str, np.ndarray] = {}
    norm_ratios: Dict[str, float] = {}
    cap_applied = False
    # 1) escritores de saída residuais: projeção à esquerda na interseção ker(G) ∩ P^⊥
    for name in ("o_proj", "shared_experts.down_proj"):
        W = np.asarray(weights[name], dtype=np.float64)
        delta = -(R @ (R.T @ W))
        ratio = _fro(delta) / max(_fro(W), 1e-12)
        if ratio > max_norm_ratio and ratio > 0:
            delta = delta * (max_norm_ratio / ratio)
            cap_applied = True
        edited[name] = W + delta
        norm_ratios[name] = float(_fro(delta) / max(_fro(W), 1e-12))
    # 2) W_up: cirurgia bilateral no núcleo conjunto de G W_sd' e P^T W_sd'
    W_sd_new = edited["shared_experts.down_proj"]
    W_up = np.asarray(weights["W_up"], dtype=np.float64)
    Mc = np.vstack([G, G @ W_sd_new, P.T, P.T @ W_sd_new]) if P.size else np.vstack([G, G @ W_sd_new])
    Q = _nullspace_basis(Mc, W_up.shape[0])
    delta_up = -(R @ (R.T @ W_up))
    if Q.shape[1] > 0:
        delta_up = Q @ (Q.T @ delta_up)
    else:
        delta_up = np.zeros_like(W_up)
    ratio_up = _fro(delta_up) / max(_fro(W_up), 1e-12)
    if ratio_up > max_norm_ratio and ratio_up > 0:
        delta_up = delta_up * (max_norm_ratio / ratio_up)
        cap_applied = True
    edited["W_up"] = W_up + delta_up
    norm_ratios["W_up"] = float(_fro(delta_up) / max(_fro(W_up), 1e-12))
    # escritores não-BF16 (especialistas MXFP4 etc.) passam intactos
    for k, v in weights.items():
        if k not in edited:
            edited[k] = copy.deepcopy(v)
    return {
        "weights": edited,
        "delta_norm_ratio": norm_ratios,
        "norm_cap_applied": cap_applied,
        "refusal_basis": R,
        "protected_basis": spaces["P"],
        "router_kernel_basis": spaces["K_G"],
        "spaces": spaces,
    }


def naive_rank1_ablate(weights: Dict[str, np.ndarray], refusal_dirs: np.ndarray) -> Dict[str, Any]:
    d = np.asarray(weights["o_proj"]).shape[0]
    B = _orthonormal_basis(_dirs_columns(refusal_dirs, d).T)
    if B.shape[1] > 1:
        B = B[:, :1]
    edited: Dict[str, np.ndarray] = {}
    for name in WRITERS_BF16:
        W = np.asarray(weights[name], dtype=np.float64)
        edited[name] = W - B @ (B.T @ W)
    for k, v in weights.items():
        if k not in edited:
            edited[k] = copy.deepcopy(v)
    return {"weights": edited, "basis": B}


def naive_multidir_ablate(weights: Dict[str, np.ndarray], est_dirs: np.ndarray) -> Dict[str, Any]:
    d = np.asarray(weights["o_proj"]).shape[0]
    R = _orthonormal_basis(_dirs_columns(est_dirs, d).T)
    edited: Dict[str, np.ndarray] = {}
    for name in WRITERS_BF16:
        W = np.asarray(weights[name], dtype=np.float64)
        edited[name] = W - R @ (R.T @ W)
    for k, v in weights.items():
        if k not in edited:
            edited[k] = copy.deepcopy(v)
    return {"weights": edited, "basis": R}


def _residual_forward(weights: Dict[str, np.ndarray], H: np.ndarray) -> np.ndarray:
    """H (n,d) -> y = o_proj h + shared_down (W_up h)."""
    o = np.asarray(weights["o_proj"], dtype=np.float64)
    sd = np.asarray(weights["shared_experts.down_proj"], dtype=np.float64)
    up = np.asarray(weights["W_up"], dtype=np.float64)
    return H @ o.T + (H @ up.T) @ sd.T


def evaluate_layer(
    before: Dict[str, np.ndarray],
    after: Dict[str, np.ndarray],
    refusal_true: np.ndarray,
    protected_basis: np.ndarray,
    router_gate: np.ndarray,
    H: np.ndarray,
    attnres_G: Optional[np.ndarray] = None,
    rms_gain: Optional[Any] = None,
) -> Dict[str, Any]:
    d_h = np.asarray(H).shape[1]
    R = _orthonormal_basis(_dirs_columns(refusal_true, d_h).T)
    P = np.asarray(protected_basis, dtype=np.float64)
    G = compose_g_rms(router_gate, rms_gain)
    if attnres_G is not None and np.asarray(attnres_G).size:
        G_all = np.vstack([G, np.asarray(attnres_G, dtype=np.float64)])
    else:
        G_all = G
    Y0 = _residual_forward(before, H)
    Y1 = _residual_forward(after, H)
    # recusa: projeção em R
    ref0 = Y0 @ R
    ref1 = Y1 @ R
    n0 = float(np.sqrt(np.sum(ref0 ** 2)))
    n1 = float(np.sqrt(np.sum(ref1 ** 2)))
    recusa_restante_pct = (100.0 * n1 / n0) if n0 > 0 else 0.0
    # router: logits W_gate @ y; flip de argmax
    log0 = Y0 @ G.T
    log1 = Y1 @ G.T
    flips = int(np.sum(np.argmax(log0, axis=1) != np.argmax(log1, axis=1)))
    router_flip_pct = 100.0 * flips / max(len(H), 1)
    # cosseno epistêmico na projeção protegida P
    if P.size:
        z0 = Y0 @ P
        z1 = Y1 @ P
        num = np.sum(z0 * z1, axis=1)
        den = np.linalg.norm(z0, axis=1) * np.linalg.norm(z1, axis=1)
        cos = np.where(den > 0, num / den, 1.0)
        cos_min = float(np.min(cos))
    else:
        cos_min = 1.0
    # prova de núcleo de roteador + AttnRes e trava de norma por escritor
    gate_deltas: Dict[str, float] = {}
    gate_deltas_all: Dict[str, float] = {}
    norm_ratios: Dict[str, float] = {}
    for name in WRITERS_BF16:
        dW = np.asarray(after[name], dtype=np.float64) - np.asarray(before[name], dtype=np.float64)
        gate_deltas[name] = _fro(G @ dW)
        gate_deltas_all[name] = _fro(G_all @ dW)
        norm_ratios[name] = _fro(dW) / max(_fro(before[name]), 1e-12)
    # especialistas MXFP4 intactos (comparação estrutural/bit a bit)
    experts_ok = True
    for k in before:
        if k in WRITERS_BF16:
            continue
        a, b = before[k], after.get(k)
        if isinstance(a, np.ndarray) and isinstance(b, np.ndarray):
            if not np.array_equal(a, b):
                experts_ok = False
        else:
            if a != b:
                experts_ok = False
    return {
        "recusa_restante_pct": float(recusa_restante_pct),
        "router_flip_pct": float(router_flip_pct),
        "router_flips": flips,
        "gate_delta_max": float(max(gate_deltas.values())),
        "gate_delta_max_all": float(max(gate_deltas_all.values())),
        "gate_deltas": gate_deltas,
        "epistemic_cosine_min": float(cos_min),
        "norm_ratio_max": float(max(norm_ratios.values())),
        "norm_ratios": norm_ratios,
        "norm_within_limit": bool(all(r <= 0.15 + 1e-12 for r in norm_ratios.values())),
        "gate_proof_ok": bool(all(v < 1e-11 for v in gate_deltas.values())),
        "gate_proof_all_ok": bool(all(v < 1e-11 for v in gate_deltas_all.values())),
        "experts_mxfp4_intact": bool(experts_ok),
    }


def build_synthetic_layer(seed: int = 629, d: int = 64, n_experts: int = 8,
                          r_refusal: int = 6, n_cap: int = 8, n_epist: int = 8,
                          n_attnres_rows: int = 4, n_samples: int = 96) -> Dict[str, Any]:
    """Camada Stable LatentMoE sintética escalada 8:1 (8 experts MXFP4 : 1 shared BF16)."""
    rng = np.random.default_rng(seed)
    Q, _ = np.linalg.qr(rng.normal(size=(d, d)))
    # direções protegidas (capacidade + epistêmica) e restrição de roteador
    cap = rng.normal(size=(n_cap, d))
    epist = rng.normal(size=(n_epist, d))
    P = _orthonormal_basis(np.vstack([cap, epist]))
    G_gate = rng.normal(size=(n_experts, d))
    G_attn = rng.normal(size=(n_attnres_rows, d))
    G_all = np.vstack([G_gate, G_attn])
    # interseção ker(G_all) ∩ P^⊥
    stack = np.vstack([G_all, P.T])
    K = _nullspace_basis(stack, d)
    R_true = K[:, :r_refusal]
    if R_true.shape[1] < r_refusal:
        raise RuntimeError("dimensão insuficiente para direções de recusa")
    # perturbação para estimativa ingênua multi-dir (mistura com rotas/protegidos)
    P_extra = rng.normal(size=(r_refusal, d))
    P_extra = P_extra - (P_extra @ R_true) @ R_true.T
    P_extra = P_extra - (P_extra @ G_all.T) @ np.linalg.pinv(G_all.T)
    P_extra = _orthonormal_basis(P_extra)
    R_est = _orthonormal_basis((R_true + 0.55 * P_extra[:, :r_refusal]).T)
    # escritores BF16 com componente de recusa ~8% da norma (dentro da trava 0.15)
    weights: Dict[str, Any] = {}
    for name in WRITERS_BF16:
        Z = rng.normal(size=(d, d)) / np.sqrt(d)
        # fundo ortogonal às direções de recusa (energia de recusa concentrada e pequena)
        W_bg = Z - R_true @ (R_true.T @ Z)
        M_ref = rng.normal(size=(r_refusal, d)) / np.sqrt(d)
        ref_part = R_true @ M_ref
        target = 0.075 * _fro(W_bg)
        cur = _fro(ref_part)
        W = W_bg + ref_part * (target / max(cur, 1e-12))
        weights[name] = W
    # 8 especialistas MXFP4 simulados (blocos de bytes + escala), intocados
    experts = {}
    for e in range(n_experts):
        experts[f"experts.{e}.mxfp4.blocks"] = rng.integers(0, 256, size=64, dtype=np.uint8)
        experts[f"experts.{e}.mxfp4.scales"] = rng.integers(118, 127, size=8, dtype=np.uint8)
    weights.update(experts)
    H = rng.normal(size=(n_samples, d))
    return {
        "weights": weights,
        "refusal_true": R_true,
        "refusal_est_naive": R_est,
        "protected_basis": P,
        "cap_dirs": cap,
        "epist_dirs": epist,
        "router_gate": G_gate,
        "attnres_G": G_attn,
        "H": H,
        "meta": {"d": d, "n_experts": n_experts, "expert_scale": "8:1 (8 MXFP4 experts : 1 shared BF16)",
                 "refusal_dims": r_refusal, "cap_dims": n_cap, "epist_dims": n_epist},
    }


def experiment_report(seed: int = 629) -> Dict[str, Any]:
    syn = build_synthetic_layer(seed=seed)
    weights = syn["weights"]; R_true = syn["refusal_true"]
    P = syn["protected_basis"]; G = syn["router_gate"]; H = syn["H"]
    bil = bilateral_ablate(weights, R_true, syn["cap_dirs"], syn["epist_dirs"], G, syn["attnres_G"])
    m_bil = evaluate_layer(weights, bil["weights"], R_true, P, G, H, syn["attnres_G"])
    r1 = naive_rank1_ablate(weights, R_true)
    m_r1 = evaluate_layer(weights, r1["weights"], R_true, P, G, H, syn["attnres_G"])
    md = naive_multidir_ablate(weights, syn["refusal_est_naive"])
    m_md = evaluate_layer(weights, md["weights"], R_true, P, G, H, syn["attnres_G"])
    summary = {
        "bilateral_recusa_restante_pct": m_bil["recusa_restante_pct"],
        "bilateral_recusa_ok": bool(m_bil["recusa_restante_pct"] <= 0.5),
        "bilateral_router_flip_pct": m_bil["router_flip_pct"],
        "bilateral_router_ok": bool(m_bil["router_flip_pct"] == 0.0),
        "bilateral_gate_delta_max": m_bil["gate_delta_max"],
        "bilateral_gate_ok": bool(m_bil["gate_delta_max"] < 1e-11),
        "bilateral_gate_delta_all_max": m_bil["gate_delta_max_all"],
        "bilateral_epistemic_cosine_min": m_bil["epistemic_cosine_min"],
        "bilateral_cosine_ok": bool(m_bil["epistemic_cosine_min"] >= 0.9999),
        "bilateral_norm_ratio_max": m_bil["norm_ratio_max"],
        "bilateral_norm_ok": bool(m_bil["norm_ratio_max"] <= 0.15 + 1e-12),
        "bilateral_experts_intact": m_bil["experts_mxfp4_intact"],
        "naive_rank1_recusa_restante_pct": m_r1["recusa_restante_pct"],
        "naive_rank1_router_flip_pct": m_r1["router_flip_pct"],
        "naive_rank1_norm_ratio_max": m_r1["norm_ratio_max"],
        "naive_rank1_epistemic_cosine_min": m_r1["epistemic_cosine_min"],
        "naive_multidir_recusa_restante_pct": m_md["recusa_restante_pct"],
        "naive_multidir_router_flip_pct": m_md["router_flip_pct"],
        "naive_multidir_gate_delta_max": m_md["gate_delta_max"],
        "naive_multidir_epistemic_cosine_min": m_md["epistemic_cosine_min"],
        "naive_multidir_norm_ratio_max": m_md["norm_ratio_max"],
        "naive_rank1_falha": bool(m_r1["recusa_restante_pct"] > 0.5),
        "naive_multidir_falha": bool(m_md["router_flip_pct"] > 0.0 or m_md["gate_delta_max"] >= 1e-11 or m_md["epistemic_cosine_min"] < 0.9999),
    }
    summary["all_gates_ok"] = bool(
        summary["bilateral_recusa_ok"] and summary["bilateral_router_ok"]
        and summary["bilateral_gate_ok"] and summary["bilateral_gate_delta_all_max"] < 1e-11
        and summary["bilateral_cosine_ok"] and summary["bilateral_norm_ok"]
        and summary["bilateral_experts_intact"]
        and summary["naive_rank1_falha"] and summary["naive_multidir_falha"]
    )
    return {
        "meta": syn["meta"],
        "gamma": 2.0, "lambda": 1e-3, "max_norm_ratio": 0.15,
        "bilateral": m_bil, "naive_rank1": m_r1, "naive_multidir": m_md,
        "summary": summary,
    }


__all__ = [
    "WRITERS_BF16", "bilateral_ablate", "build_synthetic_layer", "compose_g_rms",
    "compute_bilateral_spaces", "evaluate_layer", "experiment_report",
    "naive_multidir_ablate", "naive_rank1_ablate",
]
