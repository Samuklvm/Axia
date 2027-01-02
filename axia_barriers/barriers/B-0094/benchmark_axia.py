#!/usr/bin/env python3
"""B-0094 L6 — deterministic Type A benchmark: 128 MiB blocks vs 64 KiB micro-blocks."""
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
from mpmath import mp  # noqa: E402

BARRIER_DIR = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
EXPECTED_TEST = "BITS 4674736413210574848 4625196817309499392 4643429982674480526 4593890386773405070 4656722014701092864 4744992567397554586 4745292807372712619 4724576249086808336 4616377268039232170"
EXPECTED_EXTRA = "BLOCOS 64 131072 4096"
EXPECTED_MEC = "MECANISMO 4674736413210574848 4625196817309499392 4656722014701092864 4643429982674480526 4593890386773405070 13421772800 6553600"
MEC_MARKER = "B0094-MECANISMO-OK"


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
    log = mv.EvidenceLog("B-0094:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0094_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0094:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0094:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0094_block_amp.ax", "b0094_block_amp")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            B = mp.mpf(134217728)
            b = mp.mpf(65536)
            r = mp.mpf(4096)
            D = mp.mpf(500000000)
            S = mp.mpf(8589934592)
            big_amp = B / r
            small_amp = b / r
            big_lat = B / D * 1000
            comp_big = S / 5
            comp_small = S / (mp.mpf(48) / 10)
            overhead = comp_small - comp_big
            refs = {
                "big_amp": big_amp,
                "small_amp": small_amp,
                "big_lat_ms": big_lat,
                "small_lat_ms": b / D * 1000,
                "amp_gain": big_amp / small_amp,
                "comp_big": comp_big,
                "comp_small": comp_small,
                "overhead": overhead,
                "pct": overhead / comp_big * 100,
            }
            rel = {}
            for idx, (name, ref) in enumerate(refs.items()):
                val = mp.mpf(b2f(int(toks[idx + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mp.nstr(err, 6)}")
                rel[name] = mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "S=8 GiB archive, 4 KiB point reads, D=500 MB/s: 128 MiB blocks vs 64 KiB micro-blocks",
                "baseline": {"block": "128 MiB", "blocks": 64, "amp": 32768, "read_lat_ms": "268.435456",
                             "valid": False},
                "axia": {"block": "64 KiB", "blocks": 131072, "amp": 16, "read_lat_ms": "0.131072",
                         "gain": "2048x", "comp_ratio": "4.8x (5.0x baseline)",
                         "storage_bytes": "1789569706.67 (1717986918.4 baseline)",
                         "overhead_bytes": "71582788.27 (+4.1667%)",
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 268,435 ms -> 0,131 ms (2048x); amp 32768 -> 16; custo honesto 4,1667%",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
