#!/usr/bin/env python3
"""B-0032 L2 — symbolic proof of the zRAM CPU ceiling (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0032:L2_symbolic")
    f, P, r, D = sp.symbols("f P r D", positive=True)
    c = P * (5 + 2 * r)
    T = f * P / c
    T_simple = f / (5 + 2 * r)
    U = D * (5 + 2 * r) / f
    Rmax = (f / D - 5) / 2

    log.add(mv.sympy_equal(T - T_simple, 0, "T = f*P/c = f/(5+2r) em B/s"))
    log.add(mv.sympy_positive(sp.diff(c, r), "dc/dr = 2P > 0 (custo cresce com a razao)"))
    log.add(mv.sympy_positive(sp.diff(U, r), "dU/dr = 2D/f > 0 (utilizacao cresce com r)"))
    log.add(mv.sympy_equal(sp.diff(T, r) + 2 * f / (5 + 2 * r) ** 2, 0, "dT/dr = -2f/(5+2r)^2 < 0"))
    log.add(mv.sympy_positive(-sp.diff(T, r), "-dT/dr > 0 (vazao decresce com r)"))
    log.add(mv.sympy_equal(sp.solve(sp.Eq(U, 1), r)[0], Rmax, "U=1 => Rmax = (f/D - 5)/2"))
    log.add(mv.sympy_equal(sp.simplify(U.subs(r, Rmax)), 1, "U(Rmax, D) = 1"))
    log.add(mv.sympy_equal(sp.simplify(U - D / T_simple), 0, "U = D/T"))

    scen = {f: sp.Integer(1200000000), D: sp.Integer(140000000), P: sp.Integer(4096), r: sp.Rational(5, 2)}
    log.add(mv.sympy_equal(c.subs(scen), sp.Integer(40960), "c(2.5) = 40960 ciclos"))
    log.add(mv.sympy_equal(T_simple.subs(scen), sp.Integer(120000000), "T(2.5) = 120 MB/s"))
    log.add(mv.sympy_equal(sp.simplify(U.subs(scen)), sp.Rational(7, 6), "U(2.5,140MB/s) = 7/6"))
    log.add(mv.sympy_equal(sp.simplify(1 - 1 / U.subs(scen)), sp.Rational(1, 7), "deficit = 1/7"))
    log.add(mv.sympy_equal(sp.simplify(Rmax.subs(scen)), sp.Rational(25, 14), "Rmax = 25/14"))
    log.add(mv.sympy_ge_zero(sp.Rational(5, 2) - Rmax.subs(scen), "Rmax < 5/2 (nao cabe em 256 MiB)"))
    log.add(mv.sympy_equal(sp.simplify((640 / 256)), sp.Rational(5, 2), "R_req = 640/256 = 2.5"))
    log.add(mv.sympy_equal(256 * c.subs(scen), sp.Integer(10485760), "256 paginas = 10.48576M ciclos"))
    log.add(mv.sympy_equal(T.subs(scen), sp.Integer(120000000), "T*P/c confere com f/(5+2r)"))

    fz, dz, rz = z3.Reals("fz dz rz")
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(fz > 0, dz > 0, rz >= 1, dz * (5 + 2 * rz) > fz),
            2 * dz * rz > fz - 5 * dz,
        ),
        "Z3: D*(5+2r) > f => r > (f/D - 5)/2 (saturacao acima de Rmax)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(fz > 0, dz > 0, rz >= 1, 2 * dz * rz <= fz - 5 * dz),
            dz * (5 + 2 * rz) <= fz,
        ),
        "Z3: r <= Rmax => D*(5+2r) <= f (CPU sustenta)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
