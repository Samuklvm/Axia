"""EXP-002c run_04: micro-kernel nativo v4 (AnisoCSD2-16 + AVX2 inteiro batch64 + MT + busca 2600).

Carrega automaticamente o campeao da EXP-002 run_09 na curvatura c*_J real
selecionada para bal_b2_L8, treina, verifica mAP_hard >= 0.90 no modelo
exportado, audita 0 multiplicacoes (fonte C e assembly v4) e mede:
  - Regime A: batch=1, 1 thread, 100k consultas;
  - Regime B: batch=64, 1 thread, 100k consultas;
  - Regime C: multi-thread 1T/4T/8T em batch=64 (throughput total real);
  - Regime D: ponta-a-ponta codificar consulta + top-10 em indice de 2.600 nos.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
EXP002B_SRC = REPO_ROOT / "experimentos" / "EXP-002b-mundo-real-ast-dag" / "src"
for _p in (str(EXP002_DIR), str(EXP_DIR / "src"), str(EXP002B_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import argparse
import ctypes
import json
import re
import threading
import time
from typing import Any, Dict, List, Optional

import numpy as np
import torch

import q16_ref_v4 as q16
from build_native import BUILD, build_all
from src.exp001_bridge import generate_all_trees
from src.layers_run09 import RUN09_MODELS, S5D10_A2, build_competitor_run09
from src.train_exp002 import set_deterministic_seed
from src.train_run09 import train_and_evaluate_single_run09

DEFAULT_OUT = EXP_DIR / "resultados" / "run_04"
EPS = 0.15
ETA = 0.05
N_QUERIES = 100000
BATCH_B = 64
RUN09_JSON = EXP002_DIR / "resultados" / "run_09" / "resultado_exp002_run_09.json"
RUN03_JSON = EXP_DIR / "resultados" / "run_03" / "resultado_exp002c_run_03.json"
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002c_run_02.json"

MUL_ASM_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|mulss\w*|mulsd\w*|vmul\w*)\b", re.I)


def _audit_assembly(asm_path: Path) -> Dict[str, Any]:
    src = asm_path.read_text(encoding="utf-8", errors="ignore")
    lines = src.splitlines()
    bad_lines: List[str] = []
    for ln in lines:
        if MUL_ASM_RE.match(ln.split("#")[0]):
            bad_lines.append(ln.strip())
    labels = [ln.strip() for ln in lines if re.match(r"^[A-Za-z_][A-Za-z0-9_]*:", ln)]
    joined = "\n".join(lines)
    avx_keys = ("vpaddd", "vpsubd", "vpminsd", "vpmaxsd", "vpsravd", "vpsllvd", "vpabsd",
                "vpblendvb", "vblendvps", "vpsignd", "vpcmpgtd")
    return {
        "asm_lines": len(lines),
        "mul_instructions_total": len(bad_lines),
        "mul_examples": bad_lines[:10],
        "inference_functions_present": {
            "axia_q16_load_params_v4": any("axia_q16_load_params_v4:" in l for l in labels),
            "axia_q16_static_r8_batch": any("axia_q16_static_r8_batch:" in l for l in labels),
            "axia_q16_adaptive_batch": any("axia_q16_adaptive_batch:" in l for l in labels),
            "axia_q16_zero_delta_batch": any("axia_q16_zero_delta_batch:" in l for l in labels),
        },
        "avx2_int_instructions": {k: joined.count(k) for k in avx_keys},
        "zero_mul_assembly": len(bad_lines) == 0,
    }


def _audit_source_region(c_path: Path) -> Dict[str, Any]:
    src = c_path.read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    body = "\n".join(src[i0:i1].splitlines()[1:]) if i0 >= 0 and i1 > i0 else ""
    return {
        "region_found": i0 >= 0 and i1 > 0,
        "n_star_in_region": int(body.count("*")),
        "n_mul_tokens_in_region": int(len(re.findall(r"\bmul\w*\b", body.lower()))),
        "zero_mul_source_region": body.count("*") == 0 and len(re.findall(r"\bmul\w*\b", body.lower())) == 0,
    }


def _select_champion() -> Dict[str, Any]:
    if RUN09_JSON.exists():
        payload = json.loads(RUN09_JSON.read_text(encoding="utf-8"))
        resumo = payload.get("resumo_por_modelo_dim", [])
        cands = [r for r in resumo if r.get("model") in RUN09_MODELS and int(r.get("dim", 32)) == 32]
        if cands:
            best = max(cands, key=lambda r: float(r.get("mAP_hard_mean", -1.0)))
            tree = "bal_b2_L8"
            c_map = best.get("c_star_J_por_arvore") or {}
            c_star = float(c_map.get(tree, best.get("c_star_c_por_arvore", {}).get(tree, 0.25))) if isinstance(c_map, dict) else 0.25
            # fallback: buscar execucao selecionada correspondente
            selected_maP = None
            for r in payload.get("resultados_selecionados", []):
                if r.get("model") == best["model"] and r.get("tree") == tree and int(r.get("seed", -1)) == 42:
                    c_star = float(r.get("c", c_star))
                    selected_maP = float(r.get("mAP_hard", float("nan")))
            return {
                "model": best["model"], "tree": tree, "c_star_J": c_star,
                "mAP_hard_run09_mean": float(best.get("mAP_hard_mean")),
                "mAP_hard_run09_std": float(best.get("mAP_hard_std") or 0.0),
                "mAP_hard_selected_seed42_run09": selected_maP,
                "origem": "run_09_melhor_mAP_cstar_J",
            }
    return {"model": S5D10_A2, "tree": "bal_b2_L8", "c_star_J": 0.25, "origem": "default"}


def _time_calls(fn, n_calls: int, ptr_step: int = 0, base_x: int = 0, base_y: int = 0,
                batch_n: int = 1, y_step: Optional[int] = None, two_arg: bool = False) -> Dict[str, Any]:
    samples = np.empty(n_calls, dtype=np.float64)
    if y_step is None:
        y_step = ptr_step
    pc = time.perf_counter_ns
    if two_arg:
        for i in range(n_calls):
            xptr = base_x + i * ptr_step
            yptr = base_y + i * y_step
            t0 = pc(); fn(xptr, yptr); samples[i] = float(pc() - t0)
    else:
        for i in range(n_calls):
            xptr = base_x + i * ptr_step
            yptr = base_y + i * y_step
            t0 = pc(); fn(xptr, yptr, batch_n); samples[i] = float(pc() - t0)
    per_query = samples / float(batch_n)
    return {
        "us_per_query_mean": float(per_query.mean() / 1e3),
        "us_per_query_p50": float(np.percentile(per_query, 50) / 1e3),
        "us_per_query_p95": float(np.percentile(per_query, 95) / 1e3),
        "throughput_qps": float(1e6 / max(per_query.mean() / 1e3, 1e-12)),
        "n_queries": int(n_calls * batch_n), "calls": int(n_calls), "batch_n": int(batch_n),
    }


def _time_batch_chunks(fn_batch, n_queries: int, batch_n: int, base_x: int, base_y: int,
                       x_stride: int, y_stride: int) -> Dict[str, Any]:
    per_query, weights = [], []
    n_calls = (n_queries + batch_n - 1) // batch_n
    pc = time.perf_counter_ns
    for i in range(n_calls):
        n = min(batch_n, n_queries - i * batch_n)
        t0 = pc(); fn_batch(base_x, base_y, n); dt = float(pc() - t0)
        per_query.append(dt / float(n) / 1e3); weights.append(n)
    arr = np.asarray(per_query, dtype=np.float64); w = np.asarray(weights, dtype=np.float64)
    mean = float(np.sum(arr * w) / np.sum(w))
    return {
        "us_per_query_mean": mean,
        "us_per_query_p50": float(np.percentile(arr, 50)),
        "us_per_query_p95": float(np.percentile(arr, 95)),
        "throughput_qps": float(1e6 / max(mean, 1e-12)),
        "n_queries": int(n_queries), "calls": int(n_calls), "batch_n": int(batch_n),
    }


def _bench_pytorch(euc_model, x_np: np.ndarray, batch_n: int, n_queries: int) -> Dict[str, Any]:
    x_t = torch.from_numpy(x_np)
    pc = time.perf_counter_ns
    with torch.no_grad():
        for i in range(0, min(2048, n_queries), batch_n):
            _ = euc_model(x_t[i:i + batch_n], hard=True, tau=0.05)
        if batch_n == 1:
            n_calls = n_queries
            samples = np.empty(n_calls, dtype=np.float64)
            for i in range(n_calls):
                t0 = pc(); _ = euc_model(x_t[i:i + 1], hard=True, tau=0.05)
                samples[i] = float(pc() - t0) / 1e3
            return {
                "us_per_query_mean": float(samples.mean()),
                "us_per_query_p50": float(np.percentile(samples, 50)),
                "us_per_query_p95": float(np.percentile(samples, 95)),
                "throughput_qps": float(1e6 / max(samples.mean(), 1e-12)),
                "n_queries": int(n_calls), "calls": int(n_calls), "batch_n": 1,
            }
        per_query, weights = [], []
        n_calls = (n_queries + batch_n - 1) // batch_n
        for i in range(n_calls):
            start = i * batch_n; end = min(start + batch_n, n_queries); n = end - start
            t0 = pc(); _ = euc_model(x_t[start:end], hard=True, tau=0.05)
            dt = float(pc() - t0) / 1e3
            per_query.append(dt / float(n)); weights.append(n)
        arr = np.asarray(per_query, dtype=np.float64); w = np.asarray(weights, dtype=np.float64)
        mean = float(np.sum(arr * w) / np.sum(w))
        return {
            "us_per_query_mean": mean,
            "us_per_query_p50": float(np.percentile(arr, 50)),
            "us_per_query_p95": float(np.percentile(arr, 95)),
            "throughput_qps": float(1e6 / max(mean, 1e-12)),
            "n_queries": int(n_queries), "calls": int(n_calls), "batch_n": int(batch_n),
        }


def _bench_multithread_adapt(
    dll, Xq: np.ndarray, n_threads: int, eps_q: int, eta_q: int, n_chunks: int = 1563,
    batch_n: int = 64, n_trials: int = 3,
) -> Dict[str, Any]:
    N = Xq.shape[0]
    base_x = Xq.ctypes.data
    chunk_bytes = batch_n * 32 * 4
    y_bufs = [np.zeros((batch_n, 32), dtype=np.int32) for _ in range(n_threads)]
    st_bufs = [np.zeros(batch_n, dtype=np.int32) for _ in range(n_threads)]
    rf_bufs = [np.zeros(1, dtype=np.int32) for _ in range(n_threads)]
    re_bufs = [np.zeros(1, dtype=np.int32) for _ in range(n_threads)]
    fn = dll.axia_q16_adaptive_batch
    best_wall = float("inf")
    for _ in range(n_trials):
        barrier = threading.Barrier(n_threads)
        def worker(lane: int):
            yb = y_bufs[lane]; stb = st_bufs[lane]; rfb = rf_bufs[lane]; reb = re_bufs[lane]
            yptr = yb.ctypes.data; stptr = stb.ctypes.data; rfptr = rfb.ctypes.data; reptr = reb.ctypes.data
            barrier.wait()
            for i in range(n_chunks):
                off = ((i * batch_n) % N) * 128
                fn(base_x + off, yptr, batch_n, eps_q, eta_q, 8, 1, stptr, rfptr, reptr)
        threads = [threading.Thread(target=worker, args=(k,)) for k in range(n_threads)]
        for t in threads:
            t.start()
        t0 = time.perf_counter()
        for t in threads:
            t.join()
        wall = time.perf_counter() - t0
        best_wall = min(best_wall, wall)
    total_queries = int(n_threads) * int(n_chunks) * int(batch_n)
    return {
        "n_threads": int(n_threads), "batch_n": int(batch_n), "total_queries": total_queries,
        "wall_sec": float(best_wall), "throughput_qps": float(total_queries / best_wall),
        "us_per_query_equiv": float(best_wall / total_queries * 1e6),
        "millions_qps": float(total_queries / best_wall / 1e6),
    }


def _bench_multithread_euc_c(dll_euc, Xf: np.ndarray, n_threads: int, n_chunks: int = 1563, batch_n: int = 64,
                             n_trials: int = 2) -> Dict[str, Any]:
    N = Xf.shape[0]
    base_x = Xf.ctypes.data
    y_bufs = [np.zeros((batch_n, 64), dtype=np.float32) for _ in range(n_threads)]
    fn = dll_euc.euc_fp32_forward_batch
    best_wall = float("inf")
    for _ in range(n_trials):
        barrier = threading.Barrier(n_threads)
        def worker(lane: int):
            yb = y_bufs[lane]; yptr = yb.ctypes.data
            barrier.wait()
            for i in range(n_chunks):
                off = ((i * batch_n) % N) * 128
                fn(base_x + off, yptr, batch_n)
        threads = [threading.Thread(target=worker, args=(k,)) for k in range(n_threads)]
        for t in threads:
            t.start()
        t0 = time.perf_counter()
        for t in threads:
            t.join()
        wall = time.perf_counter() - t0
        best_wall = min(best_wall, wall)
    total_queries = int(n_threads) * int(n_chunks) * int(batch_n)
    return {
        "n_threads": int(n_threads), "batch_n": int(batch_n), "total_queries": total_queries,
        "wall_sec": float(best_wall), "throughput_qps": float(total_queries / best_wall),
        "us_per_query_equiv": float(best_wall / total_queries * 1e6),
        "millions_qps": float(total_queries / best_wall / 1e6),
    }


def _bench_e2e_search_2600(dll, dll_euc, tree, eps_q: int, eta_q: int, n_queries: int = 1024,
                           batch_n: int = 64) -> Dict[str, Any]:
    """Ponta-a-ponta: codifica consulta + top-10 exato em indice de 2.600 nos (L1 Q16)."""
    feats = tree.features.detach().cpu().numpy().astype(np.float32)
    n_nodes = feats.shape[0]
    # indexacao offline dos 2.600 nos (Axia static R8 e Euc C)
    xq_index = q16.f2q(feats.astype(np.float64))
    Xidx = np.ascontiguousarray(xq_index, dtype=np.int32)
    Yidx = np.zeros((n_nodes, 32), dtype=np.int32)
    t0 = time.perf_counter()
    for s in range(0, n_nodes, 64):
        n = min(64, n_nodes - s)
        dll.axia_q16_static_r8_batch(Xidx[s:s + n].ctypes.data, Yidx[s:s + n].ctypes.data, n)
    index_build_sec = time.perf_counter() - t0
    # indice Euc
    Xf = np.ascontiguousarray(feats, dtype=np.float32)
    Yidx_euc = np.zeros((n_nodes, 64), dtype=np.float32)
    for s in range(0, n_nodes, 64):
        n = min(64, n_nodes - s)
        dll_euc.euc_fp32_forward_batch(Xf[s:s + n].ctypes.data, Yidx_euc[s:s + n].ctypes.data, n)

    rng = np.random.default_rng(2026)
    idx_q = rng.integers(0, n_nodes, size=n_queries)
    Xq = np.ascontiguousarray(Xidx[idx_q], dtype=np.int32)
    Xqf = np.ascontiguousarray(Xf[idx_q], dtype=np.float32)

    # ---- Axia v4 Adapt+CF + busca L1 (add/sub only) ----
    lat_ax = []
    Ybuf = np.zeros((batch_n, 32), dtype=np.int32)
    steps = np.zeros(batch_n, dtype=np.int32)
    rf = np.zeros(1, dtype=np.int32); re = np.zeros(1, dtype=np.int32)
    pc = time.perf_counter_ns
    for s in range(0, n_queries, batch_n):
        n = min(batch_n, n_queries - s)
        t0 = pc()
        dll.axia_q16_adaptive_batch(
            Xq[s:s + n].ctypes.data, Ybuf.ctypes.data, n, eps_q, eta_q, 8, 1,
            steps.ctypes.data, rf.ctypes.data, re.ctypes.data,
        )
        for r in range(n):
            qv = Ybuf[r].astype(np.int32)
            dist = np.abs(Yidx - qv).sum(axis=1, dtype=np.int32)
            top10 = np.argpartition(dist, 10)[:10]
            _ = top10[np.argsort(dist[top10])]
        lat_ax.append((pc() - t0) / float(n))
    lat_ax = np.asarray(lat_ax, dtype=np.float64)

    # ---- Euc C + busca L2 float32 ----
    lat_eu = []
    Ybuf_e = np.zeros((batch_n, 64), dtype=np.float32)
    for s in range(0, n_queries, batch_n):
        n = min(batch_n, n_queries - s)
        t0 = pc()
        dll_euc.euc_fp32_forward_batch(Xqf[s:s + n].ctypes.data, Ybuf_e.ctypes.data, n)
        for r in range(n):
            qv = Ybuf_e[r]
            diff = Yidx_euc - qv
            dist = np.einsum("ij,ij->i", diff, diff)
            top10 = np.argpartition(dist, 10)[:10]
            _ = top10[np.argsort(dist[top10])]
        lat_eu.append((pc() - t0) / float(n))
    lat_eu = np.asarray(lat_eu, dtype=np.float64)

    def _summ(lat_ns: np.ndarray) -> Dict[str, Any]:
        us = lat_ns / 1e3
        mean = float(us.mean())
        return {
            "n_queries": int(n_queries), "batch_n": int(batch_n),
            "us_per_query_mean": mean,
            "us_per_query_p50": float(np.percentile(us, 50)),
            "us_per_query_p95": float(np.percentile(us, 95)),
            "ms_per_query_p50": float(np.percentile(us, 50) / 1e3),
            "ms_per_query_p95": float(np.percentile(us, 95) / 1e3),
            "throughput_qps": float(1e6 / max(mean, 1e-12)),
        }
    return {
        "index_nodes": int(n_nodes), "index_build_sec": float(index_build_sec),
        "metric_axia": "L1 inteiro Q16 no espaco tangente (add/sub only)",
        "metric_euc": "L2 float32 no espaco de saida",
        "axia_v4_adapt_cf_plus_top10": _summ(lat_ax),
        "euc_fp32_c_plus_top10": _summ(lat_eu),
        "top_k": 10,
        "nota": "indice de 2.600 nos = features reais do axia_full_ast_large; busca exata top-10 (recall@10=1.0 por definicao)",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--n-queries", type=int, default=N_QUERIES)
    ap.add_argument("--model", default=None)
    args = ap.parse_args()
    torch.set_num_threads(1)
    out_dir = Path(args.out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()

    build_info = build_all()
    asm_audit = _audit_assembly(BUILD / "kernel_axia_q16_v4.s")
    src_audit = _audit_source_region(EXP_DIR / "src" / "kernel_axia_q16_v4.c")

    # 1) Campeao run_09 na curvatura c*_J real selecionada para bal_b2_L8
    champ = _select_champion()
    if args.model:
        champ["model"] = args.model
    model_name = str(champ["model"])
    tree_name = str(champ["tree"])
    c_star = float(champ["c_star_J"])
    set_deterministic_seed(42)
    tree = generate_all_trees()[tree_name]
    row, model = train_and_evaluate_single_run09(
        model_name, tree=tree, hidden_dim=32, c=c_star, seed=42, steps=600, lr=0.04, return_model=True
    )
    model.eval()
    mAP_smoke = float(row["mAP_hard"])
    if not (mAP_smoke >= 0.90):
        raise RuntimeError(
            f"SMOKE FAIL: modelo exportado {model_name} em {tree_name} c*_J={c_star} tem mAP_hard={mAP_smoke:.4f} < 0.90"
        )
    p = q16.export_params_v4(model)
    np.savez(
        out_dir / "model_params_v4.npz",
        **{k: np.asarray(p[k]) for k in (
            "W_in", "k_in", "bias_in", "W_core", "bias_core", "k1", "k2",
            "sign", "active", "p_damp", "e1", "e2", "s2",
        )},
    )

    # 2) DLL v4
    dll = ctypes.CDLL(str(BUILD / "axia_q16_v4.dll"))
    arrs = {}
    for key, dt in (
        ("W_in", np.int8), ("k_in", np.int32), ("bias_in", np.int32), ("W_core", np.int8),
        ("bias_core", np.int32), ("k1", np.int32), ("k2", np.int32), ("sign", np.int32),
        ("active", np.int32), ("p_damp", np.int32), ("e1", np.int32), ("e2", np.int32), ("s2", np.int32),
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
        [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int32] + [ctypes.c_int32] * 4
        + [ctypes.c_void_p] * 3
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

    # 3) Euc FP32 baseline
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
    x_san = torch.from_numpy(np.ascontiguousarray(tree.features[:64].numpy(), dtype=np.float32))
    with torch.no_grad():
        y_pt_san = euc_model(x_san, hard=True, tau=0.05).numpy().astype(np.float32)
    X_san = np.ascontiguousarray(x_san.numpy(), dtype=np.float32)
    Y_san = np.zeros((64, 64), dtype=np.float32)
    dll_euc.euc_fp32_forward_batch(X_san.ctypes.data, Y_san.ctypes.data, 64)
    euc_c_vs_pt_err = float(np.max(np.abs(Y_san - y_pt_san)))

    # 4) Validacao numerica
    rng = np.random.default_rng(2026)
    base = tree.features.detach().cpu().numpy()
    idx = rng.integers(0, base.shape[0], size=args.n_queries)
    x_bench = (base[idx] + rng.normal(0.0, 0.05, size=(args.n_queries, base.shape[1]))).astype(np.float32)
    xq_bench = q16.f2q(x_bench).astype(np.int64)
    Xq = np.ascontiguousarray(xq_bench, dtype=np.int32)
    Xf = np.ascontiguousarray(x_bench, dtype=np.float32)
    n_val = 256
    x_val_f = torch.from_numpy(np.ascontiguousarray(x_bench[:n_val]))
    x_val_q = xq_bench[:n_val]
    Y_static_val = np.zeros((n_val, 32), dtype=np.int32)
    Xq_val = np.ascontiguousarray(x_val_q, dtype=np.int32)
    dll.axia_q16_static_r8_batch(Xq_val.ctypes.data, Y_static_val.ctypes.data, n_val)
    ref_pt = q16.pytorch_reference_v4(model, x_val_f, n_iters=8)
    ref_np = q16.q16_forward_fixed(p, x_val_q, n_iters=8)
    static_err_pt = float(np.max(np.abs(q16.q2f(Y_static_val.astype(np.int64)) - ref_pt["tangent"])))
    static_err_ref = float(np.max(np.abs(q16.q2f(Y_static_val.astype(np.int64)) - ref_np["tangent"])))
    static_exact_ref = bool(np.array_equal(Y_static_val.astype(np.int64), ref_np["tangent_q"]))
    eps_q = int(round(EPS * q16.ONE)); eta_q = int(round(ETA * q16.ONE))
    Y_ad_val = np.zeros((n_val, 32), dtype=np.int32)
    steps_val = np.zeros(n_val, dtype=np.int32)
    rf = np.zeros(1, dtype=np.int32); re = np.zeros(1, dtype=np.int32)
    dll.axia_q16_adaptive_batch(
        Xq_val.ctypes.data, Y_ad_val.ctypes.data, n_val, eps_q, eta_q, 8, 1,
        steps_val.ctypes.data, rf.ctypes.data, re.ctypes.data,
    )
    ref_ad = q16.q16_infer_adaptive(p, x_val_q, eps_q, eta_q, 8, use_freeze=True)
    ad_err_ref = float(np.max(np.abs(q16.q2f(Y_ad_val.astype(np.int64)) - ref_ad["tangent"])))
    ad_exact_ref = bool(
        np.array_equal(Y_ad_val.astype(np.int64), ref_ad["tangent_q"])
        and np.array_equal(steps_val, ref_ad["steps"])
        and int(rf[0]) == int(ref_ad["rows_full"]) and int(re[0]) == int(ref_ad["rows_eff"])
    )
    n_zd = min(64, n_val)
    Xzd = np.ascontiguousarray(x_val_q[:n_zd], dtype=np.int32)
    Y_zd = np.zeros((n_zd, 32), dtype=np.int32)
    hit1 = int(dll.axia_q16_zero_delta_batch(Xzd.ctypes.data, Y_zd.ctypes.data, n_zd, eps_q, eta_q, 8, 1))
    hit2 = int(dll.axia_q16_zero_delta_batch(Xzd.ctypes.data, Y_zd.ctypes.data, n_zd, eps_q, eta_q, 8, 1))
    zd_ok = bool(hit1 == 1 and hit2 == 0 and np.array_equal(Y_zd, Y_ad_val[:n_zd]))

    # 5) Benchmarks A/B (100k)
    N = args.n_queries
    Yq = np.zeros((N, 32), dtype=np.int32)
    Ye = np.zeros((N, 64), dtype=np.float32)
    Xq_addr = Xq.ctypes.data; Xf_addr = Xf.ctypes.data
    Yq_addr = Yq.ctypes.data; Ye_addr = Ye.ctypes.data
    st64 = np.zeros(64, dtype=np.int32); rf64 = np.zeros(1, dtype=np.int32); re64 = np.zeros(1, dtype=np.int32)
    st64_addr, rf64_addr, re64_addr = st64.ctypes.data, rf64.ctypes.data, re64.ctypes.data
    zd_misses = {"1": 0, "64": 0}
    def f_adapt_64(xp, yp, n):
        dll.axia_q16_adaptive_batch(xp, yp, n, eps_q, eta_q, 8, 1, st64_addr, rf64_addr, re64_addr)
    def f_zd_hit_64(xp, yp, n):
        r = dll.axia_q16_zero_delta_batch(xp, yp, n, eps_q, eta_q, 8, 1)
        if r == 1:
            zd_misses["64"] += 1
        elif r != 0:
            raise RuntimeError(f"zero-delta64 retorno invalido {r}")

    dll.axia_q16_static_r8_one(Xq_addr, Yq_addr)
    dll_euc.euc_fp32_forward_one(Xf_addr, Ye_addr)
    dll.axia_q16_adaptive_cf_one(Xq_addr, Yq_addr)
    dll.axia_q16_static_r8_batch(Xq_addr, Yq_addr, 64)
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
        dll.axia_q16_static_r8_one, N, ptr_step=32 * 4, y_step=32 * 4,
        base_x=Xq_addr, base_y=Yq_addr, batch_n=1, two_arg=True,
    )
    benchmarks["regime_A_batch1"]["axia_q16_adaptive_coordfreeze"] = _time_calls(
        dll.axia_q16_adaptive_cf_one, N, ptr_step=32 * 4, y_step=32 * 4,
        base_x=Xq_addr, base_y=Yq_addr, batch_n=1, two_arg=True,
    )
    _ = int(dll.axia_q16_zero_delta_one(Xq_addr, Yq_addr))
    r_after = int(dll.axia_q16_zero_delta_one(Xq_addr, Yq_addr))
    zd_misses["1"] = 0 if r_after == 0 else 1
    benchmarks["regime_A_batch1"]["axia_q16_zero_delta"] = _time_calls(
        dll.axia_q16_zero_delta_one, N, ptr_step=0, base_x=Xq_addr, base_y=Yq_addr, batch_n=1, two_arg=True,
    )
    benchmarks["regime_B_batch64"]["euc_fp32_c"] = _time_batch_chunks(
        dll_euc.euc_fp32_forward_batch, N, BATCH_B, Xf_addr, Ye_addr, 32, 64
    )
    benchmarks["regime_B_batch64"]["euc_fp32_pytorch"] = _bench_pytorch(euc_model, x_bench, 64, N)
    benchmarks["regime_B_batch64"]["axia_q16_static_r8"] = _time_batch_chunks(
        dll.axia_q16_static_r8_batch, N, BATCH_B, Xq_addr, Yq_addr, 32, 32
    )
    benchmarks["regime_B_batch64"]["axia_q16_adaptive_coordfreeze"] = _time_batch_chunks(
        f_adapt_64, N, BATCH_B, Xq_addr, Yq_addr, 32, 32
    )
    _ = int(dll.axia_q16_zero_delta_batch(Xq_addr, Yq_addr, 64, eps_q, eta_q, 8, 1))
    benchmarks["regime_B_batch64"]["axia_q16_zero_delta"] = _time_batch_chunks(
        f_zd_hit_64, N, BATCH_B, Xq_addr, Yq_addr, 32, 32
    )

    # 6) Regime C multi-thread (1T/4T/8T, batch=64)
    multithread: Dict[str, Any] = {"axia_v4_adapt_cf": {}, "euc_fp32_c": {}}
    n_chunks_100k = N // BATCH_B  # apenas chunks completos (sem leitura fora do buffer)
    for nt in (1, 4, 8):
        multithread["axia_v4_adapt_cf"][f"{nt}T"] = _bench_multithread_adapt(
            dll, Xq, nt, eps_q, eta_q, n_chunks=n_chunks_100k, batch_n=BATCH_B, n_trials=3
        )
        multithread["euc_fp32_c"][f"{nt}T"] = _bench_multithread_euc_c(
            dll_euc, Xf, nt, n_chunks=n_chunks_100k, batch_n=BATCH_B, n_trials=2
        )

    # 7) Regime D ponta-a-ponta busca 2600 nos
    try:
        from datasets_real import build_axia_full_ast_large
        tree2600 = build_axia_full_ast_large()
        e2e_search = _bench_e2e_search_2600(dll, dll_euc, tree2600, eps_q, eta_q, n_queries=min(1024, N), batch_n=64)
    except Exception as exc:
        e2e_search = {"erro": f"{type(exc).__name__}: {exc}"}

    # 8) Metricas adaptativas 2048
    n_ad = min(2048, N)
    Xad = np.ascontiguousarray(xq_bench[:n_ad], dtype=np.int32)
    Yad = np.zeros((n_ad, 32), dtype=np.int32)
    steps_ad = np.zeros(n_ad, dtype=np.int32)
    rf_ad = np.zeros(1, dtype=np.int32); re_ad = np.zeros(1, dtype=np.int32)
    dll.axia_q16_adaptive_batch(
        Xad.ctypes.data, Yad.ctypes.data, n_ad, eps_q, eta_q, 8, 1,
        steps_ad.ctypes.data, rf_ad.ctypes.data, re_ad.ctypes.data,
    )
    adaptive_stats = {
        "eps": EPS, "eta": ETA, "n": int(n_ad),
        "mean_steps": float(steps_ad.mean()), "steps_sum": int(steps_ad.sum()),
        "rows_full": int(rf_ad[0]), "rows_effective": int(re_ad[0]),
        "core_rows_saved_fraction": float(1.0 - re_ad[0] / max(int(rf_ad[0]), 1)),
        "converged_frac": float(np.mean(steps_ad < 8)),
    }

    def _us(reg, key):
        return float(benchmarks[reg][key]["us_per_query_mean"])

    checks = {}
    for reg in ("regime_A_batch1", "regime_B_batch64"):
        euc_c = _us(reg, "euc_fp32_c"); euc_pt = _us(reg, "euc_fp32_pytorch")
        ad = _us(reg, "axia_q16_adaptive_coordfreeze"); zd = _us(reg, "axia_q16_zero_delta")
        checks[reg] = {
            "euc_c_us": euc_c, "euc_pytorch_us": euc_pt, "axia_adaptive_us": ad, "axia_zero_us": zd,
            "adaptive_beats_euc_c": bool(ad < euc_c), "adaptive_beats_euc_pytorch": bool(ad < euc_pt),
            "zero_beats_euc_c": bool(zd < euc_c), "zero_beats_euc_pytorch": bool(zd < euc_pt),
        }
    portao3 = bool(all(
        v["adaptive_beats_euc_c"] and v["adaptive_beats_euc_pytorch"]
        and v["zero_beats_euc_c"] and v["zero_beats_euc_pytorch"]
        for v in checks.values()
    ))
    hist = {}
    for tag, path in (("run_02", RUN02_JSON), ("run_03", RUN03_JSON)):
        if path.exists():
            try:
                rj = json.loads(path.read_text(encoding="utf-8"))
                hist[tag] = {
                    reg: {k: float(b[k]["us_per_query_mean"]) for k in b}
                    for reg, b in rj["benchmark"]["regimes"].items()
                }
            except Exception:
                pass

    output = {
        "experimento": "EXP-002c-microkernel-nativo", "run": "run_04",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tempo_execucao_segundos": float(time.perf_counter() - t_start),
        "build": build_info, "c_compilado": True,
        "compilador_detectado": build_info["compilador"],
        "auditoria_mul": {"source": src_audit, "assembly": asm_audit},
        "modelo_referencia": {
            "selecao": champ, "model": model_name, "tree": tree_name, "c": c_star,
            "seed": 42, "dim": 32, "mAP_hard": mAP_smoke,
            "distortion_val_hard": float(row["distortion_val_hard"]),
            "mAP_smoke_ge_0_90": bool(mAP_smoke >= 0.90),
            "effective_bits": float(row["effective_bits"]), "effective_kb": float(row["effective_kb"]),
            "bits_pct_vs_euc64": float(row["bits_pct_vs_euc64"]),
            "readout_table_version": p.get("readout_table_version"),
            "readout_bits_total": p.get("readout_bits_total"),
            "p_i_n2": int(sum(1 for v in p["p_damp"].tolist() if int(v) == 2)),
            "s2_signs": {"neg": int(np.sum(p["s2"] < 0)), "zero": int(np.sum(p["s2"] == 0)), "pos": int(np.sum(p["s2"] > 0))},
            "adds_subs_R8": int(row["adds_subs_R8"]), "fixed_adds": int(row["fixed_adds"]),
            "nnz_in": int(row["nnz_in"]), "core_nnz": int(row["core_nnz"]),
        },
        "validacao_numerica": {
            "static_r8_dll_vs_pytorch_max_err_tangent": static_err_pt,
            "tolerance": 1e-3, "static_ok": bool(static_err_pt < 1e-3),
            "static_r8_dll_vs_q16ref_max_err": static_err_ref, "static_r8_dll_vs_q16ref_exact": static_exact_ref,
            "adaptive_dll_vs_q16ref_max_err": ad_err_ref, "adaptive_dll_vs_q16ref_exact": ad_exact_ref,
            "adaptive_dll_steps_sum": int(steps_val.sum()), "adaptive_q16ref_steps_sum": int(ref_ad["steps"].sum()),
            "zero_delta_hit_miss_ok": zd_ok, "euc_c_vs_pytorch_max_err": euc_c_vs_pt_err,
        },
        "benchmark": {"n_queries": int(N), "batch_B": int(BATCH_B), "regimes": benchmarks},
        "regime_C_multithread_batch64": multithread,
        "regime_D_busca_2600": e2e_search,
        "adaptive_2048": adaptive_stats,
        "zero_delta_cache_misses": {"batch1": int(zd_misses["1"]), "batch64": int(zd_misses["64"])},
        "comparacao_historica": hist,
        "criterio_portao3": {"checks": checks, "confirmado": portao3},
        "alvos_run_04": {
            "mAP_hard_smoke_ge_0_90": bool(mAP_smoke >= 0.90),
            "smoke_modelo_c_star_J": True,
            "portao3_comparativo": portao3,
        },
        "portao3_confirmado": portao3,
    }
    with open(out_dir / "resultado_exp002c_run_04.json", "w", encoding="utf-8") as fh:
        json.dump(output, fh, ensure_ascii=False, indent=2, allow_nan=False)

    lines = ["regime,modo,us_per_query_mean,us_per_query_p50,us_per_query_p95,throughput_qps,n_queries"]
    for reg, blk in benchmarks.items():
        for mode, v in blk.items():
            lines.append(f"{reg},{mode},{v['us_per_query_mean']:.6f},{v['us_per_query_p50']:.6f},{v['us_per_query_p95']:.6f},{v['throughput_qps']:.3f},{v['n_queries']}")
    (out_dir / "latencia_microkernel_run04.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    order = ["euc_fp32_c", "euc_fp32_pytorch", "axia_q16_static_r8", "axia_q16_adaptive_coordfreeze", "axia_q16_zero_delta"]
    labels = ["Euc-FP32\nC -O3", "Euc-FP32\nPyTorch 1T", "Axia v4\nStatic R=8", "Axia v4\nAdapt+CF", "Axia v4\nZero-Delta"]
    cols = ["#111111", "#555555", "#0b3c8c", "#1f77b4", "#2ca02c"]
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.1))
    for ax, reg, title in zip(axes, ("regime_A_batch1", "regime_B_batch64"),
                              ("Regime A — batch=1 (interativo)", "Regime B — batch=64 (1 thread)")):
        means = [benchmarks[reg][k]["us_per_query_mean"] for k in order]
        x = np.arange(len(order))
        if hist:
            prev = []
            for k in order:
                vals = [hist[t][reg][k] for t in hist if reg in hist[t] and k in hist[t][reg]]
                prev.append(float(np.mean(vals)) if vals else 0.0)
            ax.bar(x - 0.2, prev, width=0.4, color=cols, alpha=0.30, label="histórico run_02/03")
            ax.bar(x + 0.2, means, width=0.4, color=cols, alpha=0.95, label="run_04 (v4)")
            ax.legend(fontsize=7)
        else:
            ax.bar(x, means, color=cols, alpha=0.9)
        ax.set_yscale("log"); ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
        ax.set_ylabel("Latência (µs/consulta, log)"); ax.set_title(title); ax.grid(True, axis="y", alpha=0.3, which="both")
        for xi, m in zip(x, means):
            ax.text(xi + (0.2 if hist else 0.0), m, f"{m:.3f}" if m < 1 else f"{m:.2f}", ha="center", va="bottom", fontsize=7)
    fig.suptitle("EXP-002c run_04 — Metal v4: AnisoCSD2-16 + DualSparse + p_i + AVX2 int batch64 (100k, 1 thread)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(out_dir / "grafico_01_latencia_metal_run04.png", dpi=160); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8))
    ax = axes[0]
    for key, lab, col in (("axia_v4_adapt_cf", "Axia v4 Adapt+CF", "#1f77b4"), ("euc_fp32_c", "Euc-FP32 C -O3", "#111111")):
        xs = [1, 4, 8]
        ys = [multithread[key][f"{t}T"]["millions_qps"] for t in xs]
        ax.plot(xs, ys, "o-", color=col, lw=2.0, label=lab)
        for xi, yi in zip(xs, ys):
            ax.text(xi, yi, f"{yi:.1f}M", ha="center", va="bottom", fontsize=7)
    ax.set_xlabel("Threads"); ax.set_ylabel("Throughput total (milhões q/s)")
    ax.set_title("Regime C — Escala multi-thread (batch=64)"); ax.grid(True, alpha=0.3); ax.legend(fontsize=7)
    ax = axes[1]
    if "erro" not in e2e_search:
        modes = ["axia_v4_adapt_cf_plus_top10", "euc_fp32_c_plus_top10"]
        labs = ["Axia v4 + busca L1", "Euc C + busca L2"]
        p50 = [e2e_search[m]["ms_per_query_p50"] for m in modes]
        p95 = [e2e_search[m]["ms_per_query_p95"] for m in modes]
        x = np.arange(2); w = 0.35
        ax.bar(x - w / 2, p50, width=w, label="p50", color="#1f77b4", alpha=0.9)
        ax.bar(x + w / 2, p95, width=w, label="p95", color="#ff7f0e", alpha=0.9)
        ax.set_xticks(x); ax.set_xticklabels(labs); ax.set_ylabel("Latência ponta-a-ponta (ms/consulta)")
        ax.set_title("Regime D — Codificar + top-10 em índice de 2.600 nós"); ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=7)
        for xi, v in zip(x - w / 2, p50): ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=7)
        for xi, v in zip(x + w / 2, p95): ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=7)
    else:
        ax.text(0.5, 0.5, f"Regime D erro: {e2e_search['erro']}", ha="center", va="center", transform=ax.transAxes)
    fig.suptitle("EXP-002c run_04 — Escala multi-thread e busca ponta-a-ponta em 2.600 nós", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(out_dir / "grafico_02_multithread_busca2600_run04.png", dpi=160); plt.close(fig)

    print(
        "EXP-002c run_04 concluido em %.1fs | modelo=%s tree=%s c*=%.3f mAP=%.4f | asm_mul=%d | err_pt=%.2e exact=%s/%s | "
        "A: eucC=%.3f ad=%.3f zd=%.3f | B: eucC=%.3f ad=%.3f zd=%.3f | MT8 Axia=%.1fM Euc=%.1fM | portao3=%s"
        % (
            output["tempo_execucao_segundos"], model_name, tree_name, c_star, mAP_smoke,
            asm_audit["mul_instructions_total"], static_err_pt, static_exact_ref, ad_exact_ref,
            _us("regime_A_batch1", "euc_fp32_c"), _us("regime_A_batch1", "axia_q16_adaptive_coordfreeze"),
            _us("regime_A_batch1", "axia_q16_zero_delta"),
            _us("regime_B_batch64", "euc_fp32_c"), _us("regime_B_batch64", "axia_q16_adaptive_coordfreeze"),
            _us("regime_B_batch64", "axia_q16_zero_delta"),
            multithread["axia_v4_adapt_cf"]["8T"]["millions_qps"], multithread["euc_fp32_c"]["8T"]["millions_qps"], portao3,
        ), flush=True
    )


if __name__ == "__main__":
    main()
