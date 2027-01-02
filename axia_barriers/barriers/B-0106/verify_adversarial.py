#!/usr/bin/env python3
"""B-0106 L4 — adversarial red-team for skinning cost above 4 bones (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 106


def main():
    log = mv.EvidenceLog("B-0106:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1200 random skinning configurations with exact integers/Fractions.
    for _ in range(1200):
        V = rng.choice([1, 10, 1000, 60000, 100000, rng.randint(1, 500000)])
        k = rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 16, 32, 64, rng.randint(1, 128)])
        c0 = rng.choice([16, 24, 32, rng.randint(4, 64)])
        c1 = rng.choice([28, 32, 36, 40, rng.randint(8, 64)])
        p = (k + 3) // 4
        base = V * (c0 + 4 * c1)
        split = V * p * (c0 + 4 * c1)
        single = V * (c0 + k * c1)
        if p != -(-k // 4):
            raise mv.VerificationError("ceil mismatch")
        if single > split:
            raise mv.VerificationError(f"single {single} > split {split} at k={k}")
        if k <= 4 and single > split:
            raise mv.VerificationError("k<=4 single should not exceed split")
        if k == 4 and single != split:
            raise mv.VerificationError("k=4 single should equal split baseline")
        if k >= 5 and single >= split:
            raise mv.VerificationError("k>4 single should be strictly cheaper than split")
        if split != p * base:
            raise mv.VerificationError("split ratio mismatch")
        ratio_single = Fraction(single, base)
        expected_ratio = Fraction(c0 + k * c1, c0 + 4 * c1)
        if ratio_single != expected_ratio:
            raise mv.VerificationError("single ratio mismatch")
        lo = min(Fraction(1), Fraction(k, 4))
        hi = max(Fraction(1), Fraction(k, 4))
        if not (lo <= ratio_single <= hi):
            raise mv.VerificationError("ratio out of bounds")
        # Monotonicity in k for the single-pass model.
        prev = V * (c0 + (k - 1) * c1)
        if single - prev != V * c1:
            raise mv.VerificationError("linear increment mismatch")
        # Budget boundary and Kmax.
        budget = rng.choice([1000000, 10000000, 20000000, 40000000, rng.randint(1, 10**9)])
        kmax = 0
        for kk in range(1, 17):
            if V * (c0 + kk * c1) <= budget:
                kmax = kk
        cont = (Fraction(budget, V) - c0) / c1
        if cont >= 0:
            if kmax != min(16, int(cont)):
                raise mv.VerificationError("Kmax formula mismatch")
        # Split vs single bytes.
        stride = rng.choice([24, 28, 32, 40, 48])
        if V * p * stride != p * V * stride or V * stride > V * p * stride:
            raise mv.VerificationError("bytes mismatch")
        checked += 1

    # Fixed scene boundaries: K=4,5,8,9,12,16 and budget 20M.
    V, c0, c1, S, budget = 60000, 24, 36, 1200000000, 20000000
    expected_split = {4: 1, 5: 2, 8: 2, 9: 3, 12: 3, 16: 4}
    for k, p in expected_split.items():
        if (k + 3) // 4 != p:
            raise mv.VerificationError("boundary passes")
        split = V * p * (c0 + 4 * c1)
        single = V * (c0 + k * c1)
        if split != p * V * 168 or single != V * (24 + 36 * k):
            raise mv.VerificationError("boundary costs")
        if split != p * 10080000:
            raise mv.VerificationError("baseline multiple")
        checked += 1
    # Budget classification at K=4,8,9.
    if not (V * 168 < budget and V * 312 < budget < V * 2 * 168 and V * (24 + 36 * 9) > budget):
        raise mv.VerificationError("budget boundary")
    checked += 1
    # Worst-case ratios at K=8 and K=9.
    if Fraction(18720000, 10080000) != Fraction(13, 7):
        raise mv.VerificationError("ratio 13/7")
    if Fraction(20160000, 18720000) != Fraction(14, 13):
        raise mv.VerificationError("gain 14/13")
    if Fraction(1200000000, 20160000) != Fraction(1250, 21):
        raise mv.VerificationError("fps split 1250/21")
    if Fraction(1200000000, 18720000) != Fraction(2500, 39):
        raise mv.VerificationError("fps single 2500/39")
    checked += 4
    # Degenerate V=0 and huge V.
    if 0 * (c0 + 8 * c1) != 0:
        raise mv.VerificationError("V=0")
    if not (10**9 * 312 > budget):
        raise mv.VerificationError("huge V")
    checked += 2

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_skinning",
        "label": f"{checked} casos adversariais (seed {SEED}): custo linear vs passes ceil(K/4), orcamento, K_max, razoes 13/7 e 14/13",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
