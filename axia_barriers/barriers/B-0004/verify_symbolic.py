#!/usr/bin/env python3
"""B-0004 L2 — symbolic proof (SymPy + Z3) for the Von Neumann memory wall."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0004:L2_symbolic")
    F, B, w, q = sp.symbols("F B w q", positive=True)
    K = sp.Symbol("K", positive=True)
    I = q * K / w
    P = sp.Min(F, B * I)
    # Linearity of arithmetic intensity and monotonicity in K.
    log.add(mv.sympy_equal(I.subs(K, 2) - I.subs(K, 1), q / w, "I(K+1)-I(K) = q/w"))
    log.add(mv.sympy_positive(sp.diff(I, K), "dI/dK = q/w > 0"))
    log.add(mv.sympy_equal(B * I - F, B * q / w * (K - F * w / (B * q)), "cruzamento em K* = Fw/(Bq)"))
    # Scenario values.
    vals = {F: sp.Integer(100) * 10**9, B: sp.Integer(25) * 10**9, w: sp.Integer(8), q: sp.Integer(2)}
    I_star = sp.simplify((F / B).subs(vals))
    K_star = sp.simplify((F * w / (B * q)).subs(vals))
    log.add(mv.sympy_equal(I_star, sp.Integer(4), "I* = 4 FLOP/B"))
    log.add(mv.sympy_equal(K_star, sp.Integer(16), "K* = 16"))
    log.add(mv.sympy_equal(P.subs(vals).subs(K, 1), sp.Rational(25, 4) * 10**9, "P(1) = 6.25e9"))
    log.add(mv.sympy_equal(P.subs(vals).subs(K, 16), sp.Integer(100) * 10**9, "P(16) = 100e9"))
    log.add(mv.sympy_equal(P.subs(vals).subs(K, 16) / P.subs(vals).subs(K, 1), sp.Integer(16), "ganho 16x"))
    # Min bound can never be exceeded: Z3 piecewise inequality.
    Fz, Bz, Kz, wz = z3.Reals("Fz Bz Kz wz")
    qz = z3.RealVal(2)
    pz = z3.If(Fz <= Bz * qz * Kz / wz, Fz, Bz * qz * Kz / wz)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Fz > 0, Bz > 0, Kz > 0, wz > 0), z3.And(pz <= Fz, pz <= Bz * qz * Kz / wz)),
        "Z3: P=min(F,B*q*K/w) <= F e <= B*I",
    ))
    # Little's law concurrency for scenario.
    L, W = sp.Rational(80, 10**9), sp.Integer(64)
    N_exact = sp.simplify((B * L / W).subs(vals))
    log.add(mv.sympy_equal(N_exact, sp.Rational(125, 4), "N = 31.25"))
    log.add(mv.sympy_ge_zero(N_exact - 31, "31 nao basta"))
    log.add(mv.sympy_ge_zero(32 - N_exact, "32 basta"))

    # Z3: no integer K < 16 reaches F under the scenario; K=16 does.
    kz = z3.Int("k")
    Fz, Bz = 100 * 10**9, 25 * 10**9
    I0_num, I0_den = 2, 8  # q/w
    claim = z3.Implies(
        z3.And(kz >= 1, z3.RealVal(Bz) * z3.RealVal(I0_num) * kz / z3.RealVal(I0_den) >= z3.RealVal(Fz)),
        kz >= 16,
    )
    log.add(mv.z3_prove(claim, "Z3: B*I(K) >= F => K >= 16"))
    log.add(mv.z3_prove(
        z3.RealVal(Bz) * z3.RealVal(I0_num) * 16 / z3.RealVal(I0_den) == z3.RealVal(Fz),
        "Z3: K=16 atinge exatamente F",
    ))
    # Little's law in Z3 integer lines: 31*64/80ns < B < 32*64/80ns.
    lines = z3.Int("lines")
    lat_ns = z3.RealVal(8) / z3.RealVal(100000000)
    good = z3.Implies(
        z3.And(lines >= 1, z3.ToReal(lines) * z3.RealVal(64) / lat_ns >= z3.RealVal(Bz)),
        lines >= 32,
    )
    log.add(mv.z3_prove(good, "Z3: saturar B exige >= 32 linhas em voo"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
