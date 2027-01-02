#!/usr/bin/env python3
"""B-0050 L6 — deterministic Type A benchmark: emulator baseline vs batched exits + zero-copy."""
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
EXPECTED_TEST = "BITS 4616775086006316565 4608821729064380269 4625483921785744261 4623994356208991470 4633465764921445808 4634776062073746979 4608207617907344390 4614644394722200195 4625759767262920704"
EXPECTED_MEC = "MECANISMO 4616775086006316565 4608821729064380269 4608207617907344390 4614644394722200195"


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
    log = mv.EvidenceLog("B-0050:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0050_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0050:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0050:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0050_android_vulkan.ax", "b0050_android_vulkan")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0050-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            n = mv.mp.mpf(800); td0 = mv.mp.mpf("2.5"); td1 = mv.mp.mpf("1.4"); e0 = mv.mp.mpf(40); e1 = mv.mp.mpf(8)
            te = mv.mp.mpf(18); c0 = mv.mp.mpf("1.8"); c1 = mv.mp.mpf("0.1"); gpu = mv.mp.mpf("12.5")
            oh_base = (n * td0 + e0 * te) / 1000 + c0
            oh_ax = (n * td1 + e1 * te) / 1000 + c1
            frame_base = gpu + oh_base
            frame_ax = gpu + oh_ax
            refs = {
                "oh_base_ms": oh_base,
                "oh_ax_ms": oh_ax,
                "frame_base_ms": frame_base,
                "frame_ax_ms": frame_ax,
                "fps_base": mv.mp.mpf(1000) / frame_base,
                "fps_ax": mv.mp.mpf(1000) / frame_ax,
                "speedup": frame_base / frame_ax,
                "oh_reduction": oh_base / oh_ax,
                "copy_reduction": c0 / c1,
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["oh_base_ms", "oh_ax_ms", "speedup", "oh_reduction"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            if not (frame_ax < mv.mp.mpf(1000) / 60 < frame_base):
                raise mv.VerificationError("60 Hz budget boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "800 draws/frame, 40 VM exits @18 us, 1.8 ms readback, GPU 12.5 ms; Axia 1.4 us/draw, 8 exits, 0.1 ms zero-copy",
                "baseline": {
                    "overhead_ms": mv.mp.nstr(oh_base, 30),
                    "frame_ms": mv.mp.nstr(frame_base, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / frame_base, 30),
                    "meets_60hz": False,
                    "valid": False,
                },
                "axia": {
                    "overhead_ms": mv.mp.nstr(oh_ax, 30),
                    "frame_ms": mv.mp.nstr(frame_ax, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / frame_ax, 30),
                    "frame_speedup": mv.mp.nstr(frame_base / frame_ax, 30),
                    "overhead_reduction": mv.mp.nstr(oh_base / oh_ax, 30),
                    "vm_exits": "40 -> 8 (5x)",
                    "readback_reduction": "18x",
                    "meets_60hz": True,
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 17.02 ms (58.75 FPS) -> 13.864 ms (72.13 FPS), overhead 3.3138x menor, copia 18x", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
