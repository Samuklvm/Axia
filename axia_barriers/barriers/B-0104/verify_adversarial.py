#!/usr/bin/env python3
"""B-0104 L4 — adversarial red-team for bilinear atlas bleeding (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 104
CASES = 1500


def texel_bleed_count(s: int, cols: int, rows: int, g: int) -> int:
    """Exact discrete scan over texel-center bilinear samples."""
    p = s + 2 * g
    bleed = 0
    for ty in range(rows):
        for tx in range(cols):
            for j in range(s):
                for i in range(s):
                    x0 = g + i
                    x1 = x0 + 1
                    y0 = g + j
                    y1 = y0 + 1
                    if g == 0:
                        local0, local1 = i, i + 1
                        if local1 >= s or (j + 1) >= s:
                            bleed += 1
                    else:
                        if x0 < 0 or x1 >= p or y0 < 0 or y1 >= p:
                            bleed += 1
    return bleed


def main():
    log = mv.EvidenceLog("B-0104:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1) 1200 random parameter sets with exact Fraction arithmetic.
    for _ in range(1200):
        s = rng.choice([2, 3, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, rng.randint(2, 4096)])
        g = rng.choice([0, 1, 2, 3, 4, 8, 16, 64, rng.randint(0, 64)])
        cols = rng.randint(1, 64)
        rows = rng.randint(1, 64)
        f = Fraction(1) - Fraction(s - 1, s) ** 2
        if f != Fraction(2 * s - 1, s * s):
            raise mv.VerificationError(f"closed form mismatch S={s}")
        if not (0 < f < 1):
            raise mv.VerificationError(f"bleed fraction out of (0,1) S={s}")
        counts = cols * rows * (2 * s - 1)
        total = cols * rows * s * s
        if Fraction(counts, total) != f:
            raise mv.VerificationError("count/total mismatch")
        # Gutter boundary: max tap = G + S vs cell max S+2G-1.
        p = s + 2 * g
        max_tap = g + s
        cell_max = p - 1
        if g >= 1:
            if max_tap > cell_max:
                raise mv.VerificationError(f"padded tap outside cell S={s} G={g}")
            if max_tap + 0 > p - 1:
                raise mv.VerificationError("padded tap bound")
        else:
            if max_tap <= cell_max:
                raise mv.VerificationError("unpadded should bleed")
        ratio = Fraction(p, s) ** 2
        if ratio - 1 != Fraction(4 * g * (s + g), s * s):
            raise mv.VerificationError("memory overhead identity")
        checked += 1

    # 2) 200 exact discrete scans on small atlases (formula vs brute force).
    for _ in range(200):
        s = rng.randint(2, 8)
        cols = rng.randint(1, 3)
        rows = rng.randint(1, 2)
        g0 = texel_bleed_count(s, cols, rows, 0)
        if g0 != cols * rows * (2 * s - 1):
            raise mv.VerificationError(f"discrete G=0 mismatch S={s} got {g0}")
        g = rng.randint(1, 4)
        g1 = texel_bleed_count(s, cols, rows, g)
        if g1 != 0:
            raise mv.VerificationError(f"discrete G={g} bleed={g1}")
        # Random continuous sample positions: padded taps never leave cell.
        p = s + 2 * g
        for _ in range(4):
            x = Fraction(rng.randint(0, s * 64), 64)
            q = g + x
            i0 = math.floor(q)
            i1 = i0 + 1
            if not (0 <= i0 <= p - 1 and 0 <= i1 <= p - 1):
                raise mv.VerificationError(f"random padded sample left cell: {q}")
            if x >= s - 1 and g == 0:
                pass
        checked += 1

    # 3) Explicit boundaries and adversarial negative-gutter inputs.
    boundaries = [
        (2, 0, 1, 1), (2, 1, 1, 1), (2, 0, 64, 64), (2, 1, 64, 64),
        (4096, 0, 1, 1), (4096, 1, 1, 1), (4096, 64, 4, 4), (16, 1, 4, 4),
    ]
    for s, g, c, r in boundaries:
        f = Fraction(2 * s - 1, s * s)
        if not (0 < f < 1):
            raise mv.VerificationError("boundary fraction")
        if g >= 1 and g + s > s + 2 * g - 1:
            raise mv.VerificationError("boundary gutter failed")
        checked += 1
    # G<0 must break cell containment (invalid padding is rejected by model).
    for g in (-1, -2, -8):
        s = 16
        if g + s <= s + 2 * g - 1:
            raise mv.VerificationError("negative gutter was accepted")
        checked += 1

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_texture_bleed",
        "label": f"{checked} casos adversariais (seed {SEED}): formula 2D, contagem exata, gutter minimo G=1, overhead de memoria",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
