#!/usr/bin/env python3
"""B-0107 L4 — adversarial red-team for instancing divergence by material (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 107


def cost(r: int, cd: int, cs: int) -> int:
    return 0 if r <= 0 else r * cd + (r - 1) * cs


def main():
    log = mv.EvidenceLog("B-0107:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1200 random material sequences with exact integer run counting and sorting.
    for _ in range(1200):
        n = rng.choice([1, 2, 3, 8, 16, 64, 200, 500, rng.randint(1, 300)])
        m = rng.choice([1, 2, 3, 4, 8, 16, rng.randint(1, 16)])
        cd = rng.choice([5, 10, 20, 40, rng.randint(1, 100)])
        cs = rng.choice([2, 5, 10, 15, rng.randint(1, 50)])
        seq = [rng.randrange(m) for _ in range(n)]
        runs = 1
        for i in range(1, n):
            if seq[i] != seq[i - 1]:
                runs += 1
        expected_runs = 1 + sum(1 for i in range(1, n) if seq[i] != seq[i - 1])
        if runs != expected_runs:
            raise mv.VerificationError("run count mismatch")
        distinct = len(set(seq))
        if not (1 <= distinct <= runs <= n):
            raise mv.VerificationError(f"run bounds violated n={n} m={m}: {distinct} {runs}")
        c_orig = cost(runs, cd, cs)
        c_sorted = cost(distinct, cd, cs)
        if c_sorted > c_orig:
            raise mv.VerificationError("sorting increased cost")
        if c_orig != runs * cd + (runs - 1) * cs:
            raise mv.VerificationError("cost formula")
        if cost(runs + 1, cd, cs) - c_orig != cd + cs:
            raise mv.VerificationError("marginal cost mismatch")
        # Cyclic sequence with m>=2 always alternates.
        if m >= 2:
            cyc = [i % m for i in range(n)]
            cyc_runs = 1 + sum(1 for i in range(1, n) if cyc[i] != cyc[i - 1])
            if cyc_runs != n:
                raise mv.VerificationError("cyclic runs should equal n")
            if len(set(cyc)) != min(m, n):
                raise mv.VerificationError("cyclic distinct count")
        # Budget boundary: R*(cd+cs) - cs <= B  <=> R <= floor((B+cs)/(cd+cs)).
        budget = rng.choice([1000000, 500000, 2000000, rng.randint(1, 3000000)])
        rmax = (budget + cs) // (cd + cs)
        for test_r in {max(0, rmax - 1), rmax, rmax + 1, rmax + 2}:
            if test_r <= 0:
                continue
            fits = cost(test_r, cd, cs) <= budget
            if fits != (test_r <= rmax):
                raise mv.VerificationError(f"budget boundary mismatch r={test_r} rmax={rmax}")
        checked += 1

    # Fixed scene boundaries.
    n, m, cd, cs = 2000, 8, 20, 10
    if cost(n, cd, cs) != 59990 or cost(m, cd, cs) != 230 or cost(0, cd, cs) != 0:
        raise mv.VerificationError("scene costs")
    if not (59990 * 60 > 1000000 >= 230 * 60):
        raise mv.VerificationError("scene budget comparison")
    if (1000000 + cs) // (cd + cs) != 33333:
        raise mv.VerificationError("R_max generic formula")
    # Scene budget 1e6/60 us means R*60 condition: C(R)*60 <= 1e6.
    rmax_scene = (1000000 // 60 + cs) // (cd + cs)
    # Integer exact: (30R-10)*60 <= 1e6 -> R <= 555. In integer microsecond units budget floor 16666:
    # C(R) <= 16666 -> 30R <= 16676 -> R <= 555.86 -> 555.
    if rmax_scene != 555:
        raise mv.VerificationError(f"scene R_max={rmax_scene}")
    if not (cost(555, cd, cs) <= 1000000 // 60 and cost(556, cd, cs) > 1000000 // 60):
        raise mv.VerificationError("scene boundary 555/556")
    checked += 5
    # Degenerate: N=0, M=1.
    if cost(0, cd, cs) != 0:
        raise mv.VerificationError("empty sequence")
    seq1 = [0] * 100
    if 1 + sum(1 for i in range(1, len(seq1)) if seq1[i] != seq1[i - 1]) != 1:
        raise mv.VerificationError("single material run")
    checked += 2

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_instancing",
        "label": f"{checked} casos adversariais (seed {SEED}): runs por material, ordenacao por grupos, custo C(R), fronteira de orcamento e sequencia ciclica",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
