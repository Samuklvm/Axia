#!/usr/bin/env python3
"""B-0013 L6 — deterministic Type A benchmark: baseline refresh vs mitigated Rowhammer."""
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
EXPECTED_BITS = "BITS 4677104761256804352 4696837146684686336 4624633867356078080 0 0 4624633867356078080 4629418941960159232 4627730092099895296 4679028906605412352 4674525306978041856 4675730371722084352"
EXPECTED_ECC = "ECC 72 72 2556 0 1234567890123456789"
EXPECTED_MEC = "MECANISMO 4624633867356078080 0 0 4627730092099895296 4627730092099895296 4607182418800017408"
NAMES = ["T", "H", "flips_base", "flips_2x", "flips_trr",
         "refreshes_base", "refreshes_2x", "refreshes_trr", "R_base", "R_2x", "R_trr"]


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
    log = mv.EvidenceLog("B-0013:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0013_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0013:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0013:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0013_rowhammer.ax", "b0013_rowhammer")
        if EXPECTED_BITS not in lines or EXPECTED_ECC not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0013-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        ecc = lines[1].split()
        with mv.mp.workdps(130):
            refs = {
                "T": mv.mp.mpf(50000), "H": mv.mp.mpf(1000000),
                "flips_base": mv.mp.mpf(15), "flips_2x": mv.mp.mpf(0), "flips_trr": mv.mp.mpf(0),
                "refreshes_base": mv.mp.mpf(15), "refreshes_2x": mv.mp.mpf(31), "refreshes_trr": mv.mp.mpf(25),
                "R_base": mv.mp.mpf(64000), "R_2x": mv.mp.mpf(32000), "R_trr": mv.mp.mpf(40000),
            }
            rel = {}
            for i, name in enumerate(NAMES):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                if ref == 0:
                    if val != 0:
                        raise mv.VerificationError(f"{name} expected zero")
                    err = mv.mp.mpf(0)
                else:
                    err = abs(val - ref) / abs(ref)
                    if err > mv.mp.mpf("1e-15"):
                        raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            if [int(x) for x in ecc[1:]] != [72, 72, 2556, 0, 1234567890123456789]:
                raise mv.VerificationError(f"ECC counters mismatch: {ecc}")
            table = {
                "classification": "A",
                "scenario": "DRAM: limiar T=50000 hammers, H=1e6 hammers; refresh padrao 64000 vs refresh 2x 32000 / TRR 40000; ECC SECDED Hamming(71,64)+global",
                "baseline": {"refresh_interval_hammers": 64000, "refreshes": 15, "flips": 15,
                             "ecc": "nenhum", "flip_rate_per_1e6": "15", "valid": False},
                "axia": {"refresh_2x": {"interval": 32000, "refreshes": 31, "flips": 0},
                         "trr": {"interval": 40000, "refreshes": 25, "flips": 0},
                         "ecc_secded": {"codeword_bits": 72, "data_bits": 64, "parity_bits": 8,
                                        "overhead_fraction": "0.125", "single_corrected": 72,
                                        "double_detected": 2556, "syndromes": 127},
                         "flips_reduced": 15, "reduction_fraction": "1.0", "valid": True,
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(NAMES)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: 15 -> 0 flips com refresh 2x/TRR; ECC SECDED 72 bits corrige 72/72 simples e detecta 2556/2556 duplos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
