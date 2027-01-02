#!/usr/bin/env python3
"""B-0062 L6 — deterministic Type A benchmark: uncompressed shader variant cache vs IR + specialization records."""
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
TEST_REL = "axia/testes/b0062_shader_cache.ax"
SRC_REL = "axia_barriers/barriers/B-0062/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4645459718707609984 4607158951098712064 4644712415694771541 4607156030520950784 4638709815214866432 4631952216750555136 4608695346799837184',
    'CACHE 1048576 51539607552 134283264 4096',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4638707616191610880 4681491812651630592 4713017010043224064 256 8',
    'B0062-MECANISMO-OK',
]
SRC_MARKER = "B0062-MECANISMO-OK"
REF_NAMES = ['ratio', 'economia', 'quente_ratio', 'quente_saving', 'compacto_mib', 'disk_gib', 'ratio_n1']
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
    N = mp.mpf(1048576); Bv = mp.mpf(49152); r = mp.mpf(128); Bir = mp.mpf(65536); U = mp.mpf(4096)
    bruto = N * Bv; compacto = Bir + N * r
    hot_b = U * Bv; hot_c = Bir + U * r
    return {"ratio": bruto / compacto, "economia": 1 - compacto / bruto,
            "quente_ratio": hot_b / hot_c, "quente_saving": 1 - hot_c / hot_b,
            "compacto_mib": compacto / (1024 * 1024), "disk_gib": bruto / (1024 ** 3),
            "ratio_n1": (Bir + r) / Bv}


def main():
    log = mv.EvidenceLog("B-0062:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0062_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0062:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0062:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0062_shader_cache", EXPECTED_TEST)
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
                "scenario": '20 feature toggles (1,048,576 variants), 48 KiB binary each, 64 KiB IR, 128 B record, hot set 4096',
                "baseline": {"variants": 1048576, "disk_bytes": 51539607552, "disk_gib": 48.0, "hot_set_bytes": 201326592, "hot_set_mib": 192.0},
                "axia": {**{"variants": 1048576, "ir_bytes": 65536, "record_bytes": 128, "disk_bytes": 134283264, "disk_mib": "128.0625", "ratio": "383.8x", "saving": "0.9974", "hot_set_bytes": 589824, "hot_set_ratio": "341.33x", "n1_overhead_bytes": 16512}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 48 GiB -> 128.06 MiB (383.8x, 99.74%); conjunto quente 192 MiB -> 576 KiB (341.3x)', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
