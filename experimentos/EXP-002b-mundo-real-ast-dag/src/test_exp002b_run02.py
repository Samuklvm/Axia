"""Smoke test da EXP-002b run_02: selecao de c estritamente visivel."""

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
from run_realworld_run02 import hidden_mask_for, get_dataset, visible_val_metrics
from src.layers_run07 import S7, build_competitor_run07


def test_visible_selection_metrics_do_not_touch_hidden_nodes():
    tree = get_dataset("noisy_dag_n600")
    mask = hidden_mask_for(tree)
    assert abs(float(mask.mean()) - 0.15) < 0.01 and mask[0] == False
    splits = build_visible_splits(tree, mask, seed=42, val_ratio=0.20)
    for k in ("dist_train_pairs", "dist_val_pairs", "anc_pos_train", "anc_neg_train", "anc_pos_val", "anc_neg_val"):
        pairs = splits[k]
        assert not mask[pairs[:, 0]].any() and not mask[pairs[:, 1]].any()
    torch.manual_seed(0)
    model = build_competitor_run07(S7, hidden_dim=32, c=0.05)
    m1 = visible_val_metrics(model, tree, mask, splits)
    m2 = visible_val_metrics(model, tree, mask, splits)
    for k in ("J_visible", "mAP_visible", "distortion_val_visible"):
        assert np.isfinite(m1[k]) and m1[k] == m2[k]
    assert m1["J_visible"] == m1["mAP_visible"] - 0.5 * m1["distortion_val_visible"]
