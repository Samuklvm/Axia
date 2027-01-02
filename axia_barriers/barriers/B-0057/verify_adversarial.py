#!/usr/bin/env python3
"""B-0057 L4 — adversarial red-team for ASPM wake batching (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270457


def overhead(k, S, L, B):
    return L / (L + k * S / B)


def main():
    log = mv.EvidenceLog("B-0057:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        N = rng.randint(1, 200000)
        S = rng.choice([64.0, 256.0, 512.0, 1024.0, 4096.0, 8192.0, 65536.0]) * rng.uniform(0.5, 2.0)
        B = 10 ** rng.uniform(9, 10.8)
        L = 10 ** rng.uniform(-7, -4)
        alpha = rng.uniform(0.005, 0.5)
        t_un = N * (L + S / B)
        t_bat = L + N * S / B
        if not (math.isfinite(t_un) and math.isfinite(t_bat) and t_bat > 0):
            raise mv.VerificationError(f"non-finite times #{i}")
        if t_un + 1e-9 * t_un < t_bat:
            raise mv.VerificationError(f"batched slower than unbatched #{i}")
        if N == 1 and abs(t_un - t_bat) > 1e-9 * max(t_un, 1e-30):
            raise mv.VerificationError(f"N=1 mismatch #{i}")
        if abs((t_un - t_bat) - (N - 1) * L) > 1e-9 * max(t_bat, 1e-30):
            raise mv.VerificationError(f"identity t_un-t_bat failed #{i}")
        over_bat = L / t_bat
        over_un = L / (L + S / B)
        if not (0.0 <= over_bat <= over_un + 1e-15 and over_un < 1.0):
            raise mv.VerificationError(f"overhead order failed #{i}")
        # Larger batch cannot increase overhead.
        over_2 = overhead(2 * N, S, L, B)
        if over_2 > over_bat + 1e-15:
            raise mv.VerificationError(f"overhead non-monotone in N #{i}")
        # Analytic threshold vs brute force on a bounded range.
        k_star = max(1, math.ceil((1 - alpha) * L * B / (alpha * S)))
        if overhead(k_star, S, L, B) > alpha * (1 + 1e-9) + 1e-15:
            raise mv.VerificationError(f"k_star does not reach alpha #{i}")
        if k_star > 1 and overhead(k_star - 1, S, L, B) <= alpha * (1 - 1e-9):
            raise mv.VerificationError(f"k_star not minimal #{i}")
    log.add({"kind": "fuzz_batching", "label": f"{cases} cenarios aleatorios: t_un>=t_bat, sobrecarga monotona e k* minimo",
             "seed": SEED, "passed": True})

    # Scenario boundary: 562 vs 563 requests of 8192 B.
    L = 64e-6
    B = 8e9
    S = 8192.0
    alpha = 0.1
    if overhead(562, S, L, B) <= alpha:
        raise mv.VerificationError("562 requests must fail 10% target")
    if overhead(563, S, L, B) > alpha:
        raise mv.VerificationError("563 requests must meet 10% target")
    checked = 0
    for k in range(1, 4000):
        o = overhead(k, S, L, B)
        if (o <= alpha) != (k >= 563):
            raise mv.VerificationError(f"threshold mismatch at k={k}")
        checked += 1
    log.add({"kind": "threshold_scan", "label": f"k=1..3999: overhead<=10% exatamente para k>=563 ({checked} checados)", "passed": True})

    # Edge cases: L=0 (no wake cost), N=1, huge N, max bandwidth.
    for Ledge in [0.0, 1e-12, 1e-3]:
        for N in [1, 2, 1024, 1000000]:
            t_un = N * (Ledge + S / B)
            t_bat = Ledge + N * S / B
            if t_un < t_bat * (1 - 1e-12) - 1e-18:
                raise mv.VerificationError("edge batching inequality failed")
            if Ledge == 0.0 and abs(t_un - t_bat) > 1e-12 * max(t_un, 1e-30):
                raise mv.VerificationError("zero-latency batching should be neutral")
    log.add({"kind": "edges", "label": "fronteiras L=0, L=1ns, L=1ms com N=1..1e6 conferidas", "passed": True})

    # Overhead is bounded by 1 and strictly below 1 for finite S/B>0.
    for _ in range(300):
        L = 10 ** rng.uniform(-8, -2)
        B = 10 ** rng.uniform(8, 11)
        S = rng.uniform(1.0, 1e6)
        k = rng.randint(1, 100000)
        o = overhead(k, S, L, B)
        if not (0.0 < o < 1.0):
            raise mv.VerificationError("overhead escaped (0,1)")
    log.add({"kind": "overhead_bounds", "label": "300 casos extremos: 0 < overhead < 1", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
