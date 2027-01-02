#!/usr/bin/env python3
"""B-0063 L6 — deterministic Type A benchmark: managed generational GC pauses vs per-frame arena."""
from __future__ import annotations
import hashlib
import platform
import shutil
import struct
import sys
import tempfile
from pathlib import Path
from mpmath import mp
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import safe_runner  # noqa: E402
import math_verifier as mv  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
TEST_REL = "axia/testes/b0063_gc_microstutter.ax"
SRC_REL = "axia_barriers/barriers/B-0063/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4570440890318591506 4580873370336658639 4579513455610957688 4589330058796321898 4584304132692975288 4632973592812922692 4563176846121054892 4627448617123184640',
    'FRAMES 600 18 18 0',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4580873370336658639 4579513455610957688 4563176846121054817 4622945017495814144 600 18',
    'B0063-MECANISMO-OK',
]
SRC_MARKER = "B0063-MECANISMO-OK"
REF_NAMES = ['t_gc', 'max_gc', 'max_arena', 'total_pausa', 'stutter_frac', 'fps_coleta', 'total_reset', 'mem_ratio']
TOL_OVERRIDES = {"total_pausa": "5e-13", "total_reset": "5e-13"}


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


def refs_mp():
    t_gc = mp.mpf("0.0015") + mp.mpf(8388608) / mp.mpf("4e9")
    max_gc = mp.mpf("0.0145") + t_gc
    P = 25165824 // 786432
    K = 600 // P
    return {"t_gc": t_gc, "max_gc": max_gc, "max_arena": mp.mpf("0.0145") + mp.mpf(2) / 10**6,
            "total_pausa": K * t_gc, "stutter_frac": mp.mpf(K) / 600, "fps_coleta": 1 / max_gc,
            "total_reset": mp.mpf(600) * 2 / 10**6, "mem_ratio": mp.mpf(24)}


def main():
    log = mv.EvidenceLog("B-0063:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0063_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0063:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0063:L6:run:{name}:{i}")
                if r.exit_code != 0:
                    raise mv.VerificationError(f"run failed {name}")
                outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
            if len(set(outs)) != 1:
                raise mv.VerificationError(f"non-deterministic output {name}")
            lines = outs[0].splitlines()
            for expected in expected_lines:
                if expected not in lines:
                    raise mv.VerificationError(f"output mismatch {name}: {lines!r}")
            return exe, lines

        exe, lines = run3(TEST_REL, "b0063_gc_microstutter", EXPECTED_TEST)
        exe2, lines2 = run3(SRC_REL, "mecanismo", EXPECTED_SRC)
        if lines2[-1] != SRC_MARKER:
            raise mv.VerificationError("bad src marker")
        bits_line = lines[0].split()
        if bits_line[0] != "BITS" or len(bits_line) != len(REF_NAMES) + 1:
            raise mv.VerificationError(f"bad BITS line: {lines[0]!r}")
        with mp.workdps(100):
            refs = refs_mp()
            rel = {}
            axia_bits = {}
            for i, name in enumerate(REF_NAMES):
                bits = int(bits_line[i + 1])
                axia_bits[name] = bits
                val = mp.mpf(b2f(bits))
                err = abs(val - refs[name]) / abs(refs[name])
                if err > mp.mpf(TOL_OVERRIDES.get(name, "1e-15")):
                    raise mv.VerificationError(f"{name} rel err {mp.nstr(err, 8)}")
                rel[name] = mp.nstr(err, 10)
            table = {
                "classification": "A",
                "scenario": '600 frames, 60 Hz (16.667 ms), nominal 14.5 ms, 768 KiB/frame allocations, Gen0 24 MiB, live 8 MiB, scan 4 GB/s',
                "baseline": {"collections": 18, "stutter_frames": 18, "max_frame_ms": "18.097152", "fps_on_collection": "55.26", "total_pause_ms": "64.748736", "heap_mib": 24, "within_budget": False},
                "axia": {**{"collections": 0, "arena_resets": 600, "stutter_frames": 0, "max_frame_ms": "14.502", "total_reset_ms": "1.2", "arena_mib": 1, "within_budget": True, "mem_ratio": "24x"}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 18 engasgos, pico 18.097 ms, 64.75 ms de pausa -> 0 engasgos, pico 14.502 ms, arena 1 MiB', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
