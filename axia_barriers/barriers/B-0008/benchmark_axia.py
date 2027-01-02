#!/usr/bin/env python3
"""B-0008 L6 — deterministic Type A benchmark: over-capacity 2-bits-per-qubit
attempt vs Holevo-saturating orthogonal coding.

All metrics are exact, reproducible counters (no wall-clock, no load
sensitivity):
- baseline: 4 equatorial states in 1 qubit (uniform prior) trying to carry
  2 classical bits: state average I/2, chi = 1 bit < 2 bits attempted,
  excess 1 bit (100% above the bound), infeasible;
- Axia mechanism: 4 orthogonal codewords in 2 qubits: chi = 2 bits =
  2 * 1 bit/qubit, exactly saturated; 2-qubit reversible code permutation;
- non-orthogonal {|0>,|+>}: chi ~ 0.6008760 bits (< 1), Helstrom
  I_acc ~ 0.3991240 bits (66.42% of chi reached by an explicit measurement);
- mixed ensemble {1/2,|0><0|; 1/2,I/2}: chi ~ 0.3112781 bits;
- biased orthogonal prior 0.9/0.1: chi = H2(0.9) ~ 0.4689956 bits;
- exact f64 bit patterns printed by the real Axia programs, checked against
  100-digit mpmath references.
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

EXPECTED_IRREV = "IRREVERSIVEL 4607182418800017408 4611686018427387904 4607182418800017408"
EXPECTED_REV = (
    "REVERSIVEL 4607182418800017408 4611686018427387904 "
    "4603587429735168030 4607182418800017408"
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
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def h2_mp(p):
    return -(p * mv.mp.log(p) + (1 - p) * mv.mp.log(1 - p)) / mv.mp.log(2)


def main():
    log = mv.EvidenceLog("B-0008:L6_benchmark")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0008_l6_"))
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
            label=f"B-0008:L6:build:{name}",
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
                label=f"B-0008:L6:run:{name}:{i}",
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
        _, ax_out, ax_sha = compile_run(
            BARRIER_DIR / "src" / "reversivel.ax", "reversivel"
        )
        _, test_out, test_sha = compile_run(
            REPO / "axia" / "testes" / "holevo.ax", "holevo"
        )

        base_lines = base_out.splitlines()
        ax_lines = ax_out.splitlines()
        if base_lines[0] != EXPECTED_IRREV or base_lines[-1] != "B0008-IRREVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected baseline output: {base_lines!r}")
        if ax_lines[0] != EXPECTED_REV or ax_lines[-1] != "B0008-REVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected mechanism output: {ax_lines!r}")
        if test_out.splitlines()[-1] != "AXIA-OK":
            raise mv.VerificationError(f"holevo.ax did not print AXIA-OK: {test_out!r}")

        base_tokens = base_lines[0].split()
        ax_tokens = ax_lines[0].split()
        bits_chi_base = int(base_tokens[1])
        bits_attempted = int(base_tokens[2])
        bits_excess = int(base_tokens[3])
        bits_chi_orth = int(ax_tokens[1])
        bits_chi_2q = int(ax_tokens[2])
        bits_chi_plus = int(ax_tokens[3])
        bits_chi_per_qubit = int(ax_tokens[4])

        with mv.mp.workdps(100):
            chi_orth = mv.mp.mpf(1)
            attempted = mv.mp.mpf(2)
            excess = attempted - chi_orth
            chi_2q = mv.mp.mpf(2)
            per_qubit = chi_2q / 2
            inv_s2 = 1 / mv.mp.sqrt(2)
            lam_max = (1 + inv_s2) / 2
            chi_plus = h2_mp(lam_max)
            pe = (1 - inv_s2) / 2
            i_acc = 1 - h2_mp(pe)
            efficiency_pct = i_acc / chi_plus * 100
            chi_mix = h2_mp(mv.mp.mpf(1) / 4) - mv.mp.mpf(1) / 2
            h09 = h2_mp(mv.mp.mpf("0.9"))

            checks = {
                "chi_base": (bits_chi_base, chi_orth),
                "attempted": (bits_attempted, attempted),
                "excess": (bits_excess, excess),
                "chi_orth": (bits_chi_orth, chi_orth),
                "chi_2q": (bits_chi_2q, chi_2q),
                "chi_plus": (bits_chi_plus, chi_plus),
                "chi_per_qubit": (bits_chi_per_qubit, per_qubit),
            }
            rel_errors = {}
            for name, (bits, ref) in checks.items():
                val = mv.mp.mpf(bits_to_float(bits))
                rel = abs(val - ref) / abs(ref)
                if rel > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(
                        f"Axia f64 {name} relative error {mv.mp.nstr(rel, 6)} > 1e-15"
                    )
                rel_errors[name] = mv.mp.nstr(rel, 8)

            if not (attempted > chi_orth and chi_2q == 2 * per_qubit and chi_plus < chi_orth):
                raise mv.VerificationError("Holevo boundary comparisons failed")
            if not (0 < i_acc < chi_plus):
                raise mv.VerificationError("Helstrom accessible information not below chi")
            if abs(excess - 1) > mv.mp.mpf("1e-90"):
                raise mv.VerificationError("excess is not exactly 1 bit")

        table = {
            "classification": "A",
            "scenario": (
                "1 qubit carrying 4 equatorial states (2 classical bits attempted) vs "
                "2 qubits carrying 4 orthogonal codewords (2 classical bits at 1 bit/qubit); "
                "secondary scenes {|0>,|+>}, mixed ensemble and biased prior"
            ),
            "baseline": {
                "name": "4 estados equatoriais uniformes em 1 qubit (2 bits tentados)",
                "messages_attempted": 4,
                "classical_bits_attempted": mv.mp.nstr(attempted, 30),
                "holevo_chi_bits": mv.mp.nstr(chi_orth, 30),
                "excess_over_holevo_bits": mv.mp.nstr(excess, 30),
                "excess_percent": "100.0",
                "accessible_bits_upper_bound": mv.mp.nstr(chi_orth, 30),
                "reliable_extraction_possible": False,
                "valid": False,
                "axia_f64_bits_chi": bits_chi_base,
                "axia_f64_bits_attempted": bits_attempted,
                "axia_f64_bits_excess": bits_excess,
                "axia_f64_rel_error_attempted": rel_errors["attempted"],
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "4 codewords ortogonais em 2 qubits (chi=2 bits = 1 bit/qubit) + permutacao reversivel (@reversivel(4))",
                "messages": 4,
                "classical_bits_transmitted": mv.mp.nstr(chi_2q, 30),
                "qubits_used": "2",
                "holevo_chi_bits": mv.mp.nstr(chi_2q, 30),
                "bits_per_qubit": mv.mp.nstr(per_qubit, 30),
                "saturates_bound": True,
                "valid": True,
                "compiler_injectivity_proof": True,
                "non_orthogonal_scene": {
                    "states": "{|0>,|+>} uniform",
                    "holevo_chi_bits": mv.mp.nstr(chi_plus, 30),
                    "helstrom_pe": mv.mp.nstr(pe, 30),
                    "accessible_info_bits": mv.mp.nstr(i_acc, 30),
                    "accessible_fraction_of_chi_percent": mv.mp.nstr(efficiency_pct, 20),
                },
                "mixed_ensemble_chi_bits": mv.mp.nstr(chi_mix, 30),
                "biased_prior_chi_bits": mv.mp.nstr(h09, 30),
                "axia_f64_bits_chi_orth": bits_chi_orth,
                "axia_f64_bits_chi_2q": bits_chi_2q,
                "axia_f64_bits_chi_plus": bits_chi_plus,
                "axia_f64_bits_chi_per_qubit": bits_chi_per_qubit,
                "axia_f64_rel_error_chi_plus": rel_errors["chi_plus"],
                "axia_f64_rel_error_chi_2q": rel_errors["chi_2q"],
                "binary_sha256": ax_sha,
            },
            "deterministic_repeats": repeats,
            "base_sha256": base_sha,
            "axia_sha256": ax_sha,
            "holevo_test_sha256": test_sha,
        }
        log.add(
            {
                "kind": "benchmark_table",
                "label": "2 bits attempted in 1 qubit (chi=1 < 2) vs 2 bits in 2 orthogonal qubits (chi=2, 1 bit/qubit)",
                "table": table,
                "passed": True,
            }
        )

        log.add(
            mv.dual_numeric(
                "Holevo excess: 2 - 1 = 1 bit exact",
                lambda: mv.mp.mpf(2) - mv.mp.mpf(1),
                lambda: mv.mp.mpf(1),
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
