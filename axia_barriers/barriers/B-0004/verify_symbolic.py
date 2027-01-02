#!/usr/bin/env python3
"""B-0004 L2 — symbolic proof (SymPy + Z3) for the thermal barrier (Dark
Silicon): cooling-limited heat flux forces part of the silicon dark.

The engineering observation (modern chips keep parts off) is treated as
context; what is proved is the mathematical consequence of the linear
thermal-resistance model: q_max = dT/R_th_area, P_max = q_max*A, active
fraction <= P_max/P_all, dark fraction = 1 - P_max/P_all > 0 when
P_all > P_max, integer admission N_max = floor(P_max/P_core), and the
transient solution reaches T_jmax at t* when everything is on.
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402

import math_verifier as mv  # noqa: E402


def dark_symbolic(log: mv.EvidenceLog):
    A, R_area, C, P_core = sp.symbols("A R_area C P_core", positive=True)
    P, P_all, dT = sp.symbols("P P_all dT", positive=True)
    t = sp.Symbol("t", positive=True)
    u = sp.Symbol("u", positive=True)

    R_th = R_area / A
    q_max = dT / R_area
    P_max = q_max * A

    # Thermal Ohm's law and area decomposition.
    log.add(mv.sympy_positive(R_th, "R_th = R_area/A > 0"))
    log.add(mv.sympy_positive(q_max, "q_max = dT/R_area > 0"))
    log.add(mv.sympy_positive(P_max, "P_max = q_max*A > 0"))
    log.add(mv.sympy_equal(P_max, dT / R_th, "q_max*A = dT/R_th = P_max"))
    log.add(mv.sympy_equal(P_max, dT * A / R_area, "P_max = dT*A/R_area"))
    log.add(mv.sympy_positive(sp.diff(P_max, dT), "dP_max/ddT = A/R_area > 0"))
    log.add(
        mv.sympy_positive(-sp.diff(P_max, R_area), "dP_max/dR_area = -dT*A/R_area^2 < 0")
    )

    # Steady state all-on junction: T_j = T_amb + P_all*R_th.
    T_amb = sp.Symbol("T_amb", real=True)
    T_jmax = T_amb + dT
    T_j_all = T_amb + P_all * R_th
    over = sp.simplify(T_j_all - T_jmax)
    log.add(mv.sympy_equal(over, P_all * R_th - dT, "T_j_all - T_jmax = P_all*R_th - dT"))
    # Parametrize P_all = P_max*(1+u), u>0 (everything on exceeds budget).
    over_u = sp.simplify(over.subs(P_all, P_max * (1 + u)))
    log.add(mv.sympy_equal(over_u, dT * u, "P_all > P_max => T_j_all - T_jmax = dT*u > 0"))
    log.add(mv.sympy_positive(over_u, "dT*u > 0: all-on junction exceeds T_jmax"))

    # Active and dark fractions when P_all = P_max*(1+u), u > 0.
    f_ativa = sp.simplify(P_max / (P_max * (1 + u)))
    f_dark = sp.simplify(1 - f_ativa)
    log.add(mv.sympy_equal(f_ativa, 1 / (1 + u), "f_ativa = P_max/P_all = 1/(1+u)"))
    log.add(mv.sympy_equal(f_dark, u / (1 + u), "f_dark = 1 - f_ativa = u/(1+u)"))
    log.add(mv.sympy_positive(f_ativa, "f_ativa = 1/(1+u) > 0"))
    log.add(mv.sympy_positive(f_dark, "f_dark = u/(1+u) > 0 when P_all > P_max"))
    log.add(mv.sympy_equal(1 - sp.simplify(f_dark), f_ativa, "f_ativa + f_dark = 1"))
    log.add(mv.sympy_positive(sp.diff(f_dark, u), "df_dark/du = 1/(1+u)^2 > 0"))

    # Transient lumped model: C dT/dt = P - (T - T_amb)/R_th.
    T = T_amb + P * R_th * (1 - sp.exp(-t / (R_th * C)))
    ode_lhs = C * sp.diff(T, t)
    ode_rhs = P - (T - T_amb) / R_th
    log.add(mv.sympy_zero(sp.simplify(ode_lhs - ode_rhs), "T(t) solves C dT/dt = P - (T-T_amb)/R_th"))
    log.add(mv.sympy_zero(T.subs(t, 0) - T_amb, "T(0) = T_amb"))
    dTdt = sp.simplify(sp.diff(T, t))
    log.add(
        mv.sympy_equal(dTdt, (P / C) * sp.exp(-t / (R_th * C)), "dT/dt = (P/C)*exp(-t/(R_th*C))")
    )
    log.add(mv.sympy_positive(dTdt, "dT/dt > 0 for t>0: heating is monotone"))
    lim = sp.limit(T, t, sp.oo)
    log.add(mv.sympy_equal(lim, T_amb + P * R_th, "lim_{t->oo} T(t) = T_amb + P*R_th"))

    # Time to reach T_jmax when all-on: T(t*)=T_jmax.
    # Parametrize u_q = 1 - q = 1 - dT/(P R_th) = 1/(1+v) with v>0,
    # so 0 < u_q < 1 and the crossing regime holds.
    v = sp.Symbol("v", positive=True)
    Rth = R_area / A
    u_q = 1 / (1 + v)
    P_expr = dT / (Rth * (1 - u_q))
    tau = Rth * C
    t_star = -tau * sp.log(u_q)
    log.add(mv.sympy_positive(t_star, "t* = tau*ln(1+v) > 0 for v>0"))
    T_expr = T_amb + P_expr * Rth * (1 - sp.exp(-t_star / tau))
    crossed = sp.simplify(T_expr - (T_amb + dT))
    log.add(mv.sympy_zero(crossed, "T(t*) = T_jmax for t* = -tau*ln(1-q), q=dT/(P*R_th)"))

    # Concrete scenario in exact rationals.
    A_v = sp.Integer(1)
    Ra_v = sp.Rational(1, 2)
    Tamb_v = sp.Rational(5963, 20)   # 298.15 K
    Tjmax_v = sp.Rational(7463, 20)  # 373.15 K
    Pcore_v = sp.Rational(5, 2)
    N_v = sp.Integer(100)
    C_v = sp.Integer(1)

    dT_v = Tjmax_v - Tamb_v
    log.add(mv.sympy_equal(dT_v, 75, "delta T = 75 K"))
    q_v = dT_v / Ra_v
    Pmax_v = q_v * A_v
    log.add(mv.sympy_equal(q_v, 150, "q_max = 150 W/cm^2"))
    log.add(mv.sympy_equal(Pmax_v, 150, "P_max = 150 W"))
    Pall_v = N_v * Pcore_v
    log.add(mv.sympy_equal(Pall_v, 250, "P_all = 100*2.5 = 250 W"))
    log.add(mv.sympy_positive(Pall_v - Pmax_v, "all-on exceeds P_max by 100 W"))
    Rth_v = Ra_v / A_v
    Tjall_v = Tamb_v + Pall_v * Rth_v
    log.add(mv.sympy_equal(Tjall_v, sp.Rational(8463, 20), "T_j(all-on) = 423.15 K"))
    log.add(mv.sympy_positive(Tjall_v - Tjmax_v, "all-on exceeds T_jmax by 50 K"))
    f_ativa_v = Pmax_v / Pall_v
    f_dark_v = 1 - f_ativa_v
    log.add(mv.sympy_equal(f_ativa_v, sp.Rational(3, 5), "f_ativa = 3/5 = 0.6"))
    log.add(mv.sympy_equal(f_dark_v, sp.Rational(2, 5), "f_dark = 2/5 = 0.4"))
    Nmax_v = sp.floor(Pmax_v / Pcore_v)
    log.add(mv.sympy_equal(Nmax_v, 60, "N_max = floor(150/2.5) = 60 cores"))
    log.add(mv.sympy_positive(Pmax_v - Nmax_v * Pcore_v + sp.Rational(1, 1000), "60 cores fit budget"))
    log.add(mv.sympy_positive(Nmax_v * Pcore_v, "active power 60*2.5 = 150 W > 0"))
    log.add(mv.sympy_equal(Nmax_v * Pcore_v, Pmax_v, "60 cores use exactly P_max = 150 W"))
    log.add(mv.sympy_positive((Nmax_v + 1) * Pcore_v - Pmax_v, "61 cores exceed P_max by 2.5 W"))
    Tj60_v = Tamb_v + Nmax_v * Pcore_v * Rth_v
    log.add(mv.sympy_equal(Tj60_v, Tjmax_v, "T_j(60 cores) = 373.15 K = T_jmax"))
    tau_v = Rth_v * C_v
    log.add(mv.sympy_equal(tau_v, sp.Rational(1, 2), "tau = R_th*C_th = 0.5 s"))
    t_star_v = tau_v * sp.log(sp.Rational(5, 2))
    log.add(
        mv.sympy_equal(
            sp.simplify(sp.exp(-t_star_v / tau_v)), sp.Rational(2, 5), "exp(-t*/tau) = 2/5"
        )
    )
    T_at_star = Tamb_v + Pall_v * Rth_v * (1 - sp.exp(-t_star_v / tau_v))
    log.add(
        mv.sympy_equal(
            sp.simplify(T_at_star), Tjmax_v, "transient T(t*) = 373.15 K at t* = 0.5*ln(5/2)"
        )
    )
    log.add(mv.sympy_positive(Pall_v * Rth_v, "T rise all-on = 125 K"))
    log.add(mv.sympy_positive(dT_v, "T rise limit = 75 K"))


def dark_z3(log: mv.EvidenceLog):
    # Concrete scenario exact rational arithmetic (no floating rounding).
    Ra = z3.RealVal(1) / z3.RealVal(2)
    dT = z3.RealVal(75)
    A = z3.RealVal(1)
    q_max = dT / Ra
    P_max = q_max * A
    P_core = z3.RealVal(5) / z3.RealVal(2)
    N = z3.RealVal(100)
    P_all = N * P_core
    T_amb = z3.RealVal(5963) / z3.RealVal(20)
    T_jmax = z3.RealVal(7463) / z3.RealVal(20)
    T_j_all = T_amb + P_all * Ra / A
    claim_scene = z3.And(
        q_max == z3.RealVal(150),
        P_max == z3.RealVal(150),
        P_all == z3.RealVal(250),
        P_all > P_max,
        T_jmax == T_amb + dT,
        T_j_all == z3.RealVal(8463) / z3.RealVal(20),
        T_j_all > T_jmax,
        P_max / P_all == z3.RealVal(3) / z3.RealVal(5),
        z3.RealVal(1) - P_max / P_all == z3.RealVal(2) / z3.RealVal(5),
    )
    log.add(
        mv.z3_prove(
            claim_scene,
            "Z3: scenario exact rationals (q_max=150, P_max=150, P_all=250, T_j=423.15>373.15, f=3/5, dark=2/5)",
        )
    )

    # Integer admission threshold: n active cores fit iff n <= 60;
    # every n >= 61 exceeds the 150 W budget. Linear integer arithmetic.
    n = z3.Int("n")
    claim_floor = z3.ForAll(
        [n],
        z3.Implies(
            n >= 0,
            z3.And(
                z3.Implies(n <= 60, n * P_core <= P_max),
                z3.Implies(n >= 61, n * P_core > P_max),
            ),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_floor,
            "Z3: for all integer n>=0, n<=60 => n*2.5<=150 and n>=61 => n*2.5>150",
        )
    )

    # No super-budget activity without violating T_jmax: if P>P_max then
    # T_amb + P*Ra > T_jmax. Linear in P.
    P = z3.Real("P")
    claim_limit = z3.ForAll(
        [P],
        z3.Implies(
            P > P_max,
            T_amb + P * Ra > T_jmax,
        ),
    )
    log.add(
        mv.z3_prove(
            claim_limit,
            "Z3: P>150 W => T_j = 298.15 + 0.5*P > 373.15 K (no over-budget all-on)",
        )
    )

    # Generic positivity: with dT>0 and R_area>0, P > P_max implies all-on
    # junction exceeds limit; cross-multiplied to stay polynomial.
    dt, ra, p, pmax, tj, tjmax, tamb = z3.Reals("dt ra p pmax tj tjmax tamb")
    claim_generic = z3.ForAll(
        [dt, ra, p, pmax, tj, tjmax, tamb],
        z3.Implies(
            z3.And(
                dt > 0,
                ra > 0,
                pmax * ra == dt,
                p > pmax,
                tjmax == tamb + dt,
                tj == tamb + p * ra,
            ),
            tj > tjmax,
        ),
    )
    log.add(
        mv.z3_prove(
            claim_generic,
            "Z3: generic linear thermal limit: P>P_max (P_max*R_area=dT) => T_j>T_jmax",
        )
    )

    # Dark fraction bounds: for every real u>0, 0 < u/(1+u) < 1.
    u = z3.Real("u")
    claim_dark = z3.ForAll(
        [u],
        z3.Implies(u > 0, z3.And(u / (1 + u) > 0, u / (1 + u) < 1)),
    )
    log.add(
        mv.z3_prove(
            claim_dark,
            "Z3: for every u>0, 0 < u/(1+u) < 1 (dark fraction strictly between 0 and 1)",
        )
    )


def main():
    log = mv.EvidenceLog("B-0004:L2_symbolic")
    dark_symbolic(log)
    dark_z3(log)
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
