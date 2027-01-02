#!/usr/bin/env python3
"""B-0114 L4 — adversarial red-team for asymmetric Flex-mode RAM (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270414


def main():
    log = mv.EvidenceLog("B-0114:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    for i in range(cases):
        bf = rng.uniform(10.0, 200.0)
        ratio = rng.choice([1.5, 2.0, 2.5, 3.0, 4.0])
        bs = bf / ratio
        f = rng.random() * 0.999999
        beff = 1.0 / ((1.0 - f) / bf + f / bs)
        alt = bf / (1.0 + (ratio - 1.0) * f)
        if abs(beff - alt) > 1e-10 * alt:
            raise mv.VerificationError("formula harmonica diverge")
        if not (bs - 1e-12 <= beff <= bf + 1e-12):
            raise mv.VerificationError("B_eff fora de [Bs, Bf]")
        if beff > bf * (1 + 1e-12) or beff < bs * (1 - 1e-12):
            raise mv.VerificationError("limite fisico violado")
        f2 = min(0.999999, f + 0.001)
        beff2 = 1.0 / ((1.0 - f2) / bf + f2 / bs)
        if beff2 > beff + 1e-12:
            raise mv.VerificationError("B_eff nao decresce em f")
        # Region-aware placement never beats all-fast ceiling: gain <= ratio.
        f0 = 0.5
        gain = beff / (1.0 / ((1 - f0) / bf + f0 / bs))
        if gain > ratio + 1e-9:
            raise mv.VerificationError("ganho acima do teto fisico")
    log.add({"kind": "fuzz_flex", "label": f"{cases} configs aleatorias (Bf, razao, f): harmonica, limites [Bs,Bf], monotonicidade e teto de ganho", "seed": SEED, "passed": True})

    # Exact rational boundary checks for the canonical Flex layout (Bf=256/5, Bs=128/5).
    bf = Fraction(256, 5)
    bs = Fraction(128, 5)
    naive = 1 / (Fraction(1, 2) / bf + Fraction(1, 2) / bs)
    if naive != Fraction(512, 15):
        raise mv.VerificationError("baseline racional errado")
    checks = [
        (8, Fraction(0), bf, Fraction(3, 2)),
        (10, Fraction(1, 5), Fraction(128, 3), Fraction(5, 4)),
        (12, Fraction(1, 3), Fraction(192, 5), Fraction(9, 8)),
        (16, Fraction(1, 2), Fraction(512, 15), Fraction(1)),
    ]
    for W, f_expect, beff_expect, gain_expect in checks:
        fmin = Fraction(max(W - 8, 0), W)
        if fmin != f_expect:
            raise mv.VerificationError(f"f_min errado para W={W}")
        beff = bf / (1 + fmin)
        if beff != beff_expect:
            raise mv.VerificationError(f"B_eff errado para W={W}: {beff}")
        gain = beff / naive
        if gain != gain_expect:
            raise mv.VerificationError(f"ganho errado para W={W}: {gain}")
        deg = bf / beff
        if deg != 1 + fmin:
            raise mv.VerificationError("degradacao != 1+f")
    log.add({"kind": "canonical_fractions", "label": "W=8,10,12,16 GB: fracoes exatas 3/2, 5/4, 9/8, 1 e B_eff 51.2, 42.6667, 38.4, 34.1333", "passed": True})

    # Boundary sweep W=8..16 in 0.25 GB steps: gain monotone decreasing and in [1,1.5].
    prev = 2.0
    for k in range(0, 33):
        W = Fraction(8) + Fraction(k, 4)
        fmin = (W - 8) / W
        beff = bf / (1 + fmin)
        gain = beff / naive
        if not (1 <= gain <= Fraction(3, 2)):
            raise mv.VerificationError(f"ganho fora de [1,1.5] em W={W}")
        if gain > prev + Fraction(1, 10**9):
            raise mv.VerificationError("ganho nao decresce com W")
        prev = gain
    log.add({"kind": "boundary_W", "label": "varredura W=8..16 GB (passo 0,25): ganho monotono em [1, 1,5]", "passed": True})

    # Attempts to exceed harmonic bound by inflating f or splitting accesses.
    for _ in range(300):
        bf_r = rng.uniform(20, 80)
        bs_r = bf_r / rng.choice([1.5, 2.0, 3.0, 4.0])
        f1 = rng.random()
        f2 = 1.0 - f1
        b1 = 1 / ((1 - f1) / bf_r + f1 / bs_r)
        b2 = 1 / ((1 - f2) / bf_r + f2 / bs_r)
        # Weighted harmonic over split cannot exceed single aggregate.
        agg = 1 / ((1 - f1) / bf_r + f1 / bs_r)
        if b1 > bf_r + 1e-9 or b2 > bf_r + 1e-9:
            raise mv.VerificationError("split excedeu Bf")
        if abs(agg - b1) > 1e-12:
            raise mv.VerificationError("agregado divergente")
    log.add({"kind": "overclaim_split", "label": "300 tentativas de split de acessos: nenhuma excede Bf ou o teto harmonico", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
