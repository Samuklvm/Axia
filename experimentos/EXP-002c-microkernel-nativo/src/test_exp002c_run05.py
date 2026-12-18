"""Testes da EXP-002c run_05: kernel v5 com busca L1 top-10 AVX2 inteira 0-MUL.

Verifica:
  - fonte C (região auditável) sem '*' nem tokens mul; assembly v5 completo
    (codificação + busca top-k) com 0 instruções de multiplicação;
  - função axia_q16_topk_l1_avx2 presente no assembly e instruções AVX2
    vpabsd/vpsubd/vpaddd;
  - equivalência bit-exata v5 vs q16_ref_v4 (estático, adaptativo, one, zero-delta);
  - equivalência exata 100% do top-10 L1 AVX2 contra referência L1 bruta
    (int64, desempate por menor índice) em índice real de 2.600 nós e em
    casos com empates/duplicatas; recall@10 = 1.0.
"""

from __future__ import annotations

import ctypes
import re
import sys
from pathlib import Path

import numpy as np
import pytest

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
EXP002B_SRC = REPO_ROOT / "experimentos" / "EXP-002b-mundo-real-ast-dag" / "src"
for _p in (str(EXP002_DIR), str(EXP_DIR / "src"), str(EXP002B_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import q16_ref_v4 as q
from axia_v5_runtime import (
    AxiaQ16V5, EPS_Q, ETA_Q, ONE, PARAMS_V4, build_v5, ensure_v5_built,
    f2q, raw_l1_topk_reference,
)
from build_native_v5 import BUILD

MUL_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|mulss\w*|mulsd\w*|vmul\w*)\b", re.I)
BUILD_INFO = ensure_v5_built()


def _load_params_npz() -> dict:
    raw = np.load(PARAMS_V4)
    p = {k: raw[k] for k in (
        "W_in", "k_in", "bias_in", "W_core", "bias_core", "k1", "k2",
        "sign", "active", "p_damp", "e1", "e2", "s2",
    )}
    p["dim"] = 32
    return p


def test_c_source_and_assembly_v5_zero_mul_and_topk_avx2():
    dll, asm = BUILD / "axia_q16_v5.dll", BUILD / "kernel_axia_q16_v5.s"
    assert dll.exists() and asm.exists() and (BUILD / "euc_fp32.dll").exists()
    src = (EXP_DIR / "src" / "kernel_axia_q16_v5.c").read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    assert i0 >= 0 and i1 > i0
    body = "\n".join(src[i0:i1].splitlines()[1:])
    assert "*" not in body
    assert not re.search(r"\bmul\w*\b", body.lower())
    assert "axia_q16_topk_l1_avx2" in src
    lines = asm.read_text(encoding="utf-8", errors="ignore").splitlines()
    mul_lines = [l for l in lines if MUL_RE.match(l.split("#")[0])]
    assert len(mul_lines) == 0, f"assembly v5 contem {len(mul_lines)} instrucoes mul: {mul_lines[:3]}"
    joined = "\n".join(lines)
    for fn in ("axia_q16_load_params_v4", "axia_q16_static_r8_batch", "axia_q16_adaptive_batch",
               "axia_q16_zero_delta_batch", "axia_q16_static_r8_one", "axia_q16_adaptive_cf_one",
               "axia_q16_topk_l1_avx2"):
        assert re.search(rf"^{fn}:", joined, re.M), f"funcao {fn} ausente no assembly v5"
    # busca L1 vetorizada: 4 vetores __m256i por nó => vpabsd/vpsubd/vpaddd presentes
    assert "vpabsd" in joined and "vpsubd" in joined and "vpaddd" in joined
    assert joined.count("vpabsd") >= 4
    for bad in ("vpmulld", "vpmuludq", "vpmuldq", "vpmulhw", "vpmullw", "vmulps", "vmulpd"):
        assert bad not in joined


def test_v5_dll_matches_q16ref_v4_and_v4_dll_bit_exact():
    p = _load_params_npz()
    xq = f2q(np.random.default_rng(2026).normal(0.0, 0.5, size=(50, 32)).astype(np.float64))
    rt = AxiaQ16V5()
    Y_static = rt.encode_static_q(xq)
    ref_static = q.q16_forward_fixed(p, xq, n_iters=8)
    assert np.array_equal(Y_static.astype(np.int64), ref_static["tangent_q"])
    Y_ad, steps, total, rf, re_ = rt.adaptive_batch(xq, EPS_Q, ETA_Q, 8, 1)
    ref_ad = q.q16_infer_adaptive(p, xq, EPS_Q, ETA_Q, 8, use_freeze=True)
    assert np.array_equal(Y_ad.astype(np.int64), ref_ad["tangent_q"])
    assert np.array_equal(steps, ref_ad["steps"])
    assert int(total) == int(ref_ad["steps"].sum())
    assert int(rf) == int(ref_ad["rows_full"]) and int(re_) == int(ref_ad["rows_eff"])
    # one == batch (consulta única)
    y_one = rt.encode_static_one_q(xq[0])
    assert np.array_equal(y_one, Y_static[0])
    y_ad1, st1 = rt.encode_adaptive_one_q(xq[0])
    assert np.array_equal(y_ad1, Y_ad[0]) and int(st1) == int(steps[0])
    # zero-delta hit/miss (miss na primeira chamada; hit na segunda)
    Yzd = np.zeros((50, 32), dtype=np.int32)
    zd1 = int(rt.dll.axia_q16_zero_delta_batch(xq.ctypes.data, Yzd.ctypes.data, 50, EPS_Q, ETA_Q, 8, 1))
    assert zd1 == 1
    assert np.array_equal(Yzd, Y_ad)
    Yzd2 = np.zeros((50, 32), dtype=np.int32)
    zd2 = int(rt.dll.axia_q16_zero_delta_batch(xq.ctypes.data, Yzd2.ctypes.data, 50, EPS_Q, ETA_Q, 8, 1))
    assert zd2 == 0 and np.array_equal(Yzd2, Y_ad)


def test_topk_l1_exact_equivalence_with_raw_reference_and_real_2600():
    rt = AxiaQ16V5()
    rng = np.random.default_rng(7)
    # 1) casos com empates/duplicatas (desempate por menor índice)
    base = rng.integers(-3, 4, size=(40, 32)).astype(np.int32)
    idx = np.concatenate([base, base[::-1], rng.integers(-2, 3, size=(220, 32)).astype(np.int32)], axis=0)
    idx = np.ascontiguousarray(idx, dtype=np.int32)
    for _ in range(120):
        qv = rng.integers(-3, 4, size=32).astype(np.int32)
        got_i, got_d = rt.topk_l1(qv, idx, 10)
        ref_i, ref_d = raw_l1_topk_reference(qv, idx, 10)
        assert np.array_equal(got_i, ref_i), (got_i, ref_i)
        assert np.array_equal(got_d, ref_d)
    # n < top_k e top_k = 0
    small = np.ascontiguousarray(rng.integers(-10, 10, size=(7, 32)).astype(np.int32))
    qi, qd = rt.topk_l1(small[0], small, 10)
    ri, rd = raw_l1_topk_reference(small[0], small, 10)
    assert len(qi) == 7 and np.array_equal(qi, ri) and np.array_equal(qd, rd)
    qi0, qd0 = rt.topk_l1(small[0], small, 0)
    assert len(qi0) == 0 and len(qd0) == 0
    # 2) índice real de 2.600 nós de axia_full_ast_large
    from datasets_real import build_axia_full_ast_large
    tree = build_axia_full_ast_large()
    feats = tree.features.detach().cpu().numpy().astype(np.float32)
    assert feats.shape[0] == 2600
    Yidx = rt.encode_static(feats)
    assert Yidx.shape == (2600, 32)
    rq = np.random.default_rng(2026)
    q_ids = rq.integers(0, 2600, size=25)
    for qid in q_ids:
        qv = Yidx[qid]
        got_i, got_d = rt.topk_l1(qv, Yidx, 10)
        ref_i, ref_d = raw_l1_topk_reference(qv, Yidx, 10)
        assert np.array_equal(got_i, ref_i)
        assert np.array_equal(got_d, ref_d)
        recall = len(set(got_i.tolist()) & set(ref_i.tolist())) / 10.0
        assert recall == 1.0
