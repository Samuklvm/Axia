#!/usr/bin/env python3
"""B-0110 L6 — deterministic Type A benchmark: world-space FP16 vs camera-relative FP16."""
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
    "BITS 4679235614791434240 4557642822898941952 4616189618054758400 "
    "4620693217682128896 4553139223271571456 4670232813583204352 "
    "4674736413210574848 4611686018427387904 4548635623644200960 "
    "4679240012837945344 4679231218892406784 4562146422526312448"
)
EXPECTED_FP16 = "FP16 6 6 0 16384 32768 65504"
EXPECTED_MEC = (
    "MECANISMO 4616189618054758400 4553139223271571456 4670232813583204352 "
    "4611686018427387904 4548635623644200960 6 0"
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
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0110:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0110_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0110:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0110:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0110_fp16_mediump.ax", "b0110_fp16_mediump")
        if EXPECTED_BITS not in lines or EXPECTED_FP16 not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0110-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["max_fp16", "u", "passo_4096", "passo_10000", "passo_local", "razao_4096",
                 "razao_10000", "erro_4096", "erro_local", "q256", "q255", "passo_1"]
        with mv.mp.workdps(100):
            u = mv.mp.mpf(1) / 2048
            refs = {
                "max_fp16": mv.mp.mpf(65504),
                "u": u,
                "passo_4096": mv.mp.mpf(4),
                "passo_10000": mv.mp.mpf(8),
                "passo_local": mv.mp.mpf(1) / 4096,
                "razao_4096": mv.mp.mpf(16384),
                "razao_10000": mv.mp.mpf(32768),
                "erro_4096": u * 4096,
                "erro_local": u * mv.mp.mpf(1) / 4,
                "q256": mv.mp.mpf(65536),
                "q255": (mv.mp.mpf(2047) / 8) ** 2,
                "passo_1": mv.mp.mpf(1) / 1024,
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
                "scenario": "mediump binary16 (10 bits de mantissa), detalhe de 0,25 m a 4096 m e 10000 m; 6 bases 1024..16384",
                "baseline": {
                    "name": "coordenadas de mundo em FP16",
                    "spacing_4096_m": 4,
                    "spacing_10000_m": 8,
                    "max_abs_error_4096_m": "2",
                    "world_collapses": "6/6 bases",
                    "detail_0_25m_preserved": False,
                    "valid": False,
                },
                "axia": {
                    "name": "camera-relative: subtrai a camera antes do FP16 (local 0..0,25 m)",
                    "spacing_local_025_m": "1/4096 = 0.000244140625",
                    "ratio_spacing_4096": "16384x",
                    "ratio_spacing_10000": "32768x",
                    "max_abs_error_local_m": "1/8192 = 0.0001220703125",
                    "local_collapses": 0,
                    "detail_0_25m_preserved": True,
                    "max_finite": 65504,
                    "sqrt_overflow_representable_boundary": "255.875 (square 65472.015625) finito; 256 (65536) infinito",
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: mundo FP16 em 4096 m tem passo 4 m (6/6 colapsos de 0,25 m); camera-relative tem passo 2^-12 m (0 colapsos, razao 16384x)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
