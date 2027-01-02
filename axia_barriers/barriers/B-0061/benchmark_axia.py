#!/usr/bin/env python3
"""B-0061 L6 — deterministic Type A benchmark: shared-memory chunked texture upload without Resizable BAR."""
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
TEST_REL = "axia/testes/b0061_bar_transfer.ax"
SRC_REL = "axia_barriers/barriers/B-0061/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4599055117708377316 4595286436364903408 4749825437964991936 4753423961588686093 4607073793628107845 4607181989323766831 4696609298669633536',
    'CHUNKS 16384 256 1024 2048 1103',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4599055117708377316 4595286436364903408 4610604111715168654 4607073793628107845 256 4',
    'B0061-MECANISMO-OK',
]
SRC_MARKER = "B0061-MECANISMO-OK"
REF_NAMES = ['t64', 't4m', 'th64', 'th4m', 'eff4m', 'eff_rebar', 'c_min']
TOL_OVERRIDES = {}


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
    S = mp.mpf(1073741824); B = mp.mpf("6.4e9"); L = mp.mpf(8) / 10**6
    dma = S / B
    t64 = dma + 16384 * L
    t4m = dma + 256 * L
    c_min = mp.mpf((1073741824 + 1103 - 1) // 1103)
    return {"t64": t64, "t4m": t4m, "th64": S / t64, "th4m": S / t4m, "eff4m": dma / t4m,
            "eff_rebar": dma / (dma + L), "c_min": c_min}


def main():
    log = mv.EvidenceLog("B-0061:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0061_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0061:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0061:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0061_bar_transfer", EXPECTED_TEST)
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
                "scenario": '1 GiB texture, DMA 6.4 GB/s, per-chunk handshake 8 us, 64 KiB vs 4 MiB chunks, ReBAR direct reference',
                "baseline": {"chunk_bytes": 65536, "chunks": 16384, "time_ms": "298.84416", "throughput_gb_s": "3.593", "efficiency": "0.5614", "overhead": "0.4386"},
                "axia": {**{"chunk_bytes": 4194304, "chunks": 256, "time_ms": "169.82016", "throughput_gb_s": "6.322", "efficiency": "0.98806", "overhead": "0.01206", "speedup_vs_64k": "1.76x", "rebar_time_ms": "167.78016", "max_chunks_5pct": 1103}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 298.84 ms (56.1% da banda) -> 169.82 ms (98.8% da banda), teto ReBAR 167.78 ms', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
