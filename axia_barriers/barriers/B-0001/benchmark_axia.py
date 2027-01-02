#!/usr/bin/env python3
"""B-0001 L6 — deterministic Type A benchmark: naive Koomey extrapolation
(ignoring Landauer) vs the capped/reversible mechanism.

All metrics are exact, reproducible counters (no wall-clock, no load
sensitivity):
- efficiency after 64 doublings (naive) vs Landauer ceiling at 300 K;
- overshoot factor of the naive extrapolation;
- first integer doubling n=36 crossing the ceiling and crossing time t*;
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
KB = "1.380649e-23"

EXPECTED_IRREV = (
    "IRREVERSIVEL 5044770863027585024 4914238432316911405 "
    "4737664858023475431 64"
)
EXPECTED_REV = (
    "REVERSIVEL 4914238432316911405 4632934687723343880 36 "
    "4918670073461211136"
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
    log = mv.EvidenceLog("B-0001:L6_benchmark")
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
            label=f"B-0001:L6:build:{name}",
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
                label=f"B-0001:L6:run:{name}:{i}",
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
        base_exe, base_out, base_sha = compile_run(
            BARRIER_DIR / "src" / "irreversivel.ax", "irreversivel"
        )
        ax_exe, ax_out, ax_sha = compile_run(
            BARRIER_DIR / "src" / "reversivel.ax", "reversivel"
        )
        _, test_out, test_sha = compile_run(
            REPO / "axia" / "testes" / "koomey_b1.ax", "koomey"
        )

        base_lines = base_out.splitlines()
        ax_lines = ax_out.splitlines()
        if base_lines[0] != EXPECTED_IRREV or base_lines[-1] != "B0001-IRREVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected baseline output: {base_lines!r}")
        if ax_lines[0] != EXPECTED_REV or ax_lines[-1] != "B0001-REVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected mechanism output: {ax_lines!r}")
        if test_out.splitlines()[-1] != "AXIA-OK":
            raise mv.VerificationError(f"koomey_b1.ax did not print AXIA-OK: {test_out!r}")

        base_tokens = base_lines[0].split()
        ax_tokens = ax_lines[0].split()
        bits_e64 = int(base_tokens[1])
        bits_cap_base = int(base_tokens[2])
        bits_ratio = int(base_tokens[3])
        n_base = int(base_tokens[4])
        bits_cap_ax = int(ax_tokens[1])
        bits_tcross = int(ax_tokens[2])
        n_ax = int(ax_tokens[3])
        bits_e36 = int(ax_tokens[4])
        if not (n_base == 64 and n_ax == 36 and bits_cap_base == bits_cap_ax):
            raise mv.VerificationError("counter mismatch between baseline and mechanism")

        with mv.mp.workdps(100):
            kb = mv.mp.mpf(KB)
            ln2 = mv.mp.log(2)
            e0 = mv.mp.mpf("1e10")
            tau = mv.mp.mpf("1.57")
            e_bit = kb * 300 * ln2
            cap = 1 / e_bit
            e35 = e0 * mv.mp.power(2, 35)
            e36 = e0 * mv.mp.power(2, 36)
            e64 = e0 * mv.mp.power(2, 64)
            ratio = e64 / cap
            n_star = mv.mp.log(cap / e0) / ln2
            t_star = tau * n_star
            naive_100 = e0 * mv.mp.power(2, mv.mp.mpf(100) / tau)

            checks = {
                "e64": (bits_e64, e64),
                "cap": (bits_cap_base, cap),
                "ratio": (bits_ratio, ratio),
                "t_cross": (bits_tcross, t_star),
                "e36": (bits_e36, e36),
            }
            rel_errors = {}
            for name, (bits, ref) in checks.items():
                val = mv.mp.mpf(bits_to_float(bits))
                rel = abs(val - ref) / abs(ref)
                if rel > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(
                        f"Axia f64 {name} relative error {mv.mp.nstr(rel, 6)} > 1e-15"
                    )
                rel_errors[name] = mv.mp.nstr(rel, 6)

            if not (e35 < cap < e36 and ratio > 1 and e_bit > 0):
                raise mv.VerificationError("ceiling boundary checks failed")

        table = {
            "classification": "A",
            "scenario": "E0 = 1e10 ops/J, doubling every 1.57 yr, T = 300 K",
            "baseline": {
                "name": "extrapolacao ingenua (64 duplicacoes ~100,48 anos, sem Landauer)",
                "doublings": n_base,
                "years": 64 * 1.57,
                "efficiency_ops_per_J": mv.mp.nstr(e64, 30),
                "landauer_ceiling_ops_per_J": mv.mp.nstr(cap, 30),
                "overshoot_factor": mv.mp.nstr(ratio, 30),
                "implied_energy_per_op_J": mv.mp.nstr(1 / e64, 12),
                "landauer_energy_per_bit_J": mv.mp.nstr(e_bit, 30),
                "valid": False,
                "compiler_injectivity_proof": False,
                "axia_f64_bits_e64": bits_e64,
                "axia_f64_bits_ratio": bits_ratio,
                "axia_f64_rel_error_e64": rel_errors["e64"],
                "axia_f64_rel_error_ratio": rel_errors["ratio"],
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "teto de Landauer + computacao reversivel (@reversivel(4))",
                "doublings_to_ceiling_integer": n_ax,
                "doublings_to_ceiling_continuous": mv.mp.nstr(n_star, 30),
                "years_to_ceiling": mv.mp.nstr(t_star, 30),
                "efficiency_at_n36_ops_per_J": mv.mp.nstr(e36, 30),
                "landauer_ceiling_ops_per_J": mv.mp.nstr(cap, 30),
                "max_effective_irreversible_ops_per_J": mv.mp.nstr(cap, 30),
                "reversible_logical_cost_J_per_bit": "0",
                "valid": True,
                "compiler_injectivity_proof": True,
                "axia_f64_bits_cap": bits_cap_ax,
                "axia_f64_bits_t_star": bits_tcross,
                "axia_f64_bits_e36": bits_e36,
                "axia_f64_rel_error_cap": rel_errors["cap"],
                "axia_f64_rel_error_t_star": rel_errors["t_cross"],
                "axia_f64_rel_error_e36": rel_errors["e36"],
                "binary_sha256": ax_sha,
            },
            "naive_100_years": {
                "years": 100,
                "efficiency_ops_per_J": mv.mp.nstr(naive_100, 30),
                "ratio_to_ceiling": mv.mp.nstr(naive_100 / cap, 30),
            },
            "deterministic_repeats": repeats,
            "base_sha256": base_sha,
            "axia_sha256": ax_sha,
            "koomey_test_sha256": test_sha,
        }
        log.add(
            {
                "kind": "benchmark_table",
                "label": "naive Koomey extrapolation vs Landauer-capped/reversible mechanism",
                "table": table,
                "passed": True,
            }
        )

        log.add(
            mv.dual_numeric(
                "naive-100y minus ceiling is strictly positive (exact gap)",
                lambda: (mv.mp.mpf("1e10") * mv.mp.power(2, mv.mp.mpf(100) / mv.mp.mpf("1.57")))
                - (1 / (mv.mp.mpf(KB) * 300 * mv.mp.log(2))),
                lambda: (mv.mp.mpf("1e10") * mv.mp.exp(mv.mp.log(2) * mv.mp.mpf(100) / mv.mp.mpf("1.57")))
                - (1 / (mv.mp.mpf(KB) * 300 * mv.mp.log(2))),
                tol="1e-60",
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
