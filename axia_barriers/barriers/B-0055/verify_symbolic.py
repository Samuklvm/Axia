#!/usr/bin/env python3
"""B-0055 L2 — symbolic proof (SymPy + Z3) for minifilter / real-time AV I/O tax."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0055:L2_symbolic")
    N, U, p, cc, native = sp.symbols("N U p cc native", positive=True)
    O_base = N * p / 1000
    O_ax = (U * p + (N - U) * cc) / 1000
    log.add(mv.sympy_equal(sp.simplify(O_base - O_ax), (N - U) * (p - cc) / 1000, "O_base - O_axia = (N-U)*(p-cc)/1000"))
    d, q = sp.symbols("d q", positive=True)
    diff = ((N - U) * (p - cc) / 1000).subs({p: cc + d, N: U + q})
    log.add(mv.sympy_positive(sp.simplify(diff), "se p>cc e N>U, a reducao e estritamente positiva"))
    log.add(mv.sympy_equal(sp.simplify(O_base.subs({N: 5000, p: sp.Rational(1355, 3)})), sp.Rational(6775, 3), "O_base = 6775/3"))
    log.add(mv.sympy_positive(sp.simplify((O_ax).subs({U: 1000, N: 5000, p: sp.Rational(1355, 3), cc: 5})), "O_axia > 0: 1000 unicos ainda varridos"))
    log.add(mv.sympy_equal(sp.simplify((U * p / 1000).subs({U: 1000, p: sp.Rational(1355, 3)})), sp.Rational(1355, 3), "parte varrida = 1355/3 ms"))
    log.add(mv.sympy_equal(sp.simplify(((N - U) * cc / 1000).subs({N: 5000, U: 1000, cc: 5})), 20, "parte cache = 20 ms"))
    log.add(mv.sympy_equal(sp.Integer(5000 - 1000), 4000, "4000 acertos de cache"))
    hit = sp.Integer(4000) / 5000
    log.add(mv.sympy_equal(hit, sp.Rational(4, 5), "H = 4/5 = 0.8"))
    log.add(mv.sympy_positive(1 - hit, "20% dos acessos ainda sao unicos"))
    log.add(mv.sympy_equal(sp.simplify((O_base / O_ax).subs({N: 5000, U: 1000, p: sp.Rational(1355, 3), cc: 5})), sp.Rational(1355, 283), "R_O = 1355/283 = 4.787985..."))
    log.add(mv.sympy_equal(sp.simplify(O_ax.subs({N: 5000, U: 1000, p: sp.Rational(1355, 3), cc: 5})), sp.Rational(1415, 3), "O_axia = 1415/3 ms"))

    # Scenario exact values.
    cb = sp.Integer(35)
    scan = sp.Rational(1, 2) / 1200 * 10 ** 6
    per = cb + scan
    log.add(mv.sympy_equal(per, sp.Rational(1355, 3), "por arquivo unico = 1355/3 = 451.6667 us"))
    disk = sp.Integer(5000) * sp.Rational(1, 2) / 3000 * 1000
    opens = sp.Integer(5000) * 10 / 1000
    log.add(mv.sympy_equal(disk, sp.Rational(2500, 3), "disco = 2500/3 ms"))
    log.add(mv.sympy_equal(opens, 50, "aberturas = 50 ms"))
    nat = disk + opens
    log.add(mv.sympy_equal(nat, sp.Rational(2650, 3), "T_nativo = 2650/3 ms"))
    ob = sp.Integer(5000) * per / 1000
    oa = sp.Integer(1000) * per / 1000 + sp.Integer(4000) * 5 / 1000
    log.add(mv.sympy_equal(ob, sp.Rational(6775, 3), "O_base = 6775/3 ms"))
    log.add(mv.sympy_equal(oa, sp.Rational(1415, 3), "O_axia = 1415/3 ms"))
    tb = nat + ob
    ta = nat + oa
    log.add(mv.sympy_equal(tb, sp.Rational(9425, 3), "T_base = 9425/3 = 3141.6667 ms"))
    log.add(mv.sympy_equal(ta, 1355, "T_axia = 1355 ms"))
    G = tb / ta
    log.add(mv.sympy_equal(G, sp.Rational(1885, 813), "G = 1885/813 = 2.318573..."))
    R = ob / oa
    log.add(mv.sympy_equal(R, sp.Rational(1355, 283), "R_O = 1355/283"))
    slow_b = tb / nat
    slow_a = ta / nat
    log.add(mv.sympy_equal(slow_b, sp.Rational(377, 106), "desaceleracao base = 377/106"))
    log.add(mv.sympy_equal(slow_a, sp.Rational(813, 530), "desaceleracao Axia = 813/530"))
    log.add(mv.sympy_positive(slow_b - slow_a, "desaceleracao cai de 3.5566x para 1.5340x"))
    log.add(mv.sympy_positive(G - 2, "G > 2"))
    log.add(mv.sympy_positive(R - 4, "R_O > 4"))
    log.add(mv.sympy_positive(tb - 3 * nat, "T_base > 3 * T_nativo"))
    log.add(mv.sympy_positive(sp.Rational(8, 5) * nat - ta, "T_axia < 1.6 * T_nativo"))
    log.add(mv.sympy_positive(oa, "imposto Axia > 0 (1000 unicos varridos)"))

    # Z3: ordering and scenario inequalities.
    Nz, Uz, pz, ccz, natz = z3.Reals("Nz Uz pz ccz natz")
    obz = Nz * pz / 1000
    oaz = (Uz * pz + (Nz - Uz) * ccz) / 1000
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Nz > Uz, Uz > 0, pz > ccz, ccz >= 0, natz > 0),
                   z3.And(oaz < obz, natz + oaz < natz + obz, oaz > 0)),
        "Z3: cache por hash reduz o imposto mas mantem O_axia > 0 se U>0 e p>0",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Uz > 0, pz > 0), Uz * pz / 1000 > 0),
        "Z3: parte varrida dos unicos e estritamente positiva",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(9425) / z3.RealVal(3) > z3.RealVal(3) * (z3.RealVal(2650) / z3.RealVal(3)),
            z3.RealVal(1355) < z3.RealVal(8) / z3.RealVal(5) * (z3.RealVal(2650) / z3.RealVal(3)),
            z3.RealVal(1885) / z3.RealVal(813) > z3.RealVal(2),
            z3.RealVal(1355) / z3.RealVal(283) > z3.RealVal(4),
            z3.RealVal(4) / z3.RealVal(5) == z3.RealVal(0.8),
        ),
        "Z3: 3141.67 > 3*883.33; 1355 < 1.6*883.33; G > 2; R_O > 4; hit 0.8",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
