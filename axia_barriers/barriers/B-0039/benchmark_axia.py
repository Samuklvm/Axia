#!/usr/bin/env python3
"""B-0039 L6 — deterministic Type A benchmark: fixed high-ratio codec vs adaptive CPU-aware selector."""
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
EXPECTED_BITS = "BITS 4744078263993761792 4655961152654671872 4649808285585637376 4648488871632306176 4646247124496360594 4643231321174460709 4643985272004935680 4608083138725491507 4609434218613702656"
EXPECTED_AUX = "DECODE 900 1875 750 600"
EXPECTED_MEC = "MECANISMO 4611911198408756429 4615063718147915776 0 4649808285585637376 4648488871632306176"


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
    log = mv.EvidenceLog("B-0039:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0039_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0039:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0039:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0039_decode_wall.ax", "b0039_decode_wall")
        if EXPECTED_BITS not in lines or EXPECTED_AUX not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0039-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        with mv.mp.workdps(100):
            I = mv.mp.mpf(2) * mv.mp.mpf(1500000000) * mv.mp.mpf("0.5")
            I_mb = I / 1000000
            R = mv.mp.mpf(900)
            k_lz4, k_zstd, k_oodle = mv.mp.mpf("0.8"), mv.mp.mpf(2.0), mv.mp.mpf(2.5)
            refs = {
                "ips": I,
                "teto_lz4": I_mb / k_lz4,
                "teto_zstd": I_mb / k_zstd,
                "teto_oodle": I_mb / k_oodle,
                "comp_lz4": mv.mp.mpf(3000) / 7,
                "comp_zstd": mv.mp.mpf(1800) / 7,
                "comp_oodle": mv.mp.mpf(300),
                "ocup_zstd": R * k_zstd / I_mb,
                "ocup_oodle": R * k_oodle / I_mb,
            }
            rel = {}
            for i, (name, ref) in enumerate(refs.items()):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-12"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            meco = lines2[0].split()
            ref_mec = [mv.mp.mpf("2.1"), mv.mp.mpf("3.5"), mv.mp.mpf(0), mv.mp.mpf(750), mv.mp.mpf(600)]
            for i, ref in enumerate(ref_mec):
                val = mv.mp.mpf(b2f(int(meco[i + 1])))
                if ref == 0:
                    if val != 0:
                        raise mv.VerificationError("mecanismo 1900 should be 0.0")
                elif abs(val - ref) > mv.mp.mpf("1e-12") * ref:
                    raise mv.VerificationError("mecanismo ref mismatch")
            table = {
                "classification": "A",
                "scenario": "CPU 2 nucleos x 1.5 GHz x IPC 0.5 = 1.5e9 instr/s; alvo 900 MB/s; codecs LZ4/Zstd/Oodle",
                "baseline": {"strategy": "maior razao fixa (Zstd)", "codec": "Zstd", "required_cores": "2.4", "cpu_utilization": "1.2",
                             "ceiling_mb_s": "750", "meets_target": False, "valid": False},
                "axia": {"strategy": "seletor adaptativo sob teto de CPU", "codec": "LZ4", "compression_ratio": "2.1",
                         "instruction_rate_instr_s": mv.mp.nstr(I, 20), "cpu_utilization": "0.48", "required_cores": "0.96",
                         "decoded_ceiling_mb_s": "1875", "compressed_stream_mb_s": mv.mp.nstr(mv.mp.mpf(3000) / 7, 30),
                         "codecs": {"LZ4": {"k": 0.8, "ratio": 2.1, "ceiling_mb_s": "1875", "U": "0.48", "c_req": "0.96", "passes_900": True},
                                    "Zstd": {"k": 2.0, "ratio": 3.5, "ceiling_mb_s": "750", "U": "1.2", "c_req": "2.4", "passes_900": False},
                                    "Oodle": {"k": 2.5, "ratio": 3.0, "ceiling_mb_s": "600", "U": "1.5", "c_req": "3.0", "passes_900": False}},
                         "selector": {"900": "2.1 (LZ4)", "500": "3.5 (Zstd)", "1900": "0.0 (nenhum)"},
                         "axia_f64_bits": {k: int(toks[i + 1]) for i, k in enumerate(refs)},
                         "axia_f64_rel_errors": rel,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                         "valid": True},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: Zstd fixo exige 2.4 nucleos (120% CPU, teto 750 MB/s); seletor escolhe LZ4 a 900 MB/s (0.96 nucleo, 48% CPU, teto 1875 MB/s)", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
