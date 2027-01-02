#!/usr/bin/env python3
"""B-0004 L4 — adversarial red-team for the memory wall bound (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404


def main():
    log = mv.EvidenceLog("B-0004:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for i in range(cases):
        F = 10 ** rng.uniform(6, 12)
        B = 10 ** rng.uniform(6, 12)
        w = rng.choice([1.0, 2.0, 4.0, 8.0, 16.0])
        q = rng.choice([1.0, 2.0, 4.0, 8.0])
        K = rng.randint(1, 4096)
        I = q * K / w
        P = min(F, B * I)
        if not (P > 0 and math.isfinite(P)):
            raise mv.VerificationError("non-positive performance")
        if P > F * (1 + 1e-12) or P > B * I * (1 + 1e-12):
            raise mv.VerificationError("performance exceeded a bottleneck")
        if K > 1:
            I_prev = q * (K - 1) / w
            P_prev = min(F, B * I_prev)
            if P + 1e-9 * F < P_prev:
                raise mv.VerificationError("non-monotone in K")
        # Attempt to claim P above both limits must be rejected.
        if B * I > F:
            if min(F, B * I) != F:
                raise mv.VerificationError("ridge misclassified")
        else:
            if min(F, B * I) != B * I:
                raise mv.VerificationError("bandwidth-bound misclassified")
    log.add({"kind": "fuzz_ridge", "label": f"{cases} random scenarios: P=min(F,B*q*K/w), monotone and bounded", "seed": SEED, "passed": True})

    # Exact scenario concurrency boundaries.
    B = 25e9
    L = 80e-9
    W = 64.0
    for lines in range(1, 64):
        bw = lines * W / L
        if lines < 32 and bw >= B:
            raise mv.VerificationError("less than 32 lines saturated B")
        if lines >= 32 and bw < B:
            raise mv.VerificationError("32+ lines did not saturate B")
    log.add({"kind": "little_boundary", "label": "Little: 31 linhas < 25 GB/s <= 32 linhas (1..63 conferidos)", "passed": True})

    # Attempts to exceed compute bound by inflating K: none succeed.
    F = 100e9
    B = 25e9
    for K in range(1, 100):
        P = min(F, B * 0.25 * K)
        if B * 0.25 * K > F and P != F:
            raise mv.VerificationError("inflated K exceeded F")
        if B * 0.25 * K <= F and abs(P - B * 0.25 * K) > 1e-6 * P + 1e-6:
            raise mv.VerificationError("wrong bandwidth-limited P")
    log.add({"kind": "overclaim_K", "label": "K=1..99: nunca excede F=100 GFLOP/s", "passed": True})

    # K* minimality for random parameter sets: 300 cases.
    checked = 0
    for _ in range(300):
        F = 10 ** rng.uniform(6, 12)
        B = 10 ** rng.uniform(6, 12)
        w = rng.choice([4.0, 8.0])
        q = rng.choice([1.0, 2.0])
        kstar = math.ceil(F * w / (B * q))
        if kstar < 1:
            kstar = 1
        if kstar > 1:
            if B * q * (kstar - 1) / w >= F:
                raise mv.VerificationError("K* is not minimal")
        if B * q * kstar / w < F * (1 - 1e-12):
            raise mv.VerificationError("K* does not reach F")
        checked += 1
    log.add({"kind": "kstar_minimal", "label": f"{checked} random parameter sets: K*=ceil(Fw/(Bq)) minimal", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
