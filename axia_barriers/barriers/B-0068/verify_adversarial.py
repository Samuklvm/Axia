#!/usr/bin/env python3
"""B-0068 L4 — adversarial red-team battery (>=1000 seeded cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270468


def main():
    log = mv.EvidenceLog("B-0068:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200

    checked = 0
    for _ in range(cases):
        limit = Fraction(rng.randint(256, 4096))
        fixed = limit * Fraction(rng.randint(20, 80), 100)
        rate = Fraction(rng.randint(1, 50), 100)
        tstar = (limit - fixed) / rate
        t_safe = tstar.numerator // tstar.denominator
        if fixed + rate * t_safe > limit:
            raise mv.VerificationError("token seguro excedeu limite")
        if fixed + rate * (t_safe + 1) <= limit:
            raise mv.VerificationError("token seguro nao maximal")
        base = limit * Fraction(rng.randint(10, 50), 100)
        cap = limit * Fraction(rng.randint(2, 10), 100)
        if base + cap > limit:
            raise mv.VerificationError("working set Axia excedeu limite")
        t = rng.randint(0, 100_000)
        footprint = base + min(rate * t, cap)
        if footprint < base or footprint > base + cap or footprint > limit:
            raise mv.VerificationError("pegada Axia fora dos limites")
        sat = Fraction(cap, rate)
        sat_int = (sat.numerator + sat.denominator - 1) // sat.denominator
        if rate * (sat_int - 1) >= cap and sat_int > 0:
            raise mv.VerificationError("token de saturacao nao minimal")
        if rate * sat_int < cap:
            raise mv.VerificationError("token de saturacao nao satura")
        checked += 1
    if checked != cases:
        raise mv.VerificationError("contagem de casos incompleta")
    limit = Fraction(2048)
    fixed = Fraction(1800)
    rate = Fraction(3, 25)
    if fixed + rate * 2066 > limit or fixed + rate * 2067 <= limit:
        raise mv.VerificationError("cruzamento baseline fixo invalido")
    base = Fraction(350 + 160 + 64)
    cap = Fraction(96)
    if base + cap > limit or cap / rate != 800:
        raise mv.VerificationError("working set fixo Axia invalido")
    if base + cap != 670 or limit - (base + cap) != 1378:
        raise mv.VerificationError("folga fixa invalida")
    if Fraction(670, 2048) != Fraction(335, 1024) or 830 > limit:
        raise mv.VerificationError("ocupacao ou estresse fixo invalido")
    log.add({
        "kind": "fuzz_lmk",
        "label": f"{cases} casos racionais: cruzamento linear baseline, teto de KV, saturacao e pegada Axia <= limite",
        "seed": SEED,
        "passed": True,
    })
    log.add({
        "kind": "pinned_lmk",
        "label": "limite 2048 MiB: baseline vive ate t=2066 (2047,92) e morre em t=2067 (2048,04); Axia satura em 800, pico 670, folga 1378",
        "passed": True,
    })

    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
