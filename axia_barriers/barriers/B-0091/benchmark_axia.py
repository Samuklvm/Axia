#!/usr/bin/env python3
"""B-0091 L6 — deterministic Type A benchmark: individual IPC vs batching vs SHM."""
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
EXPECTED_TEST = "BITS 4618190117009236374 4625571291618515248 4625384467293973163 4621808083769884462 4595653203753948938 4610499065152986541 4636475519626295377 4604153597930623136"
EXPECTED_EXTRA = "IPC 3000 4096 60 12288000"
EXPECTED_MEC = "MECANISMO 4625571291618515249 4621808083769884462 4595653203753948938 4610499065152986542 4636475519626295378 60"
MEC_MARKER = "B0091-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0091:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0091_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0091:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0091:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0091_mojo_ipc.ax", "b0091_mojo_ipc")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            cf = mp.mpf(5) / 2
            cs = mp.mpf(1) / 1250
            per_msg = cf + mp.mpf(4096) * cs
            base_us = mp.mpf(3000) * per_msg
            base_ms = base_us / 1000
            budget_ms = mp.mpf(1000) / 60
            batch_us = mp.mpf(60) * cf + mp.mpf(3000) * mp.mpf(4096) * cs
            shm_us = mp.mpf(60) * (cf + mp.mpf(1) / 2)
            refs = {
                "per_msg_us": per_msg,
                "base_ms": base_ms,
                "budget_ms": budget_ms,
                "batch_ms": batch_us / 1000,
                "shm_ms": shm_us / 1000,
                "batch_speedup": base_us / batch_us,
                "shm_speedup": base_us / shm_us,
                "excess_ms": base_ms - budget_ms,
            }
            rel = {}
            for idx, (name, ref) in enumerate(refs.items()):
                val = mp.mpf(b2f(int(toks[idx + 1])))
                err = abs(val - ref) / abs(ref)
                tol = mp.mpf("1e-14") if name == "excess_ms" else mp.mpf("1e-15")
                if err > tol:
                    raise mv.VerificationError(f"{name} rel err {mp.nstr(err, 6)}")
                rel[name] = mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "3000 IPC messages of 4096 B per frame, cf=2.5 us, cs=0.8 ns/B, 60fps budget 16.6667 ms",
                "baseline": {"messages": 3000, "fixed_us": "7500", "copy_us": "9830.4", "frame_ms": "17.3304",
                             "payload_bytes": 12288000, "fits_60fps": False, "valid": False},
                "axia": {"batching": {"groups": 60, "frame_ms": "9.9804", "speedup": "14442/8317 (1.7364x)"},
                         "shared_memory": {"handles": 60, "frame_ms": "0.18", "speedup": "2407/25 (96.28x)",
                                           "payload_copied": False},
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 17,3304 ms -> 9,9804 ms (1,736x) -> 0,18 ms (96,28x), payload 12,288 MB",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
