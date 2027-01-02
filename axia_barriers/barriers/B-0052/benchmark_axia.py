#!/usr/bin/env python3
"""B-0052 L6 — deterministic Type A benchmark: main-thread baseline vs deterministic LPT job graph."""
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
EXPECTED_TEST = "BITS 4620130267728707584 4617878467915022336 4625478292286210048 4622663542519103488 4621537642612260864 4633475493095106921 4637107653166097677 4610737892190046747 4616471093031469056"
EXPECTED_MEC = "MECANISMO 4625478292286210048 4622663542519103488 4621537642612260864 4610737892190046747 4616471093031469056"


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
    log = mv.EvidenceLog("B-0052:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0052_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0052:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0052:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0052_main_thread.ax", "b0052_main_thread")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0052-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            serial = mv.mp.mpf("3.0") + mv.mp.mpf("0.5") + mv.mp.mpf("0.5")
            a = mv.mp.mpf("5.5")
            b = mv.mp.mpf("4.0")
            c = mv.mp.mpf("3.5")
            m2 = max(a, b + c)
            m3 = max(a, b, c)
            t_base = serial + a + b + c
            t2 = serial + m2
            t3 = serial + m3
            refs = {
                "m2": m2,
                "m3": m3,
                "t_base": t_base,
                "t2": t2,
                "t3": t3,
                "fps_base": mv.mp.mpf(1000) / t_base,
                "fps3": mv.mp.mpf(1000) / t3,
                "speedup3": t_base / t3,
                "amdahl": t_base / serial,
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["t_base", "t2", "t3", "speedup3", "amdahl"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            if not (t3 < mv.mp.mpf(1000) / 60 < t_base):
                raise mv.VerificationError("60 Hz budget boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "UI+dispatch+fence serial=4.0 ms; worker tasks logic=5.5, submit=4.0, physics=3.5 ms; deterministic LPT",
                "baseline": {
                    "frame_ms": mv.mp.nstr(t_base, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / t_base, 30),
                    "meets_60hz": False,
                    "valid": False,
                },
                "axia": {
                    "frame_w2_ms": mv.mp.nstr(t2, 30),
                    "frame_w3_ms": mv.mp.nstr(t3, 30),
                    "frame_w4_ms": mv.mp.nstr(t3, 30),
                    "fps_w3": mv.mp.nstr(mv.mp.mpf(1000) / t3, 30),
                    "speedup_w3": mv.mp.nstr(t_base / t3, 30),
                    "amdahl_limit": mv.mp.nstr(t_base / serial, 30),
                    "efficiency_w3": mv.mp.nstr((t_base / t3) / 3, 30),
                    "plateau_note": "W>=3: 9.5 ms (tarefa mais longa 5.5 ms + serial 4.0 ms); 4a thread ociosa",
                    "meets_60hz": True,
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 17.0 ms (58.82 FPS) -> 9.5 ms (105.26 FPS, 1.789x); Amdahl 4.25x; plato honesto em 9.5 ms", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
