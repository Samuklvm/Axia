#!/usr/bin/env python3
"""B-0045 L2 — symbolic proof (SymPy + Z3) for group-size vs scale metadata."""
from __future__ import annotations
import math
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def quant_mse_fraction(weights, g, dqt):
    n = len(weights)
    scales = []
    for gi in range(0, n, g):
        mx = max(abs(weights[i]) for i in range(gi, gi + g))
        scales.append(mx / Fraction(3, 2))
    if dqt:
        ss = max(scales)
        qs = []
        for s in scales:
            code = math.floor(s / ss * 255 + Fraction(1, 2))
            code = max(1, min(255, code))
            qs.append(ss * code / 255)
        scales = qs
    mse = Fraction(0)
    for gi in range(0, n, g):
        s = scales[gi // g]
        for i in range(gi, gi + g):
            wi = weights[i]
            u = wi / s + Fraction(3, 2)
            if u < 0:
                u = Fraction(0)
            if u > 3:
                u = Fraction(3)
            k = math.floor(u + Fraction(1, 2))
            if k > 3:
                k = 3
            rec = (Fraction(k) - Fraction(3, 2)) * s
            e = wi - rec
            mse += e * e
    return mse / n


def main():
    log = mv.EvidenceLog("B-0045:L2_symbolic")
    g, n, budget = sp.symbols("g n B", positive=True)
    bpe_base = 2 + sp.Integer(64) / g
    bpe_dqt = 2 + sp.Integer(64) / n + sp.Integer(8) / g
    log.add(mv.sympy_equal(bpe_base.subs(g, 64), 3, "bpe baseline g=64 = 3.0"))
    log.add(mv.sympy_equal(bpe_base.subs(g, 128), sp.Rational(5, 2), "bpe baseline g=128 = 2.5"))
    log.add(mv.sympy_equal(bpe_base.subs(g, 32), 4, "bpe baseline g=32 = 4.0"))
    log.add(mv.sympy_equal(bpe_dqt.subs({n: 512, g: 8}), sp.Rational(25, 8), "bpe dqt g=8,n=512 = 3.125"))
    log.add(mv.sympy_equal(bpe_dqt.subs({n: 512, g: 16}), sp.Rational(21, 8), "bpe dqt g=16 = 2.625"))
    log.add(mv.sympy_equal(bpe_dqt.subs({n: 512, g: 4}), sp.Rational(33, 8), "bpe dqt g=4 = 4.125"))
    B = sp.Rational(25, 8)
    log.add(mv.sympy_equal(sp.Rational(3), sp.Rational(24, 8), "3.0 = 24/8"))
    log.add(mv.sympy_ge_zero(B - 3, "baseline g=64 cabe no orcamento"))
    log.add(mv.sympy_ge_zero(4 - B, "baseline g=32 nao cabe"))
    log.add(mv.sympy_equal(bpe_dqt.subs({n: 512, g: 8}), B, "dqt g=8 consome o orcamento exato"))
    log.add(mv.sympy_ge_zero(sp.Rational(33, 8) - B, "dqt g=4 nao cabe"))

    # Exact rational MSE for the deterministic test vector.
    weights = [
        (Fraction(i % 64) - Fraction(63, 2)) / 32
        + Fraction(1, 4) * Fraction((i * 7) % 11 - 5) / 5
        for i in range(512)
    ]
    mb = quant_mse_fraction(weights, 64, False)
    md = quant_mse_fraction(weights, 8, True)
    rb = sp.Rational(mb.numerator, mb.denominator)
    rd = sp.Rational(md.numerator, md.denominator)
    log.add(mv.sympy_ge_zero(rb, "MSE baseline exato >= 0"))
    log.add(mv.sympy_ge_zero(rd, "MSE dqt exato >= 0"))
    log.add(mv.sympy_positive(rb - 2 * rd, "MSE baseline > 2 * MSE dqt (exato)"))
    log.add(mv.sympy_positive(rb - rd, "MSE dqt menor que baseline"))
    # Feasible group selection among deterministic candidates.
    mb128 = quant_mse_fraction(weights, 128, False)
    md16 = quant_mse_fraction(weights, 16, True)
    log.add(mv.sympy_ge_zero(sp.Rational(mb128.numerator, mb128.denominator) - rb, "g=64 tem MSE <= g=128 no baseline"))
    log.add(mv.sympy_ge_zero(sp.Rational(md16.numerator, md16.denominator) - rd, "g=8 tem MSE <= g=16 na dqt"))

    # Z3: feasibility thresholds cleared of division.
    gz = z3.Real("gz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(gz > 0, 16 * gz + 512 <= 25 * gz), gz >= z3.RealVal(512) / 9),
        "Z3: baseline 2+64/g <= 25/8 exige g >= 512/9",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(gz > 0, 17 * gz + 64 <= 25 * gz), gz >= 8),
        "Z3: dqt 2+1/8+8/g <= 25/8 exige g >= 8",
    ))
    log.add(mv.z3_prove(
        z3.And(z3.RealVal(2) + z3.RealVal(64) / 64 == 3,
               z3.RealVal(2) + z3.RealVal(64) / 512 + z3.RealVal(8) / 8 == z3.RealVal(25) / 8),
        "Z3: bpe 3.0 no baseline e 3.125 na dqt",
    ))
    ss, code = z3.Reals("ss code")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(ss > 0, code >= 1, code <= 255),
                   z3.And(ss * code / 255 > 0, ss * code / 255 <= ss)),
        "Z3: escala dupla shat=ss*code/255 em (0,ss]",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
