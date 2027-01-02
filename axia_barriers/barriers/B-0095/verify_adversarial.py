#!/usr/bin/env python3
"""B-0095 L4 — adversarial red-team for shared dictionary cache misses (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270095


def main():
    log = mv.EvidenceLog("B-0095:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0
    for _ in range(1300):
        K = rng.randint(2, 256)
        C = rng.randint(1, K)
        N = rng.randint(1, 100000)
        cb = rng.uniform(0.001, 1.0)
        cl = rng.uniform(cb, 5.0)
        d = rng.randint(1024, 1048576)
        hit = float(C) / float(K)
        miss_rate = 1.0 - hit
        misses = float(N) * miss_rate
        base = float(N) * cb + misses * cl
        pin = float(K) * cl + float(N) * cb
        diff = base - pin
        expected = (misses - float(K)) * cl
        if not (math.isfinite(base) and math.isfinite(pin) and base > 0 and pin > 0):
            raise mv.VerificationError("non-finite cost")
        if abs(diff - expected) > 1e-6 * max(1.0, abs(diff)):
            raise mv.VerificationError("cost difference identity violated")
        if misses > float(K) + 1e-9 and not (pin < base):
            raise mv.VerificationError("pinning must win when misses > K")
        if misses < float(K) - 1e-9 and not (pin > base):
            raise mv.VerificationError("pinning must lose when misses < K")
        load_base = misses * float(d)
        load_pin = float(K) * float(d)
        if abs(load_base / load_pin - misses / float(K)) > 1e-9:
            raise mv.VerificationError("load ratio mismatch")
        cache_mem = float(C) * float(d)
        if cache_mem > load_pin + 1e-6:
            raise mv.VerificationError("cache must not exceed pinned dictionaries")
        if N <= K and not (pin >= base - 1e-9):
            raise mv.VerificationError("small N cannot benefit from pinning")
        checked += 1
    log.add({"kind": "fuzz_dict_cache", "label": f"{checked} cenarios aleatorios: identidade de custo, limiar de pinning e razao de bytes",
             "seed": SEED, "cases": checked, "passed": True})

    # Fixed scenario boundary in N: pin wins iff N >= 43.
    boundary = 0
    for N in range(1, 201):
        base_units = 4 * N          # 0.05 ms units: N*1 + (3N/4)*4 = 4N
        pin_units = 128 + N         # 32*4 + N*1
        pin_wins = pin_units < base_units
        if pin_wins != (N >= 43):
            raise mv.VerificationError(f"threshold misclassified at N={N}")
        boundary += 1
    if not (128 + 42 >= 4 * 42) or not (128 + 43 < 4 * 43):
        raise mv.VerificationError("boundary 42/43 wrong")
    log.add({"kind": "threshold_sweep", "label": "N=1..200: pin vence sse N>=43 (42: 170>=168; 43: 171<172)",
             "cases": boundary, "passed": True})

    # Capacity sweep C=1..31 at K=32: hit rate and miss count monotonic.
    cap_sweep = 0
    prev_miss = None
    for C in range(1, 32):
        hit = float(C) / 32.0
        misses = 40000.0 * (1.0 - hit)
        if not (0.0 < hit < 1.0 and 0.0 < misses < 40000.0):
            raise mv.VerificationError(f"bad hit/miss for C={C}")
        if prev_miss is not None and misses >= prev_miss:
            raise mv.VerificationError("misses not decreasing with capacity")
        prev_miss = misses
        if C == 8 and (misses != 30000.0 or hit != 0.25):
            raise mv.VerificationError("C=8 fixed values wrong")
        cap_sweep += 1
    log.add({"kind": "capacity_sweep", "label": "C=1..31: taxa de acerto cresce e falhas caem; C=8 exato 0,25/30.000",
             "cases": cap_sweep, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
