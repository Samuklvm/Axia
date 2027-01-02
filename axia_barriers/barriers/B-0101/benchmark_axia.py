#!/usr/bin/env python3
"""B-0101 L6 - deterministic Type A benchmark: full UI tessellation vs dirty-mask delta."""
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
EXPECTED_TEST = ("BITS 4697043305114894336 4723515147065229312 4626457825205163131 "
                 "4625384467293973163 4615769282089537152 4632068764983099392 "
                 "4677269688000970752 4607290505191074300 4607474972631811396 "
                 "4626322717216342016")
EXPECTED_MEC = "MECANISMO 65536 3328 26 4626236109531200276"
MEC_MARKER = "B0101-MECANISMO-OK"


def axia_binary() -> Path:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        t, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        t, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / t / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0101:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0101_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0101:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0101:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0101_ui_tess.ax", "b0101_ui_tess")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            total_seg = mv.mp.mpf(1024000)
            total_cycles = mv.mp.mpf(61440000)
            frame_ms = mv.mp.mpf(512) / 25
            budget_ms = mv.mp.mpf(50) / 3
            over_ms = mv.mp.mpf(286) / 75
            max_fps = mv.mp.mpf(3125) / 64
            dirty_seg = mv.mp.mpf(51200)
            dirty_ms = mv.mp.mpf(128) / 125
            total_dirty_ms = mv.mp.mpf(3328) / 3125
            seg_speedup = mv.mp.mpf(20)
            refs = {
                "total_seg": total_seg, "total_cycles": total_cycles, "frame_ms": frame_ms,
                "budget_ms": budget_ms, "over_ms": over_ms, "max_fps": max_fps,
                "dirty_seg": dirty_seg, "dirty_ms": dirty_ms,
                "total_dirty_ms": total_dirty_ms, "seg_speedup": seg_speedup,
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "8000 vector shapes x 8 cubic curves x 16 segments, 60 cycles/segment at 3 GHz, 60 Hz budget; dirty mask 5% re-tessellates 400 shapes with 8 B/segment upload at 10 GB/s",
                "baseline": {"segments": "1024000", "frame_ms": mv.mp.nstr(frame_ms, 30),
                             "budget_ms": mv.mp.nstr(budget_ms, 30), "over_ms": mv.mp.nstr(over_ms, 30),
                             "max_fps": mv.mp.nstr(max_fps, 30), "valid": False},
                "axia": {"dirty_segments": "51200", "tess_ms": mv.mp.nstr(dirty_ms, 30),
                         "upload_ms": "0.04096", "total_ms": mv.mp.nstr(total_dirty_ms, 30),
                         "seg_speedup": "20", "headroom_ms": mv.mp.nstr(budget_ms - total_dirty_ms, 30),
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 20,48 ms > 16,667 ms (48,83 fps) -> 1,06496 ms (15,60 ms de folga), 20x menos segmentos",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
