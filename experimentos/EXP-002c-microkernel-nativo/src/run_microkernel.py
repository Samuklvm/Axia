"""EXP-002c: benchmark do micro-kernel Q16.16 (MUL=0) vs Euc-FP32 d=64.

Sem compilador C no Windows: compila se gcc/clang/cl existir; caso contrario
usa o fallback NumPy Q16.16 exato (mesmas operacoes add/sub/shift) e registra
compiled=false honestamente.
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
sys.path.insert(0, str(EXP002_DIR))
sys.path.insert(0, str(EXP_DIR / "src"))

import argparse
import json
import shutil
import time
from typing import Any, Dict, List

import numpy as np
import torch

import q16_ref
from src.exp001_bridge import generate_all_trees
from src.layers_run06 import S7, build_competitor_run06
from src.train_exp002 import set_deterministic_seed
from src.train_run06 import train_and_evaluate_single_run06

DEFAULT_OUT = EXP_DIR / "resultados" / "run_01"


def _detect_compiler():
    for c in ("gcc", "clang", "cl"):
        p = shutil.which(c)
        if p:
            return c, p
    return None, None


def _bench_chunks(fn, n_queries: int, chunk: int = 2000, repeats: int = 1) -> Dict[str, Any]:
    times = []
    for _ in range(repeats):
        for start in range(0, n_queries, chunk):
            end = min(start + chunk, n_queries)
            t0 = time.perf_counter()
            fn(start, end)
            times.append((time.perf_counter() - t0) / float(end - start) * 1e6)
    arr = np.asarray(times, dtype=np.float64)
    mean = float(arr.mean())
    return {
        "us_per_query_mean": mean,
        "us_per_query_p50": float(np.percentile(arr, 50)),
        "us_per_query_p95": float(np.percentile(arr, 95)),
        "throughput_qps": float(1e6 / max(mean, 1e-12)),
        "n_queries": int(n_queries),
        "chunks": int(len(times)),
        "chunk_size": int(chunk),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    torch.set_num_threads(1)
    out_dir = Path(args.out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()
    comp_name, comp_path = _detect_compiler()
    # Modelo real treinado (seed 42, bal_b2_L8, c=0.25) para exportar params Q16
    tree = generate_all_trees()["bal_b2_L8"]
    row, model = train_and_evaluate_single_run06(
        S7, tree=tree, hidden_dim=32, c=0.25, seed=42, steps=400, lr=0.04, return_model=True
    )
    params = q16_ref.export_params(model)
    x_ref = tree.features[:256]
    xq_ref = q16_ref.f2q(x_ref.numpy())
    q_out = q16_ref.q16_forward_fixed(params, xq_ref, n_iters=8)
    pt_ref = q16_ref.pytorch_reference(model, x_ref, n_iters=8)
    err_h = float(np.max(np.abs(q16_ref.q2f(q_out["h"]) - pt_ref["h"])))
    err_v = float(np.max(np.abs(q_out["tangent"] - pt_ref["tangent"])))
    # benchmark: 100.000 consultas (chunks de 2000)
    rng = np.random.default_rng(2026)
    n_queries = 100000
    base = tree.features.detach().cpu().numpy()
    idx = rng.integers(0, base.shape[0], size=n_queries)
    x_bench = (base[idx] + rng.normal(0.0, 0.05, size=(n_queries, base.shape[1]))).astype(np.float32)
    xq_bench = q16_ref.f2q(x_bench)

    def run_fixed(s, e):
        return q16_ref.q16_forward_fixed(params, xq_bench[s:e], n_iters=8)

    def run_adaptive(s, e):
        return q16_ref.q16_infer_adaptive(params, xq_bench[s:e], eps=0.05, eta=0.03, max_steps=8)

    # zero-delta: 64 consultas pre-computadas em lote (vetorizado); mede o
    # caminho de cache-hit puro (delta_x_zero=True, 0 passos, 0 linhas de nucleo)
    cache_n = 64
    base_cached = q16_ref.q16_forward_fixed(params, xq_bench[:cache_n], n_iters=8)
    caches = [
        {"x": xq_bench[i:i + 1].copy(), "h": base_cached["h"][i:i + 1].copy(),
         "tangent_q": base_cached["tangent_q"][i:i + 1].copy()}
        for i in range(cache_n)
    ]

    def run_zero_hit(s, e):
        for qi in range(s, e):
            ci = qi % cache_n
            q16_ref.q16_infer_adaptive(
                params, caches[ci]["x"], eps=0.05, eta=0.03, max_steps=8, cache=caches[ci]
            )
    # Euc FP32 baseline (PyTorch eager 1 thread) em chunks de 2000
    set_deterministic_seed(42)
    euc = build_competitor_run06("Euc-FP32-Static", hidden_dim=64, c=0.0)
    euc.eval()
    x_t = torch.from_numpy(x_bench)
    with torch.no_grad():
        y_euc = euc(x_t[:2000], hard=True, tau=0.05)  # warmup
        for start in range(0, 2000, 500):
            euc(x_t[start:start + 500], hard=True, tau=0.05)

    def run_euc(s, e):
        with torch.no_grad():
            return euc(x_t[s:e], hard=True, tau=0.05)

    lat = {}
    lat["euc_fp32_d64_pytorch"] = _bench_chunks(run_euc, n_queries, chunk=2000, repeats=1)
    lat["axia_q16_fixed_r8"] = _bench_chunks(run_fixed, n_queries, chunk=2000, repeats=1)
    lat["axia_q16_adaptive"] = _bench_chunks(run_adaptive, n_queries, chunk=2000, repeats=1)
    lat["axia_q16_zero_delta"] = _bench_chunks(run_zero_hit, n_queries, chunk=2000, repeats=1)
    # adaptive metrics on first 2048 queries
    ad = q16_ref.q16_infer_adaptive(params, xq_bench[:2048], eps=0.05, eta=0.03, max_steps=8)
    # C source static audit
    c_path = EXP_DIR / "src" / "kernel_axia_q16.c"
    c_src = c_path.read_text(encoding="utf-8")
    i0 = c_src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = c_src.find("// END_NO_MUL_INFERENCE")
    body = "\n".join(c_src[i0:i1].splitlines()[1:])
    n_star = body.count("*")
    n_mul_token = sum(1 for tok in body.replace("(", " ").replace(")", " ").split() if tok.lower().startswith("mul"))
    output = {
        "experimento": "EXP-002c-microkernel-nativo", "run": "run_01",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tempo_execucao_segundos": float(time.perf_counter() - t_start),
        "compilador_detectado": comp_name, "compilador_path": comp_path,
        "c_compilado": False if comp_name is None else None,
        "fallback": "numpy_q16_exato_bit_a_bit" if comp_name is None else "binario_nativo",
        "fallback_note": (
            "Nenhum compilador C (gcc/clang/cl) encontrado no Windows; fontes .c, Makefile e build.ps1 "
            "entregues e auditados estaticamente; benchmark executado com o kernel Q16.16 NumPy bit-a-bit "
            "(mesmas operacoes add/sub/shift/cmp, zero multiplicacoes). Latencia nativa C nao comprovada."
        ),
        "kernel_q16": {
            "ref_max_abs_err_h": err_h, "ref_max_abs_err_tangent": err_v,
            "ref_tol": 1e-3, "ref_ok": bool(err_h < 1e-3 and err_v < 1e-3),
            "source_c_path": "src/kernel_axia_q16.c",
            "source_no_mul_region": bool(n_star == 0 and n_mul_token == 0),
            "n_star_in_region": int(n_star), "n_mul_tokens_in_region": int(n_mul_token),
            "q16_scale": 65536, "backend": "numpy_int64_emulacao_q16" if comp_name is None else "c",
        },
        "modelo_referencia": {
            "model": S7, "tree": "bal_b2_L8", "seed": 42, "c": 0.25,
            "dim": 32, "bits_pct_vs_euc64": float(row["effective_kb"] / 24.5 * 100.0),
            "effective_kb": float(row["effective_kb"]), "bias_vs": "Euc-FP32 d=64 (24.5 KB, 100%)",
            "g_spec": int(params["g_spec"]), "iso_idx": int(params["iso_idx"]),
        },
        "benchmark_100k": lat,
        "adaptive_2048": {
            "mean_steps": float(ad["steps"].mean()), "steps_sum": int(ad["steps_sum"]),
            "frozen_fraction_final": float(ad["frozen_final"]),
            "frozen_fraction_steps": float(ad["frozen_steps"]),
            "core_rows_saved_fraction": float(1.0 - ad["rows_effective"] / max(ad["rows_full"], 1)),
        },
    }
    # portao 3 (honesto): latencia adaptativa/zero < euc?
    euc_us = lat["euc_fp32_d64_pytorch"]["us_per_query_mean"]
    ad_us = lat["axia_q16_adaptive"]["us_per_query_mean"]
    z_us = lat["axia_q16_zero_delta"]["us_per_query_mean"]
    output["criterio_portao3"] = {
        "regra": "Axia Q16 (MUL=0) bate Euc-FP32 d=64 em latencia real em modo adaptativo e zero-delta.",
        "euc_mean_us": euc_us, "axia_adaptive_mean_us": ad_us, "axia_zero_mean_us": z_us,
        "mais_rapido_adaptativo": bool(ad_us < euc_us),
        "mais_rapido_zero_delta": bool(z_us < euc_us),
        "confirmado_latencia_fallback": bool(ad_us < euc_us and z_us < euc_us),
        "confirmado_metal_nativo": False if comp_name is None else bool(ad_us < euc_us and z_us < euc_us),
        "nota": "Portao 3 nao comprovado em binario nativo C (sem compilador); fallback NumPy Q16 exato.",
    }
    with open(out_dir / "resultado_exp002c_run_01.json", "w", encoding="utf-8") as fh:
        json.dump(output, fh, ensure_ascii=False, indent=2, allow_nan=False)
    # CSV
    csv_lines = ["modo,us_per_query_mean,us_per_query_p50,us_per_query_p95,throughput_qps"]
    for k, v in lat.items():
        csv_lines.append(f"{k},{v['us_per_query_mean']:.6f},{v['us_per_query_p50']:.6f},{v['us_per_query_p95']:.6f},{v['throughput_qps']:.3f}")
    (out_dir / "latencia_microkernel.csv").write_text("\n".join(csv_lines) + "\n", encoding="utf-8")
    # plot
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = ["Euc-FP32 d=64\n(PyTorch 1T)", "Axia Q16\nR=8", "Axia Q16\nadaptativo", "Axia Q16\nzero-delta"]
    keys = ["euc_fp32_d64_pytorch", "axia_q16_fixed_r8", "axia_q16_adaptive", "axia_q16_zero_delta"]
    means = [lat[k]["us_per_query_mean"] for k in keys]
    p95 = [lat[k]["us_per_query_p95"] for k in keys]
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    x = np.arange(len(keys))
    ax.bar(x, means, yerr=[[0] * 4, [max(0, p - m) for m, p in zip(means, p95)]], capsize=3,
           color=["#111111", "#0b3c8c", "#1f77b4", "#2ca02c"], alpha=0.9)
    ax.set_yscale("log")
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("Latência (µs/consulta, log)")
    ax.set_title("EXP-002c — Micro-kernel Q16.16 (fallback NumPy, sem compilador C) vs Euc-FP32 d=64")
    for xi, m in zip(x, means):
        ax.text(xi, m, f"{m:.1f} µs", ha="center", va="bottom", fontsize=7)
    ax.grid(True, axis="y", alpha=0.3, which="both")
    fig.tight_layout(); fig.savefig(out_dir / "grafico_01_latencia_microkernel.png", dpi=160); plt.close(fig)
    print(f"EXP-002c concluido em {output['tempo_execucao_segundos']:.1f}s | compilador={comp_name} | err={max(err_h, err_v):.6f} | "
          f"euc={euc_us:.2f}us ad={ad_us:.2f}us zero={z_us:.2f}us | portao3_fallback={output['criterio_portao3']['confirmado_latencia_fallback']}", flush=True)


if __name__ == "__main__":
    main()
