#!/usr/bin/env python3
"""B-0048 L6 — deterministic Type A benchmark: naive vs cached/batched API translation."""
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
EXPECTED_TEST = "BITS 4662219572839972864 4656620859631337472 4625478292286210048 4624084991151492301 4633475493095106921 4634717796200874451 4608137727811883877 4612742418339980983 4620693217682128896"
EXPECTED_MEC = "MECANISMO 4662219572839972864 4656620859631337472 4608137727811883877 4612742418339980983 4620693217682128896"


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
    log = mv.EvidenceLog("B-0048:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0048_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0048:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0048:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0048_api_translation.ax", "b0048_api_translation")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0048-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            n = mv.mp.mpf(2000); cc = mv.mp.mpf("0.8"); cs = mv.mp.mpf("1.2"); cb = mv.mp.mpf("0.5"); b = mv.mp.mpf(8); gpu = mv.mp.mpf(12)
            oh_base = n * (cc + cs + cb)
            oh_ax = n * cc + (n / b) * (cs + cb)
            frame_base = gpu + oh_base / 1000
            frame_ax = gpu + oh_ax / 1000
            refs = {
                "oh_base_us": oh_base,
                "oh_ax_us": oh_ax,
                "frame_base_ms": frame_base,
                "frame_ax_ms": frame_ax,
                "fps_base": mv.mp.mpf(1000) / frame_base,
                "fps_ax": mv.mp.mpf(1000) / frame_ax,
                "speedup": frame_base / frame_ax,
                "tax_reduction": oh_base / oh_ax,
                "pipe_gain": mv.mp.mpf(64) / mv.mp.mpf(8),
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["oh_base_us", "oh_ax_us", "speedup", "tax_reduction", "pipe_gain"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            if not (frame_ax < mv.mp.mpf(1000) / 60 < frame_base):
                raise mv.VerificationError("60 Hz budget boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "N=2000 draws/frame, c_call=0.8 us, c_state=1.2 us, c_batch=0.5 us, b=8, GPU=12 ms, 64 pipelines",
                "baseline": {
                    "overhead_us": mv.mp.nstr(oh_base, 30),
                    "frame_ms": mv.mp.nstr(frame_base, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / frame_base, 30),
                    "pipeline_hitch_ms": "608.0",
                    "valid": False,
                },
                "axia": {
                    "overhead_us": mv.mp.nstr(oh_ax, 30),
                    "frame_ms": mv.mp.nstr(frame_ax, 30),
                    "fps": mv.mp.nstr(mv.mp.mpf(1000) / frame_ax, 30),
                    "frame_speedup": mv.mp.nstr(frame_base / frame_ax, 30),
                    "tax_reduction": mv.mp.nstr(oh_base / oh_ax, 30),
                    "pipeline_hitch_ms": "76.0",
                    "pipeline_gain": "8x",
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 17.0 ms (58.82 FPS) -> 14.025 ms (71.30 FPS), imposto 2.469x menor, pipeline 8x", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
