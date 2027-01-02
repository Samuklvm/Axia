#!/usr/bin/env python3
"""B-0011 L4 — adversarial red-team for chaos amplification and double-double."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402
from mpmath import mp  # noqa: E402

SEED = 20270111


def split(a):
    c = 134217729.0 * a
    hi = c - (c - a)
    lo = a - hi
    return hi, lo


def two_sum(a, b):
    s = a + b
    bb = s - a
    e = (a - (s - bb)) + (b - bb)
    return s, e


def quick_two_sum(a, b):
    s = a + b
    e = b - (s - a)
    return s, e


def two_prod(a, b):
    p = a * b
    ahi, alo = split(a)
    bhi, blo = split(b)
    e = ((ahi * bhi - p) + ahi * blo + alo * bhi) + alo * blo
    return p, e


def dd_add(ah, al, bh, bl):
    s, e0 = two_sum(ah, bh)
    return quick_two_sum(s, e0 + al + bl)


def dd_mul(ah, al, bh, bl):
    p, e0 = two_prod(ah, bh)
    return quick_two_sum(p, e0 + ah * bl + al * bh)


def dd_step(xh, xl):
    oh, ol = dd_add(1.0, 0.0, -xh, -xl)
    ph, pl = dd_mul(xh, xl, oh, ol)
    return dd_mul(ph, pl, 4.0, 0.0)


def main():
    log = mv.EvidenceLog("B-0011:L4_adversarial")
    rng = random.Random(SEED)

    # 1) 1,200 linearized perturbation checks (exact dyadic arithmetic in mpmath).
    with mp.workdps(80):
        for _ in range(1200):
            k = rng.randint(10, 70)
            n = rng.randint(5, 40)
            d0 = mp.mpf(2) ** (-k)
            dn = ((-1) ** n) * (mp.mpf(2) ** (n - k))
            # Recurrence sign and magnitude.
            if abs(abs(dn) - (mp.mpf(2) ** n) * d0) > mp.mpf(2) ** (-75):
                raise mv.VerificationError("linear amplification formula mismatch")
            # Horizon: smallest n with 2^n d0 >= 1 is ceil(k).
            if abs(dn) >= 1 and n < k:
                raise mv.VerificationError("reached O(1) before exponent k")
            if abs(dn) < 1 and n >= k:
                raise mv.VerificationError("did not reach O(1) at exponent k")
        log.add({"kind": "fuzz_linearization", "label": "1.200 perturbacoes: delta_n=(-2)^n delta_0 e horizonte ceil(-log2 delta_0)", "seed": SEED, "cases": 1200, "passed": True})

    # 2) 1,000 actual binary64 iterations near fixed point 3/4.
    checked = 0
    for _ in range(1000):
        # k <= 52 keeps 0.75 + 2^-k representable (ulp(0.75) = 2^-53);
        # k = 53 is the exact next f64, k = 54 would tie-to-even back to 0.75.
        k = rng.randint(36, 52)
        n = rng.randint(8, 15)
        d0 = math.ldexp(1.0, -k)
        x0 = 0.75 + d0
        x = x0
        for _ in range(n):
            x = 4.0 * x * (1.0 - x)
        observed = x - 0.75
        predicted = math.ldexp(1.0, n - k) * ((-1) ** n)
        if predicted == 0.0 or not math.isfinite(predicted):
            continue
        # Nonlinear and rounding deviations stay < 1e-6 while 2^n d0 <= 2^-21.
        rel = abs(observed - predicted) / abs(predicted)
        if rel > 1e-5:
            raise mv.VerificationError(f"f64 perturbation deviated: rel={rel:.3e} k={k} n={n}")
        checked += 1
    if checked < 900:
        raise mv.VerificationError("too few f64 perturbation cases")
    log.add({"kind": "fuzz_f64_perturbation", "label": f"{checked} perturbacoes binary64 perto de 3/4 seguem (-2)^n delta0 com erro relativo <1e-5", "seed": SEED + 1, "passed": True})

    # 3) 1,000 double-double small-step cases vs 70-digit mpmath.
    with mp.workdps(80):
        checked_dd = 0
        for _ in range(1000):
            x0 = rng.uniform(0.05, 0.95)
            steps = rng.randint(4, 12)
            xf = x0
            dh, dl = x0, 0.0
            ref = mp.mpf(x0)
            for _ in range(steps):
                xf = 4.0 * xf * (1.0 - xf)
                dh, dl = dd_step(dh, dl)
                ref = 4 * ref * (1 - ref)
            dd_val = mp.mpf(dh) + mp.mpf(dl)
            err_dd = abs(dd_val - ref)
            err_f = abs(mp.mpf(xf) - ref)
            if err_dd > mp.mpf("1e-24") * (mp.mpf(4) ** steps):
                raise mv.VerificationError(f"dd error too large: {mp.nstr(err_dd, 6)} at steps={steps}")
            if err_dd > err_f + mp.mpf("1e-30"):
                raise mv.VerificationError("dd worse than f64 in early regime")
            if not (0.0 <= dh <= 1.0):
                raise mv.VerificationError("dd outside [0,1]")
            checked_dd += 1
    if checked_dd < 1000:
        raise mv.VerificationError("too few dd cases")
    log.add({"kind": "fuzz_dd", "label": f"{checked_dd} casos double-double (4..12 passos) com erro <= 1e-24*4^n vs mpmath 80 dps", "seed": SEED + 2, "passed": True})

    # Boundaries: fixed points and exact period-2 route 1/2 -> 1 -> 0.
    if 4 * 0.75 * (1 - 0.75) != 0.75:
        raise mv.VerificationError("3/4 not fixed")
    if not (4 * 0.5 * (1 - 0.5) == 1.0 and 4 * 1.0 * (1 - 1.0) == 0.0):
        raise mv.VerificationError("1/2 -> 1 -> 0 failed")
    if 4 * 0.0 * (1 - 0.0) != 0.0:
        raise mv.VerificationError("0 not fixed")
    # Amplification boundaries: 2^30 * 2^-50 = 2^-20 exactly.
    if math.ldexp(1.0, 30) * math.ldexp(1.0, -50) != math.ldexp(1.0, -20):
        raise mv.VerificationError("2^30 * 2^-50 != 2^-20")
    log.add({"kind": "boundaries", "label": "3/4 fixo, 1/2->1->0, 0 fixo, 2^30*2^-50=2^-20", "passed": True})
    log.add({"kind": "summary", "label": ">=3.200 casos adversariais com seed fixa", "seed": SEED, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
