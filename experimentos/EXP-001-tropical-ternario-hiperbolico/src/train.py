"""Loop de treinamento deterministico sob orcamento identico para todos os competidores."""

from __future__ import annotations

import math
import random
import time
from typing import Any, Dict

import numpy as np
import torch
import torch.nn.functional as F

from .layers import TwoLayerCompetitor, audit_model_ops_and_memory
from .metrics import evaluate_model
from .trees import TreeDataset, build_pair_splits


def set_deterministic_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def train_and_evaluate_single(
    model_name: str,
    tree: TreeDataset,
    hidden_dim: int,
    c: float,
    seed: int,
    steps: int = 300,
    lr: float = 2e-2,
    batch_dist_pairs: int = 2048,
    batch_anc_pairs: int = 512,
    tau_start: float = 1.0,
    tau_end: float = 0.05,
    lambda_anc: float = 0.5,
    lambda_root: float = 0.1,
) -> Dict[str, Any]:
    """
    Treina um competidor sob orcamento fixo e avalia SEMPRE em inferencia dura real,
    alem da relaxacao suave (tau=tau_end) para medir o Gap Soft vs. Hard.
    """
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

    # Tensores de indices para amostragem rapida em CPU
    dist_train_t = torch.from_numpy(dist_train).long()
    dist_true_t = torch.from_numpy(dist_true_train).float()
    local_train_t = torch.from_numpy(local_train).long()
    local_true_t = torch.from_numpy(local_true).float()
    anc_pos_t = torch.from_numpy(anc_pos_train).long()
    anc_neg_t = torch.from_numpy(anc_neg_train).long()

    model = TwoLayerCompetitor(
        model_name=model_name,
        in_dim=tree.features.shape[1],
        hidden_dim=hidden_dim,
        c=c,
    )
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
        # Recozimento exponencial de temperatura tau: 1.0 -> 0.05
        frac = step / max(steps - 1, 1)
        tau = tau_start * ((tau_end / tau_start) ** frac)
        final_tau = tau

        optimizer.zero_grad(set_to_none=True)
        y = model(tree.features, hard=False, tau=tau)

        # 1. Perda de distorcao relativa (mistura balanceada local + global no split de treino)
        idx_g = torch.randint(0, n_dist, (n_global_batch,))
        idx_l = torch.randint(0, n_local, (n_local_batch,))
        u_d = torch.cat([dist_train_t[idx_g, 0], local_train_t[idx_l, 0]], dim=0)
        v_d = torch.cat([dist_train_t[idx_g, 1], local_train_t[idx_l, 1]], dim=0)
        dt = torch.cat([dist_true_t[idx_g], local_true_t[idx_l]], dim=0)

        dp = model.dist_pairs(y[u_d], y[v_d])
        rel_err = (dp - dt) / dt.clamp(min=1.0)
        loss_dist = (rel_err * rel_err).mean()

        # 2. Perda de ancestralidade multi-salto (escore geodesico sem parametros extras)
        idx_p = torch.randint(0, n_pos, (n_pos_batch,))
        idx_n = torch.randint(0, n_neg, (n_neg_batch,))
        pu, pv = anc_pos_t[idx_p, 0], anc_pos_t[idx_p, 1]
        nu, nv = anc_neg_t[idx_n, 0], anc_neg_t[idx_n, 1]

        all_u = torch.cat([pu, nu], dim=0)
        all_v = torch.cat([pv, nv], dim=0)
        labels = torch.cat(
            [torch.ones(n_pos_batch), torch.zeros(n_neg_batch)], dim=0
        )

        d_anc = model.dist_pairs(y[all_u], y[all_v])
        r_u = model.radius(y[all_u])
        r_v = model.radius(y[all_v])
        # s_anc(u -> v) = R(v) - R(u) - d(u, v) <= 0 (0 para ancestrais ideais, <= -2 para negativos)
        score_anc = r_v - r_u - d_anc
        logits_anc = 2.0 * (score_anc + 1.0)
        loss_anc = F.binary_cross_entropy_with_logits(logits_anc, labels)

        # 3. Ancoragem suave da raiz proxima a origem (garante significado de R(y) em Euc e Hyp)
        r_root = model.radius(y[0:1])
        loss_root = (r_root * r_root).mean()

        loss = loss_dist + lambda_anc * loss_anc + lambda_root * loss_root
        if not torch.isfinite(loss):
            nan_detected = True
            break

        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
        optimizer.step()
        scheduler.step()
        final_loss = float(loss.item())

    # Avaliacao obrigatoria em inferencia DURA real e em modo SUAVE (tau_end)
    metrics_hard = evaluate_model(model, tree, splits, hard=True, tau=tau_end)
    metrics_soft = evaluate_model(model, tree, splits, hard=False, tau=tau_end)
    audit = audit_model_ops_and_memory(model)

    eta_bit = metrics_hard["mAP"] / max(audit["effective_kb"], 1e-12)
    elapsed = time.perf_counter() - t0

    return {
        "model": model_name,
        "tree": tree.name,
        "b_effective": tree.b_effective,
        "depth_max": tree.depth_max,
        "n_nodes": tree.n_nodes,
        "dim": int(hidden_dim),
        "c": float(c) if model.is_hyperbolic else None,
        "seed": int(seed),
        "steps": int(steps),
        "final_loss": float(final_loss),
        "final_tau": float(final_tau),
        "nan_detected": bool(nan_detected),
        "elapsed_sec": float(elapsed),
        # Metricas oficiais em inferencia dura real
        "mAP_hard": metrics_hard["mAP"],
        "distortion_all_hard": metrics_hard["distortion_all"],
        "distortion_val_hard": metrics_hard["distortion_val"],
        "ancestry_auc_val_hard": metrics_hard["ancestry_auc_val"],
        "r_med": metrics_hard["r_med"],
        "r_hyp_mean": metrics_hard["r_hyp_mean"],
        "r_hyp_from_rmed": metrics_hard["r_hyp_from_rmed"],
        "chi": metrics_hard["chi"],
        # Metricas no modo suave (tau=0.05) e Gap Soft vs. Hard
        "mAP_soft": metrics_soft["mAP"],
        "distortion_all_soft": metrics_soft["distortion_all"],
        "distortion_val_soft": metrics_soft["distortion_val"],
        "ancestry_auc_val_soft": metrics_soft["ancestry_auc_val"],
        "gap_mAP_soft_minus_hard": float(metrics_soft["mAP"] - metrics_hard["mAP"]),
        "gap_distortion_hard_minus_soft": float(
            metrics_hard["distortion_all"] - metrics_soft["distortion_all"]
        ),
        "gap_auc_soft_minus_hard": float(
            metrics_soft["ancestry_auc_val"] - metrics_hard["ancestry_auc_val"]
        ),
        # Auditoria de memoria e operacoes
        **audit,
        "eta_bit": float(eta_bit),
    }
