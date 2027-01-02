#!/usr/bin/env python3
"""B-0104 L6 — deterministic Type A benchmark: unpadded vs padded atlas bilinear filtering."""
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
    "BITS 4593390144941195264 4606091703265263616 4608378687451037696 "
    "4598456694521987072 4670232813583204352 4671429082234224640"
)
EXPECTED_ATLAS = "ATLAS 4096 496 0 496 4096 5184"
EXPECTED_MEC = "MECANISMO 4604930618986332160 0 1 0 0 0 17 4608378687451037696"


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
    log = mv.EvidenceLog("B-0104:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0104_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0104:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0104:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0104_texture_bleed.ax", "b0104_texture_bleed")
        if EXPECTED_BITS not in lines or EXPECTED_ATLAS not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0104-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        names = ["frac_bleed", "frac_segura", "razao_mem", "overhead", "bytes0", "bytes1"]
        with mv.mp.workdps(100):
            S = mv.mp.mpf(16)
            G = mv.mp.mpf(1)
            p = S + 2 * G
            refs = {
                "frac_bleed": mv.mp.mpf(31) / 256,
                "frac_segura": mv.mp.mpf(225) / 256,
                "razao_mem": (p / S) ** 2,
                "overhead": (p / S) ** 2 - 1,
                "bytes0": mv.mp.mpf(16384),
                "bytes1": mv.mp.mpf(20736),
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
            mec_toks = lines2[0].split()
            mec_frac = mv.mp.mpf(b2f(int(mec_toks[1])))
            if abs(mec_frac - mv.mp.mpf(3) / 4) > mv.mp.mpf("1e-15"):
                raise mv.VerificationError("mechanism weight 0.75 mismatch")
            table = {
                "classification": "A",
                "scenario": "atlas 4x4 de telas 16x16 RGBA8: G=0 sem gutter vs G=1 com gutter de 1 texel",
                "baseline": {
                    "gutter_texels": 0,
                    "atlas_dims": "64x64",
                    "texels": 4096,
                    "bytes": 16384,
                    "samples": 4096,
                    "bleeding_samples": 496,
                    "bleed_fraction": "31/256 = 0.12109375",
                    "cross_tile_bleed": True,
                    "valid": False,
                },
                "axia": {
                    "gutter_texels": 1,
                    "stride_px": 18,
                    "atlas_dims": "72x72",
                    "texels": 5184,
                    "bytes": 20736,
                    "bleeding_samples": 0,
                    "gutter_absorbed_samples": 496,
                    "memory_ratio": "81/64 = 1.265625",
                    "overhead_fraction": "17/64 = 0.265625",
                    "valid": True,
                    "axia_f64_bits": bits_out,
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table",
                 "label": "Tipo A: sangramento 31/256 (496/4096) -> 0 com gutter 1 texel; custo 81/64 de memoria (17/64 de overhead)",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
