#!/usr/bin/env python3
"""B-0002 L6 — deterministic Type A benchmark: naive all-on chip (ignoring the
thermal flux ceiling) vs the dark-silicon budget + reversible mechanism.

All metrics are exact, reproducible counters (no wall-clock, no load
sensitivity):
- all-on power density 250 W/cm^2 vs cooling ceiling 150 W/cm^2;
- all-on junction 423.15 K vs limit 373.15 K (50 K over);
- integer core admission 60/100 active (40% dark silicon);
- transient crossing t* = 0.5*ln(2.5) s;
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

EXPECTED_IRREV = (
    "IRREVERSIVEL 4643000109586448384 4639481672377565184 "
    "4646151749716305510 100"
)
EXPECTED_REV = (
    "REVERSIVEL 4639481672377565184 4603579539098121011 "
    "4600877379321698714 4601924833115168887 60"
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
    log = mv.EvidenceLog("B-0002:L6_benchmark")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0004_l6_"))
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
            label=f"B-0002:L6:build:{name}",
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
                label=f"B-0002:L6:run:{name}:{i}",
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
            REPO / "axia" / "testes" / "dark_silicon_b2.ax", "dark_silicon"
        )

        base_lines = base_out.splitlines()
        ax_lines = ax_out.splitlines()
        if base_lines[0] != EXPECTED_IRREV or base_lines[-1] != "B0002-IRREVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected baseline output: {base_lines!r}")
        if ax_lines[0] != EXPECTED_REV or ax_lines[-1] != "B0002-REVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected mechanism output: {ax_lines!r}")
        if test_out.splitlines()[-1] != "AXIA-OK":
            raise mv.VerificationError(f"dark_silicon_b2.ax did not print AXIA-OK: {test_out!r}")

        base_tokens = base_lines[0].split()
        ax_tokens = ax_lines[0].split()
        bits_p_all = int(base_tokens[1])
        bits_q_max = int(base_tokens[2])
        bits_tj_all = int(base_tokens[3])
        n_all = int(base_tokens[4])
        bits_p_max = int(ax_tokens[1])
        bits_f_ativa = int(ax_tokens[2])
        bits_f_dark = int(ax_tokens[3])
        bits_t_star = int(ax_tokens[4])
        n_active = int(ax_tokens[5])
        if not (n_all == 100 and n_active == 60 and bits_q_max == bits_p_max):
            raise mv.VerificationError("counter mismatch between baseline and mechanism")

        with mv.mp.workdps(100):
            d_t = mv.mp.mpf("75")
            r_area = mv.mp.mpf("0.5")
            area = mv.mp.mpf("1")
            p_core = mv.mp.mpf("2.5")
            t_amb = mv.mp.mpf("298.15")
            t_jmax = mv.mp.mpf("373.15")
            q_max = d_t / r_area
            p_max = q_max * area
            p_all = mv.mp.mpf("100") * p_core
            r_th = r_area / area
            t_j_all = t_amb + p_all * r_th
            f_ativa = p_max / p_all
            f_dark = 1 - f_ativa
            t_star = mv.mp.mpf("0.5") * mv.mp.log(mv.mp.mpf("2.5"))
            tau = r_th * mv.mp.mpf("1")

            checks = {
                "p_all": (bits_p_all, p_all),
                "q_max": (bits_q_max, q_max),
                "t_j_all": (bits_tj_all, t_j_all),
                "p_max": (bits_p_max, p_max),
                "f_ativa": (bits_f_ativa, f_ativa),
                "f_dark": (bits_f_dark, f_dark),
                "t_star": (bits_t_star, t_star),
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

            if not (p_all > p_max and t_j_all > t_jmax and 0 < f_dark < 1):
                raise mv.VerificationError("thermal boundary checks failed")
            # Transient: T(t_star) = T_jmax with all-on power.
            t_at_star = t_amb + p_all * r_th * (1 - mv.mp.exp(-t_star / tau))
            if abs(t_at_star - t_jmax) > mv.mp.mpf("1e-90"):
                raise mv.VerificationError("transient T(t*) mismatch")

        table = {
            "classification": "A",
            "scenario": (
                "A=1 cm^2, R_th_area=0.5 cm^2*K/W, T_amb=298.15 K, "
                "T_jmax=373.15 K, P_core=2.5 W, N=100 cores, C_th=1 J/K"
            ),
            "baseline": {
                "name": "tudo ligado (ignora o teto de fluxo termico)",
                "active_cores": n_all,
                "power_W": mv.mp.nstr(p_all, 30),
                "power_density_W_per_cm2": mv.mp.nstr(p_all / area, 30),
                "cooling_ceiling_W_per_cm2": mv.mp.nstr(q_max, 30),
                "junction_K": mv.mp.nstr(t_j_all, 30),
                "junction_limit_K": mv.mp.nstr(t_jmax, 30),
                "junction_overshoot_K": mv.mp.nstr(t_j_all - t_jmax, 30),
                "over_budget_W": mv.mp.nstr(p_all - p_max, 30),
                "valid": False,
                "dark_fraction_required": mv.mp.nstr(f_dark, 30),
                "axia_f64_bits_power": bits_p_all,
                "axia_f64_bits_q_max": bits_q_max,
                "axia_f64_bits_junction": bits_tj_all,
                "axia_f64_rel_error_power": rel_errors["p_all"],
                "axia_f64_rel_error_junction": rel_errors["t_j_all"],
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "orcamento termico dark silicon + computacao reversivel (@reversivel(4))",
                "active_cores": n_active,
                "dark_cores": n_all - n_active,
                "active_fraction": mv.mp.nstr(f_ativa, 30),
                "dark_fraction": mv.mp.nstr(f_dark, 30),
                "power_W": mv.mp.nstr(n_active * p_core, 30),
                "cooling_ceiling_W_per_cm2": mv.mp.nstr(q_max, 30),
                "junction_K": mv.mp.nstr(t_amb + n_active * p_core * r_th, 30),
                "junction_limit_K": mv.mp.nstr(t_jmax, 30),
                "transient_crossing_all_on_s": mv.mp.nstr(t_star, 30),
                "valid": True,
                "compiler_injectivity_proof": True,
                "axia_f64_bits_p_max": bits_p_max,
                "axia_f64_bits_active_fraction": bits_f_ativa,
                "axia_f64_bits_dark_fraction": bits_f_dark,
                "axia_f64_bits_t_star": bits_t_star,
                "axia_f64_rel_error_p_max": rel_errors["p_max"],
                "axia_f64_rel_error_f_dark": rel_errors["f_dark"],
                "axia_f64_rel_error_t_star": rel_errors["t_star"],
                "binary_sha256": ax_sha,
            },
            "deterministic_repeats": repeats,
            "base_sha256": base_sha,
            "axia_sha256": ax_sha,
            "dark_silicon_test_sha256": test_sha,
        }
        log.add(
            {
                "kind": "benchmark_table",
                "label": "all-on naive chip vs dark-silicon thermal budget/reversible mechanism",
                "table": table,
                "passed": True,
            }
        )

        log.add(
            mv.dual_numeric(
                "all-on minus junction limit (exact gap 50 K)",
                lambda: (mv.mp.mpf("298.15") + mv.mp.mpf("250") * mv.mp.mpf("0.5"))
                - mv.mp.mpf("373.15"),
                lambda: mv.mp.mpf("250") * mv.mp.mpf("0.5") - mv.mp.mpf("75"),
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
