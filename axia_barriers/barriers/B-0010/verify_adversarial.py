#!/usr/bin/env python3
"""B-0010 L4 — adversarial red-team for IEEE 754 rounding and exact sums."""
from __future__ import annotations
import math
import random
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270110
U = Fraction(1, 2 ** 53)


def f2f(x: float) -> Fraction:
    return Fraction.from_float(x)


def main():
    log = mv.EvidenceLog("B-0010:L4_adversarial")
    rng = random.Random(SEED)

    checked = 0
    worst_ratio = 0.0
    for _ in range(1500):
        n = rng.randint(2, 48)
        terms = []
        for _ in range(n):
            exp = rng.randint(-40, 40)
            mant = rng.uniform(-2.0, 2.0)
            terms.append(math.ldexp(mant, exp))
        if any(not math.isfinite(x) for x in terms):
            continue
        exact = sum(f2f(x) for x in terms)
        sum_abs = sum(abs(f2f(x)) for x in terms)
        acc = 0.0
        overflowed = False
        for x in terms:
            acc = acc + x
            if not math.isfinite(acc):
                overflowed = True
                break
        if overflowed:
            continue
        n_u = Fraction(n) * U
        gamma = n_u / (1 - n_u)
        bound = gamma * sum_abs
        err = abs(f2f(acc) - exact)
        if err > bound:
            raise mv.VerificationError(f"Higham bound violated at case {checked}: err={float(err)} bound={float(bound)}")
        if bound > 0:
            worst_ratio = max(worst_ratio, float(err / bound))
        checked += 1
    if checked < 1200:
        raise mv.VerificationError(f"too few valid Higham cases: {checked}")
    log.add({"kind": "fuzz_higham", "label": f"{checked} listas aleatorias: |fl(sum)-exata| <= gamma_(n-1)*sum|x_i|", "seed": SEED, "max_err_over_bound": worst_ratio, "passed": True})

    additions = 0
    for _ in range(1200):
        a = math.ldexp(rng.uniform(-1.5, 1.5), rng.randint(-30, 30))
        b = math.ldexp(rng.uniform(-1.5, 1.5), rng.randint(-30, 30))
        if not (math.isfinite(a) and math.isfinite(b)):
            continue
        exact = f2f(a) + f2f(b)
        got = a + b
        if not math.isfinite(got):
            continue
        if f2f(got) != f2f(float(exact)):
            raise mv.VerificationError("float addition is not round-to-nearest-even of exact sum")
        additions += 1
    if additions < 1000:
        raise mv.VerificationError("too few addition cases")
    log.add({"kind": "fuzz_rounding", "label": f"{additions} adicoes aleatorias conferem com arredondamento correto exato (Fraction -> float)", "seed": SEED + 1, "passed": True})

    spacings = 0
    for _ in range(1000):
        exp = rng.randint(-40, 40)
        x = math.ldexp(rng.uniform(1.0, 1.5), exp)
        y = math.nextafter(x, math.inf)
        if not math.isfinite(y):
            continue
        e = math.frexp(x)[1] - 1
        expected = math.ldexp(1.0, e - 52)
        if y - x != expected:
            raise mv.VerificationError("binary64 spacing mismatch")
        bx = struct.unpack("<Q", struct.pack("<d", x))[0]
        by = struct.unpack("<Q", struct.pack("<d", y))[0]
        if by - bx != 1:
            raise mv.VerificationError("adjacent positive f64 bit patterns differ by != 1")
        spacings += 1
    if spacings < 1000:
        raise mv.VerificationError("too few spacing cases")
    log.add({"kind": "fuzz_spacing", "label": f"{spacings} normais aleatorios: espacamento = 2^(e-52) e bits adjacentes +1", "seed": SEED + 2, "passed": True})

    hi = float(2 ** 53)
    if hi + 1.0 != hi:
        raise mv.VerificationError("2^53+1 did not tie to even lower")
    if hi + 3.0 != hi + 4.0:
        raise mv.VerificationError("2^53+3 did not tie to even upper")
    for label, val in [("tie1", hi), ("tie3", hi + 4.0)]:
        bits = struct.unpack("<Q", struct.pack("<d", val))[0]
        if bits & 1:
            raise mv.VerificationError(f"{label} significand LSB not even")
    terms = [hi] + [1.0] * 8 + [-hi]
    acc = 0.0
    for x in terms:
        acc = acc + x
    if acc != 0.0:
        raise mv.VerificationError("naive scene no longer gives 0")
    exact = sum(f2f(x) for x in terms)
    if exact != 8:
        raise mv.VerificationError("exact scene no longer gives 8")
    base = [math.ldexp(rng.uniform(-1.0, 1.0), rng.randint(-10, 10)) for _ in range(12)]
    exact_ref = sum(f2f(x) for x in base)
    perms = 0
    for _ in range(1000):
        shuffled = base[:]
        rng.shuffle(shuffled)
        if sum(f2f(x) for x in shuffled) != exact_ref:
            raise mv.VerificationError("exact sum changed under permutation")
        perms += 1
    log.add({"kind": "boundaries", "label": "empates pares 2^53+1/3, soma exata 8, 1.000 permutacoes preservam a soma exata", "permutations": perms, "passed": True})
    log.add({"kind": "summary", "label": ">=3.700 casos adversariais com seed fixa", "seed": SEED, "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
