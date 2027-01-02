#!/usr/bin/env python3
"""B-0077 L6 — deterministic Type A benchmark."""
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
TEST_REL = 'axia/testes/b0077_softfloat_tax.ax'
MEC_REL = 'axia_barriers/barriers/B-0077/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4699837507758456832 4680921166116814848 4625853592255157589 4699450960701816832 4640009437958897664 4621256167635550208 4604725909912360774', 'SOFTFLOAT 10000 165 9 4908534053 10000', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4699837507758456832 4680921166116814848 4625853592255157589 4699450960701816832 4908534053 10000', 'B0077-MECANISMO-OK']
BITS_NAMES = ['cycles_base', 'cycles_axia', 'speedup', 'saved', 'cycles_per_sample_base', 'cycles_per_sample_axia', 'soft_div_share']
BITS_TOL = '1e-15'


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & ((1 << 64) - 1)))[0]


def main():
    log = mv.EvidenceLog("B-0077:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0077_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0077:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command(
                [str(exe)],
                cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"),
                stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"),
                label=f"B-0077:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / TEST_REL, 'b0077_softfloat_tax')
        for expected in EXPECTED_TEST:
            if expected not in lines:
                raise mv.VerificationError(f"test output mismatch: {lines!r}")
        exe2, lines2 = run3(REPO / MEC_REL, "mecanismo")
        for expected in EXPECTED_MEC:
            if expected not in lines2:
                raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        toks = lines[0].split()
        if toks[0] != "BITS" or len(toks) != len(BITS_NAMES) + 1:
            raise mv.VerificationError(f"unexpected BITS line: {lines[0]!r}")
        with mv.mp.workdps(100):
            n = mv.mp.mpf(10000); soft = mv.mp.mpf(165); ci = mv.mp.mpf(9)
            refs = {
                "cycles_base": n * soft,
                "cycles_axia": n * ci,
                "speedup": soft / ci,
                "saved": n * (soft - ci),
                "cycles_per_sample_base": soft,
                "cycles_per_sample_axia": ci,
                "soft_div_share": mv.mp.mpf(120) / mv.mp.mpf(165),
            }
            table = {
                "classification": "A",
                "scenario": "MCU sem FPU/divisor: soft-float 165 ciclos/amostra vs recriproco inteiro /7 9 ciclos/amostra, N=10000",
                "baseline": {"cycles": mv.mp.nstr(refs["cycles_base"], 30), "cycles_per_sample": mv.mp.nstr(refs["cycles_per_sample_base"], 30), "div_share": mv.mp.nstr(refs["soft_div_share"], 30), "valid": False},
                "axia": {"cycles": mv.mp.nstr(refs["cycles_axia"], 30), "cycles_per_sample": mv.mp.nstr(refs["cycles_per_sample_axia"], 30), "speedup": mv.mp.nstr(refs["speedup"], 30), "saved_cycles": mv.mp.nstr(refs["saved"], 30), "magic": 4908534053, "valid": True},
                "deterministic_repeats": 3,
            }
            rel = {}
            for idx, name in enumerate(BITS_NAMES, start=1):
                val = mv.mp.mpf(bits_to_float(int(toks[idx])))
                ref = refs[name]
                err = abs(val - ref) / abs(ref) if ref != 0 else abs(val - ref)
                if err > mv.mp.mpf(BITS_TOL):
                    raise mv.VerificationError(
                        f"Axia f64 {name} relative error {mv.mp.nstr(err, 6)} > {BITS_TOL}"
                    )
                rel[name] = mv.mp.nstr(err, 8)
            table["axia"]["axia_f64_bits"] = {name: int(toks[idx]) for idx, name in enumerate(BITS_NAMES, start=1)}
            table["axia"]["axia_f64_rel_errors"] = rel
            table["axia"]["binary_sha256_test"] = hashlib.sha256(exe.read_bytes()).hexdigest()
            table["axia"]["binary_sha256_mec"] = hashlib.sha256(exe2.read_bytes()).hexdigest()
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 1.650.000 -> 90.000 ciclos (18,333x), 165 -> 9 ciclos/amostra, divisao magica exata em 10.000 amostras', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
