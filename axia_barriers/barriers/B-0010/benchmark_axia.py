#!/usr/bin/env python3
"""B-0010 L6 — deterministic Type A benchmark: naive IEEE sum vs exact Axia sum."""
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
EXPECTED_BITS = "BITS 0 4620693217682128896 4845873199050653696 4845873199050653698 4607182418800017408 4607182418800017409 4372995238176751616 4368491638549381120 4382565387384913925 4625759767262920711 4612248968380809223 1"
EXPECTED_PARTES = "PARTES 1 134217728 600 72 8"
EXPECTED_MEC = "MECANISMO 0 4620693217682128896 4620693217682128896 72 600"
BIT_NAMES = ["naive", "exact", "tie1", "tie3", "um", "prox", "eps", "u", "gamma", "cota", "razao_cota", "sub"]


def axia_binary() -> Path:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        t, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        t, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / t / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0010:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0010_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0010:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0010:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0010_ieee754.ax", "b0010_ieee754")
        if EXPECTED_BITS not in lines or EXPECTED_PARTES not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0010-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(120):
            two = mv.mp.mpf(2)
            eps = two ** (-52)
            u = two ** (-53)
            gamma = mv.mp.mpf(9) * u / (1 - mv.mp.mpf(9) * u)
            cota = gamma * (two ** 54 + 8)
            refs = {
                "naive": mv.mp.mpf(0), "exact": mv.mp.mpf(8), "tie1": two ** 53, "tie3": two ** 53 + 4,
                "um": mv.mp.mpf(1), "prox": mv.mp.mpf(1) + eps, "eps": eps, "u": u,
                "gamma": gamma, "cota": cota, "razao_cota": cota / 8, "sub": two ** (-1074),
            }
            rel = {}
            for name in BIT_NAMES:
                idx = BIT_NAMES.index(name) + 1
                val = mv.mp.mpf(b2f(int(toks[idx])))
                ref = refs[name]
                if ref == 0:
                    err = abs(val)
                    if err != 0:
                        raise mv.VerificationError(f"{name} expected zero")
                else:
                    err = abs(val - ref) / abs(ref)
                    if err > mv.mp.mpf("1e-15"):
                        raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            table = {
                "classification": "A",
                "scenario": "soma de [2^53, 1^8, -2^53] em binary64: sequencial IEEE perde as unidades; soma_f64 exata arredonda uma vez",
                "baseline": {"algorithm": "soma sequencial f64", "terms": 10, "exact_value": "8", "result": "0", "error": "8", "accumulator_bytes": 8, "valid": False},
                "axia": {"algorithm": "soma_f64/partes_soma_f64 (72 digitos base 2^30)", "terms": 10, "exact_value": "8", "result": "8", "error": "0",
                         "accumulator_bytes": 600, "digits": 72, "checksum": 134217728, "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(BIT_NAMES)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: erro 8 -> 0, acumulador 8 B -> 600 B, 72 digitos exatos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
