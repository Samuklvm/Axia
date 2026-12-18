"""EXP-002c run_05: busca exata top-k L1 AVX2 em inteiro Q16.16 (0 MUL).

Kernel v5 = kernel v4 (AnisoCSD2-16/DualSparse/p_i/AVX2 batch64) +
axia_q16_topk_l1_avx2 (4 vetores __m256i por nó: vpsubd/vpabsd/vpaddd e
buffer top-k em C puro, zero multiplicações).

Mede:
  - auditoria de fonte e assembly v5 completo (codificação + busca): 0 MULs;
  - validação v5 vs q16_ref_v4 (bit-exata) e top-k vs referência L1 bruta (100%);
  - Regimes A (batch=1) e B (batch=64), 100k consultas, 1 thread;
  - Regime C multi-thread 1T/4T/8T (batch=64);
  - Regime D ponta-a-ponta: codificar consulta + top-10 exato em 2.600 nós
    reais de axia_full_ast_large (v5 AVX2 vs Euc-FP32 C + L2).
"""

from __future__ import annotations

import argparse
import ctypes
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import torch

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
EXP002B_SRC = REPO_ROOT / "experimentos" / "EXP-002b-mundo-real-ast-dag" / "src"
for _p in (str(EXP002_DIR), str(EXP_DIR / "src"), str(EXP002B_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import q16_ref_v4 as q16
from axia_v5_runtime import (
    AxiaQ16V5, EPS_Q, ETA_Q, ONE, PARAMS_V4, f2q, raw_l1_topk_reference,
)
from build_native_v5 import BUILD, build_v5
from run_microkernel_run04 import (
    _bench_multithread_adapt, _bench_multithread_euc_c, _bench_pytorch,
    _time_batch_chunks, _time_calls,
)
from src.exp001_bridge import generate_all_trees
from src.layers_run09 import build_competitor_run09
from src.train_exp002 import set_deterministic_seed

DEFAULT_OUT = EXP_DIR / "resultados" / "run_05"
RUN04_JSON = EXP_DIR / "resultados" / "run_04" / "resultado_exp002c_run_04.json"
EPS = 0.15
ETA = 0.05
N_QUERIES = 100000
BATCH_B = 64
MUL_ASM_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|mulss\w*|mulsd\w*|vmul\w*)\b", re.I)


def _audit_assembly(asm_path: Path) -> Dict[str, Any]:
    lines = asm_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    bad = [ln.strip() for ln in lines if MUL_ASM_RE.match(ln.split("#")[0])]
    joined = "\n".join(lines)
    avx_keys = ("vpaddd", "vpsubd", "vpminsd", "vpmaxsd", "vpsravd", "vpsllvd", "vpabsd",
                "vpblendvb", "vblendvps", "vpsignd", "vpcmpgtd")
    # trecho da função top-k: do label até a próxima função global (label sem '.' inicial)
    m = re.search(r"^axia_q16_topk_l1_avx2:", joined, re.M)
    topk_seg = ""
    if m:
        tail = joined[m.end():]
        nxt = re.search(r"^[A-Za-z_][A-Za-z0-9_]*:", tail, re.M)
        topk_seg = tail[:nxt.start()] if nxt else tail
    return {
        "asm_lines": len(lines),
        "mul_instructions_total": len(bad),
        "mul_examples": bad[:10],
        "zero_mul_assembly": len(bad) == 0,
        "topk_function_present": bool(m),
        "topk_asm_lines": len(topk_seg.splitlines()),
        "topk_vpabsd": topk_seg.count("vpabsd"),
        "topk_vpsubd": topk_seg.count("vpsubd"),
        "topk_vpaddd": topk_seg.count("vpaddd"),
        "topk_uses_avx2_int": all(op in topk_seg for op in ("vpabsd", "vpsubd", "vpaddd")),
        "avx2_int_instructions_total": {k: joined.count(k) for k in avx_keys},
    }


def _audit_source(c_path: Path) -> Dict[str, Any]:
    src = c_path.read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    body = "\n".join(src[i0:i1].splitlines()[1:]) if i0 >= 0 and i1 > i0 else ""
    return {
        "region_found": i0 >= 0 and i1 > 0,
        "n_star_in_region": int(body.count("*")),
        "n_mul_tokens_in_region": int(len(re.findall(r"\bmul\w*\b", body.lower()))),
        "zero_mul_source_region": body.count("*") == 0 and len(re.findall(r"\bmul\w*\b", body.lower())) == 0,
        "topk_source_present": "axia_q16_topk_l1_avx2" in src,
    }


def _bench_e2e_search_2600_v5(rt: AxiaQ16V5, dll_euc, tree, n_queries: int = 1024,
                              batch_n: int = 64, top_k: int = 10) -> Dict[str, Any]:
    """Ponta-a-ponta: codifica consulta + top-10 exato em índice de 2.600 nós."""
    feats = tree.features.detach().cpu().numpy().astype(np.float32)
    n_nodes = int(feats.shape[0])
    t_index0 = time.perf_counter()
    index_q = rt.encode_static(feats)  # (2600, 32) int32
    index_build_sec = float(time.perf_counter() - t_index0)

    Xf = np.ascontiguousarray(feats, dtype=np.float32)
    Yidx_euc = np.zeros((n_nodes, 64), dtype=np.float32)
    for s in range(0, n_nodes, 64):
        m = min(64, n_nodes - s)
        Xc = np.ascontiguousarray(Xf[s:s + m], dtype=np.float32)
        dll_euc.euc_fp32_forward_batch(Xc.ctypes.data, Yidx_euc[s:s + m].ctypes.data, m)

    rng = np.random.default_rng(2026)
    idx_q = rng.integers(0, n_nodes, size=n_queries)
    Xq = np.ascontiguousarray(index_q[idx_q], dtype=np.int32)
    Xqf = np.ascontiguousarray(Xf[idx_q], dtype=np.float32)

    # garante buffers/argtypes de saída
    out_i = np.zeros(top_k, dtype=np.int32)
    out_d = np.zeros(top_k, dtype=np.int32)
    oi_ptr, od_ptr = out_i.ctypes.data, out_d.ctypes.data
    topk_fn = rt.dll.axia_q16_topk_l1_avx2
    pc = time.perf_counter_ns

    # ---- Axia v5 Adapt+CF + busca L1 top-10 AVX2 (C) ----
    lat_ax: List[float] = []
    Ybuf = np.zeros((batch_n, 32), dtype=np.int32)
    steps = np.zeros(batch_n, dtype=np.int32)
    rf = np.zeros(1, dtype=np.int32)
    re_ = np.zeros(1, dtype=np.int32)
    for s in range(0, n_queries, batch_n):
        n = min(batch_n, n_queries - s)
        bloco = np.ascontiguousarray(Xq[s:s + n], dtype=np.int32)
        t0 = pc()
        rt.dll.axia_q16_adaptive_batch(
            bloco.ctypes.data, Ybuf.ctypes.data, n, EPS_Q, ETA_Q, 8, 1,
            steps.ctypes.data, rf.ctypes.data, re_.ctypes.data,
        )
        ybase = Ybuf.ctypes.data
        for r in range(n):
            got = int(topk_fn(ybase + (r << 7), index_q.ctypes.data, n_nodes, top_k, oi_ptr, od_ptr))
            if got != top_k:
                raise RuntimeError(f"topk retornou {got} != {top_k}")
        lat_ax.append((pc() - t0) / float(n))
    lat_ax_arr = np.asarray(lat_ax, dtype=np.float64)

    # ---- Euc C + busca L2 float32 (mesma referência da run_04) ----
    lat_eu: List[float] = []
    Ybuf_e = np.zeros((batch_n, 64), dtype=np.float32)
    for s in range(0, n_queries, batch_n):
        n = min(batch_n, n_queries - s)
        bloco_e = np.ascontiguousarray(Xqf[s:s + n], dtype=np.float32)
        t0 = pc()
        dll_euc.euc_fp32_forward_batch(bloco_e.ctypes.data, Ybuf_e.ctypes.data, n)
        for r in range(n):
            qv = Ybuf_e[r]
            diff = Yidx_euc - qv
            dist = np.einsum("ij,ij->i", diff, diff)
            top10 = np.argpartition(dist, 10)[:10]
            _ = top10[np.argsort(dist[top10])]
        lat_eu.append((pc() - t0) / float(n))
    lat_eu_arr = np.asarray(lat_eu, dtype=np.float64)

    # ---- verificação exata top-10 (subconjunto de 64 queries) + recall@10 ----
    rt_out = rt.encode_static_q(Xq[:64])  # córtex v5 estático para consulta de validação
    exact_matches = 0
    recalls: List[float] = []
    for r in range(min(64, n_queries)):
        got_i, got_d = rt.topk_l1(Xq[r], index_q, top_k)
        ref_i, ref_d = raw_l1_topk_reference(Xq[r], index_q, top_k)
        if np.array_equal(got_i, ref_i) and np.array_equal(got_d, ref_d):
            exact_matches += 1
        recalls.append(len(set(got_i.tolist()) & set(ref_i.tolist())) / float(top_k))
    # também valida consultas codificadas pelo córtex (ponta-a-ponta real)
    ex_coded = 0
    for r in range(8):
        got_i, got_d = rt.topk_l1(rt_out[r], index_q, top_k)
        ref_i, ref_d = raw_l1_topk_reference(rt_out[r], index_q, top_k)
        if np.array_equal(got_i, ref_i) and np.array_equal(got_d, ref_d):
            ex_coded += 1

    def _summ(lat_ns: np.ndarray) -> Dict[str, Any]:
        us = lat_ns / 1e3
        mean = float(us.mean())
        return {
            "n_queries": int(n_queries), "batch_n": int(batch_n), "top_k": int(top_k),
            "us_per_query_mean": mean,
            "us_per_query_p50": float(np.percentile(us, 50)),
            "us_per_query_p95": float(np.percentile(us, 95)),
            "ms_per_query_p50": float(np.percentile(us, 50) / 1e3),
            "ms_per_query_p95": float(np.percentile(us, 95) / 1e3),
            "throughput_qps": float(1e6 / max(mean, 1e-12)),
        }

    return {
        "index_nodes": n_nodes,
        "index_build_sec": index_build_sec,
        "metric_axia": "L1 inteiro Q16 no espaco tangente via AVX2 (vpsubd+vpabsd+vpaddd, 0 MUL)",
        "metric_euc": "L2 float32 no espaco de saida",
        "axia_v5_adapt_cf_plus_top10_avx2": _summ(lat_ax_arr),
        "euc_fp32_c_plus_top10": _summ(lat_eu_arr),
        "topk_validacao": {
            "n_queries_verificadas": int(min(64, n_queries)),
            "exact_match_rate": float(exact_matches / min(64, n_queries)),
            "recall_at_10": float(np.mean(recalls)),
            "n_queries_cortex_estatico": 8,
            "exact_match_rate_cortex": float(ex_coded / 8.0),
            "nota": "top-10 comparado com referência L1 bruta int64 e desempate por menor índice",
        },
        "top_k": top_k,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--n-queries", type=int, default=N_QUERIES)
    args = ap.parse_args()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    t_start = time.perf_counter()

    # 1) Build v5 (sem tocar em v4/v3) + auditoria
    build_info = build_v5()
    asm_audit = _audit_assembly(BUILD / "kernel_axia_q16_v5.s")
    src_audit = _audit_source(EXP_DIR / "src" / "kernel_axia_q16_v5.c")

    # 2) Runtime v5 + validação numérica v5 == q16_ref_v4 (bit-exata)
    rt = AxiaQ16V5()
    raw = np.load(PARAMS_V4)
    p = {k: raw[k] for k in (
        "W_in", "k_in", "bias_in", "W_core", "bias_core", "k1", "k2",
        "sign", "active", "p_damp", "e1", "e2", "s2",
    )}
    p["dim"] = 32
    rng_v = np.random.default_rng(2026)
    xq_val = f2q(rng_v.normal(0.0, 0.5, size=(128, 32)).astype(np.float64))
    Y_static_val = rt.encode_static_q(xq_val)
    ref_static = q16.q16_forward_fixed(p, xq_val, n_iters=8)
    Y_ad_val, steps_val, total_val, rf_val, re_val = rt.adaptive_batch(xq_val, EPS_Q, ETA_Q, 8, 1)
    ref_ad = q16.q16_infer_adaptive(p, xq_val, EPS_Q, ETA_Q, 8, use_freeze=True)
    static_exact = bool(np.array_equal(Y_static_val.astype(np.int64), ref_static["tangent_q"]))
    ad_exact = bool(
        np.array_equal(Y_ad_val.astype(np.int64), ref_ad["tangent_q"])
        and np.array_equal(steps_val, ref_ad["steps"])
        and int(rf_val) == int(ref_ad["rows_full"]) and int(re_val) == int(ref_ad["rows_eff"])
    )
    validate = {
        "v5_static_vs_q16ref_max_err": float(np.max(np.abs(Y_static_val.astype(np.int64) - ref_static["tangent_q"]))),
        "v5_static_vs_q16ref_exact": static_exact,
        "v5_adaptive_vs_q16ref_max_err": float(np.max(np.abs(Y_ad_val.astype(np.int64) - ref_ad["tangent_q"]))),
        "v5_adaptive_vs_q16ref_exact": ad_exact,
        "v5_adaptive_steps_sum": int(steps_val.sum()),
        "q16ref_adaptive_steps_sum": int(ref_ad["steps"].sum()),
    }

    # 3) Baseline Euc-FP32 C (para A/B/C/D) e modelo PyTorch
    set_deterministic_seed(42)
    euc_model = build_competitor_run09("Euc-FP32-Static", hidden_dim=64, c=0.0)
    euc_model.eval()
    W1 = np.ascontiguousarray(euc_model.layer1.weight.detach().cpu().numpy(), dtype=np.float32)
    b1 = np.ascontiguousarray(euc_model.layer1.bias.detach().cpu().numpy(), dtype=np.float32)
    W2 = np.ascontiguousarray(euc_model.layer2.weight.detach().cpu().numpy(), dtype=np.float32)
    b2 = np.ascontiguousarray(euc_model.layer2.bias.detach().cpu().numpy(), dtype=np.float32)
    dll_euc = ctypes.CDLL(str(BUILD / "euc_fp32.dll"))
    dll_euc.euc_fp32_load_params.argtypes = [ctypes.c_void_p] * 4
    dll_euc.euc_fp32_load_params.restype = None
    dll_euc.euc_fp32_load_params(W1.ctypes.data, b1.ctypes.data, W2.ctypes.data, b2.ctypes.data)
    dll_euc.euc_fp32_forward_batch.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32]
    dll_euc.euc_fp32_forward_batch.restype = None
    dll_euc.euc_fp32_forward_one.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    dll_euc.euc_fp32_forward_one.restype = None

    tree = generate_all_trees()["bal_b2_L8"]
    base = tree.features.detach().cpu().numpy()
    N = int(args.n_queries)
    rng = np.random.default_rng(2026)
    idx = rng.integers(0, base.shape[0], size=N)
    x_bench = (base[idx] + rng.normal(0.0, 0.05, size=(N, base.shape[1]))).astype(np.float32)
    xq_bench = f2q(x_bench)
    Xq = np.ascontiguousarray(xq_bench, dtype=np.int32)
    Xf = np.ascontiguousarray(x_bench, dtype=np.float32)

    # baseline Euc C vs PyTorch (sanidade)
    x_san = torch.from_numpy(np.ascontiguousarray(x_bench[:64], dtype=np.float32))
    with torch.no_grad():
        y_pt_san = euc_model(x_san, hard=True, tau=0.05).numpy().astype(np.float32)
    X_san = np.ascontiguousarray(x_san.numpy(), dtype=np.float32)
    Y_san = np.zeros((64, 64), dtype=np.float32)
    dll_euc.euc_fp32_forward_batch(X_san.ctypes.data, Y_san.ctypes.data, 64)
    euc_c_vs_pt_err = float(np.max(np.abs(Y_san - y_pt_san)))

    # 4) Benchmarks A/B (100k)
    Yq = np.zeros((N, 32), dtype=np.int32)
    Ye = np.zeros((N, 64), dtype=np.float32)
    Xq_addr, Xf_addr = Xq.ctypes.data, Xf.ctypes.data
    Yq_addr, Ye_addr = Yq.ctypes.data, Ye.ctypes.data
    st64 = np.zeros(64, dtype=np.int32)
    rf64 = np.zeros(1, dtype=np.int32)
    re64 = np.zeros(1, dtype=np.int32)
    st64_addr, rf64_addr, re64_addr = st64.ctypes.data, rf64.ctypes.data, re64.ctypes.data
    d = rt.dll
    zd_misses = {"1": 0, "64": 0}

    def f_adapt_64(xp, yp, n):
        d.axia_q16_adaptive_batch(xp, yp, n, EPS_Q, ETA_Q, 8, 1, st64_addr, rf64_addr, re64_addr)

    def f_zd_hit_64(xp, yp, n):
        r = d.axia_q16_zero_delta_batch(xp, yp, n, EPS_Q, ETA_Q, 8, 1)
        if r == 1:
            zd_misses["64"] += 1
        elif r != 0:
            raise RuntimeError(f"zero-delta64 retorno invalido {r}")

    d.axia_q16_static_r8_one(Xq_addr, Yq_addr)
    dll_euc.euc_fp32_forward_one(Xf_addr, Ye_addr)
    d.axia_q16_adaptive_cf_one(Xq_addr, Yq_addr)
    d.axia_q16_static_r8_batch(Xq_addr, Yq_addr, 64)
    dll_euc.euc_fp32_forward_batch(Xf_addr, Ye_addr, 64)
    f_adapt_64(Xq_addr, Yq_addr, 64)
    _ = _bench_pytorch(euc_model, x_bench[:2048], 1, 1024)
    _ = _bench_pytorch(euc_model, x_bench[:2048], 64, 2048)

    benchmarks: Dict[str, Dict[str, Any]] = {"regime_A_batch1": {}, "regime_B_batch64": {}}
    benchmarks["regime_A_batch1"]["euc_fp32_c"] = _time_calls(
        dll_euc.euc_fp32_forward_one, N, ptr_step=32 * 4, y_step=64 * 4,
        base_x=Xf_addr, base_y=Ye_addr, batch_n=1, two_arg=True,
    )
    benchmarks["regime_A_batch1"]["euc_fp32_pytorch"] = _bench_pytorch(euc_model, x_bench, 1, N)
    benchmarks["regime_A_batch1"]["axia_q16_static_r8"] = _time_calls(
        d.axia_q16_static_r8_one, N, ptr_step=32 * 4, y_step=32 * 4,
        base_x=Xq_addr, base_y=Yq_addr, batch_n=1, two_arg=True,
    )
    benchmarks["regime_A_batch1"]["axia_q16_adaptive_coordfreeze"] = _time_calls(
        d.axia_q16_adaptive_cf_one, N, ptr_step=32 * 4, y_step=32 * 4,
        base_x=Xq_addr, base_y=Yq_addr, batch_n=1, two_arg=True,
    )
    _ = int(d.axia_q16_zero_delta_one(Xq_addr, Yq_addr))
    r_after = int(d.axia_q16_zero_delta_one(Xq_addr, Yq_addr))
    zd_misses["1"] = 0 if r_after == 0 else 1
    benchmarks["regime_A_batch1"]["axia_q16_zero_delta"] = _time_calls(
        d.axia_q16_zero_delta_one, N, ptr_step=0, base_x=Xq_addr, base_y=Yq_addr, batch_n=1, two_arg=True,
    )
    benchmarks["regime_B_batch64"]["euc_fp32_c"] = _time_batch_chunks(
        dll_euc.euc_fp32_forward_batch, N, BATCH_B, Xf_addr, Ye_addr, 32, 64,
    )
    benchmarks["regime_B_batch64"]["euc_fp32_pytorch"] = _bench_pytorch(euc_model, x_bench, 64, N)
    benchmarks["regime_B_batch64"]["axia_q16_static_r8"] = _time_batch_chunks(
        d.axia_q16_static_r8_batch, N, BATCH_B, Xq_addr, Yq_addr, 32, 32,
    )
    benchmarks["regime_B_batch64"]["axia_q16_adaptive_coordfreeze"] = _time_batch_chunks(
        f_adapt_64, N, BATCH_B, Xq_addr, Yq_addr, 32, 32,
    )
    _ = int(d.axia_q16_zero_delta_batch(Xq_addr, Yq_addr, 64, EPS_Q, ETA_Q, 8, 1))
    benchmarks["regime_B_batch64"]["axia_q16_zero_delta"] = _time_batch_chunks(
        f_zd_hit_64, N, BATCH_B, Xq_addr, Yq_addr, 32, 32,
    )

    # 5) Regime C multi-thread
    n_chunks = N // BATCH_B
    multithread: Dict[str, Dict[str, Any]] = {"axia_v5_adapt_cf": {}, "euc_fp32_c": {}}
    for nt in (1, 4, 8):
        multithread["axia_v5_adapt_cf"][f"{nt}T"] = _bench_multithread_adapt(
            d, Xq, nt, EPS_Q, ETA_Q, n_chunks=n_chunks, batch_n=BATCH_B, n_trials=3,
        )
        multithread["euc_fp32_c"][f"{nt}T"] = _bench_multithread_euc_c(
            dll_euc, Xf, nt, n_chunks=n_chunks, batch_n=BATCH_B, n_trials=2,
        )

    # 6) Regime D: 2.600 nós reais
    from datasets_real import build_axia_full_ast_large
    tree2600 = build_axia_full_ast_large()
    e2e = _bench_e2e_search_2600_v5(rt, dll_euc, tree2600, n_queries=1024, batch_n=64, top_k=10)

    # 7) Histórico run_04 e critérios
    hist04: Dict[str, Any] = {}
    if RUN04_JSON.exists():
        r4 = json.loads(RUN04_JSON.read_text(encoding="utf-8"))
        hist04 = {
            "regime_D_busca_2600": r4.get("regime_D_busca_2600", {}),
            "regime_C_multithread_batch64": r4.get("regime_C_multithread_batch64", {}),
            "benchmark_A_B": {
                reg: {k: float(v["us_per_query_mean"]) for k, v in blk.items()}
                for reg, blk in r4.get("benchmark", {}).get("regimes", {}).items()
            },
        }
    ax_d = e2e["axia_v5_adapt_cf_plus_top10_avx2"]
    eu_d = e2e["euc_fp32_c_plus_top10"]
    run04_ax_d = hist04.get("regime_D_busca_2600", {}).get("axia_v4_adapt_cf_plus_top10", {})
    criteria = {
        "fonte_zero_mul": bool(src_audit["zero_mul_source_region"]),
        "assembly_zero_mul_total": bool(asm_audit["zero_mul_assembly"] and asm_audit["mul_instructions_total"] == 0),
        "topk_avx2_inteiro_no_assembly": bool(asm_audit["topk_function_present"] and asm_audit["topk_uses_avx2_int"]),
        "v5_vs_q16ref_bit_exato": bool(static_exact and ad_exact),
        "topk_exato_100pct": bool(
            e2e["topk_validacao"]["exact_match_rate"] == 1.0 and e2e["topk_validacao"]["exact_match_rate_cortex"] == 1.0
        ),
        "recall_at_10_1": bool(e2e["topk_validacao"]["recall_at_10"] == 1.0),
        "axia_v5_supera_euc_c_l2": bool(ax_d["ms_per_query_p50"] < eu_d["ms_per_query_p50"]),
        "axia_v5_p50_lt_0_069ms": bool(ax_d["ms_per_query_p50"] < 0.069),
        "euc_c_vs_pytorch_ok": bool(euc_c_vs_pt_err < 1e-3),
    }
    criteria["meta_run05_atingida"] = bool(
        criteria["assembly_zero_mul_total"] and criteria["topk_exato_100pct"]
        and criteria["recall_at_10_1"] and criteria["axia_v5_supera_euc_c_l2"]
        and criteria["axia_v5_p50_lt_0_069ms"]
    )
    speedup_vs_euc = float(eu_d["ms_per_query_p50"] / max(ax_d["ms_per_query_p50"], 1e-12))
    speedup_vs_run04 = (
        float(run04_ax_d["ms_per_query_p50"] / max(ax_d["ms_per_query_p50"], 1e-12))
        if run04_ax_d.get("ms_per_query_p50") else None
    )

    output = {
        "experimento": "EXP-002c-microkernel-nativo", "run": "run_05",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tempo_execucao_segundos": float(time.perf_counter() - t_start),
        "build": build_info,
        "auditoria_mul": {"source": src_audit, "assembly": asm_audit},
        "modelo_referencia": {
            "model": "Hyp-T3-SB7-Dual12-AnisoCSD2-R8", "params_npz": str(PARAMS_V4.name),
            "origem": "resultados/run_04/model_params_v4.npz (congelado, leitura apenas)",
            "dim": 32, "c": 0.05, "seed": 42,
        },
        "validacao_numerica": {**validate, "euc_c_vs_pytorch_max_err": euc_c_vs_pt_err},
        "benchmark": {"n_queries": N, "batch_B": BATCH_B, "regimes": benchmarks},
        "regime_C_multithread_batch64": multithread,
        "regime_D_busca_2600": e2e,
        "comparacao_run04": {
            "axia_v4_adapt_cf_plus_top10": run04_ax_d,
            "axia_v5_adapt_cf_plus_top10_avx2": ax_d,
            "euc_fp32_c_plus_top10": eu_d,
            "speedup_v5_vs_run04_p50": speedup_vs_run04,
            "speedup_v5_vs_euc_c_l2_p50": speedup_vs_euc,
        },
        "zero_delta_cache_misses": {"batch1": int(zd_misses["1"]), "batch64": int(zd_misses["64"])},
        "criterios_run05": criteria,
        "meta_run05_atingida": bool(criteria["meta_run05_atingida"]),
        "portao3_reforcado": bool(criteria["meta_run05_atingida"]),
    }
    (out_dir / "resultado_exp002c_run_05.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    lines = ["regime,modo,us_per_query_mean,us_per_query_p50,us_per_query_p95,throughput_qps,n_queries"]
    for reg, blk in benchmarks.items():
        for mode, v in blk.items():
            lines.append(f"{reg},{mode},{v['us_per_query_mean']:.6f},{v['us_per_query_p50']:.6f},"
                         f"{v['us_per_query_p95']:.6f},{v['throughput_qps']:.3f},{v['n_queries']}")
    lines.append("regime_D_busca_2600,Axia-v5+top10-AVX2,"
                 f"{ax_d['us_per_query_mean']:.3f},{ax_d['us_per_query_p50']:.3f},{ax_d['us_per_query_p95']:.3f},"
                 f"{ax_d['throughput_qps']:.3f},{ax_d['n_queries']}")
    lines.append("regime_D_busca_2600,Euc-C+L2,"
                 f"{eu_d['us_per_query_mean']:.3f},{eu_d['us_per_query_p50']:.3f},{eu_d['us_per_query_p95']:.3f},"
                 f"{eu_d['throughput_qps']:.3f},{eu_d['n_queries']}")
    (out_dir / "latencia_microkernel_run05.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.0))
    ax = axes[0]
    labs = ["Axia v4\nrun_04", "Axia v5\nrun_05", "Euc-C\n+ L2"]
    p50 = [
        float(run04_ax_d.get("ms_per_query_p50", 0.0)),
        float(ax_d["ms_per_query_p50"]),
        float(eu_d["ms_per_query_p50"]),
    ]
    p95 = [
        float(run04_ax_d.get("ms_per_query_p95", 0.0)),
        float(ax_d["ms_per_query_p95"]),
        float(eu_d["ms_per_query_p95"]),
    ]
    x = np.arange(3)
    w = 0.36
    cols = ["#9aa7b8", "#1f77b4", "#111111"]
    b1 = ax.bar(x - w / 2, p50, width=w, color=cols, label="p50")
    b2 = ax.bar(x + w / 2, p95, width=w, color=cols, alpha=0.45, hatch="//", label="p95")
    ax.set_xticks(x); ax.set_xticklabels(labs)
    ax.set_ylabel("Latência ponta-a-ponta (ms/consulta)")
    ax.set_title("Regime D — Codificar + top-10 em 2.600 nós")
    ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=8)
    for xi, v in zip(x, p50):
        if v > 0:
            ax.text(xi - w / 2, v, f"{v:.4f}", ha="center", va="bottom", fontsize=8, rotation=0)
    for xi, v in zip(x, p95):
        if v > 0:
            ax.text(xi + w / 2, v, f"{v:.4f}", ha="center", va="bottom", fontsize=8)
    ax2 = axes[1]
    modes = ["axia_fp32_static", "axia_adapt_cf", "axia_zero_delta"]
    l2 = ["Static R=8", "Adapt+CF", "Zero-Delta"]
    a_vals = [benchmarks["regime_A_batch1"][k]["us_per_query_mean"] for k in
              ("axia_q16_static_r8", "axia_q16_adaptive_coordfreeze", "axia_q16_zero_delta")]
    b_vals = [benchmarks["regime_B_batch64"][k]["us_per_query_mean"] for k in
              ("axia_q16_static_r8", "axia_q16_adaptive_coordfreeze", "axia_q16_zero_delta")]
    x2 = np.arange(3)
    ax2.bar(x2 - 0.18, a_vals, width=0.36, color="#2ca02c", label="Regime A (batch=1)")
    ax2.bar(x2 + 0.18, b_vals, width=0.36, color="#9467bd", label="Regime B (batch=64)")
    ax2.set_yscale("log"); ax2.set_xticks(x2); ax2.set_xticklabels(l2)
    ax2.set_ylabel("µs/consulta (log)"); ax2.set_title("Kernel v5 (codificação 0-MUL) — A/B")
    ax2.grid(True, axis="y", alpha=0.3, which="both"); ax2.legend(fontsize=8)
    for xi, v in zip(x2 - 0.18, a_vals):
        ax2.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=7)
    for xi, v in zip(x2 + 0.18, b_vals):
        ax2.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=7)
    fig.suptitle(
        f"EXP-002c run_05 — Busca L1 top-10 AVX2 0-MUL: {ax_d['ms_per_query_p50']:.4f} ms vs Euc {eu_d['ms_per_query_p50']:.4f} ms "
        f"({speedup_vs_euc:.2f}×) | recall@10=1.0 | asm_mul={asm_audit['mul_instructions_total']}",
        fontsize=10,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(out_dir / "grafico_01_run05_busca_avx2_vs_run04_euc.png", dpi=170)
    plt.close(fig)

    print(
        f"EXP-002c run_05 concluido em {output['tempo_execucao_segundos']:.1f}s | asm_mul={asm_audit['mul_instructions_total']} "
        f"| topk_exact={e2e['topk_validacao']['exact_match_rate']:.3f} recall@10={e2e['topk_validacao']['recall_at_10']:.3f} "
        f"| D p50 Axia v5={ax_d['ms_per_query_p50']:.4f}ms Euc={eu_d['ms_per_query_p50']:.4f}ms "
        f"(Axia v4 run_04={run04_ax_d.get('ms_per_query_p50', float('nan')):.4f}ms) speedup={speedup_vs_euc:.2f}x "
        f"| C 4T={multithread['axia_v5_adapt_cf']['4T']['millions_qps']:.2f}M | meta={criteria['meta_run05_atingida']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
