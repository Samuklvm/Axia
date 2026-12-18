"""Testes da EXP-002b run_04: AnisoCSD2-16 no mundo real + 3 datasets."""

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

from datasets_real import build_visible_splits, make_hidden_mask
from run_realworld_run04 import DATASETS, HYP_MODELS, ALL_MODELS, MODEL_A, MODEL_B, get_dataset, hidden_mask_for, visible_val_metrics
from src.layers_run09 import S5D10_A2, S7D12_A2, STATIC_V9, build_competitor_run09


def test_run04_config_uses_aniso_models_and_three_datasets():
    assert DATASETS == ["axia_real_ast", "noisy_dag_n600", "axia_full_ast_large"]
    assert HYP_MODELS == [S5D10_A2, S7D12_A2, STATIC_V9]
    assert MODEL_A == S5D10_A2 and MODEL_B == S7D12_A2
    assert "Euc-FP32-Static" in ALL_MODELS
    # modelo importado do layers_run09 carrega AnisoCSD2
    m = build_competitor_run09(MODEL_A, hidden_dim=32, c=0.05)
    assert m.readout.summary()["table_version"] == "aniso_csd2_16"


def test_run04_large_dataset_and_visible_metrics_no_leakage():
    tree = get_dataset("axia_full_ast_large")
    assert tree.n_nodes >= 2500
    mask = hidden_mask_for(tree)
    assert abs(float(mask.mean()) - 0.15) < 0.01 and not bool(mask[0])
    splits = build_visible_splits(tree, mask, seed=42, val_ratio=0.20)
    for k in ("dist_train_pairs", "dist_val_pairs", "anc_pos_train", "anc_neg_train", "anc_pos_val", "anc_neg_val"):
        pairs = splits[k]
        assert not mask[pairs[:, 0]].any() and not mask[pairs[:, 1]].any()
    torch.manual_seed(0)
    model = build_competitor_run09(MODEL_A, hidden_dim=32, c=0.05)
    m1 = visible_val_metrics(model, tree, mask, splits)
    m2 = visible_val_metrics(model, tree, mask, splits)
    for k in ("J_visible", "mAP_visible", "distortion_val_visible"):
        assert np.isfinite(m1[k]) and m1[k] == m2[k]
