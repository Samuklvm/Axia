#!/usr/bin/env python3
"""B-0090 L6 — deterministic Type A benchmark: monolithic bundle vs chunked/lazy hydration."""
from __future__ import annotations
import hashlib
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
EXPECTED_TEST = "BITS 4635329916471083008 4638144666238189568 4641240890982006784 4625384467293973163 4621819117588971520 4622945017495814144 4637018766331346944 4611339587686820943"
EXPECTED_EXTRA = "HYDRATE 2500 500 20 0"
EXPECTED_MEC = "MECANISMO 4621819117588971520 4637018766331346944 4611339587686820943 10000 104000"
MEC_MARKER = "B0090-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0090:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0090_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0090:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0090:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0090_js_hydration.ax", "b0090_js_hydration")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            t_parse = mp.mpf(2) / 25 * 1000
            t_hyd = mp.mpf(2500) * mp.mpf("0.048")
            total = t_parse + t_hyd
            budget = mp.mpf(1000) / 60
            lazy = t_parse + mp.mpf(2500) * mp.mpf("0.2") * mp.mpf("0.048")
            refs = {
                "t_parse_ms": t_parse,
                "t_hyd_ms": t_hyd,
                "total_ms": total,
                "budget_ms": budget,
                "chunk_ms": total / 20,
                "blocked_frames": total / budget,
                "lazy_ms": lazy,
                "tti_gain": total / lazy,
            }
            rel = {}
            for idx, (name, ref) in enumerate(refs.items()):
                val = mp.mpf(b2f(int(toks[idx + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mp.nstr(err, 6)}")
                rel[name] = mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "bundle 2.0 MB at 25 MB/s + 2500 components at 0.048 ms, 60fps budget 16.6667 ms",
                "baseline": {"total_ms": "200", "blocked_frames": 12, "long_tasks": 1, "chunk_ms": "200", "valid": False},
                "axia": {"chunks": 20, "chunk_ms": "10", "long_tasks": 0, "lazy_initial_ms": "104", "lazy_components": 500,
                         "tti_gain": "25/13 (1.923x)", "deferred_ms": "96", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: tarefa 200 ms -> 10 ms/chunk; TTI 104 ms; 96 ms diferidos",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
