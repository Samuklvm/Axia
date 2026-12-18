"""Smoke tests da EXP-002c: Q16.16 MUL=0 coincide com PyTorch, CoordFreeze e zero-delta."""

from __future__ import annotations

import re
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

import q16_ref
from src.layers_run06 import S7, build_competitor_run06
from src.train_exp002 import set_deterministic_seed


def test_c_sources_no_mul_in_inference_region_and_build_scripts_exist():
    c_path = EXP_DIR / "src" / "kernel_axia_q16.c"
    src = c_path.read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    assert i0 >= 0 and i1 > i0
    body = "\n".join(src[i0:i1].splitlines()[1:])
    assert "*" not in body
    assert not re.search(r"\bmul\b|\bmul[a-z]", body.lower())
    assert (EXP_DIR / "src" / "kernel_euc_fp32.c").exists()
    assert (EXP_DIR / "Makefile").exists()
    assert (EXP_DIR / "build.ps1").exists()
    # baseline FP32 deve conter multiplicacoes (duas camadas densas)
    euc_src = (EXP_DIR / "src" / "kernel_euc_fp32.c").read_text(encoding="utf-8")
    assert "*" in euc_src


def test_q16_kernel_matches_pytorch_reference_under_1e3_and_coordfreeze_zero_delta():
    torch.manual_seed(0)
    set_deterministic_seed(42)
    model = build_competitor_run06(S7, hidden_dim=32, c=0.25)
    model.eval()
    p = q16_ref.export_params(model)
    x = torch.randn(48, 32) * 0.5
    xq = q16_ref.f2q(x.numpy())
    out = q16_ref.q16_forward_fixed(p, xq, n_iters=8)
    ref = q16_ref.pytorch_reference(model, x, n_iters=8)
    err_h = float(np.max(np.abs(q16_ref.q2f(out["h"]) - ref["h"])))
    err_v = float(np.max(np.abs(out["tangent"] - ref["tangent"])))
    assert err_h < 1e-3, f"erro Q16 h {err_h}"
    assert err_v < 1e-3, f"erro Q16 tangent {err_v}"
    # determinismo bit-a-bit
    out2 = q16_ref.q16_forward_fixed(p, xq, n_iters=8)
    assert np.array_equal(out["tangent_q"], out2["tangent_q"])
    # adaptativo + CoordFreeze reduz linhas e mantem determinismo
    ad1 = q16_ref.q16_infer_adaptive(p, xq, eps=0.10, eta=0.05, max_steps=8)
    ad2 = q16_ref.q16_infer_adaptive(p, xq, eps=0.10, eta=0.05, max_steps=8)
    assert np.array_equal(ad1["tangent_q"], ad2["tangent_q"])
    assert np.array_equal(ad1["steps"], ad2["steps"])
    assert ad1["frozen_final"] >= 0.0 and ad1["frozen_final"] <= 1.0
    assert ad1["rows_effective"] <= ad1["rows_full"]
    assert ad1["steps_sum"] <= 8 * 48
    # sem parada global (eps=0) o congelamento ainda poupa linhas
    cf = q16_ref.q16_infer_adaptive(p, xq, eps=0.0, eta=0.05, max_steps=8)
    assert cf["frozen_final"] > 0.0
    assert cf["rows_effective"] < cf["rows_full"]
    # zero-delta: cache hit -> 0 passos e 0 linhas
    cache = {"x": xq.copy(), "h": out["h"].copy(), "tangent_q": out["tangent_q"].copy()}
    zd = q16_ref.q16_infer_adaptive(p, xq.copy(), eps=0.05, eta=0.03, max_steps=8, cache=cache)
    assert zd["delta_x_zero"] is True and zd["steps_sum"] == 0
    assert zd["rows_full"] == 0 and zd["rows_effective"] == 0
    assert np.array_equal(zd["tangent_q"], out["tangent_q"])
