"""Datasets reais da EXP-002b: ASTs nativas do repo axia e DAG ruidoso n600."""

from __future__ import annotations

import ast
import hashlib
import math
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import torch

from src.exp001_bridge import TreeDataset


def _hash_vec(key: str, dim: int = 32) -> np.ndarray:
    """Vetor deterministico pseudo-aleatorio derivado de hash MD5 (features reais hashed)."""
    out = []
    counter = 0
    while len(out) < dim:
        h = hashlib.md5(f"{key}|{counter}".encode("utf-8")).digest()
        for i in range(0, len(h), 2):
            if len(out) >= dim:
                break
            v = int.from_bytes(h[i:i + 2], "little") / 65535.0 * 2.0 - 1.0
            out.append(v)
        counter += 1
    arr = np.asarray(out[:dim], dtype=np.float64)
    n = np.linalg.norm(arr)
    return arr / (n + 1e-12)


def _adj_from_parents(parents: List[List[int]], n: int) -> Tuple[List[List[int]], np.ndarray]:
    adj = [set() for _ in range(n)]
    parent_arr = np.full(n, -1, dtype=np.int64)
    for v, ps in enumerate(parents):
        if ps:
            parent_arr[v] = int(ps[0])
        for p in ps:
            adj[v].add(int(p))
            adj[int(p)].add(int(v))
    adj_l = [sorted(s) for s in adj]
    return adj_l, parent_arr


def _bfs_distances(adj: List[List[int]]) -> np.ndarray:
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
    return dist


def _anc_from_parents(parents: List[List[int]], n: int) -> np.ndarray:
    children: List[List[int]] = [[] for _ in range(n)]
    for v, ps in enumerate(parents):
        for p in ps:
            children[int(p)].append(v)
    # bitset de descendentes (processamento topologico reverso)
    desc = [0] * n
    for u in range(n - 1, -1, -1):
        bits = 0
        for c in children[u]:
            bits |= (1 << c) | desc[c]
        desc[u] = bits
    anc = np.zeros((n, n), dtype=bool)
    for u in range(n):
        b = desc[u]
        while b:
            lsb = b & -b
            v = lsb.bit_length() - 1
            anc[u, v] = True
            b ^= lsb
    return anc


def _collect_ast_nodes(node: ast.AST, max_nodes: int) -> List[Tuple[ast.AST, int]]:
    """Preorder DFS com profiler de profundidade AST; retorna (no, profundidade local)."""
    out: List[Tuple[ast.AST, int]] = []
    stack: List[Tuple[ast.AST, int]] = [(node, 0)]
    while stack and len(out) < max_nodes:
        cur, dep = stack.pop()
        out.append((cur, dep))
        kids = list(ast.iter_child_nodes(cur))
        for ch in reversed(kids):
            stack.append((ch, dep + 1))
    return out


def build_axia_real_ast(target_min: int = 600, target_max: int = 800) -> TreeDataset:
    repo = Path(__file__).resolve().parents[3]
    files = sorted(
        p for p in repo.rglob("*.py")
        if ".venv" not in p.parts and "__pycache__" not in p.parts
        and ("EXP-001-tropical-ternario-hiperbolico" in p.parts or "EXP-002-atrator-hiperbolico-laco" in p.parts)
        and p.name not in ("test_exp002.py",)
    )
    chosen: List[Tuple[Path, ast.AST, int]] = []
    total = 0
    # seleciona arquivos inteiros enquanto couberem em target_max
    for p in files:
        try:
            text = p.read_text(encoding="utf-8")
            mod = ast.parse(text)
        except Exception:
            continue
        nodes = _collect_ast_nodes(mod, 10000)
        cnt = len(nodes) + 1  # + file node
        if total + cnt <= target_max and (total < target_min or total + cnt <= target_max):
            if total >= target_min and total + cnt > target_max:
                continue
            chosen.append((p, mod, len(nodes)))
            total += cnt
            if total >= target_min:
                break
    if total < target_min:
        # adiciona recorte parcial do proximo arquivo
        for p in files:
            if any(p == c[0] for c in chosen):
                continue
            try:
                mod = ast.parse(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            need = target_min - total - 1
            if need <= 0:
                break
            nodes = _collect_ast_nodes(mod, need)
            chosen.append((p, mod, len(nodes)))
            total += len(nodes) + 1
            break

    # monta arvore: raiz virtual -> arquivo -> AST
    parents: List[List[int]] = [[]]
    types: List[str] = ["AxiaRoot"]
    file_of: List[int] = [-1]
    n = 1
    for fid, (p, mod, _cnt) in enumerate(chosen):
        file_idx = n
        parents.append([0])
        types.append("File")
        file_of.append(fid)
        n += 1
        # percorre AST preservando pilha de pais
        stack: List[Tuple[ast.AST, int, int]] = []  # (node, depth, parent_idx)
        root_children = list(ast.iter_child_nodes(mod))
        for ch in reversed(root_children):
            stack.append((ch, 1, file_idx))
        while stack:
            node, dep, parent_idx = stack.pop()
            idx = n
            parents.append([parent_idx])
            types.append(type(node).__name__)
            file_of.append(fid)
            n += 1
            kids = list(ast.iter_child_nodes(node))
            for ch in reversed(kids):
                stack.append((ch, dep + 1, idx))
    parents = parents[:n]
    types = types[:n]
    file_of = file_of[:n]
    n = len(parents)
    # limita exatamente a target_max (corta ultimos nos sem deixar pais orfaos: preorder garante pai antes)
    if n > target_max:
        keep = target_max
        parents = parents[:keep]
        types = types[:keep]
        file_of = file_of[:keep]
        n = keep
    adj, parent_arr = _adj_from_parents(parents, n)
    depths = np.zeros(n, dtype=np.int64)
    for v in range(1, n):
        depths[v] = depths[parents[v][0]] + 1
    dist = _bfs_distances(adj)
    anc = _anc_from_parents(parents, n)
    n_children = np.array([len(adj[v]) - (0 if v == 0 else 1) for v in range(n)], dtype=np.float64)
    b_eff = float(np.mean([c for c in n_children if c > 0])) if np.any(n_children > 0) else 1.0

    # features estruturais reais (tipo AST, profundidade, grau, contexto local, caminho)
    max_depth = float(max(depths.max(), 1))
    type_vec_cache: Dict[str, np.ndarray] = {}
    feats = np.zeros((n, 32), dtype=np.float64)
    for v in range(n):
        t = types[v]
        tv = type_vec_cache.setdefault(t, _hash_vec(f"asttype:{t}", 32))
        dep = float(depths[v])
        ch = float(n_children[v])
        sib = float(len(parents[v]) if v > 0 else 0)
        local = _hash_vec(f"file:{file_of[v]}|parent:{types[parents[v][0]] if v > 0 else 'None'}", 32)
        depth_emb = _hash_vec(f"depth:{int(dep)}", 32)
        deg_emb = _hash_vec(f"deg:{int(ch)}:{int(sib)}", 32)
        p_acc = feats[parents[v][0]] if v > 0 else np.zeros(32)
        raw = (
            0.78 * p_acc
            + 0.62 * tv
            + 0.16 * depth_emb * (dep / max_depth)
            + 0.18 * deg_emb
            + 0.12 * local
        )
        feats[v] = raw
    rms = float(np.sqrt(np.mean(np.sum(feats * feats, axis=1)))) + 1e-8
    feats = feats * (2.0 / rms)
    features = torch.tensor(feats.astype(np.float32), dtype=torch.float32)

    return TreeDataset(
        name="axia_real_ast", b_effective=b_eff, depth_max=int(depths.max()),
        n_nodes=n, adj=adj, parent=parent_arr, depths=depths,
        dist_matrix=dist, anc_matrix=anc, features=features,
    )


def build_noisy_dag_n600(n_nodes: int = 600, seed: int = 2026) -> TreeDataset:
    rng = np.random.default_rng(seed)
    parents: List[List[int]] = [[] for _ in range(n_nodes)]
    for v in range(1, n_nodes):
        if rng.random() < 0.25 and v >= 3:
            k = int(rng.choice([2, 3]))
        else:
            k = 1
        lo = max(0, v - 40)
        candidates = np.arange(lo, v)
        k = min(k, len(candidates))
        chosen = rng.choice(candidates, size=k, replace=False)
        parents[v] = sorted(int(x) for x in chosen)
    adj, parent_arr = _adj_from_parents(parents, n_nodes)
    depths = np.zeros(n_nodes, dtype=np.int64)
    outdeg = np.zeros(n_nodes, dtype=np.int64)
    indeg = np.array([len(ps) for ps in parents], dtype=np.int64)
    for v in range(1, n_nodes):
        depths[v] = max(depths[p] + 1 for p in parents[v])
        for p in parents[v]:
            outdeg[p] += 1
    dist = _bfs_distances(adj)
    anc = _anc_from_parents(parents, n_nodes)
    b_eff = float(np.mean(outdeg[outdeg > 0])) if np.any(outdeg > 0) else 1.0
    max_depth = float(max(depths.max(), 1))
    feats = np.zeros((n_nodes, 32), dtype=np.float64)
    for v in range(n_nodes):
        tv = _hash_vec(f"dag_node_type:{v}:{indeg[v]}:{outdeg[v]}:{depths[v]}", 32)
        p_feat = np.mean([feats[p] for p in parents[v]], axis=0) if parents[v] else np.zeros(32)
        depth_emb = _hash_vec(f"dagdepth:{int(depths[v])}", 32)
        deg_emb = _hash_vec(f"dagdeg:{int(indeg[v])}:{int(outdeg[v])}", 32)
        feats[v] = 0.78 * p_feat + 0.62 * tv + 0.16 * depth_emb * (float(depths[v]) / max_depth) + 0.18 * deg_emb
    feats *= 2.0 / (float(np.sqrt(np.mean(np.sum(feats * feats, axis=1)))) + 1e-8)
    # 10% de ruido gaussiano nas features de entrada (relativo ao std global)
    noise_std = 0.10 * float(np.std(feats))
    feats = feats + rng.normal(0.0, noise_std, size=feats.shape)
    features = torch.tensor(feats.astype(np.float32), dtype=torch.float32)
    return TreeDataset(
        name="noisy_dag_n600", b_effective=b_eff, depth_max=int(depths.max()),
        n_nodes=n_nodes, adj=adj, parent=parent_arr, depths=depths,
        dist_matrix=dist, anc_matrix=anc, features=features,
    )


def build_axia_full_ast_large(target_min: int = 2500, target_max: int = 2600) -> TreeDataset:
    """ASTs reais de toda a base .py do repositório Axia (>= target_min nos)."""
    repo = Path(__file__).resolve().parents[3]
    files = sorted(
        p for p in repo.rglob("*.py")
        if ".venv" not in p.parts and "__pycache__" not in p.parts
        and ".pytest_cache" not in p.parts
    )
    chosen: List[Tuple[Path, ast.AST]] = []
    total = 1  # raiz virtual
    for p in files:
        try:
            mod = ast.parse(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        cnt = sum(1 for _ in ast.walk(mod)) + 1  # + File node
        if total >= target_min and total + cnt > target_max:
            continue
        if total + cnt > target_max and total >= target_min:
            break
        if total + cnt > target_max:
            # arquivo grande: usa recorte parcial deterministico para atingir target_min
            need = max(0, target_min - total - 1)
            if need > 0:
                chosen.append((p, mod))
                total += 1 + need
            break
        chosen.append((p, mod))
        total += cnt
        if total >= target_min:
            break
    # monta a arvore com recorte por arquivo (preorder) respeitando o teto total
    parents: List[List[int]] = [[]]
    types: List[str] = ["AxiaRoot"]
    file_of: List[int] = [-1]
    n = 1
    for fid, (p, mod) in enumerate(chosen):
        file_idx = n
        parents.append([0]); types.append("File"); file_of.append(fid); n += 1
        stack: List[Tuple[ast.AST, int, int]] = []
        for ch in reversed(list(ast.iter_child_nodes(mod))):
            stack.append((ch, 1, file_idx))
        while stack and n < target_max:
            node, dep, parent_idx = stack.pop()
            idx = n
            parents.append([parent_idx]); types.append(type(node).__name__); file_of.append(fid); n += 1
            for ch in reversed(list(ast.iter_child_nodes(node))):
                stack.append((ch, dep + 1, idx))
        if n >= target_max:
            break
        if n >= target_min and fid == len(chosen) - 1:
            break
    adj, parent_arr = _adj_from_parents(parents, n)
    depths = np.zeros(n, dtype=np.int64)
    for v in range(1, n):
        depths[v] = depths[parents[v][0]] + 1
    dist = _bfs_distances(adj)
    anc = _anc_from_parents(parents, n)
    n_children = np.array([len(adj[v]) - (0 if v == 0 else 1) for v in range(n)], dtype=np.float64)
    b_eff = float(np.mean([c for c in n_children if c > 0])) if np.any(n_children > 0) else 1.0
    max_depth = float(max(depths.max(), 1))
    type_vec_cache: Dict[str, np.ndarray] = {}
    feats = np.zeros((n, 32), dtype=np.float64)
    for v in range(n):
        t = types[v]
        tv = type_vec_cache.setdefault(t, _hash_vec(f"asttype:{t}", 32))
        dep = float(depths[v])
        ch = float(n_children[v])
        sib = float(len(parents[v]) if v > 0 else 0)
        local = _hash_vec(f"file:{file_of[v]}|parent:{types[parents[v][0]] if v > 0 else 'None'}", 32)
        depth_emb = _hash_vec(f"depth:{int(dep)}", 32)
        deg_emb = _hash_vec(f"deg:{int(ch)}:{int(sib)}", 32)
        p_acc = feats[parents[v][0]] if v > 0 else np.zeros(32)
        feats[v] = (
            0.78 * p_acc + 0.62 * tv + 0.16 * depth_emb * (dep / max_depth)
            + 0.18 * deg_emb + 0.12 * local
        )
    rms = float(np.sqrt(np.mean(np.sum(feats * feats, axis=1)))) + 1e-8
    feats = feats * (2.0 / rms)
    features = torch.tensor(feats.astype(np.float32), dtype=torch.float32)
    return TreeDataset(
        name="axia_full_ast_large", b_effective=b_eff, depth_max=int(depths.max()),
        n_nodes=n, adj=adj, parent=parent_arr, depths=depths,
        dist_matrix=dist, anc_matrix=anc, features=features,
    )


def make_hidden_mask(tree: TreeDataset, frac: float = 0.15, seed: int = 2026) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = tree.n_nodes
    k = int(round(frac * n))
    pool = np.array([i for i in range(1, n)], dtype=np.int64)  # raiz sempre visivel
    hidden = rng.choice(pool, size=k, replace=False)
    mask = np.zeros(n, dtype=bool)
    mask[hidden] = True
    return mask


def build_visible_splits(
    tree: TreeDataset, hidden_mask: np.ndarray, seed: int, val_ratio: float = 0.20
) -> Dict[str, np.ndarray]:
    """Split 80/20 apenas entre nos visiveis (nenhum par de treino/val toca hidden)."""
    rng = np.random.default_rng(seed)
    n = tree.n_nodes
    visible = np.where(~hidden_mask)[0]
    nv = len(visible)
    iu, iv = np.triu_indices(nv, k=1)
    pu_all = visible[iu]
    pv_all = visible[iv]
    n_pairs = len(pu_all)
    perm = rng.permutation(n_pairs)
    n_val = int(round(n_pairs * val_ratio))
    val_idx = perm[:n_val]
    train_idx = perm[n_val:]
    val_mask = np.zeros((n, n), dtype=bool)
    val_mask[pu_all[val_idx], pv_all[val_idx]] = True
    val_mask[pv_all[val_idx], pu_all[val_idx]] = True
    dist_train_pairs = np.stack([pu_all[train_idx], pv_all[train_idx]], axis=1)
    dist_val_pairs = np.stack([pu_all[val_idx], pv_all[val_idx]], axis=1)

    vis_bool = ~hidden_mask
    pos_u, pos_v = np.where(tree.anc_matrix & vis_bool[:, None] & vis_bool[None, :])
    pos_is_val = val_mask[pos_u, pos_v]
    anc_pos_train = np.stack([pos_u[~pos_is_val], pos_v[~pos_is_val]], axis=1)
    anc_pos_val = np.stack([pos_u[pos_is_val], pos_v[pos_is_val]], axis=1)
    rev_train = np.stack([anc_pos_train[:, 1], anc_pos_train[:, 0]], axis=1)
    rev_val = np.stack([anc_pos_val[:, 1], anc_pos_val[:, 0]], axis=1)

    def _sample_unrelated(pair_u: np.ndarray, pair_v: np.ndarray, count: int) -> np.ndarray:
        unrel = (~tree.anc_matrix[pair_u, pair_v]) & (~tree.anc_matrix[pair_v, pair_u])
        uu = pair_u[unrel]
        vv = pair_v[unrel]
        if len(uu) == 0 or count <= 0:
            return np.zeros((0, 2), dtype=np.int64)
        chosen = rng.choice(len(uu), size=min(count, len(uu)), replace=False)
        flip = rng.random(len(chosen)) < 0.5
        a = np.where(flip, vv[chosen], uu[chosen])
        b = np.where(flip, uu[chosen], vv[chosen])
        return np.stack([a, b], axis=1)

    unrel_train = _sample_unrelated(pu_all[train_idx], pv_all[train_idx], len(anc_pos_train))
    unrel_val = _sample_unrelated(pu_all[val_idx], pv_all[val_idx], len(anc_pos_val))
    anc_neg_train = np.concatenate([rev_train, unrel_train], axis=0)
    anc_neg_val = np.concatenate([rev_val, unrel_val], axis=0)
    return {
        "dist_train_pairs": dist_train_pairs,
        "dist_val_pairs": dist_val_pairs,
        "anc_pos_train": anc_pos_train,
        "anc_neg_train": anc_neg_train,
        "anc_pos_val": anc_pos_val,
        "anc_neg_val": anc_neg_val,
    }
