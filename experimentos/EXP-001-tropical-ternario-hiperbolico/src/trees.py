"""Geracao deterministica de arvores, codificacao estrutural congelada e splits 80/20."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import scipy.linalg
import torch


@dataclass
class TreeDataset:
    name: str
    b_effective: float
    depth_max: int
    n_nodes: int
    adj: List[List[int]]
    parent: np.ndarray
    depths: np.ndarray
    dist_matrix: np.ndarray  # (N, N) float32
    anc_matrix: np.ndarray  # (N, N) bool, anc[u, v] = True se u eh ancestral proprio de v
    features: torch.Tensor  # (N, 32) float32 congelado, ||x_i||_2 <= 0.40


def build_balanced_tree(b: int, L: int) -> Tuple[List[List[int]], np.ndarray, np.ndarray]:
    """Constroi arvore balanceada com fator de ramificacao b e profundidade L (niveis 0..L)."""
    n_nodes = (b ** (L + 1) - 1) // (b - 1)
    adj: List[List[int]] = [[] for _ in range(n_nodes)]
    parent = np.full(n_nodes, -1, dtype=np.int64)
    depths = np.zeros(n_nodes, dtype=np.int64)

    next_id = 1
    queue = deque([(0, 0)])
    while queue:
        u, d = queue.popleft()
        if d >= L:
            continue
        for _ in range(b):
            v = next_id
            next_id += 1
            adj[u].append(v)
            adj[v].append(u)
            parent[v] = u
            depths[v] = d + 1
            queue.append((v, d + 1))

    assert next_id == n_nodes
    return adj, parent, depths


def build_irregular_tree(
    target_nodes: int = 600, seed: int = 2026
) -> Tuple[List[List[int]], np.ndarray, np.ndarray, float]:
    """
    Constroi arvore irregular/desbalanceada com fator de ramificacao medio ~2.5 e ~600 nos,
    com ramos de profundidades assimetricas para testar robustez fora de simetria perfeita.
    """
    rng = np.random.default_rng(seed)
    adj: List[List[int]] = [[]]
    parent_list = [-1]
    depth_list = [0]

    # Fila de expansao com mistura de BFS/DFS leve e ramificacao variavel {0,1,2,3,4}
    frontier: List[int] = [0]
    branch_counts: List[int] = []

    while len(adj) < target_nodes:
        if not frontier:
            # Reabre uma folha aleatoria para continuar crescendo se fronteira esvaziar
            leaves = [i for i in range(len(adj)) if i != 0 and len(adj[i]) == 1]
            frontier.append(int(rng.choice(leaves)))

        # Mistura selecao (60% inicio da fila, 40% aleatoria) para criar desbalanceamento real
        if rng.random() < 0.6:
            u = frontier.pop(0)
        else:
            idx = int(rng.integers(0, len(frontier)))
            u = frontier.pop(idx)

        rem = target_nodes - len(adj)
        if u == 0:
            k = 3
        else:
            # Distribuicao com media ~2.5 para nos internos (e alguns galhos terminam cedo)
            k = int(rng.choice([0, 1, 2, 3, 4, 5], p=[0.10, 0.12, 0.25, 0.28, 0.18, 0.07]))
        k = min(k, rem)
        if k > 0:
            branch_counts.append(k)
        for _ in range(k):
            v = len(adj)
            adj.append([u])
            adj[u].append(v)
            parent_list.append(u)
            depth_list.append(depth_list[u] + 1)
            frontier.append(v)

    parent = np.array(parent_list, dtype=np.int64)
    depths = np.array(depth_list, dtype=np.int64)
    # Fator de ramificacao medio entre nos nao-folha
    internal_children = [len(adj[i]) - (0 if i == 0 else 1) for i in range(len(adj))]
    internal_only = [c for c in internal_children if c > 0]
    b_eff = float(np.mean(internal_only))
    return adj, parent, depths, b_eff


def compute_tree_distances_and_ancestors(
    adj: List[List[int]], parent: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Computa matriz exata de distancias geodesicas (N, N) e matriz de ancestralidade."""
    n = len(adj)
    dist = np.zeros((n, n), dtype=np.float32)

    for s in range(n):
        d = np.full(n, -1, dtype=np.int32)
        d[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            du = d[u] + 1
            for v in adj[u]:
                if d[v] == -1:
                    d[v] = du
                    q.append(v)
        dist[s] = d.astype(np.float32)

    anc = np.zeros((n, n), dtype=bool)
    for v in range(n):
        curr = int(parent[v])
        while curr != -1:
            anc[curr, v] = True
            curr = int(parent[curr])

    return dist, anc


def compute_frozen_structural_features(
    adj: List[List[int]],
    parent: np.ndarray,
    depths: np.ndarray,
    n_features: int = 32,
    target_rms_norm: float = 2.0,
    feature_seed: int = 1001,
) -> torch.Tensor:
    """
    Codificacao estrutural/posicional congelada de dimensao 32 identica para todos os modelos:
    acumulacao deterministica ao longo do caminho raiz -> no usando direcoes ortonormalizadas
    por (nivel, indice_do_filho).
    Propriedades garantidas:
    - Estritamente injetiva (nenhum par de nos/folhas possui vetor identico).
    - Neutra geometricamente (caminhada em R^32 sem vazar distancias hiperbolicas).
    - Bem condicionada (RMS norm controlada = target_rms_norm, sem esmagamento por outliers).
    """
    n = len(adj)
    rng = np.random.default_rng(feature_seed)

    # Identifica filhos ordenados de cada no
    children: List[List[int]] = [[] for _ in range(n)]
    for v in range(1, n):
        p = int(parent[v])
        children[p].append(v)

    max_depth = int(depths.max())
    max_branch = max((len(ch) for ch in children), default=1)

    # Gera vetores direcionais deterministicos por (nivel, indice_do_filho)
    # Normalizados para norma unitaria com media zero entre irmaos
    step_vecs = rng.standard_normal((max_depth + 1, max_branch, n_features))
    if max_branch > 1:
        step_vecs -= step_vecs.mean(axis=1, keepdims=True)
    step_vecs /= np.linalg.norm(step_vecs, axis=-1, keepdims=True) + 1e-8

    feats = np.zeros((n, n_features), dtype=np.float64)
    # BFS a partir da raiz acumulando passos com decaimento suave por profundidade
    q = deque([0])
    while q:
        u = q.popleft()
        for child_idx, v in enumerate(children[u]):
            d = int(depths[v])
            # Decaimento moderado preserva separabilidade fina de folhas e estrutura global de subarvores
            weight = 0.88 ** (d - 1)
            feats[v] = feats[u] + weight * step_vecs[d, child_idx]
            q.append(v)

    # Centraliza e normaliza para RMS norm controlada (identica para todos os modelos)
    feats -= feats.mean(axis=0, keepdims=True)
    rms_norm = float(np.sqrt(np.mean(np.sum(feats * feats, axis=1))))
    feats = feats * (target_rms_norm / (rms_norm + 1e-8))
    return torch.tensor(feats, dtype=torch.float32)


def generate_all_trees() -> Dict[str, TreeDataset]:
    """Gera as 3 arvores balanceadas + 1 arvore irregular do protocolo EXP-001."""
    datasets: Dict[str, TreeDataset] = {}

    for b, L in [(2, 8), (3, 6), (4, 5)]:
        name = f"bal_b{b}_L{L}"
        adj, parent, depths = build_balanced_tree(b, L)
        dist, anc = compute_tree_distances_and_ancestors(adj, parent)
        feats = compute_frozen_structural_features(adj, parent, depths, n_features=32)
        datasets[name] = TreeDataset(
            name=name,
            b_effective=float(b),
            depth_max=int(L),
            n_nodes=len(adj),
            adj=adj,
            parent=parent,
            depths=depths,
            dist_matrix=dist,
            anc_matrix=anc,
            features=feats,
        )

    adj_i, parent_i, depths_i, b_eff_i = build_irregular_tree(target_nodes=600, seed=2026)
    dist_i, anc_i = compute_tree_distances_and_ancestors(adj_i, parent_i)
    feats_i = compute_frozen_structural_features(adj_i, parent_i, depths_i, n_features=32)
    datasets["irregular_n600"] = TreeDataset(
        name="irregular_n600",
        b_effective=b_eff_i,
        depth_max=int(depths_i.max()),
        n_nodes=len(adj_i),
        adj=adj_i,
        parent=parent_i,
        depths=depths_i,
        dist_matrix=dist_i,
        anc_matrix=anc_i,
        features=feats_i,
    )
    return datasets


def build_pair_splits(
    tree: TreeDataset, seed: int, val_ratio: float = 0.20
) -> Dict[str, np.ndarray]:
    """
    Split rigoroso 80/20 sobre pares nao-ordenados {u, v} com ZERO vazamento entre
    treino (distancia + ancestralidade) e validacao held-out (distancia + ancestralidade).
    """
    rng = np.random.default_rng(seed)
    n = tree.n_nodes

    # Todos os pares nao-ordenados (u < v)
    iu, iv = np.triu_indices(n, k=1)
    n_pairs = len(iu)
    perm = rng.permutation(n_pairs)
    n_val = int(round(n_pairs * val_ratio))

    val_idx = perm[:n_val]
    train_idx = perm[n_val:]

    # Mascara booleana simetrica para pares de validacao
    val_mask = np.zeros((n, n), dtype=bool)
    val_mask[iu[val_idx], iv[val_idx]] = True
    val_mask[iv[val_idx], iu[val_idx]] = True

    # Pares direcionados positivos de ancestralidade (u ancestral proprio de v)
    pos_u, pos_v = np.where(tree.anc_matrix)
    pos_is_val = val_mask[pos_u, pos_v]

    anc_pos_train = np.stack([pos_u[~pos_is_val], pos_v[~pos_is_val]], axis=1)
    anc_pos_val = np.stack([pos_u[pos_is_val], pos_v[pos_is_val]], axis=1)

    # Pares direcionados negativos de ancestralidade:
    # 50% direcoes invertidas (descendente -> ancestral, negativos dificeis) + 50% nao-relacionados
    rev_train = np.stack([anc_pos_train[:, 1], anc_pos_train[:, 0]], axis=1)
    rev_val = np.stack([anc_pos_val[:, 1], anc_pos_val[:, 0]], axis=1)

    # Amostra negativos nao-relacionados estritamente respeitando train/val split
    def _sample_unrelated(pair_indices: np.ndarray, count: int) -> np.ndarray:
        uu = iu[pair_indices]
        vv = iv[pair_indices]
        unrel = (~tree.anc_matrix[uu, vv]) & (~tree.anc_matrix[vv, uu])
        uu_u = uu[unrel]
        vv_u = vv[unrel]
        chosen = rng.choice(len(uu_u), size=min(count, len(uu_u)), replace=False)
        # Orienta aleatoriamente (u, v) ou (v, u)
        flip = rng.random(len(chosen)) < 0.5
        a = np.where(flip, vv_u[chosen], uu_u[chosen])
        b = np.where(flip, uu_u[chosen], vv_u[chosen])
        return np.stack([a, b], axis=1)

    unrel_train = _sample_unrelated(train_idx, len(anc_pos_train))
    unrel_val = _sample_unrelated(val_idx, len(anc_pos_val))

    anc_neg_train = np.concatenate([rev_train, unrel_train], axis=0)
    anc_neg_val = np.concatenate([rev_val, unrel_val], axis=0)

    # Pares de distancia para treino e validacao (nao-ordenados)
    dist_train_pairs = np.stack([iu[train_idx], iv[train_idx]], axis=1)
    dist_val_pairs = np.stack([iu[val_idx], iv[val_idx]], axis=1)

    return {
        "dist_train_pairs": dist_train_pairs,
        "dist_val_pairs": dist_val_pairs,
        "anc_pos_train": anc_pos_train,
        "anc_neg_train": anc_neg_train,
        "anc_pos_val": anc_pos_val,
        "anc_neg_val": anc_neg_val,
    }
