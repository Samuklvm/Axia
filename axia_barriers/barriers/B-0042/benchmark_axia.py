#!/usr/bin/env python3
"""B-0042 L6 — deterministic Type A benchmark: 512 KiB LUT vs factored 2x2 KiB."""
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
EXPECTED_BITS = "BITS 4616713292430034039 4607182418800017408 4584664420663164928 4648805530981105664"
EXPECTED_MODEL = "CACHE 1024 1024 64 2048"
EXPECTED_MEC = "MECANISMO 4616713292430034039 1024 64 4648805530981105664"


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
    log = mv.EvidenceLog("B-0042:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0042_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0042:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0042:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0042_l1d_thrash.ax", "b0042_l1d_thrash")
        if EXPECTED_BITS not in lines or EXPECTED_MODEL not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0042-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[1:] != EXPECTED_BITS.split()[1:]:
            raise mv.VerificationError(f"pinned BITS mismatch: {toks!r}")
        with mv.mp.workdps(100):
            rho_base = mv.mp.mpf(1024) / 1024
            rho_fac = mv.mp.mpf(64) / 2048
            speedup = (1 + rho_base * 11) / (2 * (1 + rho_fac * 11))
            refs = {
                "speedup": speedup,
                "taxa_base": rho_base,
                "taxa_fac": rho_fac,
                "tmax": mv.mp.mpf(636),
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
                "scenario": "L1D 32 KiB (64 conjuntos x 8 vias, linha 64 B): LUT 512 KiB vs fatorada 2x2 KiB",
                "baseline": {"table_bytes": 524288, "accesses": 1024, "misses": 1024, "miss_rate": "1.0", "valid": False},
                "axia": {"table_bytes": 4096, "accesses": 2048, "misses": 64, "miss_rate": "1/32",
                         "effective_latency_cycles": "12 -> 43/16", "speedup": "192/43", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: pegada 512 KiB -> 4 KiB, faltas 1024 -> 64, ganho 192/43 (4,465x) com 2 leituras", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execuções idênticas por binário", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
