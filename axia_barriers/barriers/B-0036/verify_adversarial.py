#!/usr/bin/env python3
"""B-0036 L4 — adversarial Zipf expert distributions and occupancy (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270436


def probs(E, s):
    weights = [r ** (-s) for r in range(1, E + 1)]
    total = sum(weights)
    return [w / total for w in weights]


def main():
    log = mv.EvidenceLog("B-0036:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        E = rng.randint(1, 128)
        k = rng.randint(1, E)
        s = rng.uniform(0.5, 1.6)
        T = rng.randint(0, 2048)
        ps = probs(E, s)
        total = sum(ps)
        if abs(total - 1.0) > 1e-11:
            raise mv.VerificationError(f"probabilities sum {total}")
        if any(p <= 0.0 or not math.isfinite(p) for p in ps):
            raise mv.VerificationError("non-positive probability")
        for i in range(E - 1):
            if ps[i] < ps[i + 1] - 1e-15:
                raise mv.VerificationError("Zipf not non-increasing")
        cov = sum(ps[:k])
        if not (-1e-12 <= cov <= 1 + 1e-12):
            raise mv.VerificationError("coverage out of [0,1]")
        tail = 1.0 - cov
        if tail < -1e-12:
            raise mv.VerificationError("negative tail")
        misses = T * max(0.0, tail)
        if misses < -1e-9 or misses > T + 1e-9:
            raise mv.VerificationError("misses outside [0,T]")
        if abs(k - E) <= 0 and abs(tail) > 1e-12:
            raise mv.VerificationError("k=E should leave zero tail")
        if T == 0 and misses != 0.0:
            raise mv.VerificationError("T=0 should have zero misses")
        if k == 1 and abs(cov - ps[0]) > 1e-15:
            raise mv.VerificationError("k=1 coverage != p1")
    log.add({"kind": "fuzz_zipf", "label": f"{cases} distribuicoes Zipf aleatorias (E<=128, s em [0.5,1.6], k, T)", "seed": SEED, "passed": True})

    # Occupancy formula checks on 400 random cases.
    for _ in range(400):
        E = rng.randint(1, 24)
        s = rng.uniform(0.6, 1.5)
        T = rng.randint(1, 96)
        ps = probs(E, s)
        distinct = sum(1.0 - (1.0 - p) ** T for p in ps)
        if distinct < 1.0 - 1e-12 or distinct > min(E, T) + 1e-9:
            raise mv.VerificationError("occupancy bounds violated")
        if T == 1 and abs(distinct - 1.0) > 1e-12:
            raise mv.VerificationError("T=1 occupancy must be 1")
    log.add({"kind": "occupancy", "label": "400 casos: 1 <= D_esp(T) <= min(E,T); T=1 => 1", "passed": True})

    # Exact s=1 scenario boundaries E=64, T=1024.
    ps = probs(64, 1.0)
    if abs(ps[0] - (1 / sum(1 / r for r in range(1, 65)))) > 1e-15:
        raise mv.VerificationError("p1 mismatch")
    cov8 = sum(ps[:8])
    if not (0.572 < cov8 < 0.573):
        raise mv.VerificationError("cov8 out of range")
    misses8 = 1024 * (1 - cov8)
    if not (437.3 < misses8 < 437.4):
        raise mv.VerificationError("misses8 out of range")
    cov32 = sum(ps[:32])
    if not (0.855 < cov32 < 0.856):
        raise mv.VerificationError("cov32 out of range")
    log.add({"kind": "scenario_boundary", "label": "E=64, s=1, T=1024: p1~0.2108, C8~0.5729, F8~437.33, C32~0.8555", "passed": True})

    # Edge E=1: single expert always probability 1; any k=1 covers everything.
    for s in (0.5, 1.0, 1.5):
        p = probs(1, s)
        if p != [1.0] or abs(1.0 - sum(p[:1])) > 1e-15:
            raise mv.VerificationError("E=1 edge failed")
    log.add({"kind": "edge_e1", "label": "E=1: p=[1], cobertura total, cauda 0", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
