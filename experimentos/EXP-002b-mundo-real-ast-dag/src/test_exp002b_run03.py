"""Testes da EXP-002b run_03: dataset axia_full_ast_large (>=2500 nos) sem vazamento."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
for p in (str(EXP002_DIR), str(EXP_DIR / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from datasets_real import build_axia_full_ast_large, build_visible_splits, make_hidden_mask
from run_realworld_run03 import DATASETS, HYP_MODELS
from src.layers_run08 import RUN08_MODELS, STATIC_V8


def test_axia_full_ast_large_at_least_2500_nodes_tree_and_hidden_fraction():
    tr = build_axia_full_ast_large()
    assert tr.name == "axia_full_ast_large"
    assert tr.n_nodes >= 2500
    n = int(tr.n_nodes)
    assert sum(len(a) for a in tr.adj) // 2 == n - 1
    assert tr.features.shape == (n, 32) and torch.isfinite(tr.features).all()
    assert int(tr.parent[0]) == -1 and np.all(tr.parent[1:] >= 0) and np.all(tr.parent[1:] < np.arange(1, n))
    assert tr.dist_matrix.shape == (n, n) and tr.anc_matrix.shape == (n, n)
    mask = make_hidden_mask(tr, frac=0.15, seed=2026)
    assert abs(float(mask.mean()) - 0.15) < 0.01 and not bool(mask[0])
    splits = build_visible_splits(tr, mask, seed=42, val_ratio=0.20)
    for k in ("dist_train_pairs", "dist_val_pairs", "anc_pos_train", "anc_neg_train", "anc_pos_val", "anc_neg_val"):
        pairs = splits[k]
        assert pairs.ndim == 2 and pairs.shape[1] == 2 and len(pairs) > 0
        assert not mask[pairs[:, 0]].any() and not mask[pairs[:, 1]].any(), f"vazamento em {k}"


def test_run03_config_uses_champion_and_three_datasets():
    assert DATASETS == ["axia_real_ast", "noisy_dag_n600", "axia_full_ast_large"]
    assert len(HYP_MODELS) == 2
    assert HYP_MODELS[0] in RUN08_MODELS
    assert HYP_MODELS[1] == STATIC_V8
