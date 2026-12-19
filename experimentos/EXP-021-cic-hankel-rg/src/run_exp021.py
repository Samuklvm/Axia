"""EXP-021 — CIC-Hankel-RG: kernel CIC-3 + Dipole Sketch 4x65536 (10M tokens em <=48 MiB RSS, 0-MUL)."""
from __future__ import annotations

import csv
import ctypes
import json
import re
import subprocess
import sys
import time
from pathlib import Path

EXP = Path(__file__).resolve().parents[1]
SRC = EXP / "src"
BUILD = EXP / "build"
OUT = EXP / "resultados" / "run_01"


def zig_build() -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    src = SRC / "kernel_cic_hankel.c"
    for args in (
        ["-O3", "-march=native", "-mavx2", "-shared", "-o", str(BUILD / "kernel_cic_hankel.dll"), str(src)],
        ["-O3", "-march=native", "-mavx2", "-S", "-o", str(BUILD / "kernel_cic_hankel.s"), str(src)],
    ):
        r = subprocess.run([py, "-m", "ziglang", "cc", *args], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr + r.stdout)
    asm = (BUILD / "kernel_cic_hankel.s").read_text(encoding="utf-8", errors="ignore")
    pat = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I)
    bad = [ln.strip() for ln in asm.splitlines() if pat.match(ln.split("#")[0])]
    return {"asm_lines": len(asm.splitlines()), "mul_instructions_total": len(bad),
            "mul_examples": bad[:5], "zero_mul_assembly": len(bad) == 0,
            "avx2_ymm_lines": sum(1 for ln in asm.splitlines() if "ymm" in ln)}


def _cic3_py(x: list, decim_shift: int, out_shift: int) -> list:
    i1 = i2 = i3 = 0
    d1 = d2 = d3 = 0
    mask = (1 << decim_shift) - 1
    out = []
    cnt = 0
    for v in x:
        i1 += v; i2 += i1; i3 += i2
        cnt = (cnt + 1) & mask
        if cnt == 0:
            c1 = i3 - d1; d1 = i3
            c2 = c1 - d2; d2 = c1
            c3 = c2 - d3; d3 = c2
            out.append(c3 >> out_shift)
    return out


def test_cic(dll) -> dict:
    import numpy as np
    rng = np.random.default_rng(2101)
    x = rng.integers(-50, 51, size=512, dtype=np.int32)
    for ds, osh in ((1, 0), (2, 2), (3, 3)):
        y = np.zeros(len(x) // (1 << ds) + 2, dtype=np.int32)
        i32p = ctypes.POINTER(ctypes.c_int32)
        dll.cic3_decimate(x.ctypes.data_as(i32p), y.ctypes.data_as(i32p), len(x), ds, osh)
        ref = _cic3_py([int(v) for v in x], ds, osh)
        assert list(map(int, y[:len(ref)])) == ref, (ds, osh, list(y[:len(ref)])[:4], ref[:4])
    return {"decimations_tested": [1, 2, 3], "exact_match": True, "orders": [">>1", ">>2", ">>3"]}


def run_benchmark(write_outputs: bool = True) -> dict:
    build = zig_build()
    if not build["zero_mul_assembly"]:
        raise RuntimeError(f"assembly com multiplicação: {build['mul_examples']}")
    dll = ctypes.CDLL(str(BUILD / "kernel_cic_hankel.dll"))
    cic = test_cic(dll)
    # worker mínimo em subprocesso para medir RSS real (sem numpy/matplotlib no processo)
    worker = SRC / "worker_stream.py"
    r = subprocess.run([sys.executable, str(worker), str(BUILD / "kernel_cic_hankel.dll")],
                       capture_output=True, text=True, timeout=240)
    if r.returncode != 0:
        raise RuntimeError("worker falhou: " + r.stderr[-1500:] + r.stdout[-500:])
    w = json.loads(r.stdout.strip().splitlines()[-1])
    # Verbatim-Δ drill-down: estimativa Count-Mean-Min vs contagem exata literal
    drill = []
    for tok in w["heavy_tokens"]:
        est = w["clean_estimates"][str(tok)]
        exact = w["clean_exact"][str(tok)]
        drill.append({"token": int(tok), "cms_estimate": int(est), "verbatim_exact": int(exact),
                      "abs_error": abs(int(est) - int(exact)),
                      "rel_error_pct": round(100.0 * abs(est - exact) / max(1, exact), 3)})
    max_rel_error = max(d["rel_error_pct"] for d in drill)
    # ataque flood +100K ruídos: deslocamento máximo das estimativas dos heavy hitters
    shifts = {str(tok): int(w["noisy_estimates"][str(tok)]) - int(w["clean_estimates"][str(tok)])
              for tok in w["heavy_tokens"]}
    max_shift = max(abs(v) for v in shifts.values())
    rss = min(w["rss_after_clean_mib"], w["rss_final_mib"])
    peak = max(w["peak_after_clean_mib"], w["peak_final_mib"])
    res = {
        "exp": "EXP-021", "run": "run_01", "codec": "CIC-Hankel-RG",
        "build": build, "cic3": cic,
        "stream": {
            "processed_tokens": w["processed_tokens"], "noise_tokens": w["noise_tokens"],
            "cells": w["cells"], "sketch_bytes": w["sketch_bytes"],
            "stream_ms": round(w["stream_ms"], 2), "tokens_per_s": round(w["processed_tokens"] / max(1e-9, w["stream_ms"] / 1000.0), 0),
            "noise_ms": round(w["noise_ms"], 2),
            "rss_before_mib": w["rss_before_mib"], "rss_after_clean_mib": w["rss_after_clean_mib"],
            "rss_final_mib": w["rss_final_mib"], "peak_final_mib": w["peak_final_mib"],
            "rss_budget_mib": 48.0, "within_48_mib": bool(peak <= 48.0 and rss <= 48.0),
        },
        "verifym_delta_drilldown": {"candidates": drill, "max_rel_error_pct": max_rel_error,
                                    "drilldown_ok": max_rel_error < 1.0},
        "flood_attack_100k": {"estimate_shifts": shifts, "max_abs_shift": max_shift,
                              "heavy_hitters_preserved": max_shift < 2000},
    }
    if write_outputs:
        write_outputs_files(res)
    return res


def write_outputs_files(res: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "resultado_exp021_run_01.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT / "resumo_exp021_run_01.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["metrica", "valor"])
        for k, v in (("mul_instructions_total", res["build"]["mul_instructions_total"]),
                     ("processed_tokens", res["stream"]["processed_tokens"]),
                     ("rss_final_mib", res["stream"]["rss_final_mib"]),
                     ("peak_final_mib", res["stream"]["peak_final_mib"]),
                     ("tokens_per_s", res["stream"]["tokens_per_s"]),
                     ("max_rel_error_pct", res["verifym_delta_drilldown"]["max_rel_error_pct"]),
                     ("flood_max_shift", res["flood_attack_100k"]["max_abs_shift"])):
            w.writerow([k, v])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        dr = res["verifym_delta_drilldown"]["candidates"]
        ax[0].bar([str(d["token"]) for d in dr], [d["verbatim_exact"] for d in dr], label="exato", color="#38BDF8")
        ax[0].bar([str(d["token"]) for d in dr], [d["cms_estimate"] for d in dr], alpha=0.55, label="CMS", color="#5EEAD4")
        ax[0].set_title("Heavy hitters: CMS vs Verbatim-Δ"); ax[0].legend()
        ax[1].bar(["RSS MiB", "pico MiB", "limite"], [res["stream"]["rss_final_mib"], res["stream"]["peak_final_mib"], 48.0], color=["#A78BFA", "#FDE68A", "#FDA4AF"])
        ax[1].set_title("Fluxo 10M tokens: memória")
        fig.tight_layout(); fig.savefig(OUT / "exp021_cic_hankel_rg.png", dpi=130); plt.close(fig)
    except Exception:
        pass


if __name__ == "__main__":
    r = run_benchmark()
    print(json.dumps({"mul": r["build"]["mul_instructions_total"], "tokens": r["stream"]["processed_tokens"],
                      "rss_mib": r["stream"]["rss_final_mib"], "peak_mib": r["stream"]["peak_final_mib"],
                      "tps": r["stream"]["tokens_per_s"], "drill_max_err": r["verifym_delta_drilldown"]["max_rel_error_pct"],
                      "flood_shift": r["flood_attack_100k"]["max_abs_shift"]}, ensure_ascii=False))
