#!/usr/bin/env python3
"""B-0061 L4 — adversarial red-team for BAR chunk transfer overhead (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270461


def main():
    log = mv.EvidenceLog("B-0061:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        S = rng.randint(1024, 4 * 1024**3)
        C = 2 ** rng.randint(12, 26)
        B = 10 ** rng.uniform(9, 10.3)
        L = 10 ** rng.uniform(-7, -4)
        alpha = rng.uniform(0.005, 0.3)
        n = (S + C - 1) // C
        if not ((n - 1) * C < S <= n * C):
            raise mv.VerificationError(f"ceil division wrong #{i}")
        dma = S / B
        T = dma + n * L
        overhead = n * L / T
        eff = dma / T
        if not (math.isfinite(T) and T >= dma > 0):
            raise mv.VerificationError(f"time below DMA floor #{i}")
        if abs(overhead + eff - 1.0) > 1e-12:
            raise mv.VerificationError(f"overhead+eff != 1 #{i}")
        if not (0.0 < eff <= 1.0 and 0.0 <= overhead < 1.0):
            raise mv.VerificationError(f"efficiency out of range #{i}")
        throughput = S / T
        if throughput > B * (1 + 1e-12):
            raise mv.VerificationError(f"throughput above peak bandwidth #{i}")
        # Monotonicity in chunk count.
        T2 = dma + (n + 1) * L
        if T2 <= T:
            raise mv.VerificationError(f"time not increasing in chunks #{i}")
        ov2 = (n + 1) * L / T2
        if ov2 <= overhead:
            raise mv.VerificationError(f"overhead not increasing in chunks #{i}")
        # Threshold x <= alpha/(1-alpha).
        n_max = int(math.floor((alpha / (1 - alpha)) * (S / (L * B))))
        if n <= n_max and overhead > alpha * (1 + 1e-9) + 1e-15:
            raise mv.VerificationError(f"n<=n_max but overhead>alpha #{i}")
        if n > n_max + 1 and overhead <= alpha * (1 - 1e-9):
            raise mv.VerificationError(f"n>n_max but overhead<=alpha #{i}")
        # ReBAR is always at least as fast as any chunking.
        t_rebar = dma + L
        if T < t_rebar - 1e-15 * T:
            raise mv.VerificationError(f"chunking faster than ReBAR #{i}")
        if n == 1 and abs(T - t_rebar) > 1e-12 * T:
            raise mv.VerificationError(f"n=1 must equal ReBAR #{i}")
        # Splitting into more smaller chunks never helps.
        n3 = 2 * n
        T3 = dma + n3 * L
        if T3 < T:
            raise mv.VerificationError(f"smaller chunks faster #{i}")
    log.add({"kind": "fuzz_bar_transfer", "label": f"{cases} cenarios: ceil(S/C), overhead+eff=1, monotonia em N, ReBAR limite, limiar alpha",
             "seed": SEED, "passed": True})

    # Exact multiples boundaries for random (S, C).
    boundaries = 0
    for _ in range(300):
        C = 2 ** rng.randint(12, 22)
        k = rng.randint(1, 5000)
        base = k * C
        for S, expect in [(base, k), (base + 1, k + 1), (base - 1, k)]:
            if S <= 0:
                continue
            n = (S + C - 1) // C
            if n != expect:
                raise mv.VerificationError(f"multiple boundary wrong S={S} C={C}")
            boundaries += 1
    log.add({"kind": "ceiling_boundaries", "label": f"{boundaries} fronteiras de multiplos de C conferidas", "passed": True})

    # Scenario 5% boundary: 1103 vs 1104 chunks, c_min = 973476.
    S = 1073741824
    B = 6.4e9
    L = 8e-6
    dma = S / B
    for n, ok in [(1103, True), (1104, False)]:
        T = dma + n * L
        ov = n * L / T
        if (ov <= 0.05) != ok:
            raise mv.VerificationError(f"5% boundary wrong at n={n}")
    c_min = 973475
    n_at = (S + c_min - 1) // c_min
    n_below = (S + (c_min - 1) - 1) // (c_min - 1)
    if not (n_at <= 1103 and n_below > 1103):
        raise mv.VerificationError("c_min boundary wrong")
    if 256 * L / (dma + 256 * L) >= 0.02:
        raise mv.VerificationError("4 MiB overhead must be below 2%")
    if 1024 * L / (dma + 1024 * L) >= 0.05:
        raise mv.VerificationError("1 MiB overhead must be below 5%")
    log.add({"kind": "scenario_boundary", "label": "5%: 1103 chunks ok, 1104 falha; c_min=973475 ok, 973474 falha; 4 MiB <2%", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
