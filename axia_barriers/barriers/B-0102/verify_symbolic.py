#!/usr/bin/env python3
"""B-0102 L2 - symbolic proof (SymPy + Z3) for 16-bit Z-buffer precision cliff."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0102:L2_symbolic")
    z, n, f = sp.symbols("z n f", positive=True)
    d = f * (z - n) / ((f - n) * z)
    drev = n * (f - z) / ((f - n) * z)
    deriv = sp.diff(d, z)
    res16 = z**2 * (f - n) / (f * n * 65535)

    log.add(mv.sympy_equal(d + drev, 1, "d(z) + reversed-Z(z) = 1"))
    log.add(mv.sympy_equal(deriv, f * n / ((f - n) * z**2), "dd/dz = f*n/((f-n)z^2)"))
    log.add(mv.sympy_equal(sp.diff(drev, z), -f * n / ((f - n) * z**2),
                           "d_rev decresce com z"))
    delta = sp.Symbol("delta", positive=True)
    log.add(mv.sympy_positive((f * n / ((f - n) * z**2)).subs(f, n + delta),
                              "derivada positiva com f>n (dd/dz > 0)"))
    log.add(mv.sympy_equal(1 / (deriv * 65535), res16, "res16 = 1/(dd/dz * 65535)"))
    log.add(mv.sympy_equal(sp.diff(res16, z), 2 * z * (f - n) / (f * n * 65535),
                           "res16 cresce linear em z^2"))
    log.add(mv.sympy_equal((z**2 / 256) / z**2, sp.Rational(1, 256),
                           "res24 nominal = res16/256"))

    vals = {n: sp.Rational(1, 10), f: sp.Integer(1000)}
    z10, z100, z500 = sp.Integer(10), sp.Integer(100), sp.Integer(500)
    r16_10 = sp.simplify(res16.subs(z, z10).subs(vals))
    r16_100 = sp.simplify(res16.subs(z, z100).subs(vals))
    r16_500 = sp.simplify(res16.subs(z, z500).subs(vals))
    r24_500 = sp.simplify(r16_500 / 256)
    deriv500 = sp.simplify((f * n / ((f - n) * z**2)).subs(z, z500).subs(vals))
    deriv100 = sp.simplify((f * n / ((f - n) * z**2)).subs(z, z100).subs(vals))
    rrev500 = sp.simplify(sp.Rational(1, 2**37) / deriv500)
    rrev100 = sp.simplify(sp.Rational(1, 2**34) / deriv100)
    ratio16_24 = sp.simplify(r16_500 / r24_500)
    ratio16_rev = sp.simplify(r16_500 / rrev500)
    thresh_sq = sp.simplify((sp.Rational(1, 1000) * f * n * 65535 / (f - n)).subs(vals))

    log.add(mv.sympy_ge_zero(r16_10 - sp.Rational(1525, 100000), "r16(10) >= 0,01525 m"))
    log.add(mv.sympy_positive(sp.Rational(1526, 100000) - r16_10, "r16(10) < 0,01526 m"))
    log.add(mv.sympy_ge_zero(r16_100 - sp.Rational(1525, 1000), "r16(100) >= 1,525 m"))
    log.add(mv.sympy_positive(sp.Rational(1527, 1000) - r16_100, "r16(100) < 1,527 m"))
    log.add(mv.sympy_ge_zero(r16_500 - sp.Rational(3814, 100), "r16(500) >= 38,14 m"))
    log.add(mv.sympy_positive(sp.Rational(3815, 100) - r16_500, "r16(500) < 38,15 m"))
    log.add(mv.sympy_equal(ratio16_24, 256, "24 bits = 256x mais fino (nominal)"))
    log.add(mv.sympy_ge_zero(rrev500 - sp.Rational(181, 10**7), "rrev(500) >= 1,81e-5 m"))
    log.add(mv.sympy_positive(sp.Rational(183, 10**7) - rrev500, "rrev(500) < 1,83e-5 m"))
    log.add(mv.sympy_ge_zero(ratio16_rev - 2000000, "ganho reversed >= 2.000.000x"))
    log.add(mv.sympy_positive(2200000 - ratio16_rev, "ganho reversed < 2.200.000x"))
    log.add(mv.sympy_positive(sp.Rational(1, 100000) - rrev100, "rrev(100) < 10 um"))
    log.add(mv.sympy_equal(thresh_sq, sp.Rational(21845, 3333), "limiar^2 = 21845/3333"))
    log.add(mv.sympy_positive(thresh_sq - sp.Rational(256, 100) ** 2, "limiar > 2,56 m"))
    log.add(mv.sympy_positive(sp.Rational(257, 100) ** 2 - thresh_sq, "limiar < 2,57 m"))
    log.add(mv.sympy_equal(r16_100 / r16_10, 100, "salto 10x em z = 100x em z^2"))

    # Z3 exact scenario checks.
    z3_r16_500 = z3.RealVal(500 * 500) * z3.RealVal(9999) / (
        z3.RealVal(10) * z3.RealVal(100) * z3.RealVal(65535))
    z3_rrev_500 = (z3.RealVal(1) / z3.RealVal(2**37)) / (
        z3.RealVal(100) / (z3.RealVal(9999) * z3.RealVal(250000) / z3.RealVal(10)))
    log.add(mv.z3_prove(z3.And(z3_r16_500 > z3.RealVal("38.14"),
                               z3_r16_500 < z3.RealVal("38.15")),
                        "Z3: r16(500) em (38,14;38,15) m"))
    log.add(mv.z3_prove(z3.And(z3_rrev_500 > z3.RealVal("0.0000181"),
                               z3_rrev_500 < z3.RealVal("0.0000183")),
                        "Z3: rrev(500) em (1,81e-5;1,83e-5) m"))
    log.add(mv.z3_prove(z3_r16_500 / z3_rrev_500 > z3.RealVal(2000000),
                        "Z3: ganho reversed > 2.000.000x"))
    log.add(mv.z3_prove(z3.RealVal(65535) / z3.RealVal(9999) > z3.RealVal(256) / 100 * (z3.RealVal(256) / 100),
                        "Z3: limiar > 2,56 m"))
    log.add(mv.z3_prove(z3.RealVal(65535) / z3.RealVal(9999) < z3.RealVal(257) / 100 * (z3.RealVal(257) / 100),
                        "Z3: limiar < 2,57 m"))
    log.add(mv.z3_prove(z3.RealVal(1) / z3.RealVal(256) * z3.RealVal(256) == 1,
                        "Z3: fator nominal 256 exato"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
