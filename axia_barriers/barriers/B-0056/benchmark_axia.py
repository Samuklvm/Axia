#!/usr/bin/env python3
"""B-0056 L6 — deterministic Type A benchmark: copy 4K full frame vs damage-tile composition."""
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
TEST_REL = "axia/testes/b0056_dwm_copy.ax"
SRC_REL = "axia_barriers/barriers/B-0056/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4574300255855931769 4600843714013764193 4605716451560200970 4558239379073070673 4584942217099699948 4590669220166325589 4757559669193441280',
    'TILES 576 48 12',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4574300255855931769 4558239379073070673 4600843714013764193 4584942217099699948 4622945017495814144 1',
    'B0056-MECANISMO-OK',
]
SRC_MARKER = "B0056-MECANISMO-OK"
REF_NAMES = ['t_full', 'r_full', 'd_max', 't_damage', 'r_damage', 'd_eff', 'b_req']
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
    S = mp.mpf(33177600); c = mp.mpf(2); B = mp.mpf("1e10"); hz = mp.mpf(60)
    rmax = mp.mpf(1) / 3
    t_full = c * S / B
    r_full = t_full * hz
    d_max = rmax / r_full
    d_eff = mp.mpf(1) / 12
    t_damage = c * S * d_eff / B
    r_damage = t_damage * hz
    b_req = c * S * hz / rmax
    return {"t_full": t_full, "r_full": r_full, "d_max": d_max, "t_damage": t_damage,
            "r_damage": r_damage, "d_eff": d_eff, "b_req": b_req}


def main():
    log = mv.EvidenceLog("B-0056:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0056_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0056:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0056:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0056_dwm_copy", EXPECTED_TEST)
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
                "scenario": '4K 3840x2160 RGBA8, c=2 copies, B=10 GB/s, 60 Hz, r_max=1/3; 32x18 tiles, 48 dirty (8x6)',
                "baseline": {"copies": 2, "bytes_per_frame": 66355200, "copy_time_ms": "6.63552", "budget_ratio": "0.3981312", "within_budget": False},
                "axia": {**{"dirty_tiles": 48, "total_tiles": 576, "bytes_per_frame": 5529600, "copy_time_ms": "0.55296", "budget_ratio": "0.0331776", "within_budget": True, "speedup": "12x", "d_max": "0.837...", "b_req_bytes_s": 11943936000}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: copia 66.355.200 B (ratio 0.398) -> 5.529.600 B (ratio 0.0332), ganho 12x', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
