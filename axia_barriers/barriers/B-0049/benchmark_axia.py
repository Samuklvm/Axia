#!/usr/bin/env python3
"""B-0049 L6 — deterministic Type A benchmark: baseline DBT vs superblock cached translation."""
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
EXPECTED_TEST = "BITS 4654019854924670566 4652719440532267336 4677269688000970752 4640296548527674500 4608983858650965606 4607683444258562376 4608352645474845961 4742559805149806592 4607861979815218849"
EXPECTED_MEC = "MECANISMO 4654019854924670566 4652719440532267336 4640296548527674500 4608352645474845961 4742559805149806592"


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
    log = mv.EvidenceLog("B-0049:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0049_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0049:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0049:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0049_isa_translation.ax", "b0049_isa_translation")
        if EXPECTED_TEST not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0049-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = EXPECTED_TEST.split()
        mtoks = EXPECTED_MEC.split()
        with mv.mp.workdps(100):
            K = mv.mp.mpf(64); b = mv.mp.mpf(16); I = K * b
            c0 = I * mv.mp.mpf("1.15") + K * mv.mp.mpf(4)
            c1 = I * mv.mp.mpf("1.08") + (K / mv.mp.mpf(8)) * mv.mp.mpf(4)
            compile_cycles = K * mv.mp.mpf(800)
            refs = {
                "c0_iter": c0,
                "c1_iter": c1,
                "compile": compile_cycles,
                "break_even": compile_cycles / (c0 - c1),
                "tax0": c0 / I,
                "tax1": c1 / I,
                "gain": c0 / c1,
                "total_ax_1m": mv.mp.mpf(1000000) * c1 + compile_cycles,
                "ax_ratio_100": (mv.mp.mpf(100) * c1 + compile_cycles) / (mv.mp.mpf(100) * c0),
            }
            rel = {}
            for i, name in enumerate(refs):
                val = mv.mp.mpf(b2f(int(toks[i + 1])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref)
                if err > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"{name} rel err {mv.mp.nstr(err, 6)}")
                rel[name] = mv.mp.nstr(err, 8)
            for k, name in enumerate(["c0_iter", "c1_iter", "break_even", "gain", "total_ax_1m"]):
                if mtoks[k + 1] != toks[list(refs).index(name) + 1]:
                    raise mv.VerificationError(f"mecanismo bit mismatch for {name}")
            if not (173 * (c0 - c1) < compile_cycles < 174 * (c0 - c1)):
                raise mv.VerificationError("break-even boundary mismatch")
            table = {
                "classification": "A",
                "scenario": "K=64 blocks x b=16 instr; baseline e0=1.15 d0=4 vs Axia superblock g=8 e1=1.08 d1=4; cold compile 64*800 cycles",
                "baseline": {
                    "cycles_per_iter": mv.mp.nstr(c0, 30),
                    "tax_over_native": mv.mp.nstr(c0 / I, 30),
                    "total_1m_cycles": mv.mp.nstr(mv.mp.mpf(1000000) * c0, 30),
                    "cold_100_cycles": mv.mp.nstr(mv.mp.mpf(100) * c0, 30),
                    "valid": False,
                },
                "axia": {
                    "cycles_per_iter": mv.mp.nstr(c1, 30),
                    "tax_over_native": mv.mp.nstr(c1 / I, 30),
                    "break_even_iter": mv.mp.nstr(compile_cycles / (c0 - c1), 30),
                    "total_1m_cycles": mv.mp.nstr(mv.mp.mpf(1000000) * c1 + compile_cycles, 30),
                    "gain_1m": mv.mp.nstr((mv.mp.mpf(1000000) * c0) / (mv.mp.mpf(1000000) * c1 + compile_cycles), 30),
                    "cold_100_ratio_vs_baseline": mv.mp.nstr((mv.mp.mpf(100) * c1 + compile_cycles) / (mv.mp.mpf(100) * c0), 30),
                    "valid": True,
                    "axia_f64_bits": {name: int(toks[i + 1]) for i, name in enumerate(refs)},
                    "axia_f64_rel_errors": rel,
                    "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                    "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest(),
                },
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: imposto 1.4x -> 1.11125x, break-even 173.16 iter, ganho 1.2598x em 1e6; 100 iter perde 1.1509x", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
