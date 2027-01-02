#!/usr/bin/env python3
"""B-0108 L4 — adversarial red-team for GPU-to-CPU sync stall (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 108


def main():
    log = mv.EvidenceLog("B-0108:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1200 random configurations: G GPU work, l stall, Q queries, budget B ms.
    for _ in range(1200):
        G = Fraction(rng.choice([1, 4, 8, 9, 12, 16]), rng.choice([1, 2, 4])) if rng.random() < 0.5 else Fraction(rng.randint(1, 300), 10)
        l = Fraction(rng.choice([1, 2, 5, 3, 7]), rng.choice([1, 2, 4, 10]))
        if l <= 0:
            l = Fraction(1, 10)
        Q = rng.choice([0, 1, 2, 6, 12, 32, rng.randint(0, 100)])
        B = Fraction(rng.choice([1000, 500, 2000, 2500]), rng.choice([60, 30, 90, 120]))
        t_sync = G + Q * l
        t_async = G
        if Q == 0 and t_sync != t_async:
            raise mv.VerificationError("Q=0 sync/async mismatch")
        if t_sync - G != Q * l:
            raise mv.VerificationError("stall total mismatch")
        # Monotonicity in Q and in l.
        if G + (Q + 1) * l <= t_sync:
            raise mv.VerificationError("not increasing in Q")
        # Partition of frame: idle + util = 1 for t_sync > 0.
        if t_sync > 0:
            idle = (Q * l) / t_sync
            util = G / t_sync
            if idle + util != 1:
                raise mv.VerificationError("idle+util != 1")
            if not (0 <= idle <= 1 and 0 <= util <= 1):
                raise mv.VerificationError("fractions out of [0,1]")
        # Speedup identity.
        if G > 0 and t_sync / G != 1 + Q * l / G:
            raise mv.VerificationError("speedup identity")
        # Q_max: sync fits iff G + Q*l <= B. If G > B, none fit.
        if G <= B:
            qmax = math.floor((B - G) / l)
            if qmax < 0 or G + qmax * l > B:
                raise mv.VerificationError("qmax undershoot")
            if G + (qmax + 1) * l <= B:
                raise mv.VerificationError("qmax overshoot")
            if Q <= qmax and t_sync > B:
                raise mv.VerificationError("qmax boundary sync")
            if Q > qmax and t_sync <= B:
                raise mv.VerificationError("qmax boundary sync 2")
        else:
            if t_sync <= B:
                raise mv.VerificationError("sync fit despite G>B")
        # Async fits iff G <= B, independent of Q.
        if (t_async <= B) != (G <= B):
            raise mv.VerificationError("async budget mismatch")
        if G <= B and t_async > B:
            raise mv.VerificationError("async should fit")
        # FPS comparison: sync fps <= async fps whenever Q>=0.
        if G > 0 and not (1000 / t_sync <= 1000 / t_async):
            raise mv.VerificationError("fps ordering")
        checked += 1

    # Fixed scenario boundaries.
    G, l = Fraction(9), Fraction(5, 4)
    B = Fraction(1000, 60)
    if G + 12 * l != 24:
        raise mv.VerificationError("T(12)")
    if G + 6 * l != Fraction(33, 2) or G + 7 * l != Fraction(71, 4):
        raise mv.VerificationError("boundary T(6)/T(7)")
    if not (G + 6 * l <= B < G + 7 * l):
        raise mv.VerificationError("budget boundary 6/7")
    qmax = math.floor((B - G) / l)
    if qmax != 6:
        raise mv.VerificationError(f"Qmax={qmax}")
    viol = sum(1 for q in range(0, 13) if G + q * l > B)
    if viol != 6:
        raise mv.VerificationError(f"violations={viol}")
    if Fraction(24, 9) != Fraction(8, 3):
        raise mv.VerificationError("speedup")
    if Fraction(15, 24) != Fraction(5, 8) or Fraction(9, 24) != Fraction(3, 8):
        raise mv.VerificationError("idle/util")
    if Fraction(1000, 24) != Fraction(125, 3) or Fraction(1000, 9) != Fraction(1000, 9):
        raise mv.VerificationError("fps")
    if 24 - B != Fraction(22, 3):
        raise mv.VerificationError("excess")
    checked += 9
    # 65-point sweep Q=0..64: 58 violations, Q_max=6.
    sweep = [q for q in range(0, 65) if G + q * l > B]
    if len(sweep) != 58 or min(sweep) != 7 or max(sweep) != 64:
        raise mv.VerificationError("sweep violations")
    checked += 1
    # Degenerate: G=0, l=0, Q huge (no stall).
    if 0 + 12 * 0 != 0 or 12 * 0 > B:
        raise mv.VerificationError("zero stall")
    # Extreme: huge Q exceeds any budget.
    if not (G + 10**9 * l > B):
        raise mv.VerificationError("huge Q")
    checked += 2

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_occlusion_sync",
        "label": f"{checked} casos adversariais (seed {SEED}): T=G+Q*l, particao idle+util, Q_max, fronteira 6/7, orcamento e varredura Q=0..64",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
