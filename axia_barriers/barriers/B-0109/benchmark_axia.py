#!/usr/bin/env python3
"""B-0109 L6 — deterministic Type A benchmark: 4-deep pre-rendered queue vs 2-deep flip queue."""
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

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_BITS = (
    "BITS 4634391666548714155 4629888066921343659 4625384467293973163 "
    "4624633867356078079 4629137466983448575 4633641066610819071 "
    "4611686018427387904 4616189618054758400 4630763094925115392 "
    "4627372750820868096 4625095662239744000 4632233691727265792 "
    "4625384467293973163 4625384467293973163"
)
EXPECTED_QUEUE = "QUEUE 60 3 1 5 3 41472000 24883200 16588800 2 7"
EXPECTED_MEC = (
    "MECANISMO 4634391666548714155 4629888066921343659 4625384467293973163 "
    "4611686018427387904 4616189618054758400 4630763094925115392 "
    "4627372750820868096 1 7 41472000 24883200"
)


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0109:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0109_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0109:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0109:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0109_flip_queue.ax", "b0109_flip_queue")
        if EXPECTED_BITS not in lines or EXPECTED_QUEUE not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0109-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["lat_base", "lat_mec", "lat_zero", "fps_base", "fps_mec", "fps_zero",
                 "speedup_mec", "speedup_zero", "mib_base", "mib_mec", "mib_saved",
                 "spike_base", "spike_mec", "v"]
        with mv.mp.workdps(100):
            V = mv.mp.mpf(1000) / 60
            frame = mv.mp.mpf(1920) * 1080 * 4
            refs = {
                "lat_base": 4 * V,
                "lat_mec": 2 * V,
                "lat_zero": V,
                "fps_base": mv.mp.mpf(1000) / (4 * V),
                "fps_mec": mv.mp.mpf(1000) / (2 * V),
                "fps_zero": mv.mp.mpf(1000) / V,
                "speedup_mec": mv.mp.mpf(2),
                "speedup_zero": mv.mp.mpf(4),
                "mib_base": 5 * frame / 1048576,
                "mib_mec": 3 * frame / 1048576,
                "mib_saved": 2 * frame / 1048576,
                "spike_base": 3 * V,
                "spike_mec": V,
                "v": V,
            }
            rel = {}
            bits_out = {}
            for idx, name in enumerate(names):
                bits = int(toks[idx + 1])
                val = mv.mp.mpf(b2f(bits))
                err = abs(val - refs[name]) / abs(refs[name])
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
                bits_out[name] = bits
            table = {
                "classification": "A",
                "scenario": "60 Hz (V=16,667 ms), fila pre-renderizada d=3 baseline, mecanismo d=1, alvo 1920x1080 RGBA8",
                "baseline": {
                    "name": "fila profunda d=3 (4 buffers na frente)",
                    "queue_depth": 3,
                    "latency_ms": "66.66666666666667",
                    "fps_cap": 15,
                    "buffers": 5,
                    "bytes": 41472000,
                    "mib": "39.55078125",
                    "spike_absorption_ms": "50",
                    "valid": False,
                },
                "axia": {
                    "name": "fila curta d=1 (flip queue de 2 quadros)",
                    "queue_depth": 1,
                    "latency_ms": "33.333333333333336",
                    "fps_cap": 30,
                    "buffers": 3,
                    "bytes": 24883200,
                    "mib": "23.73046875",
                    "mib_saved": "15.8203125",
                    "latency_speedup": "2x (d=0: 4x, 60 fps)",
                    "spike_absorption_ms": "16.666666666666668",
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: fila d=3 = 66,67 ms/15 fps/39,55 MiB/50 ms de pico -> d=1 = 33,33 ms/30 fps/23,73 MiB/16,67 ms (economia de 15,82 MiB)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
