#!/usr/bin/env python3
"""B-0093 L4 — adversarial red-team for the solid-archive seek wall (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270093


def main():
    log = mv.EvidenceLog("B-0093:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0
    for _ in range(1200):
        n = rng.randint(1, 200)
        f = rng.uniform(1024.0, 64e6)
        D = rng.uniform(1e6, 5e8)
        s = rng.uniform(0.0, 0.05)
        lats = [s + float(i + 1) * f / D for i in range(n)]
        worst = max(lats)
        block = lats[0]
        media = sum(lats) / float(n)
        if abs(worst - (s + n * f / D)) > 1e-9 * worst:
            raise mv.VerificationError("worst formula mismatch")
        if abs(media - (s + (n + 1) / 2.0 * f / D)) > 1e-9 * max(media, 1e-9):
            raise mv.VerificationError("mean formula mismatch")
        if not (lats[-1] >= lats[0] and media >= block - 1e-12 and worst >= media - 1e-12):
            raise mv.VerificationError("ordering violated")
        for i in range(1, n):
            if lats[i] < lats[i - 1]:
                raise mv.VerificationError("latency not monotone")
        if worst > 0 and not math.isfinite(worst / block):
            raise mv.VerificationError("non-finite gain")
        checked += 1
    log.add({"kind": "fuzz_solid_seek", "label": f"{checked} cenarios aleatorios: pior/media/bloco, monotonicidade e soma exata",
             "seed": SEED, "cases": checked, "passed": True})

    # Fixed scenario sweep over all n=1..400: ordering and gain monotonicity.
    sweep = 0
    prev_gain = 0.0
    for n in range(1, 401):
        pior = 0.005 + float(n) * 4e6 / 8e7
        media = 0.005 + (n + 1) / 2.0 * 4e6 / 8e7
        bloco = 0.005 + 4e6 / 8e7
        if not (pior >= media >= bloco):
            raise mv.VerificationError(f"n={n} ordering")
        gain = pior / bloco
        if gain < prev_gain - 1e-12:
            raise mv.VerificationError(f"n={n} gain decreasing")
        prev_gain = gain
        if n == 100 and (abs(pior - 5.005) > 1e-12 or abs(media - 2.53) > 1e-12):
            raise mv.VerificationError("fixed n=100 mismatch")
        sweep += 1
    log.add({"kind": "sweep_n", "label": "n=1..400: pior>=media>=bloco e ganho nao decrescente; n=100 exato 5,005/2,53/0,055",
             "cases": sweep, "passed": True})

    # Storage tradeoff grid: independent blocks cost more; penalty is nonnegative.
    storage = 0
    for ratio in [2.0, 2.5, 3.0, 3.2, 3.5, 4.0, 4.5, 5.0, 6.0, 8.0]:
        for unit in [1e6, 4e8, 1e9, 8 * 2**30]:
            solid = unit / 4.0
            blocks = unit / ratio
            penalty = blocks - solid
            if ratio <= 4.0 and penalty < -1e-6:
                raise mv.VerificationError("penalty negative for ratio<=4")
            if ratio > 4.0 and penalty >= 0.0:
                raise mv.VerificationError("penalty nonnegative for ratio>4 (blocks should shrink)")
            storage += 1
    log.add({"kind": "storage_grid", "label": "grade de taxas 2,0x..8,0x x 4 unidades: penalidade de blocos bem formada",
             "cases": storage, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
