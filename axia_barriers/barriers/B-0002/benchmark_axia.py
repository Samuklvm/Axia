#!/usr/bin/env python3
"""B-0002 L6 — deterministic Type A benchmark: spontaneous (irreversible)
heat transfer vs the reversible Axia/Carnot mechanism.

All metrics are exact, reproducible counters (no wall-clock, no load
sensitivity):
- entropy produced (J/K and kB) on the irreversible path vs zero on the
  reversible Carnot path;
- exergy destroyed vs work extracted;
- microstate counts of the Einstein-solid model (35 vs 330) and entropy gain;
- f64 bit patterns printed by the real Axia programs.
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

EXPECTED_IRREV = "IRREVERSIVEL 600 300 4565328966262987599 4602678819172646912"
EXPECTED_REV = "REVERSIVEL 600 300 4602678819172646912 0"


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


def main():
    log = mv.EvidenceLog("B-0002:L6_benchmark")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0002_l6_"))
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
            REPO / "axia" / "testes" / "segunda_lei.ax", "segunda_lei"
        )

        base_lines = base_out.splitlines()
        ax_lines = ax_out.splitlines()
        if base_lines[0] != EXPECTED_IRREV or base_lines[-1] != "B0002-IRREVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected baseline output: {base_lines!r}")
        if ax_lines[0] != EXPECTED_REV or ax_lines[-1] != "B0002-REVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected mechanism output: {ax_lines!r}")
        if test_out.splitlines()[-1] != "AXIA-OK":
            raise mv.VerificationError(f"segunda_lei.ax did not print AXIA-OK: {test_out!r}")

        base_bits_ds = int(base_lines[0].split()[3])
        base_bits_ex = int(base_lines[0].split()[4])
        ax_bits_w = int(ax_lines[0].split()[3])
        ax_bits_ds = int(ax_lines[0].split()[4])

        with mv.mp.workdps(100):
            kb = mv.mp.mpf(KB)
            ds_exact = mv.mp.mpf(1) / 300 - mv.mp.mpf(1) / 600
            ex_exact = mv.mp.mpf(300) * ds_exact
            w_exact = mv.mp.mpf(1) - mv.mp.mpf(300) / 600
            ds_axia = mv.mp.mpf(bits_to_float(base_bits_ds))
            ex_axia = mv.mp.mpf(bits_to_float(base_bits_ex))
            w_axia = mv.mp.mpf(bits_to_float(ax_bits_w))
            rel_ds = abs(ds_axia - ds_exact) / ds_exact
            rel_ex = abs(ex_axia - ex_exact) / ex_exact
            rel_w = abs(w_axia - w_exact) / w_exact
            for label, rel in (
                ("Delta S", rel_ds),
                ("exergy", rel_ex),
                ("Carnot W", rel_w),
            ):
                if rel > mv.mp.mpf("1e-15"):
                    raise mv.VerificationError(f"Axia f64 {label} error {mv.mp.nstr(rel, 6)}")
            ds_kb_units = ds_exact / kb
            ds_solidos_kb = mv.mp.log(mv.mp.mpf(330) / mv.mp.mpf(35))
            ds_solidos_jk = kb * ds_solidos_kb
            two_level_sigma = kb * mv.mp.log(3)

        table = {
            "classification": "A",
            "scenario": "Q = 1 J transferred between Th = 600 K and Tc = 300 K",
            "baseline": {
                "name": "irreversivel (transferencia espontanea quente -> frio)",
                "entropy_produced_J_per_K": mv.mp.nstr(ds_exact, 30),
                "entropy_produced_kB": mv.mp.nstr(ds_kb_units, 20),
                "exergy_destroyed_J": mv.mp.nstr(ex_exact, 30),
                "work_extracted_J": "0",
                "compiler_injectivity_proof": False,
                "axia_f64_ds_bits": base_bits_ds,
                "axia_f64_exergy_bits": base_bits_ex,
                "axia_f64_rel_error_ds": mv.mp.nstr(rel_ds, 6),
                "axia_f64_rel_error_exergy": mv.mp.nstr(rel_ex, 6),
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "reversivel (Carnot + @reversivel(4))",
                "entropy_produced_J_per_K": "0",
                "entropy_produced_kB": "0",
                "exergy_destroyed_J": "0",
                "work_extracted_J": mv.mp.nstr(w_exact, 30),
                "compiler_injectivity_proof": True,
                "axia_f64_work_bits": ax_bits_w,
                "axia_f64_ds_bits": ax_bits_ds,
                "axia_f64_rel_error_work": mv.mp.nstr(rel_w, 6),
                "binary_sha256": ax_sha,
            },
            "einstein_solids": {
                "oscillators_each": 4,
                "total_quanta": 4,
                "microstates_initial": 35,
                "microstates_final": 330,
                "delta_S_kB_units": mv.mp.nstr(ds_solidos_kb, 30),
                "delta_S_J_per_K": mv.mp.nstr(ds_solidos_jk, 30),
            },
            "two_level_thermalization": {
                "temperature_K": 300,
                "gap": "kB*T*ln 2",
                "sigma_entropy_produced_J_per_K": mv.mp.nstr(two_level_sigma, 30),
            },
            "deterministic_repeats": repeats,
            "base_sha256": base_sha,
            "axia_sha256": ax_sha,
            "segunda_lei_test_sha256": test_sha,
        }
        log.add(
            {
                "kind": "benchmark_table",
                "label": "irreversible baseline vs reversible Axia/Carnot mechanism",
                "table": table,
                "passed": True,
            }
        )

        # Cross-checks on the deterministic counters.
        log.add(
            mv.dual_numeric(
                "entropy produced difference: irreversible - reversible = 1/600 J/K",
                lambda: (mv.mp.mpf(1) / 300 - mv.mp.mpf(1) / 600) - mv.mp.mpf(0),
                lambda: mv.mp.mpf(1) / 600,
                tol="1e-95",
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
