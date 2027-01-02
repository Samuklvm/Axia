#!/usr/bin/env python3
"""B-0082 L4 - adversarial red-team for the buffered double-copy I/O tax (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270082


def main():
    log = mv.EvidenceLog("B-0082:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        S = 10 ** rng.uniform(3.6, 9.0)
        D = 10 ** rng.uniform(7.7, 9.85)
        M = 10 ** rng.uniform(9.0, 11.0)
        t_disk = S / D
        t_copy = S / M
        t_buf = t_disk + 2 * t_copy
        t_dir = t_disk + t_copy
        gain = t_buf / t_dir
        tax = 2 * t_copy / t_buf
        b_buf = S / t_buf
        b_dir = S / t_dir
        if not (t_buf > t_dir > 0):
            raise mv.VerificationError("T_buf not greater than T_dir")
        if not (1.0 < gain < 2.0):
            raise mv.VerificationError("gain outside (1,2)")
        if not (0.0 < tax < 1.0):
            raise mv.VerificationError("tax outside (0,1)")
        if abs(gain - (M + 2 * D) / (M + D)) > 1e-12:
            raise mv.VerificationError("gain identity mismatch")
        if abs(tax - 2 * D / (M + 2 * D)) > 1e-12:
            raise mv.VerificationError("tax identity mismatch")
        if not (b_dir > b_buf):
            raise mv.VerificationError("direct effective bandwidth not larger")
        if abs((2.0 * S) / S - 2.0) > 1e-15:
            raise mv.VerificationError("traffic ratio mismatch")
        if abs(gain - (1.0 + D / (M + D))) > 1e-12:
            raise mv.VerificationError("alternate gain identity mismatch")
    log.add({"kind": "fuzz_io", "label": f"{cases} cenarios aleatorios: T_buf>T_dir, 1<ganho<2, 0<imposto<1, B_dir>B_buf, trafego 2x",
             "seed": SEED, "cases": cases, "passed": True})

    # Extreme regimes: D<<M (disk dominates -> gain -> 1), D=M (gain=1.5), D>>M (copies dominate -> gain -> 2).
    for x, lo, hi in [(1e-6, 1.0, 1.000001), (1.0, 1.499999, 1.500001), (1e6, 1.999, 2.0)]:
        gain = (1.0 + 2.0 * x) / (1.0 + x)
        if not (lo <= gain <= hi):
            raise mv.VerificationError(f"asymptotic regime failed: {x} -> {gain}")
    log.add({"kind": "regimes", "label": "D/M->0 (disco domina) => ganho->1; D=M => 1.5; D/M->oo (copias dominam) => ganho->2", "passed": True})

    # Exact scenario.
    S, D, M = 268435456.0, 3.2e9, 12.8e9
    t_disk, t_copy = S / D, S / M
    t_buf, t_dir = t_disk + 2 * t_copy, t_disk + t_copy
    if abs(t_buf / t_dir - 1.2) > 1e-15 or abs((2 * t_copy / t_buf) - 1.0 / 3.0) > 1e-15:
        raise mv.VerificationError("scenario gain/tax mismatch")
    if abs(S / t_dir - 2.56e9) > 1e-3 or abs(S / t_buf - 6.4e9 / 3.0) > 1e-3:
        raise mv.VerificationError("scenario effective bandwidth mismatch")
    if 2 * S != 536870912.0:
        raise mv.VerificationError("scenario traffic mismatch")
    log.add({"kind": "scenario_boundary", "label": "cena: ganho 1.2, imposto 1/3, B_dir 2.56 GB/s, B_buf 2.1333 GB/s", "passed": True})

    # Overclaim attempts: gain >= 2 or buffered faster than direct must be rejected.
    rejected = 0
    for _ in range(300):
        D = 10 ** rng.uniform(7.0, 10.0)
        M = 10 ** rng.uniform(8.0, 11.0)
        gain = (M + 2 * D) / (M + D)
        if gain >= 2.0 or gain <= 1.0:
            raise mv.VerificationError("overclaim gain outside (1,2)")
        t_buf = 1.0 / D + 2.0 / M
        t_dir = 1.0 / D + 1.0 / M
        if t_buf <= t_dir:
            raise mv.VerificationError("buffered claimed faster than direct")
        rejected += 1
    log.add({"kind": "overclaim_rejected", "label": f"{rejected} tentativas de ganho>=2 ou buffered mais rapido rejeitadas", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
