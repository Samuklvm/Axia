#!/usr/bin/env python3
"""B-0011 L6 — deterministic Type A benchmark: f64 vs double-double chaos tracking."""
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
EXPECTED_TRAJ = [
    "TRAJ 20 4605561247894222406 4605561247894595035 -4861611083013196234",
    "TRAJ 40 4591717014738873365 4591719432630429440 4340650246776470808",
    "TRAJ 60 4603262032596523019 4593635963798431563 -4885954337833029600",
    "TRAJ 80 4607176463078552065 4605461504906898301 -4877184307301666960",
    "TRAJ 90 4606008607569980132 4606976624868312257 4360229080224932553",
    "TRAJ 100 4606061843316821084 4607028802430909408 -4861094876454505092",
]
EXPECTED_BITS = "BITS 4604418534313441773 4382002437431492608 4517110420481245184 4517110426252607488 4742290407621132288 4606061843316821084 4607028802430909408"
EXPECTED_MEC = "MECANISMO 4607176463078552065 4605461504906898301 -4877184307301666960 -4627344183877625328 80"


def axia_binary() -> Path:
    m = platform.machine().lower()
    arm = m in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        t, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        t, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / t / exe


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]


def main():
    log = mv.EvidenceLog("B-0011:L6_benchmark")
    axia = axia_binary()
    outdir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    outdir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0011_l6_"))
    def run3(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command([str(axia), "build", str(src), "-o", str(exe)], cwd=str(REPO), timeout=120,
            stdout_path=str(outdir / f"{name}.build.txt"), stderr_path=str(outdir / f"{name}.build.err.txt"),
            meta_path=str(outdir / f"{name}.build.meta.json"), label=f"B-0011:L6:build:{name}")
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed {src}: {b.stderr_tail}")
        outs = []
        for i in range(3):
            r = safe_runner.run_command([str(exe)], cwd=str(REPO), timeout=120,
                stdout_path=str(outdir / f"{name}.run.{i}.txt"), stderr_path=str(outdir / f"{name}.run.{i}.err.txt"),
                meta_path=str(outdir / f"{name}.run.{i}.meta.json"), label=f"B-0011:L6:run:{name}:{i}")
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed {name}")
            outs.append((outdir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outs)) != 1:
            raise mv.VerificationError(f"non-deterministic output {name}")
        return exe, outs[0].splitlines()
    try:
        exe, lines = run3(REPO / "axia" / "testes" / "b0011_caos.ax", "b0011_caos")
        if EXPECTED_BITS not in lines or lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"test output mismatch: {lines!r}")
        for line in EXPECTED_TRAJ:
            if line not in lines:
                raise mv.VerificationError(f"missing traj line {line}")
        exe2, lines2 = run3(BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo")
        if EXPECTED_MEC not in lines2 or lines2[-1] != "B0011-MECANISMO-OK":
            raise mv.VerificationError(f"mecanismo output mismatch: {lines2!r}")
        bits_line = EXPECTED_BITS.split()[1:]
        with mv.mp.workdps(160):
            two = mv.mp.mpf(2)
            ln2 = mv.mp.log(2)
            # Exact reference orbit from exact binary64 value of 0.2.
            from fractions import Fraction
            fr = Fraction.from_float(0.2)
            xref = mv.mp.mpf(fr.numerator) / mv.mp.mpf(fr.denominator)
            refs = {}
            for i in range(1, 101):
                xref = 4 * xref * (1 - xref)
                refs[i] = xref
            # Sensitivity exact diff.
            a = mv.mp.mpf(3) / 4 + two ** (-50)
            b = mv.mp.mpf(3) / 4
            for _ in range(30):
                a = 4 * a * (1 - a)
                b = 4 * b * (1 - b)
            diff_exact = a - b
            # Analytic pins vs 100-digit refs.
            val_lambda = mv.mp.mpf(b2f(int(bits_line[0])))
            val_delta0 = mv.mp.mpf(b2f(int(bits_line[1])))
            val_diff = mv.mp.mpf(b2f(int(bits_line[2])))
            val_pred = mv.mp.mpf(b2f(int(bits_line[3])))
            val_amp = mv.mp.mpf(b2f(int(bits_line[4])))
            if abs(val_lambda - ln2) / ln2 > mv.mp.mpf("1e-15"):
                raise mv.VerificationError("lambda rel err")
            if val_delta0 != two ** (-50) or val_pred != two ** (-20) or val_amp != two ** 30:
                raise mv.VerificationError("exact power pin mismatch")
            if abs(val_diff - diff_exact) / diff_exact > mv.mp.mpf("1e-8"):
                raise mv.VerificationError("sensitivity diff rel err")
            # Trajectory error table from Axia pinned trajectory bits.
            rows = {}
            for line in EXPECTED_TRAJ:
                p = line.split()
                step = int(p[1])
                vf = mv.mp.mpf(b2f(int(p[2])))
                vdd = mv.mp.mpf(b2f(int(p[3]))) + mv.mp.mpf(b2f(int(p[4])))
                ef = abs(vf - refs[step])
                ed = abs(vdd - refs[step])
                rows[str(step)] = {
                    "f64_abs_err": mv.mp.nstr(ef, 10),
                    "dd_abs_err": mv.mp.nstr(ed, 10),
                    "f64_bits": int(p[2]), "dd_hi_bits": int(p[3]), "dd_lo_bits": int(p[4]),
                }
            if not (rows["90"]["dd_abs_err"] and mv.mp.mpf(rows["90"]["dd_abs_err"]) < mv.mp.mpf("1e-5") and mv.mp.mpf(rows["90"]["f64_abs_err"]) > mv.mp.mpf("1e-2")):
                raise mv.VerificationError("step 90 separation not confirmed")
            if mv.mp.mpf(rows["100"]["dd_abs_err"]) > mv.mp.mpf("1e-2"):
                raise mv.VerificationError("dd step 100 error too large")
            table = {
                "classification": "A",
                "scenario": "mapa logistico r=4, x0=f64(0.2), 100 passos; referencia de 160 digitos; sensibilidade em 3/4+2^-50 por 30 passos",
                "baseline": {"representation": "f64 unico", "epsilon": "2^-53", "err_step60": rows["60"]["f64_abs_err"],
                             "err_step90": rows["90"]["f64_abs_err"], "valid": False},
                "axia": {"representation": "double-double (hi+lo, TwoSum/TwoProd)", "epsilon": "u^2 = 2^-106",
                         "err_step90": rows["90"]["dd_abs_err"], "err_step100": rows["100"]["dd_abs_err"],
                         "horizon_gain_steps": 53, "valid": True,
                         "axia_f64_bits_constants": {
                             "lambda": int(bits_line[0]), "delta0": int(bits_line[1]), "diff": int(bits_line[2]),
                             "pred": int(bits_line[3]), "amp": int(bits_line[4]),
                         },
                         "axia_trajectory_vs_160dps": rows,
                         "binary_sha256_test": hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "binary_sha256_mec": hashlib.sha256(exe2.read_bytes()).hexdigest()},
                "deterministic_repeats": 3,
            }
        log.add({"kind": "benchmark_table", "label": "Tipo A: double-double mantem erro ~6e-7 no passo 90 vs 0.107 do f64; ganho de horizonte 53 passos", "table": table, "passed": True})
        log.add({"kind": "determinism", "label": "3 execucoes identicas por binario", "passed": True})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
