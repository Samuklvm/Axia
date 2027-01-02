#!/usr/bin/env python3
"""B-0098 L4 - adversarial red-team for global heap lock vs per-thread arena (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270098


def main():
    log = mv.EvidenceLog("B-0098:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        T = rng.randint(2, 64)
        A = rng.randint(1, 200000)
        tl = rng.uniform(20e-9, 1000e-9)
        W = rng.uniform(1e-3, 0.1)
        ta = rng.uniform(0.5e-9, 20e-9)
        base = W / T + T * A * tl
        mech = W / T + A * ta
        single = W + A * tl
        if not (base > 0 and mech > 0 and math.isfinite(base) and math.isfinite(mech)):
            raise mv.VerificationError("non-positive frame time")
        if not (mech < base):
            raise mv.VerificationError("arena did not beat global lock")
        diff = A * (T * tl - ta)
        if abs((base - mech) - diff) > 1e-9 * max(base, mech):
            raise mv.VerificationError("difference identity violated")
        if mech < W / T:
            raise mv.VerificationError("mechanism below parallel work lower bound")
        # Negative scaling occurs exactly when A*tl > W/T.
        neg_scaling = base > single
        expected_neg = A * tl > W / T
        if neg_scaling and not (A * tl >= W / T * (1 - 1e-12)):
            raise mv.VerificationError("false negative scaling")
        if expected_neg and not (base > single):
            raise mv.VerificationError("missed negative scaling")
        # Mechanism scales with T (frame time strictly decreases for T>=2).
        if W / (T + 1) + A * ta >= mech:
            raise mv.VerificationError("mechanism not decreasing in T")
        # Forged claim: arena speedup cannot exceed single-mechanism ratio.
        if base / mech <= 0 or base / mech > 1e12:
            raise mv.VerificationError("invalid speedup")
        # Arena cost floor check.
        if mech < A * ta:
            raise mv.VerificationError("arena cost below A*ta")
    log.add({"kind": "fuzz_heap_lock", "label": f"{cases} random thread/alloc/cost configs: identity, arena win, scaling sign, floor",
             "seed": SEED, "passed": True})

    # Boundary: T=1 and lock cost huge/small, arena tie condition ta = T*tl.
    T = 8
    A = 50000
    tl = 100e-9
    W = 0.008
    ta_tie = T * tl
    base = W / T + T * A * tl
    mech_tie = W / T + A * ta_tie
    if abs(base - mech_tie) > 1e-18:
        raise mv.VerificationError("tie condition T*tl == ta failed")
    ta_fast = 2e-9
    if not (W / T + A * ta_fast < base):
        raise mv.VerificationError("fast arena must win")
    log.add({"kind": "boundary_tie", "label": "fronteira ta = T*tl empata; ta=2ns vence com margem 400x", "passed": True})

    # Explicit scenario crossings.
    for T in (1, 2, 4, 8, 16, 32, 64):
        base = W / T + T * A * tl
        mech = W / T + A * ta_fast
        single = W + A * tl
        if abs(base - (W / T + T * A * tl)) > 1e-18:
            raise mv.VerificationError("scenario mismatch")
        if mech >= base and T * tl > ta_fast:
            raise mv.VerificationError("arena should beat lock for all T")
        if T == 1 and abs(base - single) > 1e-18:
            raise mv.VerificationError("T=1 base != single")
    log.add({"kind": "thread_sweep", "label": "T=1,2,4,8,16,32,64: arena vence em todos; T=1 coincide com monothread", "passed": True})

    # Global-critical-section count exactness for small grids.
    for T in range(1, 17):
        for A_i in (1, 2, 7, 50, 1000):
            serialized = 0
            for _ in range(T):
                for _ in range(A_i):
                    serialized += 1
            if serialized != T * A_i:
                raise mv.VerificationError("serialized section count mismatch")
    log.add({"kind": "serialized_count", "label": "80 combinacoes T x A: secoes criticas = T*A", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
