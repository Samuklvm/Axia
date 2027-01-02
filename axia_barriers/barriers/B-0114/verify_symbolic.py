#!/usr/bin/env python3
"""B-0114 L2 — symbolic proof (SymPy + Z3) for asymmetric Flex-mode RAM bandwidth."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0114:L2_symbolic")
    f, Bf, W, C = sp.symbols("f Bf W C", positive=True)
    Bs = Bf / 2
    Beff = 1 / ((1 - f) / Bf + f / Bs)
    log.add(mv.sympy_equal(Beff, Bf / (1 + f), "B_eff(f) = Bf/(1+f) com Bs=Bf/2"))
    log.add(mv.sympy_equal(sp.diff(Beff, f), -Bf / (1 + f) ** 2, "dB_eff/df = -Bf/(1+f)^2"))
    log.add(mv.sympy_positive(-sp.diff(Beff, f), "B_eff estritamente decrescente em f"))
    log.add(mv.sympy_equal(Bf / Beff, 1 + f, "degradacao = 1+f"))

    # Exact rational scenario values (Bf = 256/5 GB/s).
    vals = {Bf: sp.Rational(256, 5)}
    bf = sp.Rational(256, 5)
    beff = lambda x: bf / (1 + x)
    b_naive = beff(sp.Rational(1, 2))
    b12 = beff(sp.Rational(1, 3))
    b10 = beff(sp.Rational(1, 5))
    b16 = beff(sp.Rational(1, 2))
    b0 = beff(sp.Integer(0))
    log.add(mv.sympy_equal(bf, sp.Rational(256, 5), "Bf = 51.2 GB/s"))
    log.add(mv.sympy_equal(bf / 2, sp.Rational(128, 5), "Bs = 25.6 GB/s"))
    log.add(mv.sympy_equal(b_naive, sp.Rational(512, 15), "B_eff(1/2) = 512/15 GB/s"))
    log.add(mv.sympy_equal(b12, sp.Rational(192, 5), "B_eff(1/3) = 38.4 GB/s"))
    log.add(mv.sympy_equal(b10, sp.Rational(128, 3), "B_eff(1/5) = 128/3 GB/s"))
    log.add(mv.sympy_equal(b16, b_naive, "W=16: mesmo piso do baseline"))
    log.add(mv.sympy_equal(b0, bf, "f=0: banda cheia"))
    g12 = sp.simplify(b12 / b_naive)
    g10 = sp.simplify(b10 / b_naive)
    log.add(mv.sympy_equal(g12, sp.Rational(9, 8), "ganho W=12 = 9/8 = 1.125"))
    log.add(mv.sympy_equal(g10, sp.Rational(5, 4), "ganho W=10 = 5/4 = 1.25"))
    log.add(mv.sympy_equal(bf / b_naive, sp.Rational(3, 2), "degradacao baseline = 3/2"))
    log.add(mv.sympy_equal(bf / b12, sp.Rational(4, 3), "degradacao W=12 = 4/3"))
    log.add(mv.sympy_equal(bf / b16, sp.Rational(3, 2), "degradacao W=16 = 3/2"))
    # Gain formula vs naive interleave: (3/2)/(1+f_min), f_min=(W-C)/W.
    fmin = (W - C) / W
    gain = sp.simplify((1 + sp.Rational(1, 2)) / (1 + fmin))
    log.add(mv.sympy_equal(gain, 3 * W / (2 * (2 * W - C)) * 1, "ganho simbolico (3/2)/(1+(W-C)/W)"))
    log.add(mv.sympy_equal(gain.subs({W: 12, C: 8}), sp.Rational(9, 8), "ganho(12,8) = 9/8"))
    log.add(mv.sympy_equal(gain.subs({W: 10, C: 8}), sp.Rational(5, 4), "ganho(10,8) = 5/4"))
    log.add(mv.sympy_equal(gain.subs({W: 16, C: 8}), sp.Integer(1), "ganho(16,8) = 1"))

    # Z3 rational scenario comparisons.
    log.add(mv.z3_prove(z3.RealVal(192) / 5 > z3.RealVal(512) / 15, "Z3: 38.4 > 34.1333"))
    log.add(mv.z3_prove(z3.RealVal(128) / 3 > z3.RealVal(512) / 15, "Z3: 42.6667 > 34.1333"))
    log.add(mv.z3_prove((z3.RealVal(192) / 5) / (z3.RealVal(512) / 15) == z3.RealVal(9) / 8,
                        "Z3: ganho 12 GB = 9/8"))
    log.add(mv.z3_prove((z3.RealVal(128) / 3) / (z3.RealVal(512) / 15) == z3.RealVal(5) / 4,
                        "Z3: ganho 10 GB = 5/4"))
    Wz, Cz = z3.Reals("Wz Cz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Cz > 0, Wz >= Cz, Wz <= 2 * Cz), (Wz - Cz) / Wz <= z3.RealVal(1) / 2),
        "Z3: para W<=2C, f_min <= 1/2 (mecanismo nunca pior que baseline)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Cz > 0, Wz >= Cz, Wz <= 2 * Cz, Wz > Cz),
                   (z3.RealVal(3) / 2) / (1 + (Wz - Cz) / Wz) >= 1),
        "Z3: ganho >= 1 para W em (C, 2C]",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
