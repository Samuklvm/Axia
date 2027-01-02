#!/usr/bin/env python3
"""B-0102 L6 - deterministic Type A benchmark: 16-bit UNORM Z vs reversed-Z float32."""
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
EXPECTED_TEST = ("BITS 4579948969400313273 4609550184500193656 4630565071471645286 "
                 "4594536274452681318 4535989397383806976 4643211215818981376 "
                 "4701758079695323152 4612947270592214794")
EXPECTED_MEC = "MECANISMO 5 4547007859962501093 4532677123794496146 4592650001280562838"
MEC_MARKER = "B0102-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0102:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0102_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0102:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0102:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0102_zbuf16.ax", "b0102_zbuf16")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            n = mv.mp.mpf(1) / 10
            f = mv.mp.mpf(1000)

            def res16(z):
                return z * z * (f - n) / (f * n * 65535)

            r16_10 = res16(mv.mp.mpf(10))
            r16_100 = res16(mv.mp.mpf(100))
            r16_500 = res16(mv.mp.mpf(500))
            r24_500 = r16_500 / 256
            deriv500 = n * f / ((f - n) * mv.mp.mpf(500) ** 2)
            rrev_500 = (mv.mp.mpf(1) / mv.mp.mpf(2) ** 37) / deriv500
            ratio_16_24 = r16_500 / r24_500
            ratio_16_rev = r16_500 / rrev_500
            thresh = mv.mp.sqrt(mv.mp.mpf(21845) / mv.mp.mpf(3333))
            refs = {
                "r16_10": r16_10, "r16_100": r16_100, "r16_500": r16_500,
                "r24_500": r24_500, "rrev_500": rrev_500, "ratio_16_24": ratio_16_24,
                "ratio_16_rev": ratio_16_rev, "thresh": thresh,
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
                "scenario": "Perspective n=0.1 m f=1000 m; 16-bit UNORM Z-buffer resolution at z=10/100/500 m vs 24-bit nominal 256x and reversed-Z float32 ULP",
                "baseline": {"format": "16-bit UNORM", "resolution_10m_m": mv.mp.nstr(r16_10, 30),
                             "resolution_100m_m": mv.mp.nstr(r16_100, 30),
                             "resolution_500m_m": mv.mp.nstr(r16_500, 30),
                             "one_mm_fails_after_m": mv.mp.nstr(thresh, 30), "valid": False},
                "axia": {"format": "reversed-Z float32", "resolution_500m_m": mv.mp.nstr(rrev_500, 40),
                         "gain_vs_16bit_at_500m": mv.mp.nstr(ratio_16_rev, 30),
                         "nominal_24bit_gain": "256", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 16 bits 38,14 m em z=500 -> reversed-Z float32 1,82e-5 m (~2,1M x); limiar 1 mm em 2,56 m",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
