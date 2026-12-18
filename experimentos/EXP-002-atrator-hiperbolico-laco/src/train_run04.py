"""Treino e avaliacao da EXP-002 run_04.

Perda v4:
  L_geom = distorcao relativa + lambda_anc * BCE_anc + lambda_root * R(raiz)^2
           + lambda_rad * hinge_medio(r_tilde in [0.65, 0.95])
  L_gromov = alinhamento radial (r_c/s_g ~ profundidade) + Gromov-LCA
             (g(u,v)/s_g ~ LCA_true(u,v)) com escala positiva aprendivel s_g
  L_eq normalizada com stopgrad (run_03)
  L_total = 0.35 L_geom(h_{R/2}) + 0.65 L_geom(h_R)
            + lambda_eq L_eq + lambda_gromov L_gromov(h_R)

Otimizador: 400 passos, AdamW lr=0.04, warmup linear 25, cosseno com piso
lr_min=0.008, grad_clip_norm=2.0. Warmup de quantizacao/esparsidade nos 60
primeiros passos (smoothstep denso-Banach -> Sparse-CSD Top-K + STE).
Amostragem estratificada 2048 = 30% locais (d_tree<=2) + 30% ancestral-
descendente + 40% uniformes, estritamente do split de treino.
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, Optional, Tuple

import numpy as np
import torch
import torch.nn.functional as F

from .exp001_bridge import build_pair_splits
from .layers_run04 import (
    STATIC_V4_MODEL,
    HypT3SparseBanachModel,
    audit_sparse_csd_ops_and_memory,
    build_competitor_run04,
)
from .train_exp002 import configure_deterministic_torch, evaluate_model_full, set_deterministic_seed
from .train_run03 import normalized_equilibrium_loss

RUN04_STEPS = 400
RUN04_LR = 0.04
RUN04_WARMUP_LR_STEPS = 25
RUN04_LR_MIN = 0.008
RUN04_GRAD_CLIP = 2.0
RUN04_QUANT_WARMUP_STEPS = 60
RUN04_READOUT_ANNEAL_START = 200
LAMBDA_ANC_04 = 1.0
LAMBDA_ROOT_04 = 0.1
LAMBDA_RAD_04 = 0.15
LAMBDA_EQ_04 = 0.25
LAMBDA_GROMOV_04 = 0.25
RADIAL_FLOOR = 0.65
RADIAL_CEIL = 0.95
GROMOV_SCALE_INIT = 0.5
RUN04_MODELS = [
    "Hyp-T3-SparseBanach3-Sat-CSD-R8",
    "Hyp-T3-SparseBanach7-Sat-CSD-R8",
]


# ---------------------------------------------------------------------------
# Amostragem estratificada (estritamente split de treino)
# ---------------------------------------------------------------------------


def _pack_pairs(pairs: np.ndarray, tree: Any) -> Dict[str, torch.Tensor]:
    pairs = np.asarray(pairs, dtype=np.int64)
    depths = tree.depths.astype(np.float64)
    dmat = tree.dist_matrix.astype(np.float64)
    u = pairs[:, 0]
    v = pairs[:, 1]
    dt = dmat[u, v]
    lca = 0.5 * (depths[u] + depths[v] - dt)
    return {
        "u": torch.from_numpy(u).long(),
        "v": torch.from_numpy(v).long(),
        "dist": torch.from_numpy(dt.astype(np.float32)),
        "lca": torch.from_numpy(lca.astype(np.float32)),
    }


def build_train_strata(splits: Dict[str, np.ndarray], tree: Any) -> Dict[str, Any]:
    """Constroi as tres camadas (local, ancestral-desc, uniforme) do split de treino."""
    dist_train = splits["dist_train_pairs"]
    dmat = tree.dist_matrix
    u = dist_train[:, 0]
    v = dist_train[:, 1]
    dt = dmat[u, v].astype(np.float64)
    local_pairs = dist_train[dt <= 2.0 + 1e-9]
    anc_pairs = splits["anc_pos_train"]
    return {
        "local": _pack_pairs(local_pairs, tree),
        "anc": _pack_pairs(anc_pairs, tree),
        "uniform": _pack_pairs(dist_train, tree),
        "depths": torch.from_numpy(tree.depths.astype(np.float32)),
    }


def sample_stratified_batch(
    strata: Dict[str, Any],
    n_total: int = 2048,
    generator: Optional[torch.Generator] = None,
) -> Dict[str, torch.Tensor]:
    """30% locais + 30% ancestral-descendente + 40% uniformes (todos de treino).

    Retorna u, v, dt (distancia verdadeira) e lca (profundidade do LCA).
    """
    n_local = int(round(0.30 * n_total))
    n_anc = int(round(0.30 * n_total))
    n_unif = int(n_total) - n_local - n_anc

    def _sample(key: str, count: int) -> Dict[str, torch.Tensor]:
        src = strata[key]
        size = int(src["u"].numel())
        if size <= 0 or count <= 0:
            return {kk: src[kk][:0] for kk in ("u", "v", "dist", "lca")}
        idx = torch.randint(0, size, (int(count),), generator=generator)
        return {kk: src[kk][idx] for kk in ("u", "v", "dist", "lca")}

    parts = [
        _sample("local", n_local),
        _sample("anc", n_anc),
        _sample("uniform", n_unif),
    ]
    out = {kk: torch.cat([p[kk] for p in parts], dim=0) for kk in ("u", "v", "dist", "lca")}
    return out


# ---------------------------------------------------------------------------
# Perda v4
# ---------------------------------------------------------------------------


def gromov_alignment_loss(
    model: torch.nn.Module,
    y: torch.Tensor,
    u_d: torch.Tensor,
    v_d: torch.Tensor,
    lca_true: torch.Tensor,
    depth_t: torch.Tensor,
    gromov_log_scale: torch.Tensor,
) -> torch.Tensor:
    """Alinha raio hiperbolico e produto de Gromov ao LCA/profundidade verdadeiros."""
    scale = torch.exp(torch.clamp(gromov_log_scale, -4.0, 4.0))
    d_uv = model.dist_pairs(y[u_d], y[v_d])
    r_u = model.radius(y[u_d])
    r_v = model.radius(y[v_d])
    g_pair = 0.5 * (r_u + r_v - d_uv)
    loss_lca = (((g_pair / scale - lca_true) / (1.0 + lca_true)) ** 2).mean()

    nodes = torch.cat([u_d, v_d], dim=0)
    r_nodes = model.radius(y[nodes])
    dep = depth_t[nodes]
    loss_rad = (((r_nodes / scale - dep) / (1.0 + dep)) ** 2).mean()
    return loss_lca + loss_rad


def _geom_loss_from_y(
    model: torch.nn.Module,
    y: torch.Tensor,
    u_d: torch.Tensor,
    v_d: torch.Tensor,
    dt: torch.Tensor,
    all_u: torch.Tensor,
    all_v: torch.Tensor,
    labels: torch.Tensor,
    lambda_anc: float = LAMBDA_ANC_04,
    lambda_root: float = LAMBDA_ROOT_04,
    lambda_rad: float = LAMBDA_RAD_04,
    radial_floor: float = RADIAL_FLOOR,
    radial_ceil: float = RADIAL_CEIL,
) -> torch.Tensor:
    c = float(model.c)
    dp = model.dist_pairs(y[u_d], y[v_d])
    # Distorcao relativa absoluta (L1), alinhada a metrica oficial de distorcao:
    # sob amostragem estratificada (30% local + 30% ancestral) o termo quadratico
    # sobrepondera pares curtos e colapsa a escala radial (ver Adendo v4, secao 24).
    loss_dist = ((dp - dt).abs() / dt.clamp(min=1.0)).mean()

    d_anc = model.dist_pairs(y[all_u], y[all_v])
    r_u = model.radius(y[all_u])
    r_v = model.radius(y[all_v])
    score_anc = r_v - r_u - d_anc
    logits_anc = 2.0 * (score_anc + 1.0)
    loss_anc = F.binary_cross_entropy_with_logits(logits_anc, labels)

    r_root = model.radius(y[0:1])
    loss_root = (r_root * r_root).mean()

    r_tilde_mean = torch.sqrt((y * y).sum(dim=-1).clamp(min=1e-12)).mean() * math.sqrt(c)
    loss_rad = (
        torch.relu(float(radial_floor) - r_tilde_mean).pow(2)
        + torch.relu(r_tilde_mean - float(radial_ceil)).pow(2)
    )
    return (
        loss_dist
        + float(lambda_anc) * loss_anc
        + float(lambda_root) * loss_root
        + float(lambda_rad) * loss_rad
    )


def lr_at_step(step: int, steps: int, lr: float, warmup: int, lr_min: float) -> float:
    if step < warmup:
        return float(lr) * float(step + 1) / float(max(warmup, 1))
    span = max(int(steps) - int(warmup) - 1, 1)
    progress = min(1.0, max(0.0, float(step - warmup) / float(span)))
    return float(lr_min) + 0.5 * (float(lr) - float(lr_min)) * (1.0 + math.cos(math.pi * progress))


def quant_warmup_at_step(step: int, warmup_steps: int = RUN04_QUANT_WARMUP_STEPS) -> float:
    if warmup_steps <= 0:
        return 1.0
    if step >= warmup_steps - 1:
        return 1.0
    t = float(step) / float(max(warmup_steps - 1, 1))
    return float(t * t * (3.0 - 2.0 * t))


def readout_anneal_at_step(
    step: int, steps: int, anneal_start: int = RUN04_READOUT_ANNEAL_START
) -> float:
    """Beta de QAT da leitura CSD-2: 0 (relaxacao continua) -> 1 (duro STE)."""
    if anneal_start < 0 or step < anneal_start:
        return 0.0
    t = float(step - anneal_start) / float(max(steps - anneal_start - 1, 1))
    t = min(max(t, 0.0), 1.0)
    return float(t * t * (3.0 - 2.0 * t))


# ---------------------------------------------------------------------------
# Treino completo
# ---------------------------------------------------------------------------


def train_and_evaluate_single_run04(
    model_name: str,
    tree: Any,
    hidden_dim: int,
    c: float,
    seed: int,
    steps: int = RUN04_STEPS,
    lr: float = RUN04_LR,
    warmup_lr_steps: int = RUN04_WARMUP_LR_STEPS,
    lr_min: float = RUN04_LR_MIN,
    grad_clip: float = RUN04_GRAD_CLIP,
    quant_warmup_steps: int = RUN04_QUANT_WARMUP_STEPS,
    readout_anneal_start: int = RUN04_READOUT_ANNEAL_START,
    batch_dist_pairs: int = 2048,
    batch_anc_pairs: int = 512,
    tau_start: float = 1.0,
    tau_end: float = 0.05,
    lambda_anc: float = LAMBDA_ANC_04,
    lambda_root: float = LAMBDA_ROOT_04,
    lambda_rad: float = LAMBDA_RAD_04,
    lambda_eq: float = LAMBDA_EQ_04,
    lambda_gromov: float = LAMBDA_GROMOV_04,
    in_dim: int = 32,
    gromov_scale_init: float = GROMOV_SCALE_INIT,
    return_model: bool = False,
) -> Any:
    t0 = time.perf_counter()
    set_deterministic_seed(seed)
    configure_deterministic_torch()

    splits = build_pair_splits(tree, seed=seed, val_ratio=0.20)
    strata = build_train_strata(splits, tree)
    depth_t = strata["depths"]

    anc_pos_t = torch.from_numpy(splits["anc_pos_train"].astype(np.int64)).long()
    anc_neg_t = torch.from_numpy(splits["anc_neg_train"].astype(np.int64)).long()
    n_pos = len(anc_pos_t)
    n_neg = len(anc_neg_t)
    n_pos_batch = min(batch_anc_pairs // 2, n_pos)
    n_neg_batch = min(batch_anc_pairs // 2, n_neg)

    model = build_competitor_run04(model_name, hidden_dim, c, in_dim=in_dim)
    is_loop = isinstance(model, HypT3SparseBanachModel)
    gromov_log_scale = torch.nn.Parameter(
        torch.tensor(math.log(max(float(gromov_scale_init), 1e-6)), dtype=torch.float32)
    )
    optimizer = torch.optim.AdamW(
        list(model.parameters()) + [gromov_log_scale], lr=lr, weight_decay=0.01
    )

    nan_detected = False
    final_loss = float("nan")
    final_tau = tau_end
    R = int(getattr(model, "n_iters", 8)) if is_loop else 1

    model.train()
    for step in range(steps):
        lr_now = lr_at_step(step, steps, lr, warmup_lr_steps, lr_min)
        for grp in optimizer.param_groups:
            grp["lr"] = lr_now
        frac = step / max(steps - 1, 1)
        tau = tau_start * ((tau_end / tau_start) ** frac)
        final_tau = tau
        optimizer.zero_grad(set_to_none=True)

        batch = sample_stratified_batch(strata, n_total=batch_dist_pairs)
        u_d, v_d = batch["u"], batch["v"]
        dt, lca_true = batch["dist"], batch["lca"]

        idx_p = torch.randint(0, n_pos, (n_pos_batch,))
        idx_n = torch.randint(0, n_neg, (n_neg_batch,))
        pu, pv = anc_pos_t[idx_p, 0], anc_pos_t[idx_p, 1]
        nu, nv = anc_neg_t[idx_n, 0], anc_neg_t[idx_n, 1]
        all_u = torch.cat([pu, nu], dim=0)
        all_v = torch.cat([pv, nv], dim=0)
        labels = torch.cat([torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0)

        if is_loop:
            w_quant = quant_warmup_at_step(step, quant_warmup_steps)
            beta_ro = readout_anneal_at_step(step, steps, readout_anneal_start)
            model.set_readout_quant_beta(beta_ro)
            traj = model.forward_trajectory(
                tree.features,
                hard=False,
                tau=tau,
                n_iters=R,
                collect_states=True,
                quant_warmup=w_quant,
            )
            states = traj["states"]
            h_R = states[R]
            h_Rm1 = states[R - 1]
            y_mid = model.decode(states[R // 2], hard=False)
            y_R = model.decode(h_R, hard=False)

            def _Lg(y_state: torch.Tensor) -> torch.Tensor:
                return _geom_loss_from_y(
                    model, y_state, u_d, v_d, dt, all_u, all_v, labels,
                    lambda_anc=lambda_anc, lambda_root=lambda_root, lambda_rad=lambda_rad,
                )

            loss_geom = 0.35 * _Lg(y_mid) + 0.65 * _Lg(y_R)
            loss_eq = normalized_equilibrium_loss(h_R, h_Rm1)
            loss_gromov = gromov_alignment_loss(
                model, y_R, u_d, v_d, lca_true, depth_t, gromov_log_scale
            )
            loss = loss_geom + float(lambda_eq) * loss_eq + float(lambda_gromov) * loss_gromov
        else:
            y = model(tree.features, hard=False, tau=tau)
            loss_geom = _geom_loss_from_y(
                model, y, u_d, v_d, dt, all_u, all_v, labels,
                lambda_anc=lambda_anc, lambda_root=lambda_root, lambda_rad=lambda_rad,
            )
            loss_gromov = gromov_alignment_loss(
                model, y, u_d, v_d, lca_true, depth_t, gromov_log_scale
            )
            loss = loss_geom + float(lambda_gromov) * loss_gromov

        if not torch.isfinite(loss):
            nan_detected = True
            break
        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            list(model.parameters()) + [gromov_log_scale], max_norm=float(grad_clip)
        )
        optimizer.step()
        final_loss = float(loss.item())

    # -------- Avaliacao final (hard) --------
    metrics = evaluate_model_full(model, tree, splits, hard=True, tau=tau_end, compute_lca=True)
    audit = audit_sparse_csd_ops_and_memory(model)
    audit["model"] = model_name
    eta_bit = metrics["mAP"] / max(audit["effective_kb"], 1e-12)
    elapsed = time.perf_counter() - t0

    row = {
        "model": model_name,
        "tree": tree.name,
        "b_effective": tree.b_effective,
        "depth_max": tree.depth_max,
        "n_nodes": tree.n_nodes,
        "dim": int(hidden_dim),
        "c": float(c),
        "seed": int(seed),
        "steps": int(steps),
        "lr": float(lr),
        "lr_min": float(lr_min),
        "warmup_lr_steps": int(warmup_lr_steps),
        "quant_warmup_steps": int(quant_warmup_steps) if is_loop else 0,
        "readout_anneal_start": int(readout_anneal_start) if is_loop else None,
        "shift_in_log2_init": 1.0 if is_loop else None,
        "readout_init": {"k1": -2.0, "dk": 2.0, "s": 1.0} if is_loop else None,
        "lambda_anc": float(lambda_anc),
        "lambda_root": float(lambda_root),
        "lambda_rad": float(lambda_rad),
        "lambda_eq": float(lambda_eq) if is_loop else 0.0,
        "lambda_gromov": float(lambda_gromov),
        "final_loss": float(final_loss),
        "final_tau": float(final_tau),
        "gromov_scale_final": float(torch.exp(gromov_log_scale.detach()).item()),
        "nan_detected": bool(nan_detected),
        "elapsed_sec": float(elapsed),
        "mAP_hard": metrics["mAP"],
        "distortion_all_hard": metrics["distortion_all"],
        "distortion_val_hard": metrics["distortion_val"],
        "ancestry_auc_val_hard": metrics["ancestry_auc_val"],
        "r_med": metrics["r_med"],
        "r_hyp_mean": metrics["r_hyp_mean"],
        "r_hyp_from_rmed": metrics["r_hyp_from_rmed"],
        "chi": metrics["chi"],
        "r_tilde": metrics["r_tilde"],
        "lca_mae": metrics["lca_mae"],
        "dist_tree_mae": metrics["dist_tree_mae"],
        "lca_scale_g": metrics["lca_scale_g"],
        "tree_dist_scale_d": metrics["tree_dist_scale_d"],
        **audit,
        "eta_bit": float(eta_bit),
    }
    if return_model:
        return row, model
    return row
