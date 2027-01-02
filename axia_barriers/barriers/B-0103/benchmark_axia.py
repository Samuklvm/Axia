#!/usr/bin/env python3
"""B-0103 L6 - deterministic Type A benchmark: off-chip MSAA resolve vs on-tile resolve."""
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
EXPECTED_TEST = ("BITS 4701656855905042432 4729007345084923904 4710664055159783424 "
                 "4760168861825761280 4741632624789815296 4625478292286210048 "
                 "4635689042360486446 4609029110820021425 4590641165743046823 "
                 "4674736413210574848")
EXPECTED_MEC = "MECANISMO 32768 262144 4456448 8323072 4625478292286210048"
MEC_MARKER = "B0103-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0103:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0103_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0103:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0103:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0103_msaa_resolve.ax", "b0103_msaa_resolve")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            pixels = mv.mp.mpf(2073600)
            off_frame = mv.mp.mpf(141004800)
            tile_frame = mv.mp.mpf(8294400)
            off_bw = mv.mp.mpf(16920576000)
            tile_bw = mv.mp.mpf(995328000)
            ratio = mv.mp.mpf(17)
            budget = mv.mp.mpf(12) * mv.mp.mpf(10) ** 9
            max_fps_off = budget / off_frame
            util_off = off_bw / budget
            util_tile = tile_bw / budget
            tile_bytes = mv.mp.mpf(32768)
            refs = {
                "pixels": pixels, "off_frame": off_frame, "tile_frame": tile_frame,
                "off_bw": off_bw, "tile_bw": tile_bw, "ratio": ratio,
                "max_fps_off": max_fps_off, "util_off": util_off, "util_tile": util_tile,
                "tile_bytes": tile_bytes,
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
                "scenario": "1920x1080, MSAA 8x, RGBA8 4 B/sample, 120 Hz target, 12 GB/s mobile DRAM budget; off-chip resolve traffic 68 B/px vs on-tile 4 B/px; 32x32 tile = 32 KiB in 256 KiB SRAM",
                "baseline": {"frame_bytes": "141004800", "bandwidth_Bps": "16920576000",
                             "budget_utilization": mv.mp.nstr(util_off, 30),
                             "max_fps": mv.mp.nstr(max_fps_off, 30),
                             "budget_status": "141.0% EXCEEDED", "valid": False},
                "axia": {"frame_bytes": "8294400", "bandwidth_Bps": "995328000",
                         "budget_utilization": mv.mp.nstr(util_tile, 30),
                         "max_fps": mv.mp.nstr(budget / tile_frame, 30),
                         "ratio": "17", "bytes_saved_per_frame": "132710400",
                         "tile_bytes": "32768", "tiles_in_256KiB_sram": "8",
                         "budget_status": "8.29% OK", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 16,92 GB/s (141%, 85,10 fps) -> 0,995 GB/s (8,29%, 1.446,8 fps), reducao exata 17x",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
