#!/usr/bin/env python3
"""B-0071 L6 — deterministic Type A benchmark (3 runs, pinned f64 bits vs mpmath)."""
from __future__ import annotations
import hashlib
import math
import platform
import shutil
import struct
import sys
import tempfile
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import safe_runner  # noqa: E402
import math_verifier as mv  # noqa: E402
from mpmath import mp  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_TEST = [
    "BITS 4701670050044575744 4703265097819095040 4702039485951508480 4604858096548439568 4606569796791882451 4608335935851863582 4617051872903178627 4684447299907092480",
    "FRAG 256 34 16384 722272 151552 4",
    "AXIA-OK",
]
EXPECTED_MEC = [
    "MECANISMO 17 1114112 4605708814510179268 4607800473689136670",
    "B0071-MECANISMO-OK",
]
REL_TOL = "1e-15"


def axia_binary() -> Path:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        t, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        t, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / t / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0071:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_0071_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0071:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0071:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs!r}")
        return exe, outs[0].splitlines()

    try:
        test_exe, lines = run3(REPO / "axia/testes/b0071_activation_frag.ax", "b0071_activation_frag")
        for exp in EXPECTED_TEST:
            if exp not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}; missing {exp!r}")
        mec_exe, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        for exp in EXPECTED_MEC:
            if exp not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}; missing {exp!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            useful = mp.mpf(2076672); base = mp.mpf(2798944); axia_b = mp.mpf(2228224)
            refs = {
                "useful": useful, "base": base, "axia": axia_b,
                "util_base": useful / base, "util_axia": useful / axia_b,
                "ganho": base / axia_b,
                "razao_lixo": (base - useful) / (axia_b - useful),
                "lixo_axia": axia_b - useful,
            }
            bounds = {}
            scenario = "256 requisicoes dinamicas (comprimento 1+((73i+19) mod 512)), 32 B/token, pagina 64 KiB: buddy potencia-de-2 vs arena next-fit com reset por passo"
            baseline = {
                "allocator": "buddy/potencia-de-2", "requests": 256,
                "useful_bytes": 2076672, "allocated_bytes": 2798944,
                "waste_bytes": 722272, "utilization": mv.mp.nstr(useful / base, 30),
                "valid": False,
            }
            axia_metrics = {
                "allocator": "arena paginada 64 KiB, next-fit, reset por passo",
                "pages": 34, "allocated_bytes": 2228224,
                "waste_bytes": 151552, "utilization": mv.mp.nstr(useful / axia_b, 30),
                "memory_gain": mv.mp.nstr(base / axia_b, 30),
                "waste_reduction": mv.mp.nstr((base - useful) / (axia_b - useful), 30),
                "four_step_total_axia_bytes": 8912896, "four_step_total_baseline_bytes": 11195776,
                "valid": True,
            }

            if len(toks) != len(refs) + 1:
                raise mv.VerificationError(f"token count mismatch: {len(toks)} vs {len(refs) + 1}")
            rel = {}
            bits_map = {}
            for idx, (name, ref) in enumerate(refs.items()):
                bits = int(toks[idx + 1])
                bits_map[name] = bits
                val = mv.mp.mpf(b2f(bits))
                if ref is None:
                    lo, hi = bounds[name]
                    if not (lo <= val <= hi):
                        raise mv.VerificationError(f"{name} value {mv.mp.nstr(val, 12)} outside [{lo}, {hi}]")
                    rel[name] = "in_bound"
                else:
                    ref = mv.mp.mpf(ref)
                    err = abs(val - ref) / abs(ref)
                    if err > mv.mp.mpf(REL_TOL):
                        raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)} > {REL_TOL}")
                    rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": scenario,
                "baseline": baseline,
                "axia": {
                    **axia_metrics,
                    "axia_f64_bits": bits_map,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(test_exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(mec_exe.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({
            "kind": "benchmark_table",
            "label": "Tipo A deterministico: baseline vs mecanismo Axia, bits f64 conferidos contra mpmath 100 digs",
            "table": table,
            "passed": True,
        })
        log.add({
            "kind": "determinism",
            "label": "3 execucoes identicas por binario (teste e mecanismo)",
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
