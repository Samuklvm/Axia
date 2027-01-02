#!/usr/bin/env python3
"""B-0097 L6 - deterministic Type A benchmark: per-op FUSE vs batched io_uring."""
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
EXPECTED_TEST = ("BITS 4614306753122547343 4588447444350156144 4632940658964423235 "
                 "4695119159766286336 4668097562002063360 4674417324193519706 "
                 "4700220320060926398 4634204016564240384")
EXPECTED_MEC = "MECANISMO 8192 128 64 4674173463257153536 4648390355390457446"
MEC_MARKER = "B0097-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0097:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0097_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0097:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0097:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0097_fuse_ctx.ax", "b0097_fuse_ctx")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            N = mv.mp.mpf(400000)
            t_base = mv.mp.mpf(9887) / mv.mp.mpf(3125)
            t_mech = mv.mp.mpf(23) / mv.mp.mpf(400)
            speedup = t_base / t_mech
            sw_base = mv.mp.mpf(800000)
            sw_mech = mv.mp.mpf(12500)
            fps_base = mv.mp.mpf(100000) / t_base
            fps_mech = mv.mp.mpf(100000) / t_mech
            ratio = sw_base / sw_mech
            refs = {"t_base": t_base, "t_mech": t_mech, "speedup": speedup,
                    "switches_base": sw_base, "switches_mech": sw_mech,
                    "fps_base": fps_base, "fps_mech": fps_mech, "switch_ratio": ratio}
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "100k files x 4 KiB, 4 FUSE ops/file, 3 us context switch, 10 GB/s copy, OverlayFS 1.5 us/op; batch=64 io_uring, zero-copy, cached overlay 0.05 us/op",
                "baseline": {"seconds": mv.mp.nstr(t_base, 30), "context_switches": 800000,
                             "files_per_s": mv.mp.nstr(fps_base, 30), "valid": False},
                "axia": {"seconds": mv.mp.nstr(t_mech, 30), "batches": 6250, "context_switches": 12500,
                         "speedup": mv.mp.nstr(speedup, 30), "switch_ratio": 64,
                         "files_per_s": mv.mp.nstr(fps_mech, 30), "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 3,16384 s -> 0,0575 s (55,02x), 800.000 -> 12.500 trocas (64x)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
