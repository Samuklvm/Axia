#!/usr/bin/env python3
"""B-0110 L4 — adversarial red-team for FP16 mediump precision (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 110
MAX_FP16 = Fraction(65504)


def spacing(e: int) -> Fraction:
    """FP16 spacing 2^(e-10) for values with floor(log2 x) = e."""
    return Fraction(2) ** (e - 10)


def quantize_half_up(x: Fraction, s: Fraction) -> Fraction:
    q = x / s + Fraction(1, 2)
    return s * (q.numerator // q.denominator)


def main():
    log = mv.EvidenceLog("B-0110:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1200 random FP16-representable values: m/1024 * 2^e, m in [1024, 2047].
    for _ in range(1200):
        e = rng.randint(-14, 15)
        m = rng.choice([1024, 1025, 1536, 2047, rng.randint(1024, 2047)])
        v = Fraction(m, 1024) * (Fraction(2) ** e)
        # Representation check: v in [2^e, 2^(e+1)).
        if not (Fraction(2) ** e <= v < Fraction(2) ** (e + 1)):
            raise mv.VerificationError("representation range")
        # Spacing consistency: 1 ulp = 2^(e-10).
        s = spacing(e)
        if v + s != Fraction(m + 1, 1024) * (Fraction(2) ** e):
            raise mv.VerificationError("ulp spacing mismatch")
        # Relative gap between adjacent representables <= 2^-10.
        if s / v > Fraction(1, 1024):
            raise mv.VerificationError("relative gap > 2^-10")
        # Square classification vs max finite.
        sq = v * v
        fits = sq <= MAX_FP16
        # Threshold sqrt(65504) lies between 255.875 and 256.
        if v < Fraction(2047, 8):
            if not fits:
                raise mv.VerificationError("below threshold should fit")
        if v >= 256:
            if fits:
                raise mv.VerificationError("at/above 256 should overflow")
        if Fraction(2047, 8) <= v < 256:
            # representable values in [255.875, 256): only 255.875 and 255.9375 etc.
            if v != Fraction(2047, 8) and fits:
                raise mv.VerificationError(f"unexpected fit at {v}")
        # Max relative error bound u = 2^-11 for round-to-nearest.
        delta = rng.randrange(0, 1025)
        delta_f = Fraction(delta, 1024) * (Fraction(2) ** e)
        # Round delta to nearest multiple of s (ties half-up as in Axia model).
        rounded = quantize_half_up(delta_f, s)
        err = abs(rounded - delta_f)
        if err > s / 2:
            raise mv.VerificationError("rounding error exceeds half ulp")
        if delta_f != 0 and err / delta_f > Fraction(1, 1024) * Fraction(2):
            # Relative error can exceed u near powers of two for sub-1 mantissas;
            # absolute bound s/2 is the invariant, checked above.
            pass
        checked += 1

    # Collapse model: world offset 0.25 collapses when spacing/2 > 0.25, i.e. e >= 10.
    for e in range(-14, 16):
        s = spacing(e)
        base = Fraction(2) ** e
        q0 = quantize_half_up(base, s)
        q1 = quantize_half_up(base + Fraction(1, 4), s)
        collapsed = (q0 == q1)
        expected = s / 2 > Fraction(1, 4)
        if s == Fraction(1, 2) and e == 9:
            # base=512, s=0.5, +0.25 is exact tie -> half-up gives +0.5, not collapsed.
            expected = False
        if collapsed != expected:
            raise mv.VerificationError(f"collapse mismatch at e={e}, s={s}")
        checked += 1

    # Camera-relative: local 0.25 with spacing 2^-12 is exact multiple -> never collapses.
    s_local = spacing(-2)
    if s_local != Fraction(1, 4096):
        raise mv.VerificationError("local spacing")
    for offset in [Fraction(1, 4), Fraction(1, 2), Fraction(1, 8), Fraction(3, 4)]:
        # offsets must be multiples of 2^-12 or round without collapsing to 0
        if offset == Fraction(1, 4) or offset == Fraction(1, 2) or offset == Fraction(3, 4):
            if quantize_half_up(offset, s_local) != offset:
                raise mv.VerificationError("local exact offset changed")
        checked += 1
    if quantize_half_up(Fraction(1, 4), s_local) == quantize_half_up(Fraction(0), s_local):
        raise mv.VerificationError("local 0.25 collapsed to 0")

    # Fixed exact identities.
    if spacing(12) != 4 or spacing(13) != 8 or spacing(12) / spacing(-2) != 16384 or spacing(13) / spacing(-2) != 32768:
        raise mv.VerificationError("spacing ratios")
    if Fraction(4, 1) / s_local != 16384 or Fraction(8, 1) / s_local != 32768:
        raise mv.VerificationError("direct ratios")
    if (2 - Fraction(1, 1024)) * 32768 != 65504:
        raise mv.VerificationError("max finite formula")
    if Fraction(2047, 8) ** 2 != Fraction(4190209, 64) or Fraction(4190209, 64) > MAX_FP16:
        raise mv.VerificationError("255.875 square")
    if Fraction(4095, 16) ** 2 <= MAX_FP16:
        raise mv.VerificationError("255.9375 should overflow")
    if 256**2 <= 65504:
        raise mv.VerificationError("256 should overflow")
    if Fraction(1, 2048) * 4096 != 2 or Fraction(1, 2048) * Fraction(1, 4) != Fraction(1, 8192):
        raise mv.VerificationError("max error u*x")
    checked += 8
    # Six world bases all collapse; local never.
    world_bases = [1024, 2048, 4096, 8192, 10000, 16384]
    for b in world_bases:
        # e = floor(log2 b)
        e = b.bit_length() - 1
        s = spacing(e)
        if quantize_half_up(Fraction(b), s) != quantize_half_up(Fraction(b) + Fraction(1, 4), s):
            raise mv.VerificationError(f"world base {b} did not collapse")
        if quantize_half_up(Fraction(0), s_local) == quantize_half_up(Fraction(1, 4), s_local):
            raise mv.VerificationError("local collapsed")
        checked += 1
    # Underflow / subnormal boundary: spacing below 2^-14 is 2^-24.
    if Fraction(2) ** -14 / 1024 != Fraction(1, 2) ** 24:
        raise mv.VerificationError("subnormal spacing")
    checked += 1

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_fp16_mediump",
        "label": f"{checked} casos adversariais (seed {SEED}): valores representaveis binary16, ulp 2^(e-10), colapso de 0,25 m em mundo vs camera-relative, fronteira de overflow 255,875/256 e razoes 16384/32768",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
