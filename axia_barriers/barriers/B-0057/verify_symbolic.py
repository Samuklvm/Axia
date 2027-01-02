#!/usr/bin/env python3
"""B-0057 L2 — symbolic proof (SymPy + Z3): ASPM / L1 substate wake latency."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0057:L2_symbolic")
    S, Lw, B, alpha = sp.symbols("S Lw B alpha", positive=True)
    e = sp.Symbol("e", nonnegative=True)  # N = 1 + e
    N = 1 + e
    t_un = N * (Lw + S / B)
    t_bat = Lw + N * S / B

    log.add(mv.sympy_equal(t_un - t_bat, e * Lw, "t_un - t_bat = (N-1)*Lw"))
    log.add(mv.sympy_ge_zero(t_un - t_bat, "t_un >= t_bat para N>=1"))
    log.add(mv.sympy_equal(t_un / t_bat - 1, e * Lw / t_bat, "ganho - 1 = (N-1)Lw/t_bat"))
    log.add(mv.sympy_equal(t_un, N * Lw + N * S / B, "t_un expandido"))
    log.add(mv.sympy_equal(t_bat, Lw + N * S / B, "t_bat expandido"))

    k = sp.Symbol("k", positive=True)
    over_k = Lw / (Lw + k * S / B)
    log.add(mv.sympy_equal(over_k, Lw * B / (Lw * B + k * S), "overhead = Lw*B/(Lw*B+k*S)"))
    log.add(mv.sympy_equal(
        over_k - alpha,
        ((1 - alpha) * Lw * B - alpha * k * S) / (Lw * B + k * S),
        "overhead - alpha = ((1-alpha)LwB - alpha k S)/(LwB+kS)",
    ))
    s_min = (1 - alpha) / alpha * Lw * B
    r = sp.Symbol("r", positive=True)  # alpha = 1/(1+r) em (0,1)
    log.add(mv.sympy_positive(sp.diff(s_min, Lw).subs(alpha, 1 / (1 + r)), "S_min cresce com Lw"))
    log.add(mv.sympy_positive(sp.diff(s_min, B).subs(alpha, 1 / (1 + r)), "S_min cresce com B"))
    log.add(mv.sympy_positive(sp.diff(over_k, k) * (-1), "overhead decresce com k"))

    # Cenario: Lw=64us, B=8e9, S=8192, N=1024, alpha=1/10.
    vals = {Lw: sp.Rational(64, 10**6), B: sp.Integer(8) * 10**9, S: sp.Integer(8192),
            alpha: sp.Rational(1, 10), e: sp.Integer(1023)}
    tu0 = sp.simplify(t_un.subs(vals))
    tb0 = sp.simplify(t_bat.subs(vals))
    sm0 = sp.simplify(s_min.subs(vals))
    log.add(mv.sympy_equal(tu0, sp.Rational(66584576, 10**9), "t_un = 66.584576 ms"))
    log.add(mv.sympy_equal(tb0, sp.Rational(1112576, 10**9), "t_bat = 1.112576 ms"))
    log.add(mv.sympy_equal(sm0, sp.Integer(4608000), "S_min = 4.608.000 B"))
    ns_min = sp.ceiling(sm0 / 8192)
    log.add(mv.sympy_equal(ns_min, sp.Integer(563), "ceil(4608000/8192) = 563"))
    over_min = sp.simplify((over_k.subs({Lw: vals[Lw], B: vals[B], S: vals[S], alpha: vals[alpha]})).subs(k, 563))
    over_562 = sp.simplify((over_k.subs({Lw: vals[Lw], B: vals[B], S: vals[S], alpha: vals[alpha]})).subs(k, 562))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 10) - over_min, "overhead(563) <= 1/10"))
    log.add(mv.sympy_ge_zero(over_562 - sp.Rational(1, 10), "overhead(562) > 1/10"))
    log.add(mv.sympy_equal(sp.simplify(tu0 - tb0), sp.Rational(65472, 10**6), "t_un - t_bat = 65.472 ms = 1023*64us"))
    log.add(mv.sympy_ge_zero(sp.simplify(tu0 / tb0) - 59, "ganho > 59x"))
    log.add(mv.sympy_ge_zero(sp.Integer(60) - sp.simplify(tu0 / tb0), "ganho < 60x"))

    # Z3: limiar inteiro k>=563 e desigualdades lineares.
    Lz = z3.RealVal(64) / z3.RealVal(10**6)
    Bz = z3.RealVal(8) * z3.RealVal(10**9)
    Sz = z3.RealVal(8192)
    kz = z3.Int("k")
    log.add(mv.z3_prove(
        z3.Implies(kz >= 1, (z3.RealVal(9) * Lz * Bz <= z3.ToReal(kz) * Sz) == (kz >= 563)),
        "Z3: overhead(k)<=10% <==> k>=563",
    ))
    Nz = z3.Int("Nz")
    log.add(mv.z3_prove(
        z3.Implies(Nz >= 2, z3.ToReal(Nz) * (Lz + Sz / Bz) > Lz + z3.ToReal(Nz) * Sz / Bz),
        "Z3: N>=2 => t_un > t_bat (lote unico vence)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(Nz == 1, z3.ToReal(Nz) * (Lz + Sz / Bz) == Lz + z3.ToReal(Nz) * Sz / Bz),
        "Z3: N=1 nao ha ganho",
    ))
    k1, k2 = z3.Ints("k1 k2")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(k1 >= 1, k2 >= k1), k1 * Sz / Bz <= k2 * Sz / Bz),
        "Z3: payload k*S/B cresce com k",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
