#!/usr/bin/env python3
"""B-0072 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0072:L2_symbolic")
    N, K, G, cg, Cr = sp.symbols("N K G cg Cr", positive=True)
    guardas = N * G * cg
    t_base = guardas + N * Cr
    t_axia = guardas + K * Cr
    hit_rate = (N - K) / N
    log.add(mv.sympy_equal(t_base - (guardas + N * Cr), 0, "t_base = guardas + N*Cr"))
    log.add(mv.sympy_equal(t_axia - (guardas + K * Cr), 0, "t_axia = guardas + K*Cr"))
    log.add(mv.sympy_equal(t_base - t_axia, (N - K) * Cr, "economia = (N-K)*Cr"))
    subs = {N: 1200, K: 6, G: 8, cg: sp.Rational(15, 10**9), Cr: sp.Rational(25, 1000)}
    tb = sp.simplify(t_base.subs(subs))
    ta = sp.simplify(t_axia.subs(subs))
    sp_val = sp.simplify(tb / ta)
    log.add(mv.sympy_equal(tb, sp.Rational(30000144, 10**6), "t_base = 30.000144 s"))
    log.add(mv.sympy_equal(ta, sp.Rational(150144, 10**6), "t_axia = 0.150144 s"))
    log.add(mv.sympy_equal(sp.simplify(tb - ta), sp.Rational(2985, 100), "economia = 29.85 s"))
    log.add(mv.sympy_equal(sp_val, sp.Rational(30000144, 150144), "speedup exato = 30000144/150144"))
    log.add(mv.sympy_equal(hit_rate.subs(subs), sp.Rational(199, 200), "hit_rate = 199/200 = 0.995"))
    log.add(mv.sympy_equal((K / N).subs(subs), sp.Rational(1, 200), "fracao compilada = 1/200"))
    log.add(mv.sympy_positive(sp_val - 199, "speedup > 199"))
    log.add(mv.sympy_ge_zero(200 - sp_val, "speedup <= 200"))
    nz, kz, gz, cgz, crz = z3.Reals("n k g cg cr")
    zb = nz * gz * cgz + nz * crz
    za = nz * gz * cgz + kz * crz
    log.add(mv.z3_prove(z3.Implies(z3.And(nz >= kz, kz >= 1, gz >= 1, cgz > 0, crz > 0), zb >= za), "Z3: N>=K => t_base >= t_axia"))
    log.add(mv.z3_prove(z3.Implies(z3.And(nz >= kz, kz >= 1, gz >= 1, cgz > 0, crz > 0), za / zb <= 1), "Z3: t_axia/t_base <= 1"))
    log.add(mv.z3_prove(z3.Implies(z3.And(nz >= 1, kz >= 1, kz <= nz), z3.And((nz - kz) / nz >= 0, (nz - kz) / nz <= 1)), "Z3: 0 <= hit_rate <= 1"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(30000144) == z3.RealVal(1200) * z3.RealVal(25000) + z3.RealVal(144), z3.RealVal(150144) == z3.RealVal(6) * z3.RealVal(25000) + z3.RealVal(144), z3.RealVal(1194) == z3.RealVal(1200) - z3.RealVal(6)), "Z3: inteiros exatos em microssegundos"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
