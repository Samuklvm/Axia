#!/usr/bin/env python3
"""B-0079 L6 — deterministic Type A benchmark."""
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
TEST_REL = 'axia/testes/b0079_dispatch_tax.ax'
MEC_REL = 'axia_barriers/barriers/B-0079/src/mecanismo.ax'
EXPECTED_TEST = ['BITS 4585694844257907300 4580384199577312020 4612454925680841393 4582574750436065023 4566758108544739836 4603804719079489538 4593451932131204899 4579454656614222738', 'DISPATCH 96 12 8 96', 'AXIA-OK']
EXPECTED_MEC = ['MECANISMO 4585694844257907300 4580384199577312020 4612454925680841393 4582574750436065023 4566758108544739836 4593451932131204899 8', 'B0079-MECANISMO-OK']
BITS_NAMES = ['t_base', 't_axia', 'speedup', 'dispatch_base', 'dispatch_axia', 'frac_base', 'frac_axia', 'compute_total']
BITS_TOL = '1e-12'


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
    log = mv.EvidenceLog("B-0079:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0079_l6_"))

    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"),
            stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"),
            label=f"B-0079:L6:build:{name}",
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
                label=f"B-0079:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}: rc={r.exit_code}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}: {outs}")
        return exe, outs[0].splitlines()

    try:
        exe, lines = run3(REPO / TEST_REL, 'b0079_dispatch_tax')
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
            N = mv.mp.mpf(96); g = mv.mp.mpf(12); B = mv.mp.mpf(8)
            d = mv.mp.mpf("0.0002"); s = mv.mp.mpf("0.00005"); c = mv.mp.mpf("0.00015")
            p = d + s
            refs = {
                "t_base": N * (p + c),
                "t_axia": B * p + N * c,
                "speedup": (N * (p + c)) / (B * p + N * c),
                "dispatch_base": N * p,
                "dispatch_axia": B * p,
                "frac_base": (N * p) / (N * (p + c)),
                "frac_axia": (B * p) / (B * p + N * c),
                "compute_total": N * c,
            }
            table = {
                "classification": "A",
                "scenario": "N=96 kernels pequenos, despacho+contexto 0,25 ms, computo 0,15 ms; fusao em B=8 grupos de g=12",
                "baseline": {"dispatches": 96, "t_total_s": mv.mp.nstr(refs["t_base"], 30), "overhead_frac": mv.mp.nstr(refs["frac_base"], 30), "valid": False},
                "axia": {"dispatches": 8, "t_total_s": mv.mp.nstr(refs["t_axia"], 30), "overhead_frac": mv.mp.nstr(refs["frac_axia"], 30), "speedup": mv.mp.nstr(refs["speedup"], 30), "dispatch_reduction": "12x", "compute_total_s": mv.mp.nstr(refs["compute_total"], 30), "valid": True},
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
        log.add({"kind": "benchmark_table", "label": 'Tipo A: 38,4 -> 16,4 ms (2,3415x), overhead 24 -> 2 ms (12x), fracao 62,5% -> 12,2%', "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
