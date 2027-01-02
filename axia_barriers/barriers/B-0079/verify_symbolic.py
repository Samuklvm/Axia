#!/usr/bin/env python3
"""B-0079 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0079:L2_symbolic")
    N, g, d, s, c = sp.symbols("N g d s c", positive=True)
    p = d + s
    Tbase = N * (p + c)
    Taxia = (N / g) * p + N * c
    log.add(mv.sympy_equal(sp.simplify(Tbase - Taxia - N * p * (1 - 1 / g)), 0, "T_base - T_Axia = N*p*(1-1/g)"))
    log.add(mv.sympy_equal(sp.simplify(Tbase / Taxia - (p + c) / (p / g + c)), 0, "speedup = (p+c)/(p/g+c)"))
    log.add(mv.sympy_equal(sp.simplify((N * p) / Tbase), p / (p + c), "phi_base = p/(p+c)"))
    log.add(mv.sympy_equal(sp.simplify(((N / g) * p) / Taxia), p / (p + g * c), "phi_axia = p/(p+g*c)"))
    vals = {N: 96, g: 12, d: sp.Rational(2, 10000), s: sp.Rational(5, 100000), c: sp.Rational(15, 100000)}
    tb = sp.simplify(Tbase.subs(vals))
    ta = sp.simplify(Taxia.subs(vals))
    log.add(mv.sympy_equal(tb, sp.Rational(384, 10000), "T_base = 0.0384 s"))
    log.add(mv.sympy_equal(ta, sp.Rational(164, 10000), "T_Axia = 0.0164 s"))
    log.add(mv.sympy_equal(sp.simplify(tb / ta), sp.Rational(96, 41), "speedup = 96/41"))
    log.add(mv.sympy_equal(sp.simplify((N * p).subs(vals)), sp.Rational(24, 1000), "despacho base 0.024 s"))
    log.add(mv.sympy_equal(sp.simplify((N / g * p).subs(vals)), sp.Rational(2, 1000), "despacho Axia 0.002 s"))
    log.add(mv.sympy_equal(sp.simplify((N * p / Tbase).subs(vals)), sp.Rational(5, 8), "phi_base = 5/8"))
    log.add(mv.sympy_equal(sp.simplify(((N / g) * p / Taxia).subs(vals)), sp.Rational(5, 41), "phi_axia = 5/41"))
    log.add(mv.sympy_equal(sp.simplify((N * c).subs(vals)), sp.Rational(144, 10000), "computo total 0.0144 s"))
    log.add(mv.sympy_positive(sp.Rational(5, 8) - sp.Rational(5, 41), "overhead cai"))
    nz, gz, pz, cz = z3.Reals("n g p c")
    tb_z = nz * (pz + cz)
    ta_z = (nz / gz) * pz + nz * cz
    log.add(mv.z3_prove(z3.Implies(z3.And(nz > 0, gz >= 1, pz > 0, cz > 0), tb_z >= ta_z), "Z3: g>=1 => T_Axia <= T_base"))
    log.add(mv.z3_prove(z3.Implies(z3.And(nz > 0, gz >= 1, pz > 0, cz > 0), ta_z > 0), "Z3: T_Axia > 0"))
    log.add(mv.z3_prove(z3.Implies(z3.And(gz > 1, pz > 0, cz > 0), (pz + cz) / (pz / gz + cz) > 1), "Z3: speedup > 1 para g>1"))
    log.add(mv.z3_prove(z3.Implies(z3.And(gz > 1, pz > 0, cz > 0), (pz + cz) / (pz / gz + cz) <= gz), "Z3: speedup <= g"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(96) * z3.RealVal(4) == z3.RealVal(384), z3.RealVal(8) * z3.RealVal(25) + z3.RealVal(96) * z3.RealVal(15) == z3.RealVal(1640), z3.RealVal(384) * z3.RealVal(41) == z3.RealVal(96) * z3.RealVal(164)), "Z3: contadores em decimos de ms exatos (384, 1640, razao 96/41)"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
