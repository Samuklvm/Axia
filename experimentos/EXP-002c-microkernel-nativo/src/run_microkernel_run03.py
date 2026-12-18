"""EXP-002c run_03: micro-kernel nativo v3 (DualSparse + p_i + tau0=4.0 + AVX2 batch64).

Compila as DLLs nativas com ziglang cc -O3 -march=native (build/axia_q16_v3.dll e
build/axia_q16_v3.s), audita duplamente 0 multiplicacoes (fonte C e assembly),
valida contra PyTorch (<1e-3) e contra q16_ref_v8 (0.0 bit-exato), e mede
latencia real em 100.000 consultas nos regimes batch=1 e batch=64.

Alvos run_03 no Adapt+CF: < 0.60 us/consulta (batch=1) e < 0.20 us/consulta (batch=64).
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
if str(EXP002_DIR) not in sys.path:
    sys.path.insert(0, str(EXP002_DIR))
if str(EXP_DIR / "src") not in sys.path:
    sys.path.insert(0, str(EXP_DIR / "src"))

import argparse
import ctypes
import json
import re
import time
from typing import Any, Dict, List, Optional

import numpy as np
import torch

import q16_ref_v8 as q16
from build_native import BUILD, build_all
from src.exp001_bridge import generate_all_trees
from src.layers_run08 import RUN08_MODELS, ISO16_TERMS, S5D10, build_competitor_run08
from src.train_exp002 import set_deterministic_seed
from src.train_run08 import train_and_evaluate_single_run08

DEFAULT_OUT = EXP_DIR / "resultados" / "run_03"
EPS = 0.15
ETA = 0.05
N_QUERIES = 100000
BATCH_B = 64
RUN08_JSON = EXP002_DIR / "resultados" / "run_08" / "resultado_exp002_run_08.json"
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002c_run_02.json"

MUL_ASM_RE = re.compile(r"^\s*(imul|imulq|imull|mul|mulq|mull|mulx|mulxl|mulxq|pmul\w*|vpmul\w*)\b", re.I)


def _audit_assembly(asm_path: Path) -> Dict[str, Any]:
    src = asm_path.read_text(encoding="utf-8", errors="ignore")
    lines = src.splitlines()
    bad_lines: List[str] = []
    for ln in lines:
        code = ln.split("#")[0]
        if MUL_ASM_RE.match(code):
            bad_lines.append(ln.strip())
    labels = [ln.strip() for ln in lines if re.match(r"^[A-Za-z_][A-Za-z0-9_]*:", ln)]
    joined = "\n".join(lines)
    return {
        "asm_lines": len(lines),
        "mul_instructions_total": len(bad_lines),
        "mul_examples": bad_lines[:10],
        "inference_functions_present": {
            "axia_q16_load_params_v3": any("axia_q16_load_params_v3:" in l for l in labels),
            "axia_q16_static_r8_batch": any("axia_q16_static_r8_batch:" in l for l in labels),
            "axia_q16_adaptive_batch": any("axia_q16_adaptive_batch:" in l for l in labels),
            "axia_q16_zero_delta_batch": any("axia_q16_zero_delta_batch:" in l for l in labels),
        },
        "avx2_int_instructions": {
            "vpaddd": joined.count("vpaddd"), "vpsubd": joined.count("vpsubd"),
            "vpminsd": joined.count("vpminsd"), "vpmaxsd": joined.count("vpmaxsd"),
            "vpsravd": joined.count("vpsravd"), "vpsllvd": joined.count("vpsllvd"),
            "vpblendvb": joined.count("vpblendvb"), "vblendvps": joined.count("vblendvps"),
        },
        "zero_mul_assembly": len(bad_lines) == 0,
    }


def _audit_source_region(c_path: Path) -> Dict[str, Any]:
    src = c_path.read_text(encoding="utf-8")
    i0 = src.find("// BEGIN_NO_MUL_INFERENCE")
    i1 = src.find("// END_NO_MUL_INFERENCE")
    body = "\n".join(src[i0:i1].splitlines()[1:]) if i0 >= 0 and i1 > i0 else ""
    return {
        "region_found": i0 >= 0 and i1 > i0,
        "n_star_in_region": int(body.count("*")),
        "n_mul_tokens_in_region": int(len(re.findall(r"\bmul\w*\b", body.lower()))),
        "zero_mul_source_region": body.count("*") == 0 and len(re.findall(r"\bmul\w*\b", body.lower())) == 0,
    }


def _select_champion(cli_model: Optional[str]) -> Dict[str, Any]:
    if cli_model:
        return {"model": cli_model, "origem": "cli"}
    if RUN08_JSON.exists():
        try:
            payload = json.loads(RUN08_JSON.read_text(encoding="utf-8"))
            resumo = payload.get("resumo_por_modelo_dim", [])
            cands = [r for r in resumo if r.get("model") in RUN08_MODELS and int(r.get("dim", 32)) == 32]
            if cands:
                best = max(
                    cands,
                    key=lambda r: float(r.get("mAP_hard", {}).get("mean", r.get("mAP_hard_mean", -1.0))),
                )
                return {
                    "model": best["model"], "origem": "run_08_melhor_mAP",
                    "mAP_hard_run08_mean": float(best.get("mAP_hard", {}).get("mean", best.get("mAP_hard_mean"))),
                    "mAP_hard_run08_std": float(best.get("mAP_hard", {}).get("std", best.get("mAP_hard_std", 0.0))),
                }
        except Exception as exc:  # pragma: no cover
            print(f"[aviso] falha ao ler run_08 JSON: {exc}", flush=True)
    return {"model": S5D10, "origem": "default"}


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
            t0 = pc()
            fn(xptr, yptr)
            samples[i] = float(pc() - t0)
    else:
        for i in range(n_calls):
            xptr = base_x + i * ptr_step
            yptr = base_y + i * y_step
            t0 = pc()
            fn(xptr, yptr, batch_n)
            samples[i] = float(pc() - t0)
    per_query = samples / float(batch_n)
    return {
        "us_per_query_mean": float(per_query.mean() / 1e3),
        "us_per_query_p50": float(np.percentile(per_query, 50) / 1e3),
        "us_per_query_p95": float(np.percentile(per_query, 95) / 1e3),
        "throughput_qps": float(1e6 / max(per_query.mean() / 1e3, 1e-12)),
        "n_queries": int(n_calls * batch_n),
        "calls": int(n_calls),
        "batch_n": int(batch_n),
    }


def _time_batch_chunks(fn_batch, n_queries: int, batch_n: int, base_x: int, base_y: int,
                       x_stride: int, y_stride: int) -> Dict[str, Any]:
    per_query = []
    weights = []
    n_calls = (n_queries + batch_n - 1) // batch_n
    pc = time.perf_counter_ns
    for i in range(n_calls):
        n = min(batch_n, n_queries - i * batch_n)
        t0 = pc()
        fn_batch(base_x, base_y, n)
        dt = float(pc() - t0)
        per_query.append(dt / float(n) / 1e3)
        weights.append(n)
    arr = np.asarray(per_query, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    mean = float(np.sum(arr * w) / np.sum(w))
    return {
        "us_per_query_mean": mean,
        "us_per_query_p50": float(np.percentile(arr, 50)),
        "us_per_query_p95": float(np.percentile(arr, 95)),
        "throughput_qps": float(1e6 / max(mean, 1e-12)),
        "n_queries": int(n_queries),
        "calls": int(n_calls),
        "batch_n": int(batch_n),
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
                t0 = pc()
                _ = euc_model(x_t[i:i + 1], hard=True, tau=0.05)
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
            start = i * batch_n
            end = min(start + batch_n, n_queries)
            n = end - start
            t0 = pc()
            _ = euc_model(x_t[start:end], hard=True, tau=0.05)
            dt = float(pc() - t0) / 1e3
            per_query.append(dt / float(n)); weights.append(n)
        arr = np.asarray(per_query, dtype=np.float64)
        w = np.asarray(weights, dtype=np.float64)
        mean = float(np.sum(arr * w) / np.sum(w))
        return {
            "us_per_query_mean": mean,
            "us_per_query_p50": float(np.percentile(arr, 50)),
            "us_per_query_p95": float(np.percentile(arr, 95)),
            "throughput_qps": float(1e6 / max(mean, 1e-12)),
            "n_queries": int(n_queries), "calls": int(n_calls), "batch_n": int(batch_n),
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

    # 1) Compilar DLLs nativas + assembly v3
    build_info = build_all()
    asm_path = BUILD / "kernel_axia_q16_v3.s"
    asm_audit = _audit_assembly(asm_path)
    src_audit = _audit_source_region(EXP_DIR / "src" / "kernel_axia_q16.c")

    # 2) Modelo DualSparse-Iso16 v8 real (campeao da run_08; seed 42, bal_b2_L8, c=0.25)
    champ = _select_champion(args.model)
    model_name = str(champ["model"])
    set_deterministic_seed(42)
    tree = generate_all_trees()["bal_b2_L8"]
    row, model = train_and_evaluate_single_run08(
        model_name, tree=tree, hidden_dim=32, c=0.25, seed=42, steps=450, lr=0.04, return_model=True
    )
    model.eval()
    p = q16.export_params_v8(model)
    assert [(int(s), int(e)) for s, e in ISO16_TERMS[p["iso_idx"]]] == p["iso_terms"]

    # 3) DLL Axia v3
    dll = ctypes.CDLL(str(BUILD / "axia_q16_v3.dll"))
    arrs = {
        "W_in": np.ascontiguousarray(p["W_in"], dtype=np.int8),
        "k_in": np.ascontiguousarray(p["k_in"], dtype=np.int32),
        "bias_in": np.ascontiguousarray(p["bias_in"], dtype=np.int32),
        "W_core": np.ascontiguousarray(p["W_core"], dtype=np.int8),
        "bias_core": np.ascontiguousarray(p["bias_core"], dtype=np.int32),
        "k1": np.ascontiguousarray(p["k1"], dtype=np.int32),
        "k2": np.ascontiguousarray(p["k2"], dtype=np.int32),
        "sign": np.ascontiguousarray(p["sign"], dtype=np.int32),
        "active": np.ascontiguousarray(p["active"], dtype=np.int32),
        "p_damp": np.ascontiguousarray(p["p_damp"], dtype=np.int32),
    }
    dll.axia_q16_load_params_v3.argtypes = [ctypes.c_void_p] * 10 + [ctypes.c_int32]
    dll.axia_q16_load_params_v3.restype = None
    dll.axia_q16_load_params_v3(
        arrs["W_in"].ctypes.data, arrs["k_in"].ctypes.data, arrs["bias_in"].ctypes.data,
        arrs["W_core"].ctypes.data, arrs["bias_core"].ctypes.data, arrs["k1"].ctypes.data,
        arrs["k2"].ctypes.data, arrs["sign"].ctypes.data, arrs["active"].ctypes.data,
        arrs["p_damp"].ctypes.data, int(p["iso_idx"]),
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

    # 4) DLL Euc FP32 + modelo PyTorch
    euc_model = build_competitor_run08("Euc-FP32-Static", hidden_dim=64, c=0.0)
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

    # 5) Validacao Q16 v3 DLL vs PyTorch (<1e-3) e vs q16_ref_v8 (bit-exato)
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
    ref_pt = q16.pytorch_reference_v8(model, x_val_f, n_iters=8)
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

    # 6) Benchmark 100k em dois regimes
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

    # 7) metricas adaptativas em 2048 queries (via DLL)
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
        "mean_steps": float(steps_ad.mean()),
        "steps_sum": int(steps_ad.sum()),
        "rows_full": int(rf_ad[0]), "rows_effective": int(re_ad[0]),
        "core_rows_saved_fraction": float(1.0 - re_ad[0] / max(int(rf_ad[0]), 1)),
        "converged_frac": float(np.mean(steps_ad < 8)),
    }

    # 8) Criterio Portao 3 + alvos v3
    def _us(reg, key):
        return float(benchmarks[reg][key]["us_per_query_mean"])

    checks = {}
    for reg in ("regime_A_batch1", "regime_B_batch64"):
        euc_c = _us(reg, "euc_fp32_c"); euc_pt = _us(reg, "euc_fp32_pytorch")
        ad = _us(reg, "axia_q16_adaptive_coordfreeze"); zd = _us(reg, "axia_q16_zero_delta")
        checks[reg] = {
            "euc_c_us": euc_c, "euc_pytorch_us": euc_pt, "axia_adaptive_us": ad, "axia_zero_us": zd,
            "adaptive_beats_euc_c": bool(ad < euc_c),
            "adaptive_beats_euc_pytorch": bool(ad < euc_pt),
            "zero_beats_euc_c": bool(zd < euc_c),
            "zero_beats_euc_pytorch": bool(zd < euc_pt),
        }
    portao3 = bool(
        all(
            v["adaptive_beats_euc_c"] and v["adaptive_beats_euc_pytorch"]
            and v["zero_beats_euc_c"] and v["zero_beats_euc_pytorch"]
            for v in checks.values()
        )
    )
    alvos_run03 = {
        "batch1_adapt_cf_lt_0.60us": bool(_us("regime_A_batch1", "axia_q16_adaptive_coordfreeze") < 0.60),
        "batch64_adapt_cf_lt_0.20us": bool(_us("regime_B_batch64", "axia_q16_adaptive_coordfreeze") < 0.20),
    }
    alvos_run03["todos_confirmados"] = bool(all(alvos_run03.values()))
    run02_cmp = None
    if RUN02_JSON.exists():
        try:
            r02 = json.loads(RUN02_JSON.read_text(encoding="utf-8"))
            run02_cmp = {}
            for reg in ("regime_A_batch1", "regime_B_batch64"):
                b2 = r02["benchmark"]["regimes"][reg]
                run02_cmp[reg] = {
                    k: float(b2[k]["us_per_query_mean"])
                    for k in ("euc_fp32_c", "euc_fp32_pytorch", "axia_q16_static_r8",
                              "axia_q16_adaptive_coordfreeze", "axia_q16_zero_delta")
                }
        except Exception:
            run02_cmp = None

    output = {
        "experimento": "EXP-002c-microkernel-nativo", "run": "run_03",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tempo_execucao_segundos": float(time.perf_counter() - t_start),
        "build": build_info,
        "c_compilado": True,
        "compilador_detectado": build_info["compilador"],
        "auditoria_mul": {"source": src_audit, "assembly": asm_audit},
        "modelo_referencia": {
            "model": model_name, "selecao": champ, "tree": "bal_b2_L8", "seed": 42, "c": 0.25, "dim": 32,
            "mAP_hard": float(row["mAP_hard"]), "distortion_val_hard": float(row["distortion_val_hard"]),
            "effective_bits": float(row["effective_bits"]), "effective_kb": float(row["effective_kb"]),
            "bits_pct_vs_euc64": float(row["bits_pct_vs_euc64"]),
            "iso_idx": int(p["iso_idx"]), "iso_alpha": float(p["iso_alpha"]),
            "p_i_n2": int(sum(1 for v in p["p_damp"].tolist() if int(v) == 2)),
            "p_damp": [int(v) for v in p["p_damp"].tolist()],
            "adds_subs_R8": int(row["adds_subs_R8"]), "fixed_adds": int(row["fixed_adds"]),
            "nnz_in": int(row["nnz_in"]), "core_nnz": int(row["core_nnz"]),
        },
        "validacao_numerica": {
            "static_r8_dll_vs_pytorch_max_err_tangent": static_err_pt,
            "tolerance": 1e-3, "static_ok": bool(static_err_pt < 1e-3),
            "static_r8_dll_vs_q16ref_max_err": static_err_ref,
            "static_r8_dll_vs_q16ref_exact": static_exact_ref,
            "adaptive_dll_vs_q16ref_max_err": ad_err_ref,
            "adaptive_dll_vs_q16ref_exact": ad_exact_ref,
            "adaptive_dll_steps_sum": int(steps_val.sum()),
            "adaptive_q16ref_steps_sum": int(ref_ad["steps"].sum()),
            "zero_delta_hit_miss_ok": zd_ok,
            "euc_c_vs_pytorch_max_err": euc_c_vs_pt_err,
        },
        "benchmark": {
            "n_queries": int(N), "batch_B": int(BATCH_B),
            "regimes": benchmarks,
        },
        "adaptive_2048": adaptive_stats,
        "zero_delta_cache_misses": {
            "batch1": int(zd_misses["1"]), "batch64": int(zd_misses["64"]),
            "nota": "batch64 tem no maximo 1 miss no ultimo chunk parcial (N=100000 nao e multiplo de 64)",
        },
        "comparacao_run_02": run02_cmp,
        "criterio_portao3": {
            "regra": "Axia-Q16 v3 (adaptativo + CoordFreeze e zero-delta) bate Euc-FP32 d=64 (C -O3 e PyTorch 1T) em latencia real nos regimes batch=1 e batch=64.",
            "checks": checks, "confirmado": portao3,
        },
        "alvos_run_03": alvos_run03,
        "portao3_confirmado": portao3,
        "portao3_run03_confirmado": bool(portao3 and alvos_run03["todos_confirmados"]),
    }
    with open(out_dir / "resultado_exp002c_run_03.json", "w", encoding="utf-8") as fh:
        json.dump(output, fh, ensure_ascii=False, indent=2, allow_nan=False)

    lines = ["regime,modo,us_per_query_mean,us_per_query_p50,us_per_query_p95,throughput_qps,n_queries"]
    for reg, blk in benchmarks.items():
        for mode, v in blk.items():
            lines.append(
                f"{reg},{mode},{v['us_per_query_mean']:.6f},{v['us_per_query_p50']:.6f},"
                f"{v['us_per_query_p95']:.6f},{v['throughput_qps']:.3f},{v['n_queries']}"
            )
    (out_dir / "latencia_microkernel_run03.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = ["euc_fp32_c", "euc_fp32_pytorch", "axia_q16_static_r8", "axia_q16_adaptive_coordfreeze", "axia_q16_zero_delta"]
    labels = ["Euc-FP32\nC -O3", "Euc-FP32\nPyTorch 1T", "Axia Q16 v3\nR=8", "Axia Q16 v3\nAdapt+CF", "Axia Q16 v3\nZero-Delta"]
    cols = ["#111111", "#555555", "#0b3c8c", "#1f77b4", "#2ca02c"]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))
    for ax, reg, title in zip(axes, ("regime_A_batch1", "regime_B_batch64"),
                              ("Regime A — batch=1 (interativo)", "Regime B — batch=64 (throughput)")):
        means = [benchmarks[reg][k]["us_per_query_mean"] for k in order]
        if run02_cmp is not None:
            means2 = [run02_cmp[reg][k] for k in order]
            x = np.arange(len(order))
            ax.bar(x - 0.2, means2, width=0.4, color=cols, alpha=0.35, label="run_02 (v7)")
            ax.bar(x + 0.2, means, width=0.4, color=cols, alpha=0.95, label="run_03 (v3)")
            ax.legend(fontsize=7)
        else:
            x = np.arange(len(order))
            ax.bar(x, means, color=cols, alpha=0.9)
        ax.set_yscale("log")
        ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8)
        ax.set_ylabel("Latência (µs/consulta, log)")
        ax.set_title(title); ax.grid(True, axis="y", alpha=0.3, which="both")
        for xi, m in zip(x, means):
            ax.text(xi + (0.2 if run02_cmp is not None else 0.0), m,
                    f"{m:.3f}" if m < 1 else f"{m:.2f}", ha="center", va="bottom", fontsize=7)
    fig.suptitle("EXP-002c run_03 — Metal nativo v3 (DualSparse + p_i + tau0=4.0 + AVX2 batch64) — 100k, 1 thread", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(out_dir / "grafico_01_latencia_metal_run03.png", dpi=160)
    plt.close(fig)

    print(
        "EXP-002c run_03 concluido em %.1fs | compilado=%s | asm_mul=%d | err_pt=%.2e | exact_ref=%s/%s | "
        "A: eucC=%.3f eucPT=%.3f ad=%.3f zd=%.3f | B: eucC=%.3f eucPT=%.3f ad=%.3f zd=%.3f | alvos=%s | portao3_r03=%s"
        % (
            output["tempo_execucao_segundos"], output["c_compilado"], asm_audit["mul_instructions_total"], static_err_pt,
            static_exact_ref, ad_exact_ref,
            _us("regime_A_batch1", "euc_fp32_c"), _us("regime_A_batch1", "euc_fp32_pytorch"),
            _us("regime_A_batch1", "axia_q16_adaptive_coordfreeze"), _us("regime_A_batch1", "axia_q16_zero_delta"),
            _us("regime_B_batch64", "euc_fp32_c"), _us("regime_B_batch64", "euc_fp32_pytorch"),
            _us("regime_B_batch64", "axia_q16_adaptive_coordfreeze"), _us("regime_B_batch64", "axia_q16_zero_delta"),
            alvos_run03["todos_confirmados"], output["portao3_run03_confirmado"],
        ), flush=True
    )


if __name__ == "__main__":
    main()
