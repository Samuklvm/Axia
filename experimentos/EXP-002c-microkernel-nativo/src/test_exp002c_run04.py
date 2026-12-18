"""Testes da EXP-002c run_04: kernel v4 AnisoCSD2-16/AnisoShift-8 + AVX2 batch64.

Verifica:
  - fonte C sem '*' nem tokens mul na regiao de inferencia;
  - assembly build/kernel_axia_q16_v4.s com 0 mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*;
  - DLL v4 < 1e-3 vs PyTorch e bit-exata (0.0) vs q16_ref_v4 para AnisoCSD2-16
    (incluindo termos com s2=+1/-1 e s2=0 pelo menos uma vez) e AnisoShift-8;
  - lote quebrado n=50 (fallback escalar), p_i=2 e consultas unicas;
  - zero-delta batch/one hit/miss.
"""

from __future__ import annotations

import ctypes
import platform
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

import q16_ref_v4 as q
from build_native import BUILD, build_all
from src.layers_run09 import S5D10_A2, S5D12_AS, build_competitor_run09
from src.train_exp002 import set_deterministic_seed

MUL_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|mulss\w*|mulsd\w*|vmul\w*)\b", re.I)


def _ensure_built():
    dll = BUILD / "axia_q16_v4.dll"
    asm = BUILD / "kernel_axia_q16_v4.s"
    if not (dll.exists() and asm.exists() and (BUILD / "euc_fp32.dll").exists()):
        build_all()
    return dll, asm


def _load_dll(dll_path: Path, p: dict):
    dll = ctypes.CDLL(str(dll_path))
    arrs = {}
    for key, dt in (
        ("W_in", np.int8), ("k_in", np.int32), ("bias_in", np.int32),
        ("W_core", np.int8), ("bias_core", np.int32), ("k1", np.int32),
        ("k2", np.int32), ("sign", np.int32), ("active", np.int32),
        ("p_damp", np.int32), ("e1", np.int32), ("e2", np.int32), ("s2", np.int32),
    ):
        arrs[key] = np.ascontiguousarray(p[key], dtype=dt)
    dll.axia_q16_load_params_v4.argtypes = [ctypes.c_void_p] * 13
    dll.axia_q16_load_params_v4.restype = None
    dll.axia_q16_load_params_v4(
        arrs["W_in"].ctypes.data, arrs["k_in"].ctypes.data, arrs["bias_in"].ctypes.data,
        arrs["W_core"].ctypes.data, arrs["bias_core"].ctypes.data, arrs["k1"].ctypes.data,
        arrs["k2"].ctypes.data, arrs["sign"].ctypes.data, arrs["active"].ctypes.data,
        arrs["p_damp"].ctypes.data, arrs["e1"].ctypes.data, arrs["e2"].ctypes.data,
        arrs["s2"].ctypes.data,
    )
    dll.axia_q16_static_r8_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32]
    dll.axia_q16_static_r8_batch.restype = None
    dll.axia_q16_adaptive_batch.argtypes = (
        [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32]
        + [ctypes.c_int32] * 4 + [ctypes.c_void_p] * 3
    )
    dll.axia_q16_adaptive_batch.restype = ctypes.c_int32
    dll.axia_q16_zero_delta_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int32] * 5
    dll.axia_q16_zero_delta_batch.restype = ctypes.c_int32
    dll.axia_q16_static_r8_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    dll.axia_q16_static_r8_one.restype = None
    dll.axia_q16_adaptive_cf_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    dll.axia_q16_adaptive_cf_one.restype = ctypes.c_int32
    dll.axia_q16_zero_delta_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    dll.axia_q16_zero_delta_one.restype = ctypes.c_int32
    return dll


def test_c_source_and_assembly_v4_zero_mul_and_native_compiled():
    dll, asm = _ensure_built()
    assert dll.exists() and (BUILD / "euc_fp32.dll").exists()
    src = (EXP_DIR / "src" / "kernel_axia_q16_v4.c").read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    assert i0 >= 0 and i1 > i0
    body = "\n".join(src[i0:i1].splitlines()[1:])
    assert "*" not in body
    assert not re.search(r"\bmul\w*\b", body.lower())
    lines = asm.read_text(encoding="utf-8", errors="ignore").splitlines()
    mul_lines = [l for l in lines if MUL_RE.match(l.split("#")[0])]
    assert len(mul_lines) == 0, f"assembly v4 contem {len(mul_lines)} instrucoes mul"
    joined = "\n".join(lines)
    for fn in ("axia_q16_load_params_v4", "axia_q16_static_r8_batch", "axia_q16_adaptive_batch",
               "axia_q16_zero_delta_batch", "axia_q16_static_r8_one", "axia_q16_adaptive_cf_one"):
        assert re.search(rf"^{fn}:", joined, re.M), f"funcao {fn} ausente no assembly v4"
    if platform.machine().lower() in ("amd64", "x86_64") and "vpaddd" in joined:
        assert "vpsignd" in joined and "vpminsd" in joined
        for bad in ("vpmulld", "vpmuludq", "vpmuldq", "vpmulhw", "vpmullw", "vmulps", "vmulpd"):
            assert bad not in joined


def _prep_model(model_name: str, seed: int, p_all2: bool = False):
    torch.manual_seed(seed)
    set_deterministic_seed(42)
    model = build_competitor_run09(model_name, hidden_dim=32, c=0.25)
    with torch.no_grad():
        if hasattr(model.readout, "u"):
            model.readout.u.copy_(torch.linspace(-3.5, 3.5, 32))
        if p_all2:
            model.p_logits.fill_(5.0)
    model.eval()
    return model


def test_native_dll_v4_aniso_csd2_and_shift_match_pytorch_and_q16ref_exact():
    dll_path, _ = _ensure_built()
    eps_q = int(round(0.15 * q.ONE)); eta_q = int(round(0.05 * q.ONE))
    for model_name, seed, expect_s2 in ((S5D10_A2, 0, True), (S5D12_AS, 1, False)):
        model = _prep_model(model_name, seed, p_all2=(model_name == S5D10_A2))
        p = q.export_params_v4(model)
        if model_name == S5D10_A2:
            assert set(int(v) for v in p["s2"].tolist()) >= {-1, 0, 1}
            assert int(p["s2"].max()) == 1 and int(p["s2"].min()) == -1
        else:
            assert set(int(v) for v in p["s2"].tolist()) == {0}
            assert set(int(v) for v in p["e2"].tolist()) == {0}
        dll = _load_dll(dll_path, p)
        torch.manual_seed(seed + 10)
        x = torch.randn(50, 32) * 0.5
        xq = q.f2q(x.numpy().astype(np.float64))
        Xq = np.ascontiguousarray(xq, dtype=np.int32)
        Y = np.zeros((50, 32), dtype=np.int32)
        dll.axia_q16_static_r8_batch(Xq.ctypes.data, Y.ctypes.data, 50)
        ref_pt = q.pytorch_reference_v4(model, x, n_iters=8)
        ref_np = q.q16_forward_fixed(p, xq, n_iters=8)
        err_pt = float(np.max(np.abs(q.q2f(Y.astype(np.int64)) - ref_pt["tangent"])))
        assert err_pt < 1e-3, f"erro DLL v4 vs PyTorch {model_name}: {err_pt}"
        assert np.array_equal(Y.astype(np.int64), ref_np["tangent_q"]), f"nao exato {model_name}"
        Y2 = np.zeros((50, 32), dtype=np.int32)
        dll.axia_q16_static_r8_batch(Xq.ctypes.data, Y2.ctypes.data, 50)
        assert np.array_equal(Y, Y2)
        # adaptativo + CoordFreeze (n=50 => grupos AVX2 + cauda escalar)
        Yad = np.zeros((50, 32), dtype=np.int32)
        st = np.zeros(50, dtype=np.int32)
        rf = np.zeros(1, dtype=np.int32); re = np.zeros(1, dtype=np.int32)
        tot = dll.axia_q16_adaptive_batch(
            Xq.ctypes.data, Yad.ctypes.data, 50, eps_q, eta_q, 8, 1,
            st.ctypes.data, rf.ctypes.data, re.ctypes.data,
        )
        ref_ad = q.q16_infer_adaptive(p, xq, eps_q, eta_q, 8, use_freeze=True)
        assert np.array_equal(Yad.astype(np.int64), ref_ad["tangent_q"])
        assert np.array_equal(st, ref_ad["steps"])
        assert int(tot) == int(ref_ad["steps"].sum())
        assert int(rf[0]) == int(ref_ad["rows_full"]) and int(re[0]) == int(ref_ad["rows_eff"])
        # n=48 (caminho AVX2 puro)
        Y48 = np.zeros((48, 32), dtype=np.int32)
        st48 = np.zeros(48, dtype=np.int32)
        rf48 = np.zeros(1, dtype=np.int32); re48 = np.zeros(1, dtype=np.int32)
        dll.axia_q16_adaptive_batch(
            Xq[:48].ctypes.data, Y48.ctypes.data, 48, eps_q, eta_q, 8, 1,
            st48.ctypes.data, rf48.ctypes.data, re48.ctypes.data,
        )
        ref48 = q.q16_infer_adaptive(p, xq[:48], eps_q, eta_q, 8, use_freeze=True)
        assert np.array_equal(Y48.astype(np.int64), ref48["tangent_q"])
        assert np.array_equal(st48, ref48["steps"])
        assert int(rf48[0]) == int(ref48["rows_full"]) and int(re48[0]) == int(ref48["rows_eff"])
        # zero-delta em lote
        Yzd = np.zeros((48, 32), dtype=np.int32)
        h1 = int(dll.axia_q16_zero_delta_batch(Xq[:48].ctypes.data, Yzd.ctypes.data, 48, eps_q, eta_q, 8, 1))
        h2 = int(dll.axia_q16_zero_delta_batch(Xq[:48].ctypes.data, Yzd.ctypes.data, 48, eps_q, eta_q, 8, 1))
        assert h1 == 1 and h2 == 0
        assert np.array_equal(Yzd, Y48)


def test_one_query_functions_v4_match_q16ref_and_zero_delta_one():
    dll_path, _ = _ensure_built()
    model = _prep_model(S5D10_A2, 3, p_all2=True)
    p = q.export_params_v4(model)
    assert set(model.p_hard_int().tolist()) == {2}
    dll = _load_dll(dll_path, p)
    torch.manual_seed(7)
    x = torch.randn(12, 32) * 0.5
    xq = q.f2q(x.numpy().astype(np.float64))
    eps_q = int(round(0.15 * q.ONE)); eta_q = int(round(0.05 * q.ONE))
    for row in range(6):
        xi = np.ascontiguousarray(xq[row:row + 1], dtype=np.int32)
        yi = np.zeros((1, 32), dtype=np.int32)
        dll.axia_q16_static_r8_one(xi.ctypes.data, yi.ctypes.data)
        ref_s = q.q16_forward_fixed(p, xq[row:row + 1], n_iters=8)
        assert np.array_equal(yi.astype(np.int64), ref_s["tangent_q"])
        ya = np.zeros((1, 32), dtype=np.int32)
        s = int(dll.axia_q16_adaptive_cf_one(xi.ctypes.data, ya.ctypes.data))
        ref_a = q.q16_infer_adaptive(p, xq[row:row + 1], eps_q, eta_q, 8, use_freeze=True)
        assert np.array_equal(ya.astype(np.int64), ref_a["tangent_q"])
        assert s == int(ref_a["steps"][0])
        yz = np.zeros((1, 32), dtype=np.int32)
        h1 = int(dll.axia_q16_zero_delta_one(xi.ctypes.data, yz.ctypes.data))
        h2 = int(dll.axia_q16_zero_delta_one(xi.ctypes.data, yz.ctypes.data))
        assert h1 == 1 and h2 == 0
        assert np.array_equal(yz, ya)
