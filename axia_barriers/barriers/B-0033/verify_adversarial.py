#!/usr/bin/env python3
"""B-0033 L4 — adversarial LRU traces for streaming vs protected bypass (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270433


def lru(trace, cap, hot_set, protect):
    cache = []
    hits = hot_hits = hot_evict = 0
    for page in trace:
        is_hot = page in hot_set
        if page in cache:
            cache.remove(page)
            cache.append(page)
            hits += 1
            if is_hot:
                hot_hits += 1
            continue
        if protect and not is_hot:
            continue
        if len(cache) >= cap:
            old = cache.pop(0)
            if old in hot_set:
                hot_evict += 1
        cache.append(page)
    return hits, hot_hits, hot_evict, cache


def main():
    log = mv.EvidenceLog("B-0033:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1400
    for _ in range(cases):
        C = rng.randint(2, 12)
        H = rng.randint(1, C)
        B = rng.randint(C + 1, 2 * C + 10)
        R = rng.randint(1, 7)
        hot = set(range(H))
        trace = []
        for r in range(R):
            for s in range(B):
                trace.append(1000 + r * B + s)
            for h in range(H):
                trace.append(h)
        total = R * (B + H)
        bh, bhh, bhe, bcache = lru(trace, C, hot, False)
        ph, phh, phe, pcache = lru(trace, C, hot, True)
        if len(bcache) > C or len(pcache) > C:
            raise mv.VerificationError("cache exceeded capacity")
        if bh != 0 or bhh != 0:
            raise mv.VerificationError("baseline had hits with B>C")
        if bhe != (R - 1) * H:
            raise mv.VerificationError("baseline hot eviction count mismatch")
        if ph != (R - 1) * H or phh != (R - 1) * H:
            raise mv.VerificationError("protected hit count mismatch")
        if ph + (R * B + H) != total:
            raise mv.VerificationError("protected misses do not sum to accesses")
        if phe != 0:
            raise mv.VerificationError("protected evicted a hot page")
        if len(pcache) != min(H, R * H):
            raise mv.VerificationError("protected cache should contain only hot pages")
        if not (ph >= bh):
            raise mv.VerificationError("protection lost hits")
    log.add({"kind": "fuzz_lru", "label": f"{cases} traces LRU aleatorios: baseline thrash e bypass protege o conjunto quente", "seed": SEED, "passed": True})

    # Fixed boundary scenarios.
    sc = [(4, 4, 16, 8), (8, 4, 32, 8), (1, 1, 2, 1), (2, 8, 9, 8), (6, 3, 20, 8)]
    for R, H, B, C in sc:
        hot = set(range(H))
        trace = []
        for r in range(R):
            trace.extend(1000 + r * B + s for s in range(B))
            trace.extend(range(H))
        bh, bhh, bhe, bc = lru(trace, C, hot, False)
        ph, phh, phe, pc = lru(trace, C, hot, True)
        if bh != 0 or ph != (R - 1) * H or phe != 0:
            raise mv.VerificationError(f"boundary scenario failed: {(R, H, B, C)}")
    log.add({"kind": "boundary_scenarios", "label": "5 fronteiras (R,H,B,C) conferidas, inclusive R=1 e H=C", "passed": True})

    # R=1 edge: no reuse yet, bypass hits must be zero.
    for H in range(1, 9):
        B, C, R = H + 1, H, 1
        trace = list(range(1000, 1000 + B)) + list(range(H))
        bh, _, _, _ = lru(trace, C, set(range(H)), False)
        ph, _, phe, _ = lru(trace, C, set(range(H)), True)
        if bh != 0 or ph != 0 or phe != 0:
            raise mv.VerificationError("R=1 boundary")
    log.add({"kind": "r1_boundary", "label": "R=1: sem reutilizacao, ambos os modos tem 0 acertos", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
