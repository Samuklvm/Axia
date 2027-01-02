#!/usr/bin/env python3
"""B-0060 L6 — deterministic Type A benchmark: mipmap thrashing vs pinned mip-tail residency."""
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
TEST_REL = "axia/testes/b0060_mipmap_thrash.ax"
SRC_REL = "axia_barriers/barriers/B-0060/src/mecanismo.ax"
EXPECTED_TEST = [
    'BITS 4594003723496936347 4620723089810759265 4604180019048437077 4602678819172646912 4575989325059511957 4598175219142623226 4725777208897961984',
    'MIP 13 6 12 4',
    'AXIA-OK',
]
EXPECTED_SRC = [
    'MECANISMO 4600925174727507304 4594003723496936347 4716770009374785536 36 0 4',
    'B0060-MECANISMO-OK',
]
SRC_MARKER = "B0060-MECANISMO-OK"
REF_NAMES = ['t_reload', 'ratio', 'fallback', 'detalhe', 'swap', 'tail_share', 'chain']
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
    chain = mp.mpf(89478484); tail = mp.mpf(22369620); N = mp.mpf(12)
    budget = mp.mpf(1) / 60
    t_reload = N * chain / (mp.mpf(8) * 10**9)
    return {"t_reload": t_reload, "ratio": t_reload / budget, "fallback": mp.mpf(8) / 12,
            "detalhe": mp.mpf("0.5"), "swap": mp.mpf(67108864) / (mp.mpf(8) * 10**9),
            "tail_share": tail / chain, "chain": chain}


def main():
    log = mv.EvidenceLog("B-0060:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0060_l6_"))
    try:
        def run3(rel: str, name: str, expected_lines):
            src = REPO / rel
            exe = tmp / f"{name}.exe"
            b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
                meta_path=str(outdir / f"{name}.build.meta.json"), label="B-0060:L6:build:{name}")
            if b.exit_code != 0:
                raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
            outs = []
            for i in range(3):
                r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                    stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                    meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label="B-0060:L6:run:{name}:{i}")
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

        exe, lines = run3(TEST_REL, "b0060_mipmap_thrash", EXPECTED_TEST)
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
                "scenario": '12 textures 4096x4096 RGBA8, chain 89,478,484 B, VRAM 512 MiB, PCIe 8 GB/s, cyclic scan cache 6 < 12',
                "baseline": {"resident_full_chains": 6, "visible_textures": 12, "reload_bytes_frame": 1073741808, "reload_time_ms": "134.217726", "budget_ratio": "8.053", "within_budget": False},
                "axia": {**{"pinned_tails_bytes": 268435440, "base_slots": 4, "reload_bytes_frame_steady": 0, "within_budget": True, "fallback_textures": 8, "detail_ratio": 0.5, "single_swap_ms": "8.388608"}, "axia_f64_bits": axia_bits, "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": 'Tipo A: thrash 1.07 GB/quadro (134.2 ms) -> 0 B/quadro; custo 8/12 texturas em meio detalhe', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
