"""Testes da EXP-002c run_02: DLL nativa C (ziglang) MUL=0 e equivalencia <1e-3."""

from __future__ import annotations

import ctypes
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

import q16_ref_v7 as q
from build_native import BUILD, build_all
from src.layers_run07 import S7, build_competitor_run07
from src.train_exp002 import set_deterministic_seed


def _ensure_built():
    dll = BUILD / "axia_q16.dll"
    asm = BUILD / "kernel_axia_q16.s"
    if not (dll.exists() and asm.exists()):
        build_all()
    return dll, asm


def test_c_source_and_assembly_zero_mul_and_native_compiled():
    dll, asm = _ensure_built()
    assert dll.exists() and (BUILD / "euc_fp32.dll").exists()
    src = (EXP_DIR / "src" / "kernel_axia_q16.c").read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    assert i0 >= 0 and i1 > i0
    body = "\n".join(src[i0:i1].splitlines()[1:])
    assert "*" not in body
    assert not re.search(r"\bmul\w*\b", body.lower())
    lines = asm.read_text(encoding="utf-8", errors="ignore").splitlines()
    bad = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*)\b", re.I)
    mul_lines = [l for l in lines if bad.match(l.split("#")[0])]
    assert len(mul_lines) == 0, f"assembly contem {len(mul_lines)} instrucoes mul"
    joined = "\n".join(lines)
    for fn in ("axia_q16_static_r8_batch", "axia_q16_adaptive_batch", "axia_q16_zero_delta_batch"):
        assert re.search(rf"^{fn}:", joined, re.M), f"funcao {fn} ausente no assembly"
    euc_src = (EXP_DIR / "src" / "kernel_euc_fp32.c").read_text(encoding="utf-8")
    assert "*" in euc_src


def test_native_dll_matches_pytorch_under_1e3_adaptive_coordfreeze_and_zero_delta():
    dll_path, _ = _ensure_built()
    torch.manual_seed(0)
    set_deterministic_seed(42)
    model = build_competitor_run07(S7, hidden_dim=32, c=0.25)
    model.eval()
    p = q.export_params_v7(model)
    dll = ctypes.CDLL(str(dll_path))
    W_in = np.ascontiguousarray(p["W_in"], dtype=np.int8)
    k_in = np.ascontiguousarray(p["k_in"], dtype=np.int32)
    b_in = np.ascontiguousarray(p["bias_in"], dtype=np.int32)
    W_core = np.ascontiguousarray(p["W_core"], dtype=np.int8)
    b_core = np.ascontiguousarray(p["bias_core"], dtype=np.int32)
    k1 = np.ascontiguousarray(p["k1"], dtype=np.int32)
    k2 = np.ascontiguousarray(p["k2"], dtype=np.int32)
    sg = np.ascontiguousarray(p["sign"], dtype=np.int32)
    act = np.ascontiguousarray(p["active"], dtype=np.int32)
    dll.axia_q16_load_params.argtypes = [ctypes.c_void_p] * 9 + [ctypes.c_int32]
    dll.axia_q16_load_params(
        W_in.ctypes.data, k_in.ctypes.data, b_in.ctypes.data, W_core.ctypes.data, b_core.ctypes.data,
        k1.ctypes.data, k2.ctypes.data, sg.ctypes.data, act.ctypes.data, int(p["iso_idx"]),
    )
    dll.axia_q16_static_r8_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32]
    dll.axia_q16_static_r8_batch.restype = None
    dll.axia_q16_adaptive_batch.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
        ctypes.c_int32, ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    ]
    dll.axia_q16_adaptive_batch.restype = ctypes.c_int32
    dll.axia_q16_zero_delta_batch.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
        ctypes.c_int32, ctypes.c_int32,
    ]
    dll.axia_q16_zero_delta_batch.restype = ctypes.c_int32

    x = torch.randn(48, 32) * 0.5
    xf = x.numpy().astype(np.float64)
    xq = q.f2q(xf)
    Xq = np.ascontiguousarray(xq, dtype=np.int32)
    Y = np.zeros((48, 32), dtype=np.int32)
    dll.axia_q16_static_r8_batch(Xq.ctypes.data, Y.ctypes.data, 48)
    ref_pt = q.pytorch_reference_v7(model, x, n_iters=8)
    ref_np = q.q16_forward_fixed(p, xq, n_iters=8)
    err_pt = float(np.max(np.abs(q.q2f(Y.astype(np.int64)) - ref_pt["tangent"])))
    assert err_pt < 1e-3, f"erro DLL vs PyTorch {err_pt}"
    assert np.array_equal(Y.astype(np.int64), ref_np["tangent_q"])
    # determinismo bit-a-bit
    Y2 = np.zeros((48, 32), dtype=np.int32)
    dll.axia_q16_static_r8_batch(Xq.ctypes.data, Y2.ctypes.data, 48)
    assert np.array_equal(Y, Y2)

    eps_q = int(round(0.15 * q.ONE)); eta_q = int(round(0.05 * q.ONE))
    Yad = np.zeros((48, 32), dtype=np.int32)
    steps = np.zeros(48, dtype=np.int32)
    rf = np.zeros(1, dtype=np.int32); re = np.zeros(1, dtype=np.int32)
    tot = dll.axia_q16_adaptive_batch(
        Xq.ctypes.data, Yad.ctypes.data, 48, eps_q, eta_q, 8, 1,
        steps.ctypes.data, rf.ctypes.data, re.ctypes.data,
    )
    ref_ad = q.q16_infer_adaptive(p, xq, eps_q, eta_q, 8, use_freeze=True)
    assert np.array_equal(Yad.astype(np.int64), ref_ad["tangent_q"])
    assert np.array_equal(steps, ref_ad["steps"])
    assert int(tot) == int(ref_ad["steps"].sum())
    assert int(rf[0]) == int(ref_ad["rows_full"]) and int(re[0]) == int(ref_ad["rows_eff"])
    assert int(re[0]) <= int(rf[0])
    # zero-delta: miss (1) na primeira chamada, hit (0) na segunda com y identico
    Yzd = np.zeros((48, 32), dtype=np.int32)
    h1 = int(dll.axia_q16_zero_delta_batch(Xq.ctypes.data, Yzd.ctypes.data, 48, eps_q, eta_q, 8, 1))
    h2 = int(dll.axia_q16_zero_delta_batch(Xq.ctypes.data, Yzd.ctypes.data, 48, eps_q, eta_q, 8, 1))
    assert h1 == 1 and h2 == 0
    assert np.array_equal(Yzd, Yad)
