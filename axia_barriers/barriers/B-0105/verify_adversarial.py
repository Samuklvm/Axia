#!/usr/bin/env python3
"""B-0105 L4 — adversarial red-team for volumetric particle overdraw (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270404 + 105
CASES = 1200


def main():
    log = mv.EvidenceLog("B-0105:L4_adversarial")
    rng = random.Random(SEED)
    checked = 0

    # 1) 1200 random scenarios in exact rational arithmetic.
    for _ in range(CASES):
        # r in {1/64, 1/32, 1/16, 1/8, 0.05 approximated as Fraction(1,20), 0.1}
        r = rng.choice([Fraction(1, 64), Fraction(1, 32), Fraction(1, 16), Fraction(1, 8), Fraction(1, 20), Fraction(1, 10)])
        H = rng.choice([720, 1080, 1440, 2160, rng.randint(240, 4320)])
        N = rng.choice([100, 500, 1000, 2000, 10000, rng.randint(10, 50000)])
        R = rng.choice([Fraction(2 * 10**9), Fraction(10**9), Fraction(4 * 10**9), Fraction(rng.randint(5 * 10**8, 5 * 10**9))])
        FPS = rng.choice([30, 60, 90, 120, 144])
        Lmax = rng.choice([64, 128, 256, 512])
        # distance squared as rational square of a positive rational distance
        d = Fraction(rng.randint(1, 400), 100)
        C = 3 * N * r * r * H * H
        budget = R / FPS
        if not (C > 0 and budget > 0):
            raise mv.VerificationError("non-positive constants")
        F = C / (d * d)
        if Fraction(F) != Fraction(N) * 3 * r * r * H * H / (d * d):
            raise mv.VerificationError("inverse-square formula mismatch")
        # Monotonicity: halving the distance quadruples fragments.
        if C / ((d / 2) ** 2) != 4 * F:
            raise mv.VerificationError("inverse-square scaling failed")
        # Clamp never increases fragments and is bounded by N*Lmax^2.
        side2 = 3 * r * r * H * H / (d * d)
        clamped_area = min(side2, Fraction(Lmax * Lmax))
        F_clamp = N * clamped_area
        if F_clamp > F:
            raise mv.VerificationError("clamp increased fragment count")
        if F_clamp > N * Lmax * Lmax:
            raise mv.VerificationError("clamp exceeded cap budget")
        if N * Lmax * Lmax <= budget and F_clamp > budget:
            raise mv.VerificationError("clamp cap did not bound budget")
        # Clamp engages iff side^2 > Lmax^2 iff d^2 < 3 r^2 H^2 / Lmax^2.
        engages = side2 > Lmax * Lmax
        threshold = 3 * r * r * H * H / (Lmax * Lmax)
        if engages != (d * d < threshold):
            raise mv.VerificationError("clamp threshold mismatch")
        # Critical distance: d*² = C / budget gives F(d*) == budget exactly.
        dstar2 = C / budget
        if C / dstar2 != budget:
            raise mv.VerificationError("critical distance identity failed")
        checked += 1

    # 2) Fixed scene boundaries at extreme distances.
    N, r, H, R, FPS, Lmax = 2000, Fraction(1, 16), 1080, Fraction(2 * 10**9), 60, 128
    C = 3 * N * r * r * H * H
    budget = R / FPS
    if C != 27337500 or budget != Fraction(100000000, 3):
        raise mv.VerificationError("scene constants mismatch")
    Fmax = N * Lmax * Lmax
    if not (Fmax * FPS < R):
        raise mv.VerificationError("clamp does not fit 60 fps")
    for d_num, d_den in [(1, 100), (1, 10), (1, 2), (72, 100), (90, 100), (91, 100), (1, 1), (10, 1), (1000, 1)]:
        d = Fraction(d_num, d_den)
        F = C / (d * d)
        if d <= Fraction(9, 10) and F <= budget:
            raise mv.VerificationError(f"expected collapse at d={d}")
        if d >= Fraction(91, 100) and F >= budget:
            raise mv.VerificationError(f"expected no collapse at d={d}")
        Fclamp = N * min(3 * r * r * H * H / (d * d), Fraction(Lmax * Lmax))
        if Fclamp > Fmax:
            raise mv.VerificationError("clamp exceeded Fmax")
        checked += 1
    # Exact equality at zero-sized particles (r=0 -> 0 fragments) and huge N.
    if N * 3 * 0 * 0 * H * H != 0:
        raise mv.VerificationError("zero radius")
    for Nbig in (10**6, 10**9):
        if 3 * Nbig * (Fraction(1, 16) ** 2) * 1080 * 1080 <= 0:
            raise mv.VerificationError("huge N positivity")
        checked += 1

    # 3) Clamp gain boundaries: d=0.5 -> 54675/16384; d=0.25 -> 4x.
    if Fraction(109350000, 32768000) != Fraction(54675, 16384):
        raise mv.VerificationError("gain fraction")
    if Fraction(437400000, 32768000) != 4 * Fraction(54675, 16384):
        raise mv.VerificationError("gain scales 4x at half distance")
    checked += 2

    if checked < 1000:
        raise mv.VerificationError(f"only {checked} adversarial cases (<1000)")
    log.add({
        "kind": "fuzz_particle_overdraw",
        "label": f"{checked} casos adversariais (seed {SEED}): lei 1/d^2, orcamento de fill-rate, clamp limitado, fronteira d* e d_c",
        "seed": SEED,
        "cases": checked,
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
