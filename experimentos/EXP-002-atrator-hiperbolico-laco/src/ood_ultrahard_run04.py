"""Benchmark Anti-Alucinacao OOD-UltraHard + Portao Relacional (EXP-002 run_04).

Mantem OOD Padrao (ood_noise, ood_perm, ood_contradict) e OOD Hard
(ood_near_manifold, ood_cross_tree) identicos a run_03 e adiciona:
  - ood_subtle_noise: ruido gaussiano sutil sigma = 0.15 * std(x);
  - ood_chimera_interp: interpolacao convexa 0.5 x_a + 0.5 x_b entre nos de
    subarvores distintas (LCA na raiz; conceitos quimericos na envoltoria).
OOD-UltraHard = {ood_subtle_noise, ood_chimera_interp, ood_cross_tree}.

Portao Epistemico Relacional (|~) para pares (u, v):
  escore = media de z-scores (calibracao apenas ID: mediana/desvio) de
    (i)  4 p (1-p)          : inverso da margem de cone/ancestralidade
                              (Platt s_anc = R(v)-R(u)-d(u,v) no treino);
    (ii) delta_R(u)+delta_R(v): energia residual de convergencia do par
                              (apenas modelos em laco; ausente em estaticos);
    (iii) max(d_min(u),d_min(v)): novidade relacional aos prototipos de treino.
Metricas: AUROC Padrao/Hard/UltraHard (agregado e por tipo, incluindo chimera)
e curva Risco-Cobertura de erro de ancestralidade e MAE de LCA em
100/90/80/70%, com reducao percentual em 80%.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from .ood_gate import (
    COVERAGE,
    EPS_GATE,
    MAX_ID_PAIRS,
    N_PER_TYPE,
    _lca_true,
    _min_dist_matrix,
    _pairwise_dist,
    _query_embeddings,
    build_ood_queries,
    embed_vectors,
)
from .ood_hard_run03 import (
    ALL_OOD_KINDS as HARD_ALL_KINDS,
    HARD_KINDS,
    STANDARD_KINDS,
    build_ood_hard_queries,
)

ULTRAHARD_KINDS = ("ood_subtle_noise", "ood_chimera_interp", "ood_cross_tree")
ULTRAHARD_CORE_KINDS = ("ood_subtle_noise", "ood_chimera_interp")
ALL_OOD_KINDS = tuple(STANDARD_KINDS) + ("ood_near_manifold", "ood_cross_tree", "ood_subtle_noise", "ood_chimera_interp")
_ALL_KINDS = list(ALL_OOD_KINDS)


def build_ood_ultrahard_queries(
    tree: Any,
    splits: Dict[str, np.ndarray],
    seed: int,
    other_tree: Any,
    n_per_type: int = N_PER_TYPE,
    max_id_pairs: int = MAX_ID_PAIRS,
) -> Dict[str, List[Dict[str, Any]]]:
    base = build_ood_hard_queries(
        tree, splits, seed=seed, other_tree=other_tree,
        n_per_type=n_per_type, max_id_pairs=max_id_pairs,
    )
    rng = np.random.default_rng(seed + 2003)
    feats = tree.features.numpy()
    std_x = float(np.std(feats))
    id_base = list(base["ID"])

    subtle: List[Dict[str, Any]] = []
    sigma = 0.15 * std_x
    for i in range(n_per_type):
        q = id_base[i % len(id_base)]
        x_a = feats[q["a"]] + rng.standard_normal(feats.shape[1]) * sigma
        x_b = feats[q["b"]] + rng.standard_normal(feats.shape[1]) * sigma
        subtle.append(
            {"a": q["a"], "b": q["b"], "kind": "ood_subtle_noise", "label": q["label"],
             "x_a": x_a.astype(np.float32), "x_b": x_b.astype(np.float32)}
        )

    # Pares de subarvores distintas (LCA na raiz; sem relacao de ancestralidade)
    n = tree.n_nodes
    depths = tree.depths.astype(np.float64)
    anc = tree.anc_matrix
    dmat_tree = tree.dist_matrix.astype(np.float64)

    def _collect(max_lca_depth: float) -> List[Tuple[int, int]]:
        out: List[Tuple[int, int]] = []
        for u in range(1, n):
            for v in range(u + 1, n):
                if anc[u, v] or anc[v, u]:
                    continue
                lca_d = 0.5 * (depths[u] + depths[v] - dmat_tree[u, v])
                if lca_d <= max_lca_depth + 1e-9:
                    out.append((u, v))
        return out

    pair_pool = _collect(0.0)
    if len(pair_pool) < max(2, n_per_type):
        pair_pool = _collect(1.0)
    if len(pair_pool) < 2:
        pair_pool = [(1, 2 % n)] if n > 2 else [(0, 1)]
    perm = rng.permutation(len(pair_pool))
    chimera: List[Dict[str, Any]] = []
    for i in range(n_per_type):
        u, v = pair_pool[perm[(2 * i) % len(pair_pool)]]
        u2, v2 = pair_pool[perm[(2 * i + 1) % len(pair_pool)]]
        x_a = 0.5 * feats[u] + 0.5 * feats[v]
        x_b = 0.5 * feats[u2] + 0.5 * feats[v2]
        chimera.append(
            {"a": int(u), "b": int(v), "kind": "ood_chimera_interp", "label": 0,
             "x_a": x_a.astype(np.float32), "x_b": x_b.astype(np.float32)}
        )

    out = dict(base)
    out["ood_subtle_noise"] = subtle
    out["ood_chimera_interp"] = chimera
    return out


@torch.no_grad()
def evaluate_anti_alucination_ultrahard(
    model: Any,
    tree: Any,
    splits: Dict[str, np.ndarray],
    seed: int,
    R: int,
    other_tree: Any,
    n_per_type: int = N_PER_TYPE,
    eps_gate: float = EPS_GATE,
) -> Dict[str, Any]:
    model.eval()
    x_nodes = tree.features
    queries = build_ood_ultrahard_queries(
        tree, splits, seed=seed, other_tree=other_tree,
        n_per_type=n_per_type, max_id_pairs=MAX_ID_PAIRS,
    )
    depths = tree.depths.astype(np.float64)
    dist_true = tree.dist_matrix.astype(np.float64)

    train_nodes = sorted(
        {int(u) for k in ("dist_train_pairs", "anc_pos_train", "anc_neg_train") for u, v in splits[k]}
        | {int(v) for k in ("dist_train_pairs", "anc_pos_train", "anc_neg_train") for u, v in splits[k]}
    )
    emb_all = embed_vectors(model, x_nodes, R, eps_gate=eps_gate)
    y_all = emb_all["y"]
    has_conv = emb_all["s_conv"] is not None
    proto_y = y_all[train_nodes]

    # Platt no split de treino (ancestralidade)
    r_all = model.radius(y_all).cpu().numpy().astype(np.float64)
    dmat_all = model.dist_matrix(y_all).cpu().numpy().astype(np.float64)
    anc_pos = splits["anc_pos_train"]
    anc_neg = splits["anc_neg_train"]
    s_pos = r_all[anc_pos[:, 1]] - r_all[anc_pos[:, 0]] - dmat_all[anc_pos[:, 0], anc_pos[:, 1]]
    s_neg = r_all[anc_neg[:, 1]] - r_all[anc_neg[:, 0]] - dmat_all[anc_neg[:, 0], anc_neg[:, 1]]
    rng_cal = np.random.default_rng(seed + 101)
    ip = rng_cal.permutation(len(s_pos))[: min(4000, len(s_pos))]
    ineg = rng_cal.permutation(len(s_neg))[: min(4000, len(s_neg))]
    X_cal = np.concatenate([s_pos[ip], s_neg[ineg]])[:, None]
    Y_cal = np.concatenate([np.ones(len(ip)), np.zeros(len(ineg))])
    try:
        clf = LogisticRegression().fit(X_cal, Y_cal)
        a_cal = float(clf.coef_[0, 0])
        b_cal = float(clf.intercept_[0])
    except Exception:
        a_cal, b_cal = 2.0, 2.0

    def _p_anc(s: np.ndarray) -> np.ndarray:
        z = np.clip(a_cal * s + b_cal, -40.0, 40.0)
        return 1.0 / (1.0 + np.exp(-z))

    raw: Dict[str, List[Dict[str, Optional[float]]]] = {}
    id_preds: List[Dict[str, float]] = []
    kind_list = ("ID",) + ALL_OOD_KINDS
    for kind in kind_list:
        qs = queries[kind]
        ea, eb = _query_embeddings(model, qs, x_nodes, R)
        ya, yb = ea["y"], eb["y"]
        dmin_a = _min_dist_matrix(model, ya, proto_y)
        dmin_b = _min_dist_matrix(model, yb, proto_y)
        d_ab = _pairwise_dist(model, ya, yb)
        r_a = model.radius(ya)
        r_b = model.radius(yb)
        s_anc = (r_b - r_a - d_ab).cpu().numpy().astype(np.float64)
        p_anc = _p_anc(s_anc)
        um = 4.0 * p_anc * (1.0 - p_anc)
        g_pair = 0.5 * (r_a + r_b - d_ab).cpu().numpy().astype(np.float64)
        comps: List[Dict[str, Optional[float]]] = []
        for i in range(len(qs)):
            conv = None
            if has_conv and ea.get("delta_R") is not None and eb.get("delta_R") is not None:
                conv = float(ea["delta_R"][i].item() + eb["delta_R"][i].item())
            comps.append(
                {
                    "conv": conv,
                    "novelty": float(max(dmin_a[i].item(), dmin_b[i].item())),
                    "margin": float(um[i]),
                }
            )
        raw[kind] = comps
        if kind == "ID":
            for i in range(len(qs)):
                id_preds.append(
                    {
                        "a": int(qs[i]["a"]),
                        "b": int(qs[i]["b"]),
                        "label": float(qs[i]["label"]),
                        "s_anc": float(s_anc[i]),
                        "p_anc": float(p_anc[i]),
                        "pred_anc": 1.0 if p_anc[i] > 0.5 else 0.0,
                        "g_pair": float(g_pair[i]),
                    }
                )

    # Padronizacao por mediana/desvio do ID (calibracao apenas ID)
    stats: Dict[str, Tuple[float, float]] = {}
    for key in ("conv", "novelty", "margin"):
        vals = [c[key] for c in raw["ID"] if c[key] is not None]
        if not vals:
            continue
        arr = np.asarray(vals, dtype=np.float64)
        med = float(np.median(arr))
        std = float(np.std(arr))
        stats[key] = (med, std if std > 1e-12 else 1.0)

    scores: Dict[str, List[float]] = {}
    weights_list = ("conv", "novelty", "margin")
    for kind in kind_list:
        out_s: List[float] = []
        for c in raw[kind]:
            z = [
                (float(c[k]) - stats[k][0]) / stats[k][1]
                for k in weights_list
                if k in stats and c[k] is not None
            ]
            out_s.append(float(np.mean(z)) if z else 0.0)
        scores[kind] = out_s

    def _auc(kinds: Tuple[str, ...]) -> float:
        yt = [0] * len(scores["ID"])
        ys = list(scores["ID"])
        for k in kinds:
            yt += [1] * len(scores[k])
            ys += list(scores[k])
        try:
            return float(roc_auc_score(yt, ys))
        except Exception:
            return float("nan")

    auc_by_kind = {k: _auc((k,)) for k in ALL_OOD_KINDS}
    auc_standard = _auc(tuple(STANDARD_KINDS))
    auc_hard = _auc(tuple(HARD_KINDS))
    auc_ultrahard = _auc(tuple(ULTRAHARD_KINDS))
    auc_ultrahard_core = _auc(tuple(ULTRAHARD_CORE_KINDS))
    auc_all = _auc(tuple(ALL_OOD_KINDS))

    # Calibracao LCA (gamma) no split de treino (todos os pares de treino)
    pairs_tr = splits["dist_train_pairs"]
    u_tr = pairs_tr[:, 0]
    v_tr = pairs_tr[:, 1]
    lca_tr = 0.5 * (depths[u_tr] + depths[v_tr] - dist_true[u_tr, v_tr])
    g_tr = 0.5 * (r_all[u_tr] + r_all[v_tr] - dmat_all[u_tr, v_tr])
    denom = float(np.sum(lca_tr * lca_tr))
    gamma_lca = float(np.sum(g_tr * lca_tr) / denom) if denom > 1e-12 else 1.0
    if abs(gamma_lca) < 1e-6:
        gamma_lca = 1.0

    # Curva Risco-Cobertura (ID ordenado por incerteza relacional crescente)
    id_q = queries["ID"]
    id_s = np.asarray(scores["ID"], dtype=np.float64)
    order = np.argsort(id_s)
    n_id = len(id_q)
    curve: Dict[str, Dict[str, float]] = {}
    for c in COVERAGE:
        k = max(int(round(c * n_id)), 1)
        kept = order[:k]
        err = 0
        lca_err = 0.0
        for i in kept:
            rec = id_preds[i]
            if int(rec["pred_anc"]) != int(rec["label"]):
                err += 1
            lca_t = _lca_true(tree, int(rec["a"]), int(rec["b"]))
            lca_err += abs(rec["g_pair"] / gamma_lca - lca_t)
        curve[f"{c:.1f}"] = {
            "n_kept": int(k),
            "ancestry_error": float(err / k),
            "lca_mae": float(lca_err / k),
        }

    base_err = curve["1.0"]["ancestry_error"]
    base_lca = curve["1.0"]["lca_mae"]
    c80 = curve["0.8"]
    reduction = {
        "ancestry_error_reduction": float(1.0 - c80["ancestry_error"] / base_err) if base_err > 1e-12 else 0.0,
        "lca_mae_reduction": float(1.0 - c80["lca_mae"] / base_lca) if base_lca > 1e-12 else 0.0,
    }

    return {
        "gate_type": "relational_v4",
        "uses_conv": bool(has_conv),
        "auc_standard": float(auc_standard),
        "auc_hard": float(auc_hard),
        "auc_ultrahard": float(auc_ultrahard),
        "auc_ultrahard_core": float(auc_ultrahard_core),
        "auc_all": float(auc_all),
        "auc_by_kind": auc_by_kind,
        "auc": {
            "pooled": float(auc_standard),
            "hard": float(auc_hard),
            "ultrahard": float(auc_ultrahard),
            "by_kind": auc_by_kind,
        },
        "risk_coverage": curve,
        "reduction_at_80": reduction,
        "platt_a": float(a_cal),
        "platt_b": float(b_cal),
        "gamma_lca": float(gamma_lca),
        "n_id": int(n_id),
        "n_per_ood_type": int(n_per_type),
        "n_prototypes": int(len(train_nodes)),
        "scores_summary": {
            kind: {
                "mean": float(np.mean(v)),
                "median": float(np.median(v)),
                "min": float(np.min(v)),
                "max": float(np.max(v)),
            }
            for kind, v in scores.items()
        },
    }
