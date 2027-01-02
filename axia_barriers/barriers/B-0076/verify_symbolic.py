#!/usr/bin/env python3
"""B-0076 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0076:L2_symbolic")
    n, W, L, c = sp.symbols("n W L c", positive=True)
    Cb = n * (L + c)
    Ca = (n / W) * (L + W * c)
    Cmin = n * L / W
    log.add(mv.sympy_equal(sp.simplify(Ca - (Cmin + n * c)), 0, "C_Axia = teto + n*c"))
    log.add(mv.sympy_equal(sp.simplify(Cb / Ca - W * (L + c) / (L + W * c)), 0, "speedup = W(L+c)/(L+Wc)"))
    log.add(mv.sympy_equal(sp.simplify(Ca - Cmin), n * c, "folga sobre o teto = n*c"))
    log.add(mv.sympy_positive(sp.simplify(Ca - Cmin), "Ca > Cmin (teto respeitado)"))
    vals = {n: 4096, W: 4, L: 100, c: 5}
    cb = sp.simplify(Cb.subs(vals))
    ca = sp.simplify(Ca.subs(vals))
    cmin = sp.simplify(Cmin.subs(vals))
    log.add(mv.sympy_equal(cb, 430080, "C_base = 430080"))
    log.add(mv.sympy_equal(ca, 122880, "C_Axia = 122880"))
    log.add(mv.sympy_equal(cmin, 102400, "C_min = 102400"))
    log.add(mv.sympy_equal(sp.simplify(cb / ca), sp.Rational(7, 2), "speedup = 7/2 = 3.5"))
    log.add(mv.sympy_equal(sp.simplify(cmin / ca), sp.Rational(5, 6), "eficiencia = 5/6"))
    log.add(mv.sympy_equal(sp.simplify((1 / (L + c)).subs({L: 100, c: 5})), sp.Rational(1, 105), "IPC base = 1/105"))
    log.add(mv.sympy_equal(sp.simplify((W / (L + W * c)).subs({W: 4, L: 100, c: 5})), sp.Rational(1, 30), "IPC Axia = 1/30"))
    acc = sum(i % 13 for i in range(4096))
    log.add(mv.sympy_equal(acc, 24570, "soma de i mod 13 em 4096 elementos = 24570"))
    log.add(mv.sympy_equal(315 * 78, 24570, "315 ciclos completos * 78 + 0"))
    nz, wz, lz, cz = z3.Reals("n W L c")
    cbz = nz * (lz + cz)
    caz = (nz / wz) * (lz + wz * cz)
    log.add(mv.z3_prove(z3.Implies(z3.And(nz > 0, wz > 0, lz > 0, cz > 0), caz >= nz * lz / wz), "Z3: C_Axia >= teto nL/W"))
    log.add(mv.z3_prove(z3.Implies(z3.And(nz > 0, wz >= 1, lz > 0, cz > 0), cbz >= caz), "Z3: ganho >= 1"))
    log.add(mv.z3_prove(z3.Implies(z3.And(lz > 0, cz > 0, wz >= 1), wz * (lz + cz) <= wz * (lz + wz * cz)), "Z3: speedup <= W"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(4096) * z3.RealVal(105) == z3.RealVal(430080), z3.RealVal(1024) * z3.RealVal(120) == z3.RealVal(122880), z3.RealVal(7) * z3.RealVal(122880) == z3.RealVal(2) * z3.RealVal(430080)), "Z3: contadores exatos e razao 3.5"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
