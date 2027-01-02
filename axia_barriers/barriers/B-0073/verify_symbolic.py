#!/usr/bin/env python3
"""B-0073 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0073:L2_symbolic")
    P, Ps, R, tau, V, alpha, Iref, E0, Ntasks, r, d = sp.symbols("P Ps R tau V alpha Iref E0 N r d", positive=True)
    t_star = tau * sp.log(P / (P - Ps))
    t_base = t_star + (Ntasks - r * t_star) * P / (r * Ps)
    log.add(mv.sympy_equal(sp.simplify(t_base - (P * Ntasks / (r * Ps) + t_star * (1 - P / Ps))), 0, "t_base = P*N/(r*Ps) + t* (1 - P/Ps)"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(t_star, tau) - sp.log(P / (P - Ps))), 0, "dt*/dtau = ln(P/(P-Ps))"))
    log.add(mv.sympy_equal(sp.simplify(sp.diff(t_star, Ps) - tau / (P - Ps)), 0, "dt*/dPs = tau/(P-Ps)"))
    I_base = P / V
    I_axia = d * P / V
    f = lambda I: sp.exp(-alpha * (I - Iref))
    log.add(mv.sympy_equal(sp.simplify(f(I_axia) / f(I_base) - sp.exp(alpha * P * (1 - d) / V)), 0, "f_axia/f_base = exp(alpha*P*(1-d)/V)"))
    vals = {P: sp.Integer(8), Ps: sp.Integer(6), R: sp.Integer(10), tau: sp.Integer(400), V: sp.Rational(37, 10),
            alpha: sp.Rational(2, 5), Iref: sp.Integer(1), E0: sp.Integer(11000), Ntasks: sp.Integer(10000),
            r: sp.Integer(10), d: sp.Rational(7, 10)}
    ts_val = sp.simplify(t_star.subs(vals))
    log.add(mv.sympy_equal(ts_val, 400 * sp.log(4), "t* = 400 ln 4"))
    tb_val = sp.simplify(t_base.subs(vals))
    log.add(mv.sympy_equal(sp.simplify(tb_val - (sp.Rational(4000, 3) - sp.Rational(400, 3) * sp.log(4))), 0, "t_base = (4000 - 400 ln 4)/3"))
    fb = sp.simplify(f(I_base).subs(vals))
    fa = sp.simplify(f(I_axia).subs(vals))
    log.add(mv.sympy_equal(fb, sp.exp(-sp.Rational(86, 185)), "f_base = exp(-86/185)"))
    log.add(mv.sympy_equal(fa, sp.exp(-sp.Rational(38, 185)), "f_axia = exp(-38/185)"))
    log.add(mv.sympy_equal(sp.simplify(fa / fb), sp.exp(sp.Rational(48, 185)), "f_axia/f_base = exp(48/185)"))
    e_need = sp.simplify((Ntasks * P / r).subs(vals))
    log.add(mv.sympy_equal(e_need, 8000, "E_need = 8000 J"))
    usable_base = sp.simplify((E0 * f(I_base)).subs(vals))
    usable_axia = sp.simplify((E0 * f(I_axia)).subs(vals))
    log.add(mv.sympy_equal(usable_base, 11000 * sp.exp(-sp.Rational(86, 185)), "usable_base"))
    log.add(mv.sympy_equal(usable_axia, 11000 * sp.exp(-sp.Rational(38, 185)), "usable_axia"))
    if not (usable_base < e_need):
        raise mv.VerificationError("usable_base deveria ser < 8000")
    if not (usable_axia > e_need):
        raise mv.VerificationError("usable_axia deveria ser > 8000")
    log.add({"kind": "exact_inequality", "label": "usable_base < 8000 < usable_axia (exponenciais exatas)", "passed": True})
    t_ss_base = sp.simplify((sp.Rational(29815, 100) + P * R).subs(vals))
    t_ss_axia = sp.simplify((sp.Rational(29815, 100) + d * P * R).subs(vals))
    log.add(mv.sympy_equal(t_ss_base, sp.Rational(37815, 100), "T_ss_base = 378.15 K"))
    log.add(mv.sympy_equal(t_ss_axia, sp.Rational(35415, 100), "T_ss_axia = 354.15 K"))
    if not (t_ss_axia <= sp.Rational(35815, 100) < t_ss_base):
        raise mv.VerificationError("ordem termica invalida")
    log.add({"kind": "exact_inequality", "label": "T_ss_axia=354.15 <= T_max=358.15 < T_ss_base=378.15", "passed": True})
    L = z3.Real("L")
    tb_z = z3.RealVal(400) * L + (z3.RealVal(10000) - z3.RealVal(4000) * L) / z3.RealVal("7.5")
    log.add(mv.z3_prove(tb_z == z3.RealVal(4000) / z3.RealVal(3) - z3.RealVal(400) / z3.RealVal(3) * L, "Z3: t_base = 4000/3 - (400/3) ln 4"))
    log.add(mv.z3_prove(z3.And(z3.RealVal(35415) <= z3.RealVal(35815), z3.RealVal(35815) < z3.RealVal(37815), z3.RealVal(6910) < z3.RealVal(8000), z3.RealVal(8000) < z3.RealVal(8957)), "Z3: desigualdades racionais do cenario"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
