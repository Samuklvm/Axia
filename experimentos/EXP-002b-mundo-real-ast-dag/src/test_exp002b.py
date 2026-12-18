"""Smoke tests da EXP-002b: datasets reais, split visivel sem vazamento, zero-shot."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
if str(EXP002_DIR) not in sys.path:
    sys.path.insert(0, str(EXP002_DIR))
if str(EXP_DIR / "src") not in sys.path:
    sys.path.insert(0, str(EXP_DIR / "src"))

from datasets_real import build_axia_real_ast, build_noisy_dag_n600, build_visible_splits, make_hidden_mask
from run_realworld import zero_shot_metrics
from src.layers_run06 import S7, build_competitor_run06


def test_real_datasets_shapes_hidden_and_zero_shot_no_leakage():
    ast_tree = build_axia_real_ast()
    assert 600 <= ast_tree.n_nodes <= 800
    assert ast_tree.depth_max >= 6
    assert ast_tree.features.shape == (ast_tree.n_nodes, 32)
    assert np.isfinite(ast_tree.features.numpy()).all()
    assert ast_tree.dist_matrix.shape == (ast_tree.n_nodes, ast_tree.n_nodes)
    assert ast_tree.anc_matrix.diagonal().sum() == 0
    # ramificacao heterogenea real
    degs = [len(a) for a in ast_tree.adj]
    assert max(degs) > 2
    dag = build_noisy_dag_n600()
    assert dag.n_nodes == 600
    assert dag.features.shape == (600, 32)
    assert dag.depth_max >= 5
    # ~25% dos nos com 2-3 pais: approx numero de arestas > 599*1.2
    n_edges = sum(len(a) for a in dag.adj) // 2
    assert n_edges > 650
    assert dag.anc_matrix.sum() > 600
    for tree in (ast_tree, dag):
        mask = make_hidden_mask(tree, frac=0.15, seed=2026)
        assert abs(float(mask.mean()) - 0.15) < 0.01
        assert mask[0] == False
        splits = build_visible_splits(tree, mask, seed=42)
        for key in ("dist_train_pairs", "dist_val_pairs", "anc_pos_train", "anc_neg_train", "anc_pos_val", "anc_neg_val"):
            pairs = splits[key]
            assert pairs.ndim == 2 and pairs.shape[1] == 2
            assert not mask[pairs[:, 0]].any()
            assert not mask[pairs[:, 1]].any()
        # zero-shot metricas com modelo nao treinado sao finitas e deterministicas
        torch.manual_seed(0)
        model = build_competitor_run06(S7, hidden_dim=32, c=0.25)
        model.eval()
        zs1 = zero_shot_metrics(model, tree, mask)
        zs2 = zero_shot_metrics(model, tree, mask)
        assert zs1["n_hidden"] == int(mask.sum())
        for k in ("mAP_zeroshot", "distortion_zeroshot", "ancestry_auc_zeroshot"):
            assert np.isfinite(zs1[k])
            assert zs1[k] == zs2[k]
