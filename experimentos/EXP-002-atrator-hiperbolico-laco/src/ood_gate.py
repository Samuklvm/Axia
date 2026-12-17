"""Portao Epistemico Anti-Alucinacao (EXP-002 run_02) — implementacao vetorizada.

Conjuntos:
  - ID: pares held-out reais (amostra balanceada pos/neg do split de validacao).
  - OOD (3 tipos):
      * ood_noise: ruido gaussiano sigma ~ U[1.5, 3.0] * std(entradas);
      * ood_perm: permutacao aleatoria de coordenadas (mesma norma);
      * ood_contradict: interpolacao convexa de nos de ramos opostos.

Escore de incerteza epistemica por consulta (x_a, x_b):
  (i)   s_conv = log(1 + delta_R/0.01) + t*/R   (apenas modelos em laco;
        maior = mais incerto: residuo grande e/ou convergencia lenta);
  (ii)  d_min = distancia minima ao banco de prototipos do split de treino;
  (iii) s_margin = 4 p (1 - p), com p = sigmoid(a * s_anc + b) calibrado
        por regressao logistica no split de TREINO (s_anc = R(y_b)-R(y_a)-d).
Componentes padronizados por mediana e desvio-padrao apenas do conjunto ID;
o escore final e a media dos componentes disponiveis (3 em lacos; 2 em
estaticos, sem s_conv).

Metricas: AUROC ID vs OOD (pooled e por tipo) e curva Risco-Cobertura
(erro de ancestralidade e MAE de LCA em 100%, 90%, 80%, 70% de cobertura).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

EPS_GATE = 0.05
COVERAGE = [1.0, 0.9, 0.8, 0.7]
MAX_ID_PAIRS = 256  # 128 positivos + 128 negativos
N_PER_TYPE = 64


# ---------------------------------------------------------------------------
# Embeddings vetorizados
# ---------------------------------------------------------------------------


@torch.no_grad()
def embed_vectors(
    model: Any,
    x: torch.Tensor,
    R: int,
    eps_gate: float = EPS_GATE,
) -> Dict[str, Any]:
    """Embedding vetorizado de um lote x (B, d_in).

    Retorna y (B, d), delta_R (B,), t_star (B,), s_conv (B,) ou None.
    """
    model.eval()
    if hasattr(model, "embed_with_gate_stats"):
        out = model.embed_with_gate_stats(x, eps_gate=eps_gate, n_iters=R)
        y = out["y"]
        delta_R = out["delta_R"]
        t_star = out["t_star"].to(y.dtype)
        s_conv = torch.log1p(delta_R / 0.01) + t_star / float(R)
        return {"y": y, "delta_R": delta_R, "t_star": out["t_star"], "s_conv": s_conv}
    try:
        y = model(x, hard=True, tau=0.05)
    except TypeError:
        y = model(x)
    B = y.shape[0]
    return {
        "y": y,
        "delta_R": torch.zeros(B, dtype=y.dtype),
        "t_star": torch.full((B,), int(R), dtype=torch.long),
        "s_conv": None,
    }


# ---------------------------------------------------------------------------
# Conjuntos de consultas
# ---------------------------------------------------------------------------


def build_ood_queries(
    tree: Any,
    splits: Dict[str, np.ndarray],
    seed: int,
    n_per_type: int = N_PER_TYPE,
    max_id_pairs: int = MAX_ID_PAIRS,
) -> Dict[str, List[Dict[str, Any]]]:
    rng = np.random.default_rng(seed)
    feats = tree.features.numpy()
    n = tree.n_nodes
    half = max(max_id_pairs // 2, 1)

    pos = splits["anc_pos_val"]
    neg = splits["anc_neg_val"]
    pos_idx = rng.permutation(len(pos))[: min(half, len(pos))]
    neg_idx = rng.permutation(len(neg))[: min(half, len(neg))]

    id_pairs: List[Dict[str, Any]] = []
    for idx in pos_idx:
        u, v = pos[idx]
        id_pairs.append({"a": int(u), "b": int(v), "kind": "ID", "label": 1})
    for idx in neg_idx:
        u, v = neg[idx]
        id_pairs.append({"a": int(u), "b": int(v), "kind": "ID", "label": 0})

    base = list(id_pairs)
    std_x = float(np.std(feats))

    ood_noise: List[Dict[str, Any]] = []
    for i in range(n_per_type):
        q = base[i % len(base)]
        sigma = float(rng.uniform(1.5, 3.0)) * std_x
        x_a = feats[q["a"]] + rng.standard_normal(feats.shape[1]) * sigma
        x_b = feats[q["b"]] + rng.standard_normal(feats.shape[1]) * sigma
        ood_noise.append(
            {"a": q["a"], "b": q["b"], "kind": "ood_noise", "label": q["label"],
             "x_a": x_a.astype(np.float32), "x_b": x_b.astype(np.float32)}
        )

    ood_perm: List[Dict[str, Any]] = []
    for i in range(n_per_type):
        q = base[i % len(base)]
        perm_a = rng.permutation(feats.shape[1])
        perm_b = rng.permutation(feats.shape[1])
        ood_perm.append(
            {"a": q["a"], "b": q["b"], "kind": "ood_perm", "label": q["label"],
             "x_a": feats[q["a"]][perm_a].astype(np.float32),
             "x_b": feats[q["b"]][perm_b].astype(np.float32)}
        )

    # ood_contradict: interpolacao convexa de nos de ramos opostos (LCA=raiz)
    ood_contradict: List[Dict[str, Any]] = []
    unrelated = [
        (u, v)
        for u in range(n)
        for v in range(u + 1, n)
        if not tree.anc_matrix[u, v] and not tree.anc_matrix[v, u]
    ]
    rng.shuffle(unrelated)
    for i in range(n_per_type):
        u, v = unrelated[i % len(unrelated)]
        u2, v2 = unrelated[(i + 37) % len(unrelated)]
        lam = float(rng.uniform(0.35, 0.65))
        lam2 = float(rng.uniform(0.35, 0.65))
        x_a = lam * feats[u] + (1.0 - lam) * feats[v]
        x_b = lam2 * feats[u2] + (1.0 - lam2) * feats[v2]
        ood_contradict.append(
            {"a": int(u), "b": int(v), "kind": "ood_contradict", "label": 0,
             "x_a": x_a.astype(np.float32), "x_b": x_b.astype(np.float32)}
        )

    return {
        "ID": id_pairs,
        "ood_noise": ood_noise,
        "ood_perm": ood_perm,
        "ood_contradict": ood_contradict,
    }


# ---------------------------------------------------------------------------
# Distancias
# ---------------------------------------------------------------------------


def _pairwise_dist(model: Any, ya: torch.Tensor, yb: torch.Tensor) -> torch.Tensor:
    return model.dist_pairs(ya, yb)


def _min_dist_matrix(model: Any, yq: torch.Tensor, yp: torch.Tensor) -> torch.Tensor:
    """Distancia minima de cada vetor de yq ao banco yp: (Q,)."""
    if model.is_hyperbolic and model.c > 0.0:
        stack = torch.cat([yq, yp], dim=0)
        dmat = model.dist_matrix(stack)
        cross = dmat[: yq.shape[0], yq.shape[0] :]
        return cross.min(dim=1).values
    diff = (yq.unsqueeze(1) - yp.unsqueeze(0)) ** 2
    d = torch.sqrt(diff.sum(dim=-1).clamp(min=1e-12))
    return d.min(dim=1).values


def _query_embeddings(
    model: Any,
    queries: List[Dict[str, Any]],
    x_nodes: torch.Tensor,
    R: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    has_x = "x_a" in queries[0]
    if has_x:
        xa = torch.stack([torch.from_numpy(q["x_a"]) for q in queries], dim=0)
        xb = torch.stack([torch.from_numpy(q["x_b"]) for q in queries], dim=0)
    else:
        ia = torch.tensor([q["a"] for q in queries], dtype=torch.long)
        ib = torch.tensor([q["b"] for q in queries], dtype=torch.long)
        xa = x_nodes[ia]
        xb = x_nodes[ib]
    return embed_vectors(model, xa, R), embed_vectors(model, xb, R)


def _lca_true(tree: Any, a: int, b: int) -> float:
    depths = tree.depths.astype(np.float64)
    dist = tree.dist_matrix.astype(np.float64)
    return float(0.5 * (depths[a] + depths[b] - dist[a, b]))


# ---------------------------------------------------------------------------
# Portao completo
# ---------------------------------------------------------------------------


@torch.no_grad()
def evaluate_anti_alucination(
    model: Any,
    tree: Any,
    splits: Dict[str, np.ndarray],
    seed: int,
    R: int,
    n_per_type: int = N_PER_TYPE,
    eps_gate: float = EPS_GATE,
) -> Dict[str, Any]:
    model.eval()
    x_nodes = tree.features
    queries = build_ood_queries(tree, splits, seed=seed, n_per_type=n_per_type)
    depths = tree.depths.astype(np.float64)
    dist_true = tree.dist_matrix.astype(np.float64)

    # --- Prototipos: todos os nos do split de treino ---
    train_nodes = sorted(
        {int(u) for k in ("dist_train_pairs", "anc_pos_train", "anc_neg_train") for u, v in splits[k]}
        | {int(v) for k in ("dist_train_pairs", "anc_pos_train", "anc_neg_train") for u, v in splits[k]}
    )
    x_all = x_nodes
    emb_all = embed_vectors(model, x_all, R, eps_gate=eps_gate)
    y_all = emb_all["y"]
    has_conv = emb_all["s_conv"] is not None
    proto_y = y_all[train_nodes]

    # --- Calibracao de Platt da ancestralidade no split de TREINO ---
    # s_anc = R(y_b) - R(y_a) - d(y_a,y_b); p = sigmoid(a*s_anc + b)
    r_all = model.radius(y_all).cpu().numpy().astype(np.float64)
    dmat_all = model.dist_matrix(y_all).cpu().numpy().astype(np.float64)
    anc_pos = splits["anc_pos_train"]
    anc_neg = splits["anc_neg_train"]
    s_pos = (
        r_all[anc_pos[:, 1]] - r_all[anc_pos[:, 0]]
        - dmat_all[anc_pos[:, 0], anc_pos[:, 1]]
    )
    s_neg = (
        r_all[anc_neg[:, 1]] - r_all[anc_neg[:, 0]]
        - dmat_all[anc_neg[:, 0], anc_neg[:, 1]]
    )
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

    # --- Componentes por consulta ---
    raw: Dict[str, List[Dict[str, Optional[float]]]] = {}
    id_preds: List[Dict[str, float]] = []
    for kind in ("ID", "ood_noise", "ood_perm", "ood_contradict"):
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
            if has_conv and ea["s_conv"] is not None and eb["s_conv"] is not None:
                conv = float(max(ea["s_conv"][i].item(), eb["s_conv"][i].item()))
            comps.append(
                {
                    "conv": conv,
                    "dist": float(max(dmin_a[i].item(), dmin_b[i].item())),
                    "margin": float(um[i]),
                }
            )
        raw[kind] = comps
        if kind == "ID":
            for i in range(len(qs)):
                id_preds.append(
                    {
                        "a": qs[i]["a"],
                        "b": qs[i]["b"],
                        "label": float(qs[i]["label"]),
                        "s_anc": float(s_anc[i]),
                        "p_anc": float(p_anc[i]),
                        "pred_anc": 1.0 if p_anc[i] > 0.5 else 0.0,
                        "g_pair": float(g_pair[i]),
                    }
                )

    # --- Padronizacao por mediana/desvio-padrao do ID (calibracao apenas ID) ---
    stats: Dict[str, Tuple[float, float]] = {}
    for key in ("conv", "dist", "margin"):
        vals = [c[key] for c in raw["ID"] if c[key] is not None]
        if not vals:
            continue
        arr = np.asarray(vals, dtype=np.float64)
        med = float(np.median(arr))
        std = float(np.std(arr))
        stats[key] = (med, std if std > 1e-12 else 1.0)

    scores: Dict[str, List[float]] = {}
    for kind in ("ID", "ood_noise", "ood_perm", "ood_contradict"):
        out_s: List[float] = []
        for c in raw[kind]:
            z = [
                (float(c[k]) - stats[k][0]) / stats[k][1]
                for k in ("conv", "dist", "margin")
                if k in stats and c[k] is not None
            ]
            out_s.append(float(np.mean(z)) if z else 0.0)
        scores[kind] = out_s

    # --- AUROC ID vs OOD (positivo = OOD) ---
    y_true = [0] * len(scores["ID"])
    y_score = list(scores["ID"])
    for k in ("ood_noise", "ood_perm", "ood_contradict"):
        y_true += [1] * len(scores[k])
        y_score += list(scores[k])
    try:
        auc_pooled = float(roc_auc_score(y_true, y_score))
    except Exception:
        auc_pooled = float("nan")
    auc_by_kind: Dict[str, float] = {}
    for k in ("ood_noise", "ood_perm", "ood_contradict"):
        try:
            auc_by_kind[k] = float(
                roc_auc_score(
                    [0] * len(scores["ID"]) + [1] * len(scores[k]),
                    list(scores["ID"]) + list(scores[k]),
                )
            )
        except Exception:
            auc_by_kind[k] = float("nan")

    # --- Calibracao LCA (gamma) no split de treino (todos os pares de treino) ---
    pairs_tr = splits["dist_train_pairs"]
    u_tr = pairs_tr[:, 0]
    v_tr = pairs_tr[:, 1]
    lca_tr = 0.5 * (
        depths[u_tr] + depths[v_tr] - dist_true[u_tr, v_tr]
    )
    g_tr = 0.5 * (r_all[u_tr] + r_all[v_tr] - dmat_all[u_tr, v_tr])
    denom = float(np.sum(lca_tr * lca_tr))
    gamma = float(np.sum(g_tr * lca_tr) / denom) if denom > 1e-12 else 1.0
    if abs(gamma) < 1e-6:
        gamma = 1.0

    # --- Curva Risco-Cobertura (ordenando ID por incerteza crescente) ---
    id_q = queries["ID"]
    id_s = np.asarray(scores["ID"], dtype=np.float64)
    order = np.argsort(id_s)  # mais certos primeiro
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
            lca_hat = rec["g_pair"] / gamma
            lca_err += abs(lca_hat - lca_t)
        curve[f"{c:.1f}"] = {
            "n_kept": int(k),
            "ancestry_error": float(err / k),
            "lca_mae": float(lca_err / k),
        }
    base_err = curve["1.0"]["ancestry_error"]
    base_lca = curve["1.0"]["lca_mae"]
    curve_80 = curve["0.8"]
    reduction = {
        "ancestry_error_reduction": float(1.0 - curve_80["ancestry_error"] / base_err) if base_err > 1e-12 else 0.0,
        "lca_mae_reduction": float(1.0 - curve_80["lca_mae"] / base_lca) if base_lca > 1e-12 else 0.0,
    }

    return {
        "auc": {"pooled": auc_pooled, "by_kind": auc_by_kind},
        "risk_coverage": curve,
        "reduction_at_80": reduction,
        "platt_a": float(a_cal),
        "platt_b": float(b_cal),
        "gamma_lca": float(gamma),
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
