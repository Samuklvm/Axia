#!/usr/bin/env python3
"""B-0092 L6 — deterministic Type A benchmark: UTF-16 vs compact UTF-8 string corpus."""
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
EXPECTED_TEST = "BITS 4710986074627768320 4706740173038157824 4611220128810763370 4706187943323107328 4631849862213569443 4610184818551597739 4630601136862343987"
EXPECTED_EXTRA = "MEM 8800000 4640000 100000 1"
EXPECTED_MEC = "MECANISMO 4710986074627768320 4706740173038157824 4611220128810763370 4631849862213569443 85000"
MEC_MARKER = "B0092-MECANISMO-OK"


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


def main():
    log = mv.EvidenceLog("B-0092:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0092_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0092:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0092:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0092_utf16_waste.ax", "b0092_utf16_waste")
        if EXPECTED_TEST not in lines or EXPECTED_EXTRA not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != MEC_MARKER:
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        with mp.workdps(100):
            u16 = mp.mpf(100000) * (64 + 24)
            u8 = mp.mpf(85000) * 40 + mp.mpf(10000) * 72 + mp.mpf(5000) * 104
            p16 = mp.mpf(6400000)
            p8 = mp.mpf(3840000)
            refs = {
                "u16": u16,
                "u8": u8,
                "ratio": u16 / u8,
                "saved": u16 - u8,
                "saved_pct": (u16 - u8) / u16 * 100,
                "payload_ratio": p16 / p8,
                "avg_u8": p8 / 100000,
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
                "scenario": "100,000 strings x 32 cp: 85% ASCII, 10% Latin-1, 5% CJK; UTF-16 headers 24 B vs UTF-8 headers 8 B",
                "baseline": {"encoding": "UTF-16", "bytes": 8800000, "bytes_per_avg_string": "88", "valid": False},
                "axia": {"encoding": "UTF-8 compacto", "bytes": 4640000, "bytes_per_avg_string": "46.4",
                         "ratio": "55/29 (1.8966x)", "saved_bytes": 4160000, "saved_pct": "520/11 (47.27%)",
                         "payload_ratio": "5/3 (1.6667x)", "avg_utf8_payload": "38.4 B",
                         "honest_scope": "CJK puro (3 B/cp) ou emoji podem inverter o ganho; depende do corpus",
                         "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 8,8 MB -> 4,64 MB (1,8966x, -47,27%); payload 5/3; escopo CJK declarado",
                 "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
