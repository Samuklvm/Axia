"""EXP-002c run_06: escala multi-thread NATIVA sem GIL (Win32 CreateThread) e
busca top-10 L1 em lote AVX2 sobre 2.600 nós (0 MUL).

Benchmarks:
  - codificação adaptativa+CF (axia_q16_adaptive_mt): 1T/4T/6T/8T/12T, 1M
    consultas, 5 trials;
  - busca top-10 L1 em lote (axia_q16_topk_l1_batch_avx2): 1T/4T/6T/8T/12T,
    131.072 consultas sobre índice real de 2.600 nós, 3 trials;
  - comparação com run_05 e Euc-C (arquivados e re-validados).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP002_DIR = REPO_ROOT / "experimentos" / "EXP-002-atrator-hiperbolico-laco"
EXP002B_SRC = REPO_ROOT / "experimentos" / "EXP-002b-mundo-real-ast-dag" / "src"
for _p in (str(EXP002_DIR), str(EXP_DIR / "src"), str(EXP002B_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from axia_v6_runtime import (
    AxiaQ16V6, EPS_Q, ETA_Q, build_v6, f2q, raw_l1_topk_reference,
)
from build_native_v6 import BUILD
from src.exp001_bridge import generate_all_trees

DEFAULT_OUT = EXP_DIR / "resultados" / "run_06"
RUN05_JSON = EXP_DIR / "resultados" / "run_05" / "resultado_exp002c_run_05.json"
MUL_ASM_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|mulss\w*|mulsd\w*|vmul\w*)\b", re.I)
THREADS = [1, 4, 6, 8, 12]


def _audit_assembly(asm_path: Path) -> Dict[str, Any]:
    lines = asm_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    bad = [ln.strip() for ln in lines if MUL_ASM_RE.match(ln.split("#")[0])]
    joined = "\n".join(lines)
    return {
        "asm_lines": len(lines),
        "mul_instructions_total": len(bad),
        "mul_examples": bad[:10],
        "zero_mul_assembly": len(bad) == 0,
        "functions_present": {
            "axia_q16_adaptive_mt": bool(re.search(r"^axia_q16_adaptive_mt:", joined, re.M)),
            "axia_q16_topk_l1_batch_avx2": bool(re.search(r"^axia_q16_topk_l1_batch_avx2:", joined, re.M)),
            "axia_q16_topk_l1_avx2": bool(re.search(r"^axia_q16_topk_l1_avx2:", joined, re.M)),
            "axia_q16_adaptive_batch": bool(re.search(r"^axia_q16_adaptive_batch:", joined, re.M)),
        },
        "avx2_int_instructions": {
            k: joined.count(k) for k in ("vpaddd", "vpsubd", "vpabsd", "vpsravd", "vpsllvd", "vpsignd")
        },
    }


def _hash_arr(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a).view(np.uint8)).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--n-encoding", type=int, default=1_000_000)
    ap.add_argument("--enc-trials", type=int, default=5)
    ap.add_argument("--n-search", type=int, default=131_072)
    ap.add_argument("--search-trials", type=int, default=3)
    args = ap.parse_args()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()

    build_info = build_v6()
    asm_audit = _audit_assembly(BUILD / "kernel_axia_q16_v6.s")
    src_text = (EXP_DIR / "src" / "kernel_axia_q16_v6.c").read_text(encoding="utf-8")
    src_audit = {
        "native_win32_create_thread": "CreateThread" in src_text,
        "native_win32_wait_multiple": "WaitForMultipleObjects" in src_text,
        "cache_line_64_aligned": "aligned(64)" in src_text and "AxMtCtx" in src_text,
        "max_threads": 16,
    }

    rt = AxiaQ16V6()
    rng = np.random.default_rng(2026)

    # ------------------------------------------------------------------
    # 1) Validação de exatidão MT (codificação) + benchmark 1M
    # ------------------------------------------------------------------
    print("[run06] gerando 1M consultas Q16...", flush=True)
    tree = generate_all_trees()["bal_b2_L8"]
    base = tree.features.detach().cpu().numpy()
    N = int(args.n_encoding)
    idx = rng.integers(0, base.shape[0], size=N)
    x_bench = (base[idx] + rng.normal(0.0, 0.05, size=(N, base.shape[1]))).astype(np.float32)
    Xq = np.ascontiguousarray(f2q(x_bench), dtype=np.int32)
    del x_bench, idx
    # validação exata em subconjunto contra single-thread + q16_ref não é necessário aqui
    # (test_exp002c_run06 cobre q16_ref bit-exato); validação MT vs 1T em todo o buffer:
    Y0, st0, tot0, rf0, re0 = rt.adaptive_batch(Xq, EPS_Q, ETA_Q, 8, 1)
    ref_y_hash = _hash_arr(Y0); ref_st_hash = _hash_arr(st0)
    del Y0, st0
    enc_results: Dict[str, Any] = {}
    for nt in THREADS:
        Y = np.zeros((N, 32), dtype=np.int32)
        steps = np.zeros(N, dtype=np.int32)
        rf = np.zeros(1, dtype=np.int32); re_ = np.zeros(1, dtype=np.int32)
        # warmup (páginas + thread pool do SO) fora do tempo
        _ = rt.dll.axia_q16_adaptive_mt(Xq.ctypes.data, Y.ctypes.data, N, EPS_Q, ETA_Q, 8, 1,
                                        int(nt), steps.ctypes.data, rf.ctypes.data, re_.ctypes.data)
        walls = []
        total_ret = 0
        for _ in range(int(args.enc_trials)):
            t0 = time.perf_counter()
            ret = int(rt.dll.axia_q16_adaptive_mt(
                Xq.ctypes.data, Y.ctypes.data, N, EPS_Q, ETA_Q, 8, 1, int(nt),
                steps.ctypes.data, rf.ctypes.data, re_.ctypes.data))
            walls.append(time.perf_counter() - t0)
            total_ret = ret
        best = min(walls) if walls else 0.0
        mean_w = sum(walls) / max(len(walls), 1)
        exact = (_hash_arr(Y) == ref_y_hash and _hash_arr(steps) == ref_st_hash
                 and total_ret == tot0 and int(rf[0]) == rf0 and int(re_[0]) == re0)
        rec = {
            "n_threads": int(nt), "n_queries": N, "trials": len(walls),
            "best_wall_sec": float(best), "mean_wall_sec": float(mean_w),
            "throughput_qps_best": float(N / best) if best > 0 else 0.0,
            "throughput_qps_mean": float(N / mean_w) if mean_w > 0 else 0.0,
            "millions_qps_best": float(N / best / 1e6) if best > 0 else 0.0,
            "millions_qps_mean": float(N / mean_w / 1e6) if mean_w > 0 else 0.0,
            "us_per_query_equiv": float(best / N * 1e6) if best > 0 else 0.0,
            "steps_sum": int(total_ret), "rows_full": int(rf[0]), "rows_eff": int(re_[0]),
            "exact_match_vs_1T": bool(exact),
        }
        enc_results[f"{nt}T"] = rec
        print(f"[run06] encoding {nt}T: {rec['millions_qps_best']:.2f}M q/s (best) "
              f"{rec['millions_qps_mean']:.2f}M (mean) exact={exact}", flush=True)

    # ------------------------------------------------------------------
    # 2) Índice real 2.600 nós + benchmark busca top-10 em lote
    # ------------------------------------------------------------------
    print("[run06] preparando índice real de 2.600 nós...", flush=True)
    from datasets_real import build_axia_full_ast_large
    tree2600 = build_axia_full_ast_large()
    feats = tree2600.features.detach().cpu().numpy().astype(np.float32)
    Yidx = rt.encode_static(feats)
    assert Yidx.shape == (2600, 32)
    Q = int(args.n_search)
    q_ids = rng.integers(0, 2600, size=Q)
    q_feats = (feats[q_ids] + rng.normal(0.0, 0.02, size=(Q, 32))).astype(np.float32)
    Qq = np.ascontiguousarray(rt.encode_static(q_feats), dtype=np.int32)
    del q_feats
    top_k = 10
    # validação exata: 64 queries vs raw L1 + todas as threads vs 1T
    sample = min(64, Q)
    ref_oi = np.zeros((Q, top_k), dtype=np.int32)
    ref_od = np.zeros((Q, top_k), dtype=np.int32)
    exact_ret = int(rt.dll.axia_q16_topk_l1_batch_avx2(
        Qq.ctypes.data, Yidx.ctypes.data, 2600, Q, top_k,
        ref_oi.ctypes.data, ref_od.ctypes.data, 1))
    ref_i_hash = _hash_arr(ref_oi); ref_d_hash = _hash_arr(ref_od)
    raw_exact = 0
    recall_vals = []
    for i in range(sample):
        ri, rd = raw_l1_topk_reference(Qq[i], Yidx, top_k)
        ok = np.array_equal(ref_oi[i], ri) and np.array_equal(ref_od[i], rd)
        raw_exact += int(ok)
        recall_vals.append(len(set(ref_oi[i].tolist()) & set(ri.tolist())) / float(top_k))
    search_results: Dict[str, Any] = {}
    for nt in THREADS:
        oi = np.zeros((Q, top_k), dtype=np.int32)
        od = np.zeros((Q, top_k), dtype=np.int32)
        t0 = time.perf_counter()
        ret = int(rt.dll.axia_q16_topk_l1_batch_avx2(
            Qq.ctypes.data, Yidx.ctypes.data, 2600, Q, top_k,
            oi.ctypes.data, od.ctypes.data, int(nt)))
        warm = time.perf_counter() - t0
        walls = []
        for _ in range(int(args.search_trials)):
            t0 = time.perf_counter()
            ret = int(rt.dll.axia_q16_topk_l1_batch_avx2(
                Qq.ctypes.data, Yidx.ctypes.data, 2600, Q, top_k,
                oi.ctypes.data, od.ctypes.data, int(nt)))
            walls.append(time.perf_counter() - t0)
        best = min(walls) if walls else 0.0
        mean_w = sum(walls) / max(len(walls), 1)
        exact = (ret == Q * top_k and _hash_arr(oi) == ref_i_hash and _hash_arr(od) == ref_d_hash)
        rec = {
            "n_threads": int(nt), "n_queries": Q, "index_nodes": 2600, "top_k": top_k,
            "trials": len(walls), "warmup_sec": float(warm),
            "best_wall_sec": float(best), "mean_wall_sec": float(mean_w),
            "throughput_qps_best": float(Q / best) if best > 0 else 0.0,
            "throughput_qps_mean": float(Q / mean_w) if mean_w > 0 else 0.0,
            "kqps_best": float(Q / best / 1e3) if best > 0 else 0.0,
            "us_per_query_best": float(best / Q * 1e6) if best > 0 else 0.0,
            "exact_match_vs_1T": bool(exact),
        }
        search_results[f"{nt}T"] = rec
        print(f"[run06] topk batch {nt}T: {rec['throughput_qps_best']:.0f} q/s "
              f"({rec['kqps_best']:.1f}k q/s) exact={exact}", flush=True)

    topk_validation = {
        "n_queries_sample": int(sample), "exact_match_rate_vs_raw_l1": float(raw_exact / sample),
        "recall_at_10": float(np.mean(recall_vals)), "all_threads_equal_1T": bool(
            all(search_results[f"{nt}T"]["exact_match_vs_1T"] for nt in THREADS)),
        "single_query_reference_throughput_qps_v6_1T": None,
    }

    # ------------------------------------------------------------------
    # 3) Histórico run_05/Euc-C e critérios
    # ------------------------------------------------------------------
    hist: Dict[str, Any] = {}
    if RUN05_JSON.exists():
        r5 = json.loads(RUN05_JSON.read_text(encoding="utf-8"))
        d5 = r5.get("regime_D_busca_2600", {})
        hist = {
            "run_05_D_axia_v5_top10": d5.get("axia_v5_adapt_cf_plus_top10_avx2"),
            "run_05_D_euc_c_l2": d5.get("euc_fp32_c_plus_top10"),
            "run_05_benchmark_AB": {
                reg: {k: float(v["us_per_query_mean"]) for k, v in blk.items()}
                for reg, blk in r5.get("benchmark", {}).get("regimes", {}).items()
            },
            "run_05_regime_C": {
                k: {tk: float(tv["millions_qps"]) for tk, tv in blk.items()}
                for k, blk in r5.get("regime_C_multithread_batch64", {}).items()
            },
        }
    e8 = enc_results["8T"]["throughput_qps_best"]
    e4 = enc_results["4T"]["throughput_qps_best"]
    e12 = enc_results["12T"]["throughput_qps_best"]
    s8 = search_results["8T"]["throughput_qps_best"]
    s12 = search_results["12T"]["throughput_qps_best"]
    s4 = search_results["4T"]["throughput_qps_best"]
    criteria = {
        "assembly_zero_mul": bool(asm_audit["zero_mul_assembly"] and asm_audit["mul_instructions_total"] == 0),
        "mt_adaptive_exato": bool(all(enc_results[f"{nt}T"]["exact_match_vs_1T"] for nt in THREADS)),
        "topk_batch_exato": bool(topk_validation["exact_match_rate_vs_raw_l1"] == 1.0
                                 and topk_validation["all_threads_equal_1T"]),
        "recall_at_10_1": bool(topk_validation["recall_at_10"] == 1.0),
        "encoding_8T_supera_4T": bool(e8 > e4),
        "encoding_12T_supera_4T": bool(e12 > e4),
        "encoding_gt_25M": bool(min(e8, e12) > 25_000_000.0),
        "topk_8T_gt_400k_qps": bool(s8 > 400_000.0),
        "topk_12T_gt_400k_qps": bool(s12 > 400_000.0),
        "topk_8T_supera_4T": bool(s8 > s4),
        "topk_12T_supera_4T": bool(s12 > s4),
    }
    criteria["meta_run06_atingida"] = bool(all(criteria.values()))
    output = {
        "experimento": "EXP-002c-microkernel-nativo", "run": "run_06",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tempo_execucao_segundos": float(time.perf_counter() - t_start),
        "build": build_info,
        "auditoria_mul": {"assembly": asm_audit, "source": src_audit},
        "kernel": "kernel_axia_q16_v6.c: v5 + CreateThread/WaitForMultipleObjects + AxMtCtx aligned(64) + topk em lote AVX2",
        "benchmark_encoding_1M": {
            "n_queries": N, "batch": "adaptive+CF (axia_q16_adaptive_mt, tira paralela)",
            "trials": int(args.enc_trials), "resultados_por_threads": enc_results,
            "validacao_exata_vs_1T": criteria["mt_adaptive_exato"],
        },
        "benchmark_topk_batch_2600": {
            "index_nodes": 2600, "n_queries": Q, "top_k": top_k,
            "trials": int(args.search_trials), "resultados_por_threads": search_results,
            "validacao": topk_validation,
        },
        "comparacao_run05_euc": hist,
        "criterios_run06": criteria,
        "meta_run06_atingida": bool(criteria["meta_run06_atingida"]),
    }
    (out_dir / "resultado_exp002c_run_06.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False, default=str), encoding="utf-8")

    lines = ["benchmark,threads,n_queries,throughput_qps_best,milhoes_qps_best,kqps_best,us_por_query_best,wall_best_s,exact_match_vs_1T"]
    for nt in THREADS:
        a = enc_results[f"{nt}T"]
        lines.append(f"encoding_adaptive_mt,{nt},{N},{a['throughput_qps_best']:.1f},{a['millions_qps_best']:.4f},{a['throughput_qps_best']/1e3:.1f},{a['us_per_query_equiv']:.5f},{a['best_wall_sec']:.6f},{a['exact_match_vs_1T']}")
    for nt in THREADS:
        a = search_results[f"{nt}T"]
        lines.append(f"topk_batch_l1_2600,{nt},{Q},{a['throughput_qps_best']:.1f},{a['throughput_qps_best']/1e6:.4f},{a['kqps_best']:.1f},{a['us_per_query_best']:.5f},{a['best_wall_sec']:.6f},{a['exact_match_vs_1T']}")
    (out_dir / "latencia_run06.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.2))
    ax = axes[0]
    xs = THREADS
    enc_m = [enc_results[f"{t}T"]["millions_qps_best"] for t in THREADS]
    ax.plot(xs, enc_m, "o-", color="#1f77b4", lw=2.2, label="Axia v6 native MT (0 MUL)")
    ax.axhline(25.0, color="#2ca02c", ls="--", alpha=0.8, label="meta > 25M q/s")
    ax.axhline(enc_results["4T"]["millions_qps_best"], color="#ff7f0e", ls=":", alpha=0.8, label="linha 4T")
    for x, y in zip(xs, enc_m):
        ax.text(x, y, f"{y:.1f}M", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(xs); ax.set_xlabel("Threads nativas Win32 (sem GIL)"); ax.set_ylabel("Throughput (milhões q/s)")
    ax.set_title("Codificação adaptativa+CF — 1M consultas")
    ax.grid(True, alpha=0.3); ax.legend(fontsize=7)
    ax2 = axes[1]
    topk_k = [search_results[f"{t}T"]["kqps_best"] for t in THREADS]
    ax2.plot(xs, topk_k, "s-", color="#9467bd", lw=2.2, label="Axia v6 top-10 em lote (2.600 nós)")
    ax2.axhline(400.0, color="#2ca02c", ls="--", alpha=0.8, label="meta > 400k q/s")
    r5_d = hist.get("run_05_D_axia_v5_top10", {}) if isinstance(hist, dict) else {}
    if isinstance(r5_d, dict) and r5_d.get("throughput_qps"):
        ax2.axhline(float(r5_d["throughput_qps"]) / 1e3, color="#7f7f7f", ls=":", label=f"run_05 E2E 1T ({float(r5_d['throughput_qps'])/1e3:.0f}k q/s)")
    for x, y in zip(xs, topk_k):
        ax2.text(x, y, f"{y:.0f}k", ha="center", va="bottom", fontsize=8)
    ax2.set_xticks(xs); ax2.set_xlabel("Threads nativas Win32 (sem GIL)"); ax2.set_ylabel("Throughput (mil q/s)")
    ax2.set_title("Busca exata top-10 L1 em lote AVX2 — 2.600 nós")
    ax2.grid(True, alpha=0.3); ax2.legend(fontsize=7)
    fig.suptitle(
        f"EXP-002c run_06 — Escala nativa sem GIL: enc 12T={enc_results['12T']['millions_qps_best']:.1f}M q/s | "
        f"topk 12T={search_results['12T']['kqps_best']:.0f}k q/s | recall@10=1.0 | asm_mul={asm_audit['mul_instructions_total']}",
        fontsize=10,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(out_dir / "grafico_01_escala_mt_e_busca_lote_run06.png", dpi=170)
    plt.close(fig)

    print(
        f"EXP-002c run_06 concluido em {output['tempo_execucao_segundos']:.1f}s | asm_mul={asm_audit['mul_instructions_total']} "
        f"| enc 1T/4T/6T/8T/12T = {enc_results['1T']['millions_qps_best']:.2f}/{enc_results['4T']['millions_qps_best']:.2f}/"
        f"{enc_results['6T']['millions_qps_best']:.2f}/{enc_results['8T']['millions_qps_best']:.2f}/{enc_results['12T']['millions_qps_best']:.2f}M q/s "
        f"| topk 1T/4T/6T/8T/12T = {search_results['1T']['kqps_best']:.0f}/{search_results['4T']['kqps_best']:.0f}/"
        f"{search_results['6T']['kqps_best']:.0f}/{search_results['8T']['kqps_best']:.0f}/{search_results['12T']['kqps_best']:.0f}k q/s "
        f"| recall@10={topk_validation['recall_at_10']:.2f} | meta={criteria['meta_run06_atingida']}",
        flush=True,
    )


if __name__ == "__main__":
    main()
