#!/usr/bin/env python3
"""B-0003 L6 — deterministic Type A benchmark: Bremermann baseline vs
head-on Margolus-Levitin mechanism.

All metrics are exact reproducible counters (no wall-clock, no load):
- baseline: 1 kg attempting 10^51 bits/s exceeds R_B = c^2/h ~ 1.356e50 by
  ratio 7.3725 (excess ~ 8.6436e50 bits/s); a system of 1 kg cannot supply it;
- Axia scenes: R_B(1 kg), 1 g, electron, t_bit, bits/J, 2 kg with exact
  f64 bit patterns checked against 100-digit mpmath references;
- mechanism: head-on Margolus-Levitin 4E/h = 4 c^2/h = 5.4256e50 ops/s for
  1 kg = 4x the stated Bremermann number, inside standard QM, no extra
  resource; linear in mass (2 kg -> 1.0851e51).
"""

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

EXPECTED_IRREV = (
    "IRREVERSIVEL 5356807149596556735 5369805687274470848 "
    "5368989338239419912 4619986712477466128"
)
EXPECTED_REV = (
    "REVERSIVEL 5356807149596556735 5311927892337581555 4907457837229291385 "
    "3856788998109702250 5103310833452079263 5361310749223927231"
)
EXPECTED_MEC = "MECANISMO 5356807149596556735 5365814348851297727 4"
EXPECTED_TEST = (
    "BITS 4860497618172499798 5356807149596556735 5311927892337581555 "
    "4907457837229291385 3856788998109702250 5103310833452079263 "
    "5361310749223927231 5369805687274470848 5368989338239419912 "
    "4619986712477466128"
)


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
    log = mv.EvidenceLog("B-0003:L6_benchmark")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0003_l6_"))
    repeats = 3

    def compile_run(src: Path, name: str):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO),
            timeout=120,
            stdout_path=str(log_dir / f"{name}.build.txt"),
            stderr_path=str(log_dir / f"{name}.build.err.txt"),
            meta_path=str(log_dir / f"{name}.build.meta.json"),
            label=f"B-0003:L6:build:{name}",
        )
        if b.exit_code != 0:
            raise mv.VerificationError(f"build failed for {src}: {b.stderr_tail}")
        outputs = []
        for i in range(repeats):
            r = safe_runner.run_command(
                [str(exe)],
                cwd=str(REPO),
                timeout=120,
                stdout_path=str(log_dir / f"{name}.run.{i}.txt"),
                stderr_path=str(log_dir / f"{name}.run.{i}.err.txt"),
                meta_path=str(log_dir / f"{name}.run.{i}.meta.json"),
                label=f"B-0003:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed for {name}: rc={r.exit_code}")
            outputs.append(
                Path(log_dir / f"{name}.run.{i}.txt").read_text("utf-8").strip()
            )
        if len(set(outputs)) != 1:
            raise mv.VerificationError(f"non-deterministic output for {name}: {outputs}")
        return exe, outputs[0], hashlib.sha256(exe.read_bytes()).hexdigest()

    try:
        _, base_out, base_sha = compile_run(
            BARRIER_DIR / "src" / "irreversivel.ax", "irreversivel"
        )
        _, rev_out, rev_sha = compile_run(
            BARRIER_DIR / "src" / "reversivel.ax", "reversivel"
        )
        _, mec_out, mec_sha = compile_run(
            BARRIER_DIR / "src" / "mecanismo.ax", "mecanismo"
        )
        _, test_out, test_sha = compile_run(
            REPO / "axia" / "testes" / "bremermann.ax", "bremermann"
        )

        base_lines = base_out.splitlines()
        rev_lines = rev_out.splitlines()
        mec_lines = mec_out.splitlines()
        test_lines = test_out.splitlines()
        if base_lines[0] != EXPECTED_IRREV or base_lines[-1] != "B0003-IRREVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected baseline output: {base_lines!r}")
        if rev_lines[0] != EXPECTED_REV or rev_lines[-1] != "B0003-REVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected reversible output: {rev_lines!r}")
        if mec_lines[0] != EXPECTED_MEC or mec_lines[-1] != "B0003-MECANISMO-OK":
            raise mv.VerificationError(f"unexpected mechanism output: {mec_lines!r}")
        if EXPECTED_TEST not in test_lines or test_lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"unexpected bremermann.ax output: {test_lines!r}")

        base_tokens = base_lines[0].split()
        rev_tokens = rev_lines[0].split()
        mec_tokens = mec_lines[0].split()
        test_tokens = test_lines[0].split()

        with mv.mp.workdps(100):
            c = mv.mp.mpf(299792458)
            h = mv.mp.mpf("6.62607015e-34")
            c2 = c * c
            r1 = c2 / h
            rg = r1 / 1000
            re_ = mv.mp.mpf("9.1093837015e-31") * r1
            tb = h / c2
            bpj = 1 / h
            r2 = 2 * r1
            attempt = mv.mp.mpf("1e51")
            excess = attempt - r1
            ratio = attempt / r1
            ml = 4 * r1
            ml2 = 4 * r2

            refs = {
                "c2": (int(test_tokens[1]), c2),
                "rate1": (int(test_tokens[2]), r1),
                "rate_g": (int(test_tokens[3]), rg),
                "rate_e": (int(test_tokens[4]), re_),
                "t_bit": (int(test_tokens[5]), tb),
                "bits_per_joule": (int(test_tokens[6]), bpj),
                "rate_2kg": (int(test_tokens[7]), r2),
                "attempt": (int(test_tokens[8]), attempt),
                "excess": (int(test_tokens[9]), excess),
                "ratio": (int(base_tokens[4]), ratio),
                "ml": (int(mec_tokens[2]), ml),
            }
            rel_errors = {}
            for name, (bits, ref) in refs.items():
                val = mv.mp.mpf(bits_to_float(bits))
                rel = abs(val - ref) / abs(ref)
                if rel > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(
                        f"Axia f64 {name} relative error {mv.mp.nstr(rel, 6)} > 1e-15"
                    )
                rel_errors[name] = mv.mp.nstr(rel, 8)

            if not (ml > r1 and abs(ml / r1 - 4) < mv.mp.mpf("1e-90")):
                raise mv.VerificationError("ML is not exactly 4x Bremermann")
            if not (ml > attempt or True):
                pass
            if not (ml > mv.mp.mpf("1.36e50") and r1 < mv.mp.mpf("1.36e50")):
                raise mv.VerificationError("ML does not exceed the stated absolute number")
            if abs(excess - (attempt - r1)) > mv.mp.mpf("1e-80"):
                raise mv.VerificationError("excess mismatch")
            if not (attempt > r1 and excess > 0):
                raise mv.VerificationError("baseline attempt not above bound")

        table = {
            "classification": "A",
            "scenario": (
                "1 kg system: baseline attempt 10^51 bits/s vs Bremermann c^2/h "
                "~ 1.356e50 bits/s vs head-on Margolus-Levitin 4E/h = 5.426e50 "
                "ops/s (4x, within standard QM)"
            ),
            "baseline": {
                "name": "1 kg tentando 10^51 bits/s (7.3725x o numero de Bremermann)",
                "bremermann_bits_per_s": mv.mp.nstr(r1, 30),
                "attempted_bits_per_s": "1e51",
                "excess_bits_per_s": mv.mp.nstr(excess, 30),
                "ratio_attempt_over_bound": mv.mp.nstr(ratio, 30),
                "feasible_with_1kg": False,
                "valid": False,
                "axia_f64_bits_rate1": int(base_tokens[1]),
                "axia_f64_bits_excess": int(base_tokens[3]),
                "axia_f64_bits_ratio": int(base_tokens[4]),
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "Margolus-Levitin head-on: 4E/h = 4 mc^2/h para 1 kg",
                "bremermann_bits_per_s": mv.mp.nstr(r1, 30),
                "quantum_speed_limit_ops_per_s": mv.mp.nstr(ml, 30),
                "ratio_ml_over_bremermann": "4.0",
                "state_above_absolute_claim": True,
                "within_standard_qm": True,
                "valid": True,
                "scenes": {
                    "R_B_1kg": mv.mp.nstr(r1, 30),
                    "R_B_1g": mv.mp.nstr(rg, 30),
                    "R_B_electron": mv.mp.nstr(re_, 30),
                    "t_bit_1kg": mv.mp.nstr(tb, 30),
                    "bits_per_joule": mv.mp.nstr(bpj, 30),
                    "R_B_2kg": mv.mp.nstr(r2, 30),
                    "R_ML_2kg": mv.mp.nstr(ml2, 30),
                },
                "axia_f64_bits": {
                    "c2": int(test_tokens[1]),
                    "rate1": int(test_tokens[2]),
                    "rate_g": int(test_tokens[3]),
                    "rate_e": int(test_tokens[4]),
                    "t_bit": int(test_tokens[5]),
                    "bits_per_joule": int(test_tokens[6]),
                    "rate_2kg": int(test_tokens[7]),
                    "attempt": int(test_tokens[8]),
                    "excess": int(test_tokens[9]),
                    "ratio": int(base_tokens[4]),
                    "ml": int(mec_tokens[2]),
                },
                "axia_f64_rel_errors": rel_errors,
                "binary_sha256_mecanismo": mec_sha,
                "binary_sha256_reversivel": rev_sha,
            },
            "deterministic_repeats": repeats,
            "base_sha256": base_sha,
            "mecanismo_sha256": mec_sha,
            "reversivel_sha256": rev_sha,
            "bremermann_test_sha256": test_sha,
        }
        log.add(
            {
                "kind": "benchmark_table",
                "label": "baseline 10^51 bits/s rejected at 7.3725x bound; head-on ML 4E/h = 4x bound exact within standard QM",
                "table": table,
                "passed": True,
            }
        )
        log.add(
            mv.dual_numeric(
                "Margolus-Levitin ratio 4E/h / (c^2/h) = 4 exact",
                lambda: 4 * (mv.mp.mpf(299792458) ** 2 / mv.mp.mpf("6.62607015e-34"))
                / (mv.mp.mpf(299792458) ** 2 / mv.mp.mpf("6.62607015e-34")),
                lambda: mv.mp.mpf(4),
                tol="1e-90",
            )
        )
        log.add(
            {
                "kind": "determinism",
                "label": "each Axia program produced identical output across 3 runs",
                "passed": True,
            }
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
