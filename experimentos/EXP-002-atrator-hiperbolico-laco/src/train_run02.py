"""Treino da EXP-002 run_02 para Hyp-T3-Banach / Hyp-T3-Eq.

Mesma estrutura do treino da run_01 (300 passos, Adam lr=0.02, lotes
2048/512, tau 1.0->0.05), mas para os novos atrators:

  - Hyp-T3-Banach / Hyp-T3-Eq usam p=1 e a mesma arquitetura da run_01
    (iso-memoria exata 0.3011 KB em d=16, 0.7066 KB em d=32, MUL=0).
  - Para Hyp-T3-Eq (e igualmente para Hyp-T3-Banach, para comparacao
    justa) a perda inclui:
      * supervisao multi-passo: 0.35 * L_geom(h_{R/2}) + 0.65 * L_geom(h_R)
      * penalidade de velocidade zero no ponto fixo:
        lambda_eq * (1/d) * ||h_R - h_{R-1}||_1  (lambda_eq=0.25)
      * barreira suave na parede: lambda_wall * mean(ReLU(|h_R| - 3)^2)
        (lambda_wall=0.1)
  - A funcao L_geom usa a mesma combinacao da perda base:
    distorcao relativa + ancestralidade (lambda_anc=0.5) + raiz
    (lambda_root=0.1) + saturacao suave (lambda_sat=0.1, tilde r > 0.94).
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional

import numpy as np
import torch
import torch.nn.functional as F

from .exp001_bridge import (
    build_pair_splits,
    compute_ancestry_auc,
    compute_hierarchical_map,
    compute_mean_relative_distortion,
    exp0,
)
from .layers_loop import HypT3LoopModel
from .layers_run02 import HypT3AttractorModel, build_competitor, build_competitor_run02
from .train_exp002 import (
    LAMBDA_SAT,
    LAMBDA_TANGENT,
    SAT_THRESHOLD,
    configure_deterministic_torch,
    set_deterministic_seed,
)

LAMBDA_EQ = 0.25
LAMBDA_WALL = 0.1
SAT_THRESHOLD_EQ = 0.94
# lr da run_02: com a init s_i = -0.5*log2(d)-1 (e trava de Banach k_eff~-5)
# o lr=0.02 da run_01 estagna em bacia de mAP baixo; lr=0.05 torna o treino
# estavel (ver diagnostico no diario de pesquisa).
RUN02_LR = 5e-2
RUN02_EPS_STOP = [0.01, 0.03, 0.05, 0.10, 0.15]
RUN02_VARIANTS = ("Hyp-T3-Banach-R4", "Hyp-T3-Banach-R8", "Hyp-T3-Eq-R4", "Hyp-T3-Eq-R8")


def _is_run02_model(model_name: str) -> bool:
    return model_name in RUN02_VARIANTS


# ---------------------------------------------------------------------------
# Helpers de avaliacao (reutilizados do train_exp002)
# ---------------------------------------------------------------------------


def _eval_mAP_dist_from_y(model, tree, splits, y):
    from .exp001_bridge import compute_hierarchical_map, compute_mean_relative_distortion

    dmat = model.dist_matrix(y).detach().cpu().numpy()
    return {
        "mAP": float(compute_hierarchical_map(dmat, tree.adj)),
        "distortion_val": float(
            compute_mean_relative_distortion(
                dmat, tree.dist_matrix, pairs=splits["dist_val_pairs"]
            )
        ),
    }


def _geom_loss_at_state(
    model: HypT3AttractorModel,
    h_state: torch.Tensor,
    u_d: torch.Tensor,
    v_d: torch.Tensor,
    dt: torch.Tensor,
    all_u: torch.Tensor,
    all_v: torch.Tensor,
    labels: torch.Tensor,
) -> torch.Tensor:
    """L_geom(h) = distorcao + ancestralidade + raiz + saturacao suave."""
    c = float(model.c)
    y = exp0(h_state, c)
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

    sq_norm = (y * y).sum(dim=-1).clamp(min=1e-12)
    r_tilde = torch.sqrt(sq_norm) * math.sqrt(c)
    sat_pen = torch.relu(r_tilde - SAT_THRESHOLD_EQ).pow(2).mean()

    return (
        loss_dist
        + 0.5 * loss_anc
        + 0.1 * loss_root
        + LAMBDA_SAT * sat_pen
    )


# ---------------------------------------------------------------------------
# Treino
# ---------------------------------------------------------------------------


def train_and_evaluate_single_exp002_run02(
    model_name: str,
    tree: Any,
    hidden_dim: int,
    c: float,
    seed: int,
    steps: int = 300,
    lr: float = RUN02_LR,
    batch_dist_pairs: int = 2048,
    batch_anc_pairs: int = 512,
    tau_start: float = 1.0,
    tau_end: float = 0.05,
    in_dim: int = 32,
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

    is_run02 = _is_run02_model(model_name)
    if is_run02:
        from .layers_run02 import build_competitor_run02

        model = build_competitor_run02(model_name, hidden_dim, c, in_dim=in_dim)
    else:
        model = build_competitor(model_name, hidden_dim, c, in_dim=in_dim)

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
        labels = torch.cat(
            [torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0
        )

        if is_run02:
            # Trajetoria suave (unica) com estados para supervisao multi-passo.
            R = int(model.n_iters)
            traj = model.forward_trajectory(
                tree.features, hard=False, tau=tau, n_iters=R, collect_states=True
            )
            states = traj["states"]

            def _Lg(h_state: torch.Tensor) -> torch.Tensor:
                return _geom_loss_at_state(
                    model, h_state, u_d, v_d, dt, all_u, all_v, labels
                )

            mid_idx = R // 2
            h_R = states[R]
            loss = 0.35 * _Lg(states[mid_idx]) + 0.65 * _Lg(h_R)
            # Penalidade de ponto fixo: lambda_eq * (1/d) * ||h_R - h_{R-1}||_1
            h_Rm1 = states[R - 1]
            eq_pen = LAMBDA_EQ * (h_R - h_Rm1).abs().sum(dim=-1).mean() / float(
                max(int(model.hidden_dim), 1)
            )
            # Barreira suave na parede do cubo Lambda=4
            wall_pen = LAMBDA_WALL * torch.relu(h_R.abs() - 3.0).pow(2).mean()
            loss = loss + eq_pen + wall_pen
        else:
            y = model(tree.features, hard=False, tau=tau)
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
            loss = loss_dist + 0.5 * loss_anc + 0.1 * loss_root
            if model.is_hyperbolic and model.c > 0.0:
                sq_norm = (y * y).sum(dim=-1).clamp(min=1e-12)
                r_tilde = torch.sqrt(sq_norm) * math.sqrt(c)
                sat_pen = torch.relu(r_tilde - SAT_THRESHOLD).pow(2).mean()
                loss = loss + LAMBDA_SAT * sat_pen

        if not torch.isfinite(loss):
            nan_detected = True
            break
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()
        scheduler.step()
        final_loss = float(loss.item())

    # Avaliacao final
    from .train_exp002 import evaluate_model_full

    metrics = evaluate_model_full(
        model, tree, splits, hard=True, tau=tau_end, compute_lca=True
    )
    if isinstance(model, HypT3AttractorModel):
        from .layers_run02 import audit_competitor_ops_and_memory_run02

        audit = audit_competitor_ops_and_memory_run02(model)
    else:
        from .layers_loop import audit_competitor_ops_and_memory

        audit = audit_competitor_ops_and_memory(model)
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
        "c": float(c) if is_run02 else None,
        "seed": int(seed),
        "steps": int(steps),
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


def evaluate_model_full_run02(model, tree, splits, hard=True, tau=0.05, n_iters=None, compute_lca=True):
    """Avaliacao que aceita modelos HypT3AttractorModel (com forward_trajectory)."""
    from .train_exp002 import _eval_y_arrays

    model.eval()
    if hasattr(model, "forward_trajectory"):
        y = model(tree.features, hard=hard, tau=tau, n_iters=n_iters)
    else:
        y = model(tree.features, hard=hard, tau=tau)
    metrics = _eval_y_arrays(model, tree, splits, y, compute_lca=compute_lca)
    r_hyp_mean = float(model.radius(y).detach().cpu().numpy().mean())
    metrics["r_hyp_mean"] = r_hyp_mean
    return metrics
