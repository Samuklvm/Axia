#!/usr/bin/env python3
"""B-0089 L6 — deterministic Type A benchmark: interleaved reflow vs phased batch."""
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
EXPECTED_TEST = "BITS 4692333547057315840 4692339044615454720 4641245394581634154 4603831740677253759 4644313808880618659 4625384467293973163 4629841154425225216"
EXPECTED_EXTRA = "REFLOW 400 33 399"
EXPECTED_MEC = "MECANISMO 200128000 628000 400 1 4644313808880618659"
MEC_MARKER = "B0089-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0089:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0089_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0089:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0089:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0089_layout_thrash.ax", "b0089_layout_thrash")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            refs = {
                "layout_ns": mp.mpf(1000) * 500,
                "per_iter_ns": mp.mpf(500320),
                "thrash_ms": mp.mpf(400) * 500320 / mp.mpf(1000000),
                "batch_ms": (mp.mpf(400) * 50 + 500000 + mp.mpf(400) * 250 + mp.mpf(400) * 20) / mp.mpf(1000000),
                "speedup": mp.mpf(200128000) / 628000,
                "budget_ms": mp.mpf(1000) / 60,
                "max_upd": mp.mpf(33),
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
                "scenario": "DOM M=1000 nodes, N=400 updates, layout 500000 ns, 60fps budget 16.6667 ms",
                "baseline": {"reflows": 400, "thrash_ms": "200.128", "updates_per_frame_max": 33, "fits_frame": False,
                             "valid": False},
                "axia": {"reflows": 1, "batch_ms": "0.628", "speedup": "50032/157 (318.675x)", "saved_ns": 199500000,
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 200,128 ms -> 0,628 ms (318,675x), reflows 400 -> 1, max 33/quadro",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
