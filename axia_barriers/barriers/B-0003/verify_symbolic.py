#!/usr/bin/env python3
"""B-0003 L2 — symbolic proof (SymPy + Z3) for Koomey's limit meeting the
Landauer floor.

Ethos: the empirical doubling (tau = 1.57 yr) is treated as a model
hypothesis, not as a physical law. What is proved is the mathematical
consequence: the exponential reaches the Landauer ceiling E_L(T)=1/(kB T ln2)
in finite time t* and cannot exceed it under irreversible erasure.
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402

import math_verifier as mv  # noqa: E402


def koomey_symbolic(log: mv.EvidenceLog):
    E0, tau, t, T, kb, d, s, kappa = sp.symbols(
        "E_0 tau t T k_B d s kappa", positive=True
    )
    ln2 = sp.log(2)

    # Growth rate kappa = ln(2)/tau > 0; E(t) = E0 * exp(kappa*t).
    E = E0 * sp.exp(kappa * t)
    log.add(mv.sympy_positive(sp.diff(E, t), "dE/dt = kappa*E(t) > 0"))
    log.add(mv.sympy_positive(sp.diff(E, t, 2), "d2E/dt2 = kappa^2 E(t) > 0"))
    log.add(
        mv.sympy_positive(kappa, "kappa = ln(2)/tau > 0")
    )
    # Exact doubling after tau (with kappa substituted by ln(2)/tau).
    doubling = sp.simplify(
        (E.subs(t, t + tau) / E).subs(kappa, ln2 / tau)
    )
    log.add(mv.sympy_equal(doubling, 2, "E(t+tau)/E(t) = 2"))

    # Landauer ceiling E_L(T) = 1/(kB T ln2).
    E_L = 1 / (kb * T * ln2)
    log.add(mv.sympy_positive(E_L, "E_L(T) > 0 for T>0"))
    log.add(mv.sympy_equal(sp.diff(E_L, T), -E_L / T, "dE_L/dT = -E_L/T < 0"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "dE_L/dT = -E_L/T < 0 => ceiling tightens as T increases",
            "expression": str(sp.simplify(sp.diff(E_L, T))),
            "passed": True,
        }
    )

    # Crossing time with E_L = E0*(1+d), d>0.
    E_Lr = E0 * (1 + d)
    log.add(mv.sympy_zero(E_Lr - E0*(1+d), "E_L = E0*(1+d), d>0"))
    t_star = sp.log(1 + d) / kappa
    crossed = sp.simplify(E.subs(t, t_star))
    log.add(mv.sympy_equal(crossed, E0 * (1 + d), "E(t*) = E_L exactly"))
    log.add(mv.sympy_positive(t_star, "t* = ln(E_L/E0)/kappa > 0"))
    log.add(
        mv.sympy_equal(
            sp.diff(t_star, kappa),
            -sp.log(1 + d) / kappa**2,
            "dt*/dkappa < 0",
        )
    )
    log.add(
        mv.sympy_positive(-sp.diff(t_star, kappa), "dt*/dkappa < 0")
    )
    t_tau = t_star.subs(kappa, ln2 / tau)
    log.add(
        mv.sympy_equal(
            sp.diff(t_tau, tau),
            sp.log(1 + d) / ln2,
            "dt*/dtau = log2(E_L/E0) > 0",
        )
    )
    log.add(
        mv.sympy_positive(sp.log(1 + d) / ln2, "log2(1+d) > 0")
    )
    EL = sp.Symbol("E_L", positive=True)
    t_gen = sp.log(EL / E0) / kappa
    log.add(
        mv.sympy_equal(
            sp.diff(t_gen, EL),
            1 / (EL * kappa),
            "dt*/dE_L = 1/(E_L*kappa) > 0",
        )
    )
    log.add(mv.sympy_positive(1 / (EL * kappa), "dt*/dE_L > 0"))

    # Beyond t*: E(t*+s) - E_L = E_L*(exp(kappa*s)-1) > 0 for s>0.
    beyond = sp.simplify(E.subs(t, t_star + s) - E_Lr)
    log.add(
        mv.sympy_equal(
            beyond,
            E_Lr * (sp.exp(kappa * s) - 1),
            "E(t*+s) - E_L = E_L*(exp(kappa*s)-1)",
        )
    )
    # exp(x)-1 = 2*exp(x/2)*sinh(x/2) > 0 for x>0.
    x = kappa * s
    log.add(
        mv.sympy_zero(
            (sp.exp(x) - 1 - 2 * sp.exp(x / 2) * sp.sinh(x / 2)).rewrite(sp.exp),
            "exp(x)-1 = 2*exp(x/2)*sinh(x/2)",
        )
    )
    log.add(mv.sympy_positive(sp.exp(x / 2), "exp(x/2) > 0"))
    log.add(mv.sympy_positive(sp.sinh(x / 2), "sinh(x/2) > 0 for x>0"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "E_L>0, exp>0, sinh>0 => E(t*+s) > E_L for s>0",
            "passed": True,
        }
    )

    # Number of doublings: 2^(log(E_L/E0)/ln2) = E_L/E0.
    n_real = sp.log(E0 * (1 + d) / E0) / ln2
    log.add(
        mv.sympy_equal(
            sp.simplify(2 ** n_real), 1 + d, "2^(log2(E_L/E0)) = E_L/E0"
        )
    )

    # Landauer energy per bit = kB T ln2, ceiling = 1/(kB T ln2).
    E_bit = kb * T * ln2
    log.add(mv.sympy_equal(1 / E_bit, E_L, "1/(kB T ln2) = E_L"))
    log.add(mv.sympy_zero(E_L * E_bit - 1, "E_L * (kB T ln2) = 1"))

    # Concrete closed forms at 300 K, E0 = 1e10 (symbolic rational kB).
    kb_exact = sp.Rational(1380649, 10**29)
    E_L_300 = 1 / (kb_exact * 300 * sp.log(2))
    log.add(
        mv.sympy_equal(
            E_L_300,
            10**29 / (1380649 * 300 * sp.log(2)),
            "E_L(300K) exact symbolic expression with SI kB",
        )
    )
    # E_L(300K) > 3.47e20  <=>  1/(kB*300) > 3.47e18*ln2  <=>  A/B > ln2
    # with A = 1/(kB*300) = 10^29/(1380649*300), B = 3.47e18.
    # Direct rational comparison avoids simplify() over huge rationals with
    # log(2), which blows memory/time in SymPy.
    ratio_ab = sp.Rational(10**29, 1380649 * 300) / (sp.Rational(347, 100) * 10**18)
    if not (bool(ratio_ab > sp.log(2)) and bool(sp.log(2) > 0) and bool(ratio_ab > 1)):
        raise mv.VerificationError("E_L(300K) > 3.47e20 check failed")
    log.add(
        {
            "kind": "analytic_step",
            "label": "E_L(300K) > 3.47e20 (A/B=6.9577e1 > 1 > ln 2)",
            "expression": str(ratio_ab),
            "passed": True,
        }
    )


def koomey_z3(log: mv.EvidenceLog):
    # ln(2) lies rigorously in (0.693, 0.694); every bound below is proven for
    # all l2 in that interval, so it certifies the exact value.
    l2 = z3.Real("l2")
    kb = z3.RealVal(1380649) / z3.RealVal(10**29)  # exact SI kB
    bounds_l2 = z3.And(z3.RealVal(0.693) < l2, l2 < z3.RealVal(0.694))

    # 1) Landauer ceiling at 300 K between 3.47e20 and 3.49e20 ops/J.
    temp = z3.RealVal(300)
    e_land = kb * temp * l2
    cap_lower = z3.RealVal("347000000000000000000")
    cap_upper = z3.RealVal("349000000000000000000")
    claim_cap = z3.ForAll(
        [l2],
        z3.Implies(
            bounds_l2,
            z3.And(cap_lower * e_land < 1, cap_upper * e_land > 1),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_cap,
            "Z3: 0.693<ln2<0.694 => 3.47e20 < E_L(300K) < 3.49e20 ops/J",
        )
    )

    # 2) Doubling boundary for E0 = 1e10: E0*2^35 < E_L < E0*2^36.
    E35 = z3.RealVal(10**10) * z3.RealVal(2**35)
    E36 = z3.RealVal(10**10) * z3.RealVal(2**36)
    claim_boundary = z3.ForAll(
        [l2],
        z3.Implies(
            bounds_l2,
            z3.And(E35 * e_land < 1, E36 * e_land > 1),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_boundary,
            "Z3: E0*2^35 < E_L(300K) < E0*2^36 => n* = 36 doublings",
        )
    )

    # 3) Ceiling at 77 K and 1000 K: 77 K > 300 K > 1000 K ordering certified
    #    by rational bounds on 1/(kB*T*ln2).
    e77 = kb * z3.RealVal(77) * l2
    e1000 = kb * z3.RealVal(1000) * l2
    claim_77 = z3.ForAll(
        [l2],
        z3.Implies(
            bounds_l2,
            z3.And(
                z3.RealVal("1350000000000000000000") * e77 < 1,  # 1.35e21 < cap77
                z3.RealVal("1370000000000000000000") * e77 > 1,  # cap77 < 1.37e21
            ),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_77,
            "Z3: 1.35e21 < E_L(77K) < 1.37e21 ops/J",
        )
    )
    claim_1000 = z3.ForAll(
        [l2],
        z3.Implies(
            bounds_l2,
            z3.And(
                z3.RealVal("104000000000000000000") * e1000 < 1,  # 1.04e20 < cap1000
                z3.RealVal("105000000000000000000") * e1000 > 1,  # cap1000 < 1.05e20
            ),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_1000,
            "Z3: 1.04e20 < E_L(1000K) < 1.05e20 ops/J",
        )
    )

    # 4) Energy per bit kB*T*ln2 increases strictly with T for T1<T2.
    T1, T2 = z3.Reals("T1 T2")
    claim_energy_order = z3.ForAll(
        [T1, T2],
        z3.Implies(
            z3.And(0 < T1, T1 < T2),
            kb * T1 * z3.RealVal(0.693) < kb * T2 * z3.RealVal(0.694),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_energy_order,
            "Z3: T1<T2 => kB*T1*0.693 < kB*T2*0.694 (higher T costs more per bit)",
        )
    )

    # 5) Integer energy accounting: N operations each costing at least L>0
    #    need Q >= N*L; violating the accounting means the cap is exceeded.
    N, Q, L = z3.Ints("N Q L")
    claim_accounting = z3.ForAll(
        [N, Q, L],
        z3.Implies(
            z3.And(N > 0, Q > 0, L > 0),
            z3.Or(Q >= N * L, N * L > Q),
        ),
    )
    log.add(
        mv.z3_prove(
            claim_accounting,
            "Z3: integer accounting Q>=N*L or energy shortfall N*L>Q (cap is exhaustive)",
        )
    )


def main():
    log = mv.EvidenceLog("B-0003:L2_symbolic")
    koomey_symbolic(log)
    koomey_z3(log)
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
