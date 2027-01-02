#!/usr/bin/env python3
"""B-0057 L6 — deterministic Type A benchmark: ASPM L1.2 wake latency unbatched vs single-batch."""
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
TEST_REL = "axia/testes/b0057_aspm_wake.ax"
SRC_REL = "axia_barriers/barriers/B-0057/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4589462345009760611 4562773674082579822 4633619564150564355 4607040573142462432 4588450926194322725 4706705813299789824 4706710211346300928',
    'WAKE 1024 1 563 1024',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4598469544264501479 4572002234266205328 4633271209671089199 4591075238638069548 7 4096',
    'B0057-MECANISMO-OK',
]
SRC_MARKER = "B0057-MECANISMO-OK"
REF_NAMES = ['t_un', 't_bat', 'speedup', 'over_un', 'over_bat', 's_min', 's_lote_min']
TOL_OVERRIDES = {"t_un": "5e-13", "speedup": "5e-13"}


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
    N = mp.mpf(1024); S = mp.mpf(8192); L = mp.mpf(64) / 10**6; B = mp.mpf(8) * 10**9
    t_un = N * (L + S / B)
    t_bat = L + N * S / B
    speedup = t_un / t_bat
    over_un = L / (L + S / B)
    over_bat = L / t_bat
    return {"t_un": t_un, "t_bat": t_bat, "speedup": speedup, "over_un": over_un,
            "over_bat": over_bat, "s_min": mp.mpf(4608000), "s_lote_min": mp.mpf(563 * 8192)}


def main():
    log = mv.EvidenceLog("B-0057:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0057_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0057:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0057:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0057_aspm_wake", EXPECTED_TEST)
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
                "scenario": 'PCIe ASPM L1.2 exit 64 us, B=8 GB/s, 1024 requests x 8 KiB (8 MiB), target overhead <= 10%',
                "baseline": {"wakes": 1024, "requests": 1024, "bytes": 8388608, "time_ms": "66.584576", "overhead_fraction": "0.984252", "throughput_mb_s": 126.0},
                "axia": {**{"wakes": 1, "requests": 1024, "bytes": 8388608, "time_ms": "1.112576", "overhead_fraction": "0.057524", "speedup": "59.85x", "min_batch_requests": 563, "min_batch_bytes": 4612096}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 1024 despertares/66.58 ms -> 1 despertar/1.113 ms; sobrecarga 98.4% -> 5.75%', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
