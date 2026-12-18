"""Treino e avaliacao da EXP-002 run_03 (Hyp-T3-Banach-NL / NL-Rad).

Perda:
  L_geom(h) = distorcao relativa + lambda_anc * BCE_ancestralidade
              + lambda_root * R(raiz)^2
              + lambda_rad * [ReLU(0.65 - r_tilde)^2 + ReLU(r_tilde - 0.95)^2]
  L_eq      = mean_n[ ||h_R,n - h_{R-1,n}||_1 / (stopgrad(||h_R,n||_1) + 1.0) ]
  L_total   = 0.35 L_geom(h_{R/2}) + 0.65 L_geom(h_R) + lambda_eq * L_eq
Protocolo: 300 passos, Adam lr=0.03, cosine, lotes 2048/512, tau 1.0->0.05.
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional

import torch
import torch.nn.functional as F

from .exp001_bridge import build_pair_splits
from .layers_run03 import (
    HypT3BanachNLModel,
    audit_banach_nl_ops_and_memory,
    build_competitor_run03,
)
from .train_exp002 import configure_deterministic_torch, evaluate_model_full, set_deterministic_seed

RUN03_LR = 3e-2
LAMBDA_ANC_03 = 0.5
LAMBDA_ROOT_03 = 0.1
LAMBDA_RAD_03 = 0.2
LAMBDA_EQ_03 = 0.25
RADIAL_FLOOR = 0.65
RADIAL_CEIL = 0.95
RADIAL_INIT_03 = 1.0
RUN03_MODELS = [
    "Hyp-T3-Banach-NL-R4",
    "Hyp-T3-Banach-NL-R8",
    "Hyp-T3-Banach-NL-Rad-R8",
]


def normalized_equilibrium_loss(h_R: torch.Tensor, h_Rm1: torch.Tensor) -> torch.Tensor:
    """L_eq = mean_n [ ||h_R,n - h_{R-1,n}||_1 / (stopgrad(||h_R,n||_1) + 1.0) ].

    Invariante a escala para ||h_R||_1 >> 1; o stopgrad no denominador impede
    que o otimizador "pague" a penalidade encolhendo a norma do estado.
    """
    num = (h_R - h_Rm1).abs().sum(dim=-1)
    den = h_R.abs().sum(dim=-1).detach() + 1.0
    return (num / den).mean()


def _geom_loss_run03(
    model: HypT3BanachNLModel,
    h_state: torch.Tensor,
    u_d: torch.Tensor,
    v_d: torch.Tensor,
    dt: torch.Tensor,
    all_u: torch.Tensor,
    all_v: torch.Tensor,
    labels: torch.Tensor,
    lambda_anc: float = LAMBDA_ANC_03,
    lambda_root: float = LAMBDA_ROOT_03,
    lambda_rad: float = LAMBDA_RAD_03,
    radial_floor: float = RADIAL_FLOOR,
    radial_ceil: float = RADIAL_CEIL,
) -> torch.Tensor:
    c = float(model.c)
    y = model.decode(h_state, hard=False)
    dp = model.dist_pairs(y[u_d], y[v_d])
    rel_err = (dp - dt) / dt.clamp(min=1.0)
    loss_dist = (rel_err * rel_err).mean()

    d_anc = model.dist_pairs(y[all_u], y[all_v])
    r_u = model.radius(y[all_u])
    r_v = model.radius(y[all_v])
    score_anc = r_v - r_u - d_anc
    logits_anc = 2.0 * (score_anc + 1.0)
    loss_anc = F.binary_cross_entropy_with_logits(logits_anc, labels)

    r_root = model.radius(y[0:1])
    loss_root = (r_root * r_root).mean()

    # r_tilde = sqrt(c) * r_med (media sobre os nos do lote), como na metrica;
    # hinge suave apenas na media preserva a distribuicao radial individual
    # (raiz perto de 0, folhas profundas ate ~0.97) sem empilhar todos os nos no teto.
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


def train_and_evaluate_single_run03(
    model_name: str,
    tree: Any,
    hidden_dim: int,
    c: float,
    seed: int,
    steps: int = 300,
    lr: float = RUN03_LR,
    batch_dist_pairs: int = 2048,
    batch_anc_pairs: int = 512,
    tau_start: float = 1.0,
    tau_end: float = 0.05,
    lambda_anc: float = LAMBDA_ANC_03,
    lambda_root: float = LAMBDA_ROOT_03,
    lambda_rad: float = LAMBDA_RAD_03,
    lambda_eq: float = LAMBDA_EQ_03,
    in_dim: int = 32,
    radial_init: float = RADIAL_INIT_03,
    radial_per_coord: bool = False,
    return_model: bool = False,
) -> Any:
    t0 = time.perf_counter()
    set_deterministic_seed(seed)

    splits = build_pair_splits(tree, seed=seed, val_ratio=0.20)
    dist_train = splits["dist_train_pairs"]
    dist_true_train = tree.dist_matrix[dist_train[:, 0], dist_train[:, 1]]
    local_mask = dist_true_train <= 2.0
    local_train = dist_train[local_mask]
    local_true = dist_true_train[local_mask]
    anc_pos_train = splits["anc_pos_train"]
    anc_neg_train = splits["anc_neg_train"]

    dist_train_t = torch.from_numpy(dist_train).long()
    dist_true_t = torch.from_numpy(dist_true_train).float()
    local_train_t = torch.from_numpy(local_train).long()
    local_true_t = torch.from_numpy(local_true).float()
    anc_pos_t = torch.from_numpy(anc_pos_train).long()
    anc_neg_t = torch.from_numpy(anc_neg_train).long()

    if model_name == "Hyp-T3-Banach-NL-Rad-R8":
        model = build_competitor_run03(
            model_name, hidden_dim, c, in_dim=in_dim, radial_per_coord=radial_per_coord
        )
        if radial_init != 0.0:
            with torch.no_grad():
                model.radial.soft_scale.fill_(float(radial_init))
    else:
        model = build_competitor_run03(model_name, hidden_dim, c, in_dim=in_dim)

    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=steps, eta_min=lr * 0.1
    )

    n_dist = len(dist_train_t)
    n_local = len(local_train_t)
    n_pos = len(anc_pos_t)
    n_neg = len(anc_neg_t)
    n_local_batch = min(batch_dist_pairs // 4, n_local)
    n_global_batch = min(batch_dist_pairs - n_local_batch, n_dist)
    n_pos_batch = min(batch_anc_pairs // 2, n_pos)
    n_neg_batch = min(batch_anc_pairs // 2, n_neg)

    nan_detected = False
    final_loss = float("nan")
    final_tau = tau_end
    R = int(model.n_iters)

    model.train()
    for step in range(steps):
        frac = step / max(steps - 1, 1)
        tau = tau_start * ((tau_end / tau_start) ** frac)
        final_tau = tau
        optimizer.zero_grad(set_to_none=True)

        idx_g = torch.randint(0, n_dist, (n_global_batch,))
        idx_l = torch.randint(0, n_local, (n_local_batch,))
        u_d = torch.cat([dist_train_t[idx_g, 0], local_train_t[idx_l, 0]], dim=0)
        v_d = torch.cat([dist_train_t[idx_g, 1], local_train_t[idx_l, 1]], dim=0)
        dt = torch.cat([dist_true_t[idx_g], local_true_t[idx_l]], dim=0)

        idx_p = torch.randint(0, n_pos, (n_pos_batch,))
        idx_n = torch.randint(0, n_neg, (n_neg_batch,))
        pu, pv = anc_pos_t[idx_p, 0], anc_pos_t[idx_p, 1]
        nu, nv = anc_neg_t[idx_n, 0], anc_neg_t[idx_n, 1]
        all_u = torch.cat([pu, nu], dim=0)
        all_v = torch.cat([pv, nv], dim=0)
        labels = torch.cat([torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0)

        traj = model.forward_trajectory(
            tree.features, hard=False, tau=tau, n_iters=R, collect_states=True
        )
        states = traj["states"]
        h_R = states[R]
        h_Rm1 = states[R - 1]

        def _Lg(h_state: torch.Tensor) -> torch.Tensor:
            return _geom_loss_run03(
                model, h_state, u_d, v_d, dt, all_u, all_v, labels,
                lambda_anc=lambda_anc, lambda_root=lambda_root, lambda_rad=lambda_rad,
            )

        mid_idx = R // 2
        loss_geom = 0.35 * _Lg(states[mid_idx]) + 0.65 * _Lg(h_R)

        # L_eq normalizada com stopgrad no denominador (invariante a escala)
        loss_eq = normalized_equilibrium_loss(h_R, h_Rm1)
        loss = loss_geom + float(lambda_eq) * loss_eq

        if not torch.isfinite(loss):
            nan_detected = True
            break
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()
        scheduler.step()
        final_loss = float(loss.item())

    # -------- Avaliacao final (hard) --------
    metrics = evaluate_model_full(model, tree, splits, hard=True, tau=tau_end, compute_lca=True)
    audit = audit_banach_nl_ops_and_memory(model)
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
        "final_loss": float(final_loss),
        "final_tau": float(final_tau),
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
