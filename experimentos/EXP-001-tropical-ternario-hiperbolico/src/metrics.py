"""Metricas obrigatorias do EXP-001: mAP hierarquico, distorcao, AUC held-out e chi*."""

from __future__ import annotations

import math
from typing import Dict

import numpy as np
import torch
from sklearn.metrics import roc_auc_score

from .layers import TwoLayerCompetitor
from .trees import TreeDataset


def compute_hierarchical_map(dist_pred: np.ndarray, adj: list[list[int]]) -> float:
    """
    mAP Hierarquico padrao (Nickel & Kiela 2017 / Sala et al. 2018):
    mede a reconstrucao exata da vizinhanca de arestas da arvore.
    """
    n = dist_pred.shape[0]
    dmat = dist_pred.copy()
    np.fill_diagonal(dmat, np.inf)
    order = np.argsort(dmat, axis=1)

    # Ranks 1-indexados: ranks[u, v] = posicao de v ordenado por distancia crescente de u
    ranks = np.empty_like(order)
    rows = np.arange(n)[:, None]
    ranks[rows, order] = np.arange(1, n + 1)[None, :]

    ap_sum = 0.0
    for u in range(n):
        nbrs = adj[u]
        if not nbrs:
            continue
        nbr_ranks = np.sort(ranks[u, nbrs])
        precisions = np.arange(1, len(nbr_ranks) + 1, dtype=np.float64) / nbr_ranks
        ap_sum += float(precisions.mean())

    return ap_sum / float(n)


def compute_mean_relative_distortion(
    dist_pred: np.ndarray, dist_true: np.ndarray, pairs: np.ndarray | None = None
) -> float:
    """Distorcao media relativa D = mean(|d_pred - d_true| / d_true)."""
    if pairs is None:
        iu, iv = np.triu_indices(dist_true.shape[0], k=1)
    else:
        iu, iv = pairs[:, 0], pairs[:, 1]
    dp = dist_pred[iu, iv]
    dt = dist_true[iu, iv]
    return float(np.mean(np.abs(dp - dt) / np.maximum(dt, 1e-8)))


def compute_ancestry_auc(
    dist_pred: np.ndarray,
    radii: np.ndarray,
    pos_pairs: np.ndarray,
    neg_pairs: np.ndarray,
) -> float:
    """
    ROC-AUC de ancestralidade multi-salto no conjunto held-out (20%) usando o escore
    geodesico sem parametros extras: s(u -> v) = R(v) - R(u) - d(u, v).
    """
    pos_scores = (
        radii[pos_pairs[:, 1]]
        - radii[pos_pairs[:, 0]]
        - dist_pred[pos_pairs[:, 0], pos_pairs[:, 1]]
    )
    neg_scores = (
        radii[neg_pairs[:, 1]]
        - radii[neg_pairs[:, 0]]
        - dist_pred[neg_pairs[:, 0], neg_pairs[:, 1]]
    )
    y_true = np.concatenate([np.ones(len(pos_scores)), np.zeros(len(neg_scores))])
    y_score = np.concatenate([pos_scores, neg_scores])
    if not np.all(np.isfinite(y_score)):
        return 0.5
    return float(roc_auc_score(y_true, y_score))


@torch.no_grad()
def evaluate_model(
    model: TwoLayerCompetitor,
    tree: TreeDataset,
    splits: Dict[str, np.ndarray],
    hard: bool = True,
    tau: float = 0.05,
) -> Dict[str, float]:
    """Avalia o modelo (modo hard ou soft) retornando todas as metricas obrigatorias."""
    model.eval()
    y = model(tree.features, hard=hard, tau=tau)
    dmat = model.dist_matrix(y).cpu().numpy()
    radii = model.radius(y).cpu().numpy()
    euclid_norms = torch.linalg.norm(y, dim=-1).cpu().numpy()

    map_val = compute_hierarchical_map(dmat, tree.adj)
    dist_all = compute_mean_relative_distortion(dmat, tree.dist_matrix, pairs=None)
    dist_val = compute_mean_relative_distortion(
        dmat, tree.dist_matrix, pairs=splits["dist_val_pairs"]
    )
    auc_val = compute_ancestry_auc(
        dmat, radii, splits["anc_pos_val"], splits["anc_neg_val"]
    )

    r_med = float(np.mean(euclid_norms))
    if model.is_hyperbolic and model.c > 0.0:
        sqrt_c = math.sqrt(model.c)
        scaled = min(sqrt_c * r_med, 1.0 - 1e-5)
        r_hyp_from_rmed = float((2.0 / sqrt_c) * math.atanh(scaled))
        chi = float((sqrt_c * r_med) / math.log(tree.b_effective))
    else:
        r_hyp_from_rmed = float("nan")
        chi = float("nan")

    return {
        "mAP": float(map_val),
        "distortion_all": float(dist_all),
        "distortion_val": float(dist_val),
        "ancestry_auc_val": float(auc_val),
        "r_med": r_med,
        "r_hyp_mean": float(np.mean(radii)),
        "r_hyp_from_rmed": r_hyp_from_rmed,
        "chi": chi,
    }
