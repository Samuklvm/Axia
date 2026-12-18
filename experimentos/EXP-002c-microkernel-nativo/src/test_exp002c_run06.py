"""Testes da EXP-002c run_06: kernel v6 com despachante Win32 nativo sem GIL,
buffers alinhados a 64 bytes e busca top-10 em lote AVX2 multi-thread (0 MUL).
"""

from __future__ import annotations

import json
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

import q16_ref_v4 as q16
from axia_v6_runtime import (
    AxiaQ16V6, EPS_Q, ETA_Q, PARAMS_V4, build_v6, f2q, raw_l1_topk_reference,
)
from build_native_v6 import BUILD

MUL_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|mulss\w*|mulsd\w*|vmul\w*)\b", re.I)


def _load_params() -> dict:
    raw = np.load(PARAMS_V4)
    p = {k: raw[k] for k in (
        "W_in", "k_in", "bias_in", "W_core", "bias_core", "k1", "k2",
        "sign", "active", "p_damp", "e1", "e2", "s2",
    )}
    p["dim"] = 32
    return p


def test_v6_assembly_zero_mul_and_native_win32_mt_symbols():
    build_v6()
    dll, asm = BUILD / "axia_q16_v6.dll", BUILD / "kernel_axia_q16_v6.s"
    assert dll.exists() and asm.exists()
    lines = asm.read_text(encoding="utf-8", errors="ignore").splitlines()
    mul_lines = [l for l in lines if MUL_RE.match(l.split("#")[0])]
    assert len(mul_lines) == 0, f"assembly v6 contem {len(mul_lines)} mul: {mul_lines[:3]}"
    joined = "\n".join(lines)
    for fn in ("axia_q16_adaptive_mt", "axia_q16_topk_l1_batch_avx2", "axia_q16_topk_l1_avx2",
               "axia_q16_adaptive_batch", "axia_q16_static_r8_batch"):
        assert re.search(rf"^{fn}:", joined, re.M), f"funcao {fn} ausente no assembly v6"
    src = (EXP_DIR / "src" / "kernel_axia_q16_v6.c").read_text(encoding="utf-8")
    assert "CreateThread" in src and "WaitForMultipleObjects" in src
    assert "aligned(64)" in src and "AxMtCtx" in src
    assert "AX_MAX_THREADS 16" in src


def test_v6_math_and_native_mt_exact_any_thread_count():
    p = _load_params()
    rt = AxiaQ16V6()
    rng = np.random.default_rng(2026)
    xq = f2q(rng.normal(0.0, 0.5, size=(128, 32)))
    ys = rt.encode_static_q(xq)
    ref_s = q16.q16_forward_fixed(p, xq, n_iters=8)
    assert np.array_equal(ys.astype(np.int64), ref_s["tangent_q"])
    Y1, st1, tot1, rf1, re1 = rt.adaptive_batch(xq, EPS_Q, ETA_Q, 8, 1)
    ref_ad = q16.q16_infer_adaptive(p, xq, EPS_Q, ETA_Q, 8, use_freeze=True)
    assert np.array_equal(Y1.astype(np.int64), ref_ad["tangent_q"])
    assert np.array_equal(st1, ref_ad["steps"])
    assert tot1 == int(ref_ad["steps"].sum()) and rf1 == int(ref_ad["rows_full"]) and re1 == int(ref_ad["rows_eff"])
    # n=1000 (não divisível por 3/6/8/12): cobre distribuição com teto
    xq2 = f2q(rng.normal(0.0, 0.5, size=(1000, 32)))
    Ybase, stb, totb, rfb, reb = rt.adaptive_batch(xq2, EPS_Q, ETA_Q, 8, 1)
    for nt in (1, 2, 4, 6, 8, 12):
        Y, st, tot, rf, re = rt.adaptive_mt(xq2, EPS_Q, ETA_Q, 8, 1, nt)
        assert np.array_equal(Y, Ybase), f"Y difere nt={nt}"
        assert np.array_equal(st, stb), f"steps difere nt={nt}"
        assert (tot, rf, re) == (totb, rfb, reb), f"totais diferem nt={nt}: {(tot,rf,re)} vs {(totb,rfb,reb)}"


def test_v6_topk_batch_exact_multithread_and_real_2600_nodes():
    from datasets_real import build_axia_full_ast_large
    rt = AxiaQ16V6()
    tree = build_axia_full_ast_large()
    feats = tree.features.detach().cpu().numpy().astype(np.float32)
    assert feats.shape[0] == 2600
    Yidx = rt.encode_static(feats)
    rng = np.random.default_rng(2026)
    q_ids = rng.integers(0, 2600, size=67)
    q_feats = (feats[q_ids] + rng.normal(0.0, 0.02, size=(67, 32))).astype(np.float32)
    Qq = rt.encode_static(q_feats)
    # referência single-query (DLL v6) e raw L1 bruta
    ref_oi = np.zeros((67, 10), dtype=np.int32)
    ref_od = np.zeros((67, 10), dtype=np.int32)
    for i in range(67):
        ref_oi[i], ref_od[i] = rt.topk_l1(Qq[i], Yidx, top_k=10)
    for i in range(0, 67, 7):
        ri, rd = raw_l1_topk_reference(Qq[i], Yidx, 10)
        assert np.array_equal(ref_oi[i], ri) and np.array_equal(ref_od[i], rd)
        assert len(set(ref_oi[i].tolist()) & set(ri.tolist())) == 10
    for nt in (1, 4, 8, 12):
        oi, od = rt.topk_l1_batch(Qq, Yidx, top_k=10, n_threads=nt)
        assert oi.shape == (67, 10) and od.shape == (67, 10)
        assert np.array_equal(oi, ref_oi), f"topk indices diferem nt={nt}"
        assert np.array_equal(od, ref_od), f"topk dists diferem nt={nt}"
    # top_k genérico (5) em lote multi-thread
    ref5_i, ref5_d = rt.topk_l1(Qq[0], Yidx, top_k=5)
    oi5, od5 = rt.topk_l1_batch(Qq, Yidx, top_k=5, n_threads=8)
    assert np.array_equal(oi5[0], ref5_i) and np.array_equal(od5[0], ref5_d)
    for i in range(67):
        ri, rd = rt.topk_l1(Qq[i], Yidx, top_k=5)
        assert np.array_equal(oi5[i], ri) and np.array_equal(od5[i], rd)


def test_resultado_run06_meta():
    p = EXP_DIR / "resultados" / "run_06" / "resultado_exp002c_run_06.json"
    if not p.exists():
        pytest.skip("EXP-002c run_06 ainda nao executado")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["auditoria_mul"]["assembly"]["mul_instructions_total"] == 0
    c = d["criterios_run06"]
    for k in ("assembly_zero_mul", "mt_adaptive_exato", "topk_batch_exato", "recall_at_10_1",
              "encoding_8T_supera_4T", "encoding_12T_supera_4T", "encoding_gt_25M",
              "topk_8T_gt_400k_qps", "topk_12T_gt_400k_qps"):
        assert c[k] is True, k
    assert d["meta_run06_atingida"] is True
    assert d["benchmark_encoding_1M"]["n_queries"] == 1000000
    out = p.parent
    for fn in ("grafico_01_escala_mt_e_busca_lote_run06.png", "latencia_run06.csv"):
        assert (out / fn).exists() and (out / fn).stat().st_size > 500
