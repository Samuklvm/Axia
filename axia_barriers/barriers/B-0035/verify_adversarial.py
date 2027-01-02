#!/usr/bin/env python3
"""B-0035 L4 — adversarial MoE routing traces for LRU thrashing vs grouped batches (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270435


def lru_misses(cap, reqs):
    cache = []
    misses = 0
    for e in reqs:
        if e in cache:
            cache.remove(e)
            cache.append(e)
        else:
            misses += 1
            if len(cache) >= cap:
                cache.pop(0)
            cache.append(e)
    return misses


def main():
    log = mv.EvidenceLog("B-0035:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        distinct_total = rng.randint(1, 9)
        length = rng.randint(1, 180)
        cap = rng.randint(1, 12)
        reqs = [rng.randrange(distinct_total) for _ in range(length)]
        d = len(set(reqs))
        m = lru_misses(cap, reqs)
        if m < d or m > length:
            raise mv.VerificationError(f"misses out of bounds: {m} not in [{d},{length}]")
        if cap >= d and m != d:
            raise mv.VerificationError("capacity >= distinct should force one load per expert")
        if cap == 1:
            expected = 1 + sum(1 for i in range(1, len(reqs)) if reqs[i] != reqs[i - 1])
            if m != expected:
                raise mv.VerificationError("K=1 misses != 1 + transitions")
        # Grouped schedule preserves multiset and loads each distinct expert once.
        grouped = sorted(reqs)
        if len(grouped) != len(reqs) or sum(grouped) != sum(reqs):
            raise mv.VerificationError("grouped schedule changed multiset")
        mg = lru_misses(cap, grouped)
        if mg != d:
            raise mv.VerificationError("grouped schedule should have exactly d misses")
        if mg > m:
            raise mv.VerificationError("grouping increased misses")
    log.add({"kind": "fuzz_lru", "label": f"{cases} rotas MoE aleatorias: LRU, agrupamento e cotas distinct/min/max", "seed": SEED, "passed": True})

    # Exact cyclic thrash scenario.
    reqs = [i % 4 for i in range(128)]
    for K in (1, 2, 3):
        if lru_misses(K, reqs) != 128:
            raise mv.VerificationError(f"K={K} should thrash 128")
    for K in (4, 5, 8):
        if lru_misses(K, reqs) != 4:
            raise mv.VerificationError(f"K={K} should fit in 4 misses")
    if len(set(reqs)) != 4:
        raise mv.VerificationError("distinct experts")
    log.add({"kind": "boundary_cliff", "label": "ciclo 0,1,2,3 x32: K=1..3 -> 128 faltas; K=4..8 -> 4 faltas; penhasco 124", "passed": True})

    # Random cycle lengths: capacity below cycle length thrashes fully; at/above it loads once per expert.
    for cycle in range(2, 25):
        seq = [i % cycle for i in range(cycle * 5)]
        for K in range(1, cycle + 4):
            m = lru_misses(K, seq)
            if K < cycle and m != len(seq):
                raise mv.VerificationError("cycle below capacity did not thrash")
            if K >= cycle and m != cycle:
                raise mv.VerificationError("cycle fitting capacity did not settle")
    log.add({"kind": "cycle_sweep", "label": "ciclos de 2..24 especialistas x5: fronteira K=comprimento do ciclo exata", "passed": True})

    # Grouped batch with K=1 always equals distinct count on random permutations.
    for _ in range(600):
        reqs = [rng.randrange(1, 12) for _ in range(rng.randint(1, 120))]
        if lru_misses(1, sorted(reqs)) != len(set(reqs)):
            raise mv.VerificationError("grouped K=1 mismatch")
    log.add({"kind": "grouped_boundary", "label": "600 lotes agrupados com K=1: faltas = numero de especialistas distintos", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
