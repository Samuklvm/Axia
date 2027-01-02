#!/usr/bin/env python3
"""B-0058 L6 — deterministic Type A benchmark: TBDR tile spill vs two-pass fit."""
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
TEST_REL = "axia/testes/b0058_tbdr_spill.ax"
SRC_REL = "axia_barriers/barriers/B-0058/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4638707616191610880 4683743612465315840 4733248023994302464 4737751623621672960 4581822743088458545 4554755810606000020 4556261064922414720 4634237376561480165',
    'TILES 2040 2 4080',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4581822743088458545 4556261064922414720 4632479554170926758 4545649441655118766 2 0',
    'B0058-MECANISMO-OK',
]
SRC_MARKER = "B0058-MECANISMO-OK"
REF_NAMES = ['b_max', 'overflow', 'spill', 'dram', 't_spill', 't_dram_fit', 't_fit_total', 'gain']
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
    T = mp.mpf(32); C = mp.mpf(131072); b = mp.mpf(256); tiles = mp.mpf(2040)
    b_max = C / (T * T)
    overflow = T * T * b - C
    spill = tiles * overflow
    dram = 2 * spill
    t_spill = dram / mp.mpf(25) / 10**9
    t_dram_fit = mp.mpf(8294400) / mp.mpf(25) / 10**9
    t_fit_total = t_dram_fit + mp.mpf(4080) * mp.mpf(20) / 10**9
    return {"b_max": b_max, "overflow": overflow, "spill": spill, "dram": dram,
            "t_spill": t_spill, "t_dram_fit": t_dram_fit, "t_fit_total": t_fit_total,
            "gain": dram / mp.mpf(8294400)}


def main():
    log = mv.EvidenceLog("B-0058:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0058_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0058:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0058:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0058_tbdr_spill", EXPECTED_TEST)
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
                "scenario": '1920x1080, tiles 32x32 (2040 tiles), SRAM 128 KiB/tile, b=256 B/px, DRAM 25 GB/s, 60 Hz',
                "baseline": {"passes": 1, "bytes_per_pixel": 256, "overflow_per_tile": 131072, "spill_bytes_frame": 267386880, "dram_bytes_frame": 534773760, "time_ms": "21.3909504", "within_budget": False},
                "axia": {**{"passes": 2, "bytes_per_pixel_per_pass": 128, "b_max_bytes_px": 128, "spill_bytes_frame": 0, "dram_bytes_frame": 8294400, "time_ms": "0.413376", "setup_tiles": 4080, "within_budget": True, "gain_dram": "64.47x"}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: spill 534.77 MB (21.39 ms, estoura 16.67 ms) -> 8.29 MB + setup (0.413 ms), zero spill', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
