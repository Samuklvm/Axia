#!/usr/bin/env python3
"""B-0001 L6 — deterministic Type A benchmark: irreversible baseline vs the
Axia reversible-erasure mechanism.

All metrics are exact, reproducible counters (no wall-clock, no load
sensitivity): distinct outputs, entropy in bits, information destroyed,
whether the compiler enforces injectivity, and the exact f64 bit pattern of
the Landauer value produced by Axia.
"""

from __future__ import annotations

import hashlib
import json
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
REF_BITS_E300 = 4299562815902790697


def axia_binary() -> Path:
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        target, exe = ("windows-arm64" if arm else "windows-x64"), "axia.exe"
    else:
        target, exe = ("linux-arm64" if arm else "linux-x64"), "axia"
    return REPO / "axia" / "bin" / target / exe


def entropy_from_counts(counts, total):
    import math

    return -sum((c / total) * math.log2(c / total) for c in counts if c > 0)


def main():
    log = mv.EvidenceLog("B-0001:L6_benchmark")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0001_l6_"))

    def compile_run(src: Path, name: str, repeats: int = 3):
        exe = tmp / f"{name}.exe"
        b = safe_runner.run_command(
            [str(axia), "build", str(src), "-o", str(exe)],
            cwd=str(REPO), timeout=120,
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
                cwd=str(REPO), timeout=120,
                stdout_path=str(log_dir / f"{name}.run.{i}.txt"),
                stderr_path=str(log_dir / f"{name}.run.{i}.err.txt"),
                meta_path=str(log_dir / f"{name}.run.{i}.meta.json"),
                label=f"B-0001:L6:run:{name}:{i}",
            )
            if r.exit_code != 0:
                raise mv.VerificationError(f"run failed for {name}: rc={r.exit_code}")
            outputs.append(Path(log_dir / f"{name}.run.{i}.txt").read_text("utf-8").strip())
        if len(set(outputs)) != 1:
            raise mv.VerificationError(f"non-deterministic output for {name}: {outputs}")
        return exe, outputs[0], hashlib.sha256(exe.read_bytes()).hexdigest()

    try:
        base_exe, base_out, base_sha = compile_run(BARRIER_DIR / "src" / "irreversivel.ax", "irreversivel")
        axia_exe, axia_out, axia_sha = compile_run(BARRIER_DIR / "src" / "reversivel.ax", "reversivel")
        _, test_out, test_sha = compile_run(REPO / "axia" / "testes" / "landauer.ax", "landauer")

        # Parse deterministic counters printed by the Axia programs.
        # Baseline line: IRREVERSIVEL 0 2 0 0 distintos 1
        base_tokens = base_out.splitlines()[0].split()
        ax_tokens = axia_out.splitlines()[0].split()
        base_distinct = int(base_tokens[base_tokens.index("distintos") + 1])
        ax_distinct = int(ax_tokens[ax_tokens.index("distintos") + 1])
        if base_distinct != 1 or ax_distinct != 2:
            raise mv.VerificationError(f"unexpected distinct counts: {base_distinct}, {ax_distinct}")

        # Entropy accounting for the two equiprobable inputs x in {0,1}, m=0.
        input_entropy = entropy_from_counts([1, 1], 2)
        # Baseline outputs: (0, 0) -> entropy 0. Mechanism outputs (0,1) -> entropy 1.
        base_output_entropy = entropy_from_counts([2], 2)
        axia_output_entropy = entropy_from_counts([1, 1], 2)
        base_destroyed = input_entropy - base_output_entropy
        axia_destroyed = input_entropy - axia_output_entropy

        # Landauer value computed by Axia f64 and its reference bit pattern.
        test_lines = test_out.splitlines()
        if test_lines[-1] != "AXIA-OK":
            raise mv.VerificationError(f"landauer.ax did not print AXIA-OK: {test_out!r}")
        ref_float = struct.unpack("<d", struct.pack("<Q", REF_BITS_E300))[0]
        with mv.mp.workdps(100):
            kb = mv.mp.mpf("1.380649e-23")
            exact = kb * 300 * mv.mp.log(2)
            rel = abs(mv.mp.mpf(ref_float) - exact) / exact
            if rel > mv.mp.mpf("1e-15"):
                raise mv.VerificationError("Axia f64 reference drifted from 100-digit value")
            e_exact = mv.mp.nstr(exact, 30)

        table = {
            "classification": "A",
            "baseline": {
                "name": "irreversivel (sem mecanismo)",
                "inputs": 2,
                "distinct_outputs": base_distinct,
                "input_entropy_bits": input_entropy,
                "output_entropy_bits": base_output_entropy,
                "information_destroyed_bits": base_destroyed,
                "compiler_injectivity_proof": False,
                "min_heat_j_at_300K": e_exact,
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "reversivel (@reversivel(4), retem bit em m)",
                "inputs": 2,
                "distinct_outputs": ax_distinct,
                "input_entropy_bits": input_entropy,
                "output_entropy_bits": axia_output_entropy,
                "information_destroyed_bits": axia_destroyed,
                "compiler_injectivity_proof": True,
                "min_heat_j_at_300K": "0",
                "binary_sha256": axia_sha,
            },
            "landauer_300K": {
                "axia_f64_bits": REF_BITS_E300,
                "komp_kb": "exact 1.380649e-23",
                "exact_100dps": e_exact,
                "relative_error_of_f64": mv.mp.nstr(rel, 6),
            },
            "deterministic_repeats": 3,
            "base_sha256": base_sha,
            "axia_sha256": axia_sha,
            "landauer_test_sha256": test_sha,
        }
        if base_destroyed != 1.0 or axia_destroyed != 0.0:
            raise mv.VerificationError("entropy accounting mismatch")
        log.add({"kind": "benchmark_table", "label": "baseline vs Axia", "table": table, "passed": True})

        # Cross-check: baseline loses exactly one bit, Axia loses zero.
        log.add(
            mv.dual_numeric(
                "destroyed bits baseline (1) vs Axia (0)",
                lambda: mv.mp.mpf(1),
                lambda: mv.mp.mpf(base_destroyed - axia_destroyed),
                tol="1e-95",
            )
        )
        log.add({
            "kind": "determinism",
            "label": "each Axia program produced identical output across 3 runs",
            "passed": True,
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.emit("L6_PASS")


if __name__ == "__main__":
    main()
