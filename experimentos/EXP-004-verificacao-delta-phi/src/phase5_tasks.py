"""Geradores de tarefas da EXP-004 Axia-Seed (4 regimes, 1.000 tarefas)."""

from __future__ import annotations

import hashlib
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002B_SRC = REPO_ROOT / "experimentos" / "EXP-002b-mundo-real-ast-dag" / "src"
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
for _p in (str(EXP002B_SRC), str(EXP002_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from datasets_real import build_axia_real_ast, build_noisy_dag_n600  # noqa: E402


def load_real_graphs() -> Dict[str, Any]:
    ast_tree = build_axia_real_ast()
    dag_tree = build_noisy_dag_n600()
    out = {}
    for gid, tree in (("ast", ast_tree), ("dag", dag_tree)):
        out[gid] = {
            "tree": tree, "name": gid, "n_nodes": int(tree.n_nodes),
            "features": tree.features.detach().cpu().numpy().astype(np.float32),
            "anc": np.asarray(tree.anc_matrix, dtype=bool),
            "parent": np.asarray(tree.parent, dtype=np.int64),
        }
    return out


def sample_hierarchy_pairs(tree_obj: Dict[str, Any], n: int, seed: int, forbid: set | None = None) -> List[Tuple[int, int, int]]:
    rng = np.random.default_rng(seed)
    anc = tree_obj["anc"]
    n_nodes = int(tree_obj["n_nodes"])
    forbid = forbid or set()
    pos_target = n // 2
    neg_target = n - pos_target
    out: List[Tuple[int, int, int]] = []
    # positivos: u ancestral estrito de v
    anc_cols = [np.where(anc[:, v])[0] for v in range(n_nodes)]
    candidates_v = [v for v in range(n_nodes) if anc_cols[v].size > 0]
    tries = 0
    while sum(1 for x in out if x[2] == 1) < pos_target and tries < n * 50:
        tries += 1
        v = int(rng.choice(candidates_v))
        us = anc_cols[v]
        u = int(rng.choice(us))
        key = (min(u, v), max(u, v))
        if key in forbid:
            continue
        if (u, v) not in [(a, b) for a, b, _ in out]:
            out.append((u, v, 1))
    tries = 0
    while sum(1 for x in out if x[2] == 0) < neg_target and tries < n * 100:
        tries += 1
        u = int(rng.integers(0, n_nodes)); v = int(rng.integers(0, n_nodes))
        if u == v or anc[u, v] or anc[v, u]:
            continue
        key = (min(u, v), max(u, v))
        if key in forbid:
            continue
        # negativo orientado (u,v) sem relacao de ancestralidade em nenhuma direcao
        out.append((u, v, 0))
    return out


def load_memory_schedule(seed: int = 42, n_turns: int = 25000):
    """Reusa o gerador/engine da EXP-003 (Verbatim-Δ) para a memoria literal."""
    exp003_src = REPO_ROOT / "experimentos" / "EXP-003-memoria-verbatim-delta" / "src"
    if str(exp003_src) not in sys.path:
        sys.path.insert(0, str(exp003_src))
    from generator25k import build_schedule_25k
    return build_schedule_25k(seed=seed, n_turns=n_turns)


# bancos de expressoes para verificacao de patch (todas benignas, executadas em sandbox)
_PATCH_FAMILIES = [
    ("x + 1", "x - 1"),
    ("2 * x + 3", "2 * x + 1"),
    ("x * x + 1", "x * x - 1"),
    ("3 * x - 2", "3 * x + 2"),
    ("x + 2 * x", "x - 2 * x"),
    ("abs(x) + 1", "abs(x) - 1"),
    ("max(x, 0) + 2", "min(x, 0) + 2"),
    ("(x + 1) * (x - 1)", "x * x - 2"),
    ("2 * x * x + 1", "2 * x * x - 1"),
    ("x // 2 + 3", "x // 2 - 3"),
    ("(x % 3) + x", "(x % 3) - x"),
    ("x * 3 + 5", "x * 3 + 4"),
    ("4 * x - 1", "4 * x + 1"),
    ("x + 7", "x - 7"),
    ("(x * x) + (x * 2) + 1", "x * x + x * 2 - 1"),
    ("abs(x - 3) + 2", "abs(x + 3) + 2"),
]


def _eval_expr(expr: str, x: int) -> int:
    env = {"x": int(x), "abs": abs, "max": max, "min": min}
    return int(eval(expr, {"__builtins__": {}}, env))


def make_patch_tasks(n: int, seed: int, id_offset: int = 0) -> List[Dict[str, Any]]:
    rng = random.Random(int(seed) * 7919 + 13)
    tasks: List[Dict[str, Any]] = []
    inputs = [-3, -2, -1, 0, 1, 2, 3, 4, 5]
    for i in range(n):
        fam = rng.randrange(len(_PATCH_FAMILIES))
        correct, buggy = _PATCH_FAMILIES[fam]
        label = 1 if i % 2 == 0 else 0
        expr = correct if label == 1 else buggy
        # comentario/docstring variam o texto sem alterar a semantica
        tag = hashlib.md5(f"{seed}|{id_offset + i}|{fam}".encode()).hexdigest()[:8]
        code = f"def f(x):\n    # patch-{id_offset + i:04d}-{tag}\n    return {expr}\n"
        expected = [_eval_expr(correct, x) for x in inputs]
        tasks.append({
            "regime": "patch", "task_id": int(id_offset + i), "family": int(fam),
            "label": int(label), "expr": expr, "correct_expr": correct, "buggy_expr": buggy,
            "code": code, "test_inputs": list(inputs), "expected_outputs": expected,
        })
    return tasks
