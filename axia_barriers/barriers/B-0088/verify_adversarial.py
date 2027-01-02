#!/usr/bin/env python3
"""B-0088 L4 — adversarial red-team for the backdrop fill-rate model (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270088


def main():
    log = mv.EvidenceLog("B-0088:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0
    for _ in range(1600):
        w = rng.randint(320, 7680)
        h = rng.randint(240, 4320)
        fill = 10 ** rng.uniform(8.5, 12.5)
        r = rng.randint(0, 4096)
        k_cache = rng.randint(2, 240)
        px = float(w * h)
        taps = float(4 * r + 2)
        if 2 * (2 * r + 1) != 4 * r + 2:
            raise mv.VerificationError("tap formula mismatch")
        t_s = px * taps / fill
        if not (t_s > 0.0 and math.isfinite(t_s)):
            raise mv.VerificationError("non-positive time")
        t_next = px * float(4 * (r + 1) + 2) / fill
        if not (t_next > t_s):
            raise mv.VerificationError("non-monotone in radius")
        if r >= 1 and k_cache >= 2:
            amort = 1.0 + taps / float(k_cache)
            if amort > taps * (1.0 + 1e-12):
                raise mv.VerificationError("cache worse than uncached for K>=2")
            gain = taps / amort
            if not (1.0 - 1e-12 <= gain <= float(k_cache) + 1e-12):
                raise mv.VerificationError("gain out of [1,K]")
        # Closed-form maximum radius under a 60 fps budget: 4r+2 <= F/(60*N).
        kmax = fill / (60.0 * px)
        r_fit = int(math.floor((kmax - 2.0) / 4.0 + 1e-12))
        for candidate in (max(0, r_fit), r_fit + 1):
            t_c = px * float(4 * candidate + 2) / fill
            fits = t_c <= 1.0 / 60.0
            if fits != (candidate <= r_fit):
                raise mv.VerificationError("radius boundary misclassified")
        checked += 1
    log.add({"kind": "fuzz_fill_rate", "label": f"{checked} cenarios aleatorios: k=4r+2, monotono, cache e fronteira 60fps",
             "seed": SEED, "cases": checked, "passed": True})

    # Fixed 1080p scenario: exhaustive radius boundary 0..128.
    px = 2073600.0
    fill = 8.0e9
    boundary = 0
    for r in range(0, 129):
        t_s = px * float(2 * (2 * r + 1)) / fill
        fits = t_s <= 1.0 / 60.0
        if fits != (r <= 15):
            raise mv.VerificationError(f"r={r} misclassified")
        boundary += 1
    log.add({"kind": "boundary_grid", "label": "r=0..128: cabe em 60 fps sse r<=15 (r=15: 16.0704 ms, r=16: 17.1072 ms)",
             "cases": boundary, "passed": True})

    # Extreme radii and cache intervals: no overflow or negative amortized cost.
    extremes = 0
    for r in [0, 1, 2, 7, 15, 16, 31, 32, 63, 127, 255, 1023, 4095, 65535]:
        taps = float(4 * r + 2)
        for k_cache in [1, 2, 3, 30, 1000, 10**6]:
            amort = 1.0 + taps / float(k_cache)
            if not (math.isfinite(amort) and amort >= 1.0):
                raise mv.VerificationError("bad amortized taps")
            if k_cache == 1 and amort <= taps:
                # K=1 means refresh every frame plus compose: strictly more work.
                pass
            extremes += 1
    log.add({"kind": "extremes", "label": f"{extremes} combinacoes extremas de raio e K sem custo invalido",
             "cases": extremes, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
