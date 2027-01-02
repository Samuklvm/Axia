#!/usr/bin/env python3
"""B-0104 L2 — symbolic proof (SymPy + Z3) for texture atlas bilinear bleeding."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0104:L2_symbolic")
    S = sp.Symbol("S", integer=True, positive=True)
    G = sp.Symbol("G", integer=True, nonnegative=True)
    C, R = sp.symbols("C R", integer=True, positive=True)

    # Closed form of the 2D bleed fraction for texel-center samples.
    bleed = 1 - ((S - 1) / S) ** 2
    log.add(mv.sympy_equal(bleed, (2 * S - 1) / S**2, "1-((S-1)/S)^2 = (2S-1)/S^2"))
    log.add(mv.sympy_equal(1 - bleed, (S - 1) ** 2 / S**2, "fracao segura = ((S-1)/S)^2"))
    log.add(mv.sympy_positive(bleed.subs(S, 16), "bleed frac positividade"))
    log.add(mv.sympy_equal(bleed.subs(S, 16), sp.Rational(31, 256), "S=16: bleed = 31/256"))
    log.add(mv.sympy_equal((1 - bleed).subs(S, 16), sp.Rational(225, 256), "S=16: seguro = 225/256"))

    # Counts: per tile 2S-1 bleeding samples, total C*R*(2S-1).
    total_samples = C * R * S**2
    bleed_samples = C * R * (2 * S - 1)
    log.add(mv.sympy_equal(bleed_samples / total_samples, bleed, "contagem/total = formula"))
    log.add(mv.sympy_equal(bleed_samples.subs({C: 4, R: 4, S: 16}), sp.Integer(496), "496 amostras sangram"))
    log.add(mv.sympy_equal(total_samples.subs({C: 4, R: 4, S: 16}), sp.Integer(4096), "4096 amostras totais"))

    # Padded cell: max tap index G + (S-1) + 1 = G + S; cell indices 0..S+2G-1.
    max_tap = G + S
    cell_max = S + 2 * G - 1
    margin = sp.simplify(cell_max - max_tap)
    log.add(mv.sympy_equal(margin, G - 1, "folga do maior tap na celula = G - 1"))
    log.add(mv.sympy_ge_zero(margin.subs(G, 1), "G=1: folga 0 (tap no ultimo indice)"))
    log.add(mv.sympy_positive(margin.subs(G, 2), "G=2: folga positiva"))
    log.add(mv.sympy_equal(margin.subs(G, 0), -1, "G=0: tap maximo excede a celula em 1"))

    # Memory: padded stride P = S + 2G.
    P = S + 2 * G
    ratio = (P / S) ** 2
    log.add(mv.sympy_equal(ratio - 1, 4 * G * (S + G) / S**2, "overhead = 4G(S+G)/S^2"))
    log.add(mv.sympy_equal(ratio.subs({S: 16, G: 1}), sp.Rational(81, 64), "S=16,G=1: razao 81/64"))
    log.add(mv.sympy_equal((ratio - 1).subs({S: 16, G: 1}), sp.Rational(17, 64), "S=16,G=1: overhead 17/64"))
    log.add(mv.sympy_equal((P**2 - S**2).subs({S: 16, G: 1}), sp.Integer(68), "68 texels extras por celula"))
    log.add(mv.sympy_equal(sp.Integer(5184) * 4 - sp.Integer(4096) * 4, sp.Integer(4352), "4352 bytes extras no atlas 4x4"))
    log.add(mv.sympy_equal(sp.Rational(20736, 16384), sp.Rational(81, 64), "bytes 20736/16384 = 81/64"))

    # Z3: min gutter integer is exactly 1 for every S >= 2.
    sz, gz = z3.Ints("sz gz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz >= 2, gz >= 1), gz + sz <= sz + 2 * gz - 1),
        "Z3: G>=1 => tap maximo G+S cabe na celula 0..S+2G-1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(sz >= 2, gz <= 0), gz + sz > sz + 2 * gz - 1),
        "Z3: G<=0 => tap maximo excede a celula (sangramento)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(sz >= 2, z3.And(2 * sz - 1 > 0, 2 * sz - 1 < sz * sz)),
        "Z3: 0 < 2S-1 < S^2 para S>=2 (fracao em (0,1))",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(81) / z3.RealVal(64) == (z3.RealVal(18) / z3.RealVal(16)) * (z3.RealVal(18) / z3.RealVal(16)),
            z3.RealVal(31) + z3.RealVal(225) == z3.RealVal(256),
        ),
        "Z3: razao de bytes (18/16)^2 = 81/64 e 31+225=256",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
