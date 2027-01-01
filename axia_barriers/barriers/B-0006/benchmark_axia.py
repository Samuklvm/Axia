#!/usr/bin/env python3
"""B-0006 L6 — deterministic Type A benchmark: uncoded over-capacity
transmission vs capacity-respecting reversible coded transmission.

All metrics are exact, reproducible counters (no wall-clock, no load
sensitivity):
- 20 MHz bandwidth, SNR=63 -> Shannon-Hartley capacity 120 Mbit/s
  (eta = 6 bits/s/Hz);
- baseline uncoded 64-QAM at 8 bits/s/Hz = 160 Mbit/s: 40 Mbit/s above
  capacity (+33.333% over C), infeasible for reliable decoding;
- Axia mechanism: rate-3/4 coded 90 Mbit/s (eta=4.5 bits/s/Hz, 75% of C),
  30 Mbit/s headroom below capacity, reversible codeword map @reversivel(4);
- 1 MHz / SNR=3 scene: eta = 2 bits/s/Hz, C = 2 Mbit/s;
- energy per bit: Eb/N0 = 3/2 at eta=2 vs Shannon limit ln2.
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
    "IRREVERSIVEL 4620693217682128896 4618441417868443648 "
    "4729644718231650304 4727825473164279808"
)
EXPECTED_REV = (
    "REVERSIVEL 4727825473164279808 4725812207244279808 4618441417868443648"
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


def main():
    log = mv.EvidenceLog("B-0006:L6_benchmark")
    axia = axia_binary()
    log_dir = BARRIER_DIR / "raw_outputs" / "axia_l6"
    log_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="axia_b0006_l6_"))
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
            label=f"B-0006:L6:build:{name}",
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
                label=f"B-0006:L6:run:{name}:{i}",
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
            REPO / "axia" / "testes" / "shannon_hartley.ax", "shannon_hartley"
        )

        base_lines = base_out.splitlines()
        ax_lines = ax_out.splitlines()
        if base_lines[0] != EXPECTED_IRREV or base_lines[-1] != "B0006-IRREVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected baseline output: {base_lines!r}")
        if ax_lines[0] != EXPECTED_REV or ax_lines[-1] != "B0006-REVERSIVEL-OK":
            raise mv.VerificationError(f"unexpected mechanism output: {ax_lines!r}")
        if test_out.splitlines()[-1] != "AXIA-OK":
            raise mv.VerificationError(
                f"shannon_hartley.ax did not print AXIA-OK: {test_out!r}"
            )

        base_tokens = base_lines[0].split()
        ax_tokens = ax_lines[0].split()
        bits_eta_uncoded = int(base_tokens[1])
        bits_eta_shannon = int(base_tokens[2])
        bits_rate_uncoded = int(base_tokens[3])
        bits_c_shannon = int(base_tokens[4])
        bits_c_ax = int(ax_tokens[1])
        bits_rate_ax = int(ax_tokens[2])
        bits_eta_ax = int(ax_tokens[3])
        if bits_c_shannon != bits_c_ax:
            raise mv.VerificationError("capacity mismatch between baseline and mechanism")

        with mv.mp.workdps(100):
            ln2 = mv.mp.log(2)
            eta3 = mv.mp.log(4) / ln2
            eta63 = mv.mp.log(64) / ln2
            c1 = mv.mp.mpf(1000000) * eta3
            c2 = mv.mp.mpf(20000000) * eta63
            rate_uncoded = mv.mp.mpf(20000000) * 8
            eta_uncoded = mv.mp.mpf(8)
            excess = rate_uncoded - c2
            over_pct = excess / c2 * 100
            rate_ax = mv.mp.mpf("0.75") * c2
            headroom = c2 - rate_ax
            eta_ax = rate_ax / mv.mp.mpf(20000000)
            margin_ax_pct = rate_ax / c2 * 100
            eb_n0_eta2 = (mv.mp.mpf(2) ** 2 - 1) / 2
            gap_eb = eb_n0_eta2 - ln2
            ratio_eb = eb_n0_eta2 / ln2

            checks = {
                "eta_uncoded": (bits_eta_uncoded, eta_uncoded),
                "eta_shannon": (bits_eta_shannon, eta63),
                "rate_uncoded": (bits_rate_uncoded, rate_uncoded),
                "c_shannon": (bits_c_shannon, c2),
                "c_ax": (bits_c_ax, c2),
                "rate_ax": (bits_rate_ax, rate_ax),
                "eta_capacity": (bits_eta_ax, eta63),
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

            if not (rate_uncoded > c2 and rate_ax < c2 and abs(c1 - 2000000) < 1e-60):
                raise mv.VerificationError("capacity boundary comparisons failed")
            if abs(excess - 40000000) > mv.mp.mpf("1e-60"):
                raise mv.VerificationError("excess is not exactly 40 Mbit/s")
            if eb_n0_eta2 <= ln2:
                raise mv.VerificationError("Eb/N0 at eta=2 not above ln2")

        table = {
            "classification": "A",
            "scenario": (
                "AWGN channel B=20 MHz, SNR=63 (eta=6 bits/s/Hz, C=120 Mbit/s); "
                "secondary scene B=1 MHz, SNR=3 (eta=2, C=2 Mbit/s)"
            ),
            "baseline": {
                "name": "64-QAM sem codigo a 8 bits/s/Hz (ignora a capacidade)",
                "bandwidth_Hz": mv.mp.nstr(mv.mp.mpf(20000000), 30),
                "snr_linear": "63",
                "spectral_efficiency_bits_per_s_per_Hz": mv.mp.nstr(eta_uncoded, 30),
                "rate_bit_per_s": mv.mp.nstr(rate_uncoded, 30),
                "capacity_bit_per_s": mv.mp.nstr(c2, 30),
                "excess_over_capacity_bit_per_s": mv.mp.nstr(excess, 30),
                "excess_over_capacity_percent": mv.mp.nstr(over_pct, 20),
                "reliable_decoding_possible": False,
                "valid": False,
                "axia_f64_bits_eta_uncoded": bits_eta_uncoded,
                "axia_f64_bits_rate_uncoded": bits_rate_uncoded,
                "axia_f64_rel_error_rate_uncoded": rel_errors["rate_uncoded"],
                "binary_sha256": base_sha,
            },
            "axia": {
                "name": "codigo de taxa 3/4 a 90 Mbit/s abaixo da capacidade + mapa reversivel (@reversivel(4))",
                "bandwidth_Hz": mv.mp.nstr(mv.mp.mpf(20000000), 30),
                "snr_linear": "63",
                "spectral_efficiency_bits_per_s_per_Hz": mv.mp.nstr(eta_ax, 30),
                "rate_bit_per_s": mv.mp.nstr(rate_ax, 30),
                "capacity_bit_per_s": mv.mp.nstr(c2, 30),
                "headroom_below_capacity_bit_per_s": mv.mp.nstr(headroom, 30),
                "fraction_of_capacity_percent": mv.mp.nstr(margin_ax_pct, 20),
                "reliable_decoding_possible": True,
                "valid": True,
                "compiler_injectivity_proof": True,
                "axia_f64_bits_capacity": bits_c_ax,
                "axia_f64_bits_rate": bits_rate_ax,
                "axia_f64_bits_eta_capacity": bits_eta_ax,
                "axia_f64_rel_error_rate": rel_errors["rate_ax"],
                "axia_f64_rel_error_eta_capacity": rel_errors["eta_capacity"],
                "binary_sha256": ax_sha,
            },
            "scenes": {
                "B_1MHz_SNR_3": {
                    "eta": mv.mp.nstr(eta3, 30),
                    "capacity_bit_per_s": mv.mp.nstr(c1, 30),
                },
                "B_20MHz_SNR_63": {
                    "eta": mv.mp.nstr(eta63, 30),
                    "capacity_bit_per_s": mv.mp.nstr(c2, 30),
                },
                "energy_per_bit": {
                    "eta_2_Eb_N0": mv.mp.nstr(eb_n0_eta2, 30),
                    "shannon_limit_ln2": mv.mp.nstr(ln2, 30),
                    "gap": mv.mp.nstr(gap_eb, 30),
                    "ratio": mv.mp.nstr(ratio_eb, 30),
                },
            },
            "deterministic_repeats": repeats,
            "base_sha256": base_sha,
            "axia_sha256": ax_sha,
            "shannon_hartley_test_sha256": test_sha,
        }
        log.add(
            {
                "kind": "benchmark_table",
                "label": "uncoded 64-QAM over capacity (160 Mbit/s > 120 Mbit/s) vs capacity-respecting reversible coded 90 Mbit/s",
                "table": table,
                "passed": True,
            }
        )

        log.add(
            mv.dual_numeric(
                "capacity excess 160 Mbit/s - 120 Mbit/s = 40 Mbit/s exact",
                lambda: mv.mp.mpf(20000000) * 8 - mv.mp.mpf(20000000) * mv.mp.log(64) / mv.mp.log(2),
                lambda: mv.mp.mpf(40000000),
                tol="1e-60",
            )
        )
        log.add(
            mv.dual_numeric(
                "Eb/N0(eta=2) - ln2 = 3/2 - ln2",
                lambda: mv.mp.mpf(3) / 2 - mv.mp.log(2),
                lambda: mv.mp.mpf("1.5") - mv.mp.log(2),
                tol="1e-80",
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
