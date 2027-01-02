#!/usr/bin/env python3
"""B-0040 L6 — deterministic Type A benchmark: serial rANS vs 4 interleaved lanes."""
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
EXPECTED_BITS = "BITS 4616189618054758400 4598175219545276416 4629137466983448576 4645375054702444544"
EXPECTED_MODEL = "RANS 31 30 128 4 379"
EXPECTED_MEC = "MECANISMO 4616189618054758400 32 8 7 6 87"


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
    log = mv.EvidenceLog("B-0040:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0040_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0040:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0040:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0040_huffman_serial.ax", "b0040_huffman_serial")
        if EXPECTED_BITS not in lines or EXPECTED_MODEL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0040-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        expected_tokens = EXPECTED_BITS.split()[1:]
        if toks[1:] != expected_tokens:
            raise mv.VerificationError(f"pinned BITS mismatch: {toks!r}")
        with mv.mp.workdps(100):
            checksum = sum((i % 7) * ((i * 13 + i // 3) % 4) for i in range(128))
            refs = {
                "speedup": mv.mp.mpf(128) / mv.mp.mpf(32),
                "ratio": mv.mp.mpf(32) / mv.mp.mpf(128),
                "lane_bytes": mv.mp.mpf(30),
                "checksum": mv.mp.mpf(checksum),
            }
            rel = {}
            for name, ref in refs.items():
                idx = list(refs).index(name) + 1
                val = mv.mp.mpf(b2f(int(toks[idx])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "rANS N=128 simbolos, M=4096, L=65536: 1 estado serial (31 B) vs 4 estados intercalados (30 B)",
                "baseline": {"states": 1, "critical_path_steps": 128, "bytes": 31, "valid": False},
                "axia": {"states": 4, "critical_path_steps": 32, "depth_speedup": "4x", "bytes": 30,
                         "checksum": 379, "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: profundidade 128 -> 32 (4x), bytes 31 -> 30, checksum 379 identico", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
