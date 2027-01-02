#!/usr/bin/env python3
"""B-0059 L6 — deterministic Type A benchmark: transparency overdraw cliff vs front-to-back early-Z."""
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
TEST_REL = "axia/testes/b0059_overdraw_cliff.ax"
SRC_REL = "axia_barriers/barriers/B-0059/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4579122615220895966 4577130366860935335 4580794639632952046 4580296577542961888 4633092771548465281 4611650834055299072 4571153621781053440 4575230640451719402 4616207279229767696',
    'CLIFF 7 8 7',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4580794639632952046 4575230640451719402 4616207279229767696 4611650834055299072 8',
    'B0059-MECANISMO-OK',
]
SRC_MARKER = "B0059-MECANISMO-OK"
REF_NAMES = ['t_frag8', 't_mem8', 't_8', 't_7', 'fps8', 'shaded', 'trans', 't_eff', 'reduction']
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
    P = mp.mpf(2073600); t_op = mp.mpf("0.004"); R = mp.mpf("1.2e9"); Bm = mp.mpf("12.8e9")
    t_frag8 = P * 8 / R
    t_mem8 = P * 8 * 8 / Bm
    t_8 = t_op + t_frag8
    t_7 = t_op + P * 7 / R
    shaded = mp.mpf(255) / 128
    return {"t_frag8": t_frag8, "t_mem8": t_mem8, "t_8": t_8, "t_7": t_7, "fps8": 1 / t_8,
            "shaded": shaded, "trans": mp.mpf(1) / 256, "t_eff": t_op + P * shaded / R,
            "reduction": mp.mpf(8) / shaded}


def main():
    log = mv.EvidenceLog("B-0059:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0059_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0059:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0059:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0059_overdraw_cliff", EXPECTED_TEST)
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
                "scenario": '1080p, t_opaque=4 ms, R_frag=1.2 Gpx/s, B_mem=12.8 GB/s, 8 B/layer blend, alpha=0.5, 60 Hz budget 16.667 ms',
                "baseline": {"layers": 8, "shaded_layers": 8, "frame_ms": "17.824", "fps_raw": "56.10", "within_budget": False, "mem_ms": "10.368"},
                "axia": {**{"layers": 8, "alpha": 0.5, "shaded_layers": "1.9921875", "transmittance": "0.00390625", "frame_ms": "7.4425", "within_budget": True, "reduction": "4.0157x", "l_max_integer": 7}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: L=8 17.824 ms/56.1 fps -> early-Z 7.4425 ms, 4.016x menos camadas', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
