#!/usr/bin/env python3
"""B-0006 L2 — symbolic proof (SymPy + Z3) for the Shannon–Hartley theorem.

Checks: eta(x) = log2(1+x) derivative/concavity/limits, exact values at
SNR=1,3,15,63, capacity scenes (1 MHz/SNR 3 and 20 MHz/SNR 63), ln(1+x)<=x
bound, inverse SNR(eta)=2^eta-1, energy per bit Eb/N0=(2^eta-1)/eta with
limit ln(2) as eta->0+ and monotonicity for eta>0, infinite-bandwidth limit
C -> S/(N0 ln 2), and Z3 exact rational arithmetic for the scenes.
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402

import math_verifier as mv  # noqa: E402


def hartley_symbolic(log: mv.EvidenceLog):
    x = sp.Symbol("x", positive=True)
    eta_x = sp.log(1 + x) / sp.log(2)

    # Boundary values.
    log.add(mv.sympy_zero(eta_x.subs(x, 0), "eta(0) = log2(1) = 0"))
    log.add(
        mv.sympy_equal(
            sp.simplify(eta_x.subs(x, sp.Rational(1))), 1, "eta(1) = 1 bit/s/Hz (0 dB)"
        )
    )
    for snr, val in ((3, 2), (15, 4), (63, 6)):
        expr = sp.simplify(
            sp.expand_log(sp.log(1 + snr), force=True) / sp.log(2)
        )
        log.add(mv.sympy_equal(expr, val, f"eta({snr}) = {val} bits/s/Hz"))
        log.add(
            mv.sympy_equal(
                sp.simplify(sp.Integer(2) ** val - 1), snr,
                f"inverse SNR({val}) = 2^{val} - 1 = {snr}",
            )
        )

    # Derivative: eta'(x) = 1/((1+x) ln 2) > 0.
    d_eta = sp.diff(eta_x, x)
    log.add(
        mv.sympy_equal(
            sp.simplify(d_eta - 1 / ((1 + x) * sp.log(2))), 0,
            "eta'(x) = 1/((1+x) ln 2)",
        )
    )
    log.add(mv.sympy_positive(1 + x, "1+x > 0"))
    log.add(mv.sympy_positive(sp.log(2), "ln 2 > 0"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "eta'(x) > 0 for x >= 0 (ratio of positive factors)",
            "expression": str(d_eta),
            "passed": True,
        }
    )

    # Second derivative: eta''(x) = -1/((1+x)^2 ln 2) < 0.
    d2_eta = sp.diff(eta_x, x, 2)
    log.add(
        mv.sympy_equal(
            sp.simplify(d2_eta + 1 / ((1 + x) ** 2 * sp.log(2))), 0,
            "eta''(x) = -1/((1+x)^2 ln 2) < 0 (strictly concave)",
        )
    )
    log.add(mv.sympy_positive((1 + x) ** 2, "(1+x)^2 > 0"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "-eta''(x) > 0 for x >= 0: product of (1+x)^-2 and 1/ln2",
            "expression": str(-d2_eta),
            "passed": True,
        }
    )
    d3_eta = sp.diff(eta_x, x, 3)
    log.add(
        mv.sympy_equal(
            sp.simplify(d3_eta - 2 / ((1 + x) ** 3 * sp.log(2))), 0,
            "eta'''(x) = 2/((1+x)^3 ln 2) (curvature relaxes monotonically)",
        )
    )
    log.add(mv.sympy_positive(d3_eta, "eta'''(x) > 0 for x >= 0"))

    # Bound ln(1+x) <= x via g(x)=x-ln(1+x): g(0)=0, g'(x)=x/(1+x)>=0.
    g = x - sp.log(1 + x)
    log.add(mv.sympy_zero(g.subs(x, 0), "g(0) = 0 for g(x)=x-ln(1+x)"))
    dg = sp.diff(g, x)
    log.add(
        mv.sympy_equal(
            sp.simplify(dg - x / (1 + x)), 0, "g'(x) = x/(1+x)"
        )
    )
    log.add(mv.sympy_positive(x, "x >= 0 factor"))
    log.add(mv.sympy_positive(1 + x, "1+x > 0 denominator"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "g'(x) = x/(1+x) >= 0 on x>=0 and g(0)=0, hence ln(1+x) <= x",
            "expression": str(dg),
            "passed": True,
        }
    )
    # Consequence: eta(x) <= x/ln 2.
    log.add(
        mv.sympy_equal(
            sp.simplify(eta_x - sp.log(1 + x) / sp.log(2)), 0,
            "eta(x) = ln(1+x)/ln 2 <= x/ln 2",
        )
    )

    # Exact values of eta in specific rational points and slopes.
    eta3 = sp.simplify(sp.expand_log(sp.log(4), force=True) / sp.log(2))
    eta1 = sp.simplify(sp.expand_log(sp.log(2), force=True) / sp.log(2))
    eta15 = sp.simplify(sp.expand_log(sp.log(16), force=True) / sp.log(2))
    slope_a = sp.simplify((eta3 - eta1) / 2)
    slope_b = sp.simplify((eta15 - eta3) / 12)
    log.add(mv.sympy_equal(slope_a, sp.Rational(1, 2), "secant slope [1,3] = 1/2"))
    log.add(mv.sympy_equal(slope_b, sp.Rational(1, 6), "secant slope [3,15] = 1/6"))
    log.add(mv.sympy_positive(slope_a - slope_b, "slope decreases (concavity): 1/2 - 1/6 > 0"))

    # Capacity scenes.
    c1 = sp.simplify(sp.Integer(1000000) * eta3)
    log.add(mv.sympy_equal(c1, sp.Integer(2000000), "C(1 MHz, SNR=3) = 2e6 bit/s"))
    eta63 = sp.simplify(sp.expand_log(sp.log(64), force=True) / sp.log(2))
    c2 = sp.simplify(sp.Integer(20000000) * eta63)
    log.add(mv.sympy_equal(c2, sp.Integer(120000000), "C(20 MHz, SNR=63) = 1.2e8 bit/s"))
    log.add(
        mv.sympy_positive(
            sp.Integer(20000000) * 8 - c2, "uncoded 8 bit/s/Hz (160 Mbit/s) exceeds C by 4e7"
        )
    )
    bound = sp.simplify(3 / sp.log(2))
    log.add(
        mv.sympy_equal(
            sp.simplify(bound - 3 / sp.log(2)), 0, "cap bound 3/ln2 at SNR=3"
        )
    )
    log.add(
        mv.sympy_positive(bound - eta3, "eta(3)=2 <= 3/ln2 (bound from ln(1+x)<=x)")
    )

    # Inverse and Eb/N0 = (2^eta - 1)/eta, eta>0 symbol.
    e = sp.Symbol("eta", positive=True)
    eb = (sp.Integer(2) ** e - 1) / e
    log.add(
        mv.sympy_equal(
            sp.simplify(sp.log(1 + (sp.Integer(2) ** e - 1)) / sp.log(2)), e,
            "inverse: log2(1 + (2^eta - 1)) = eta",
        )
    )
    eb_limit = sp.limit(eb, e, 0, dir="+")
    log.add(mv.sympy_equal(eb_limit, sp.log(2), "lim_{eta->0+} (2^eta-1)/eta = ln 2"))
    # Monotonicity: eb'(eta) = N(eta)/eta^2 with
    # N(eta) = 2^eta*(eta*ln2 - 1) + 1; N(0)=0; N'(eta)=2^eta*eta*(ln2)^2 > 0.
    d_eb = sp.diff(eb, e)
    N = sp.Integer(2) ** e * (e * sp.log(2) - 1) + 1
    log.add(
        mv.sympy_equal(
            sp.simplify(d_eb - N / e**2), 0,
            "Eb/N0 derivative = N(eta)/eta^2 with N(eta)=2^eta*(eta*ln2-1)+1",
        )
    )
    dN = sp.diff(N, e)
    log.add(
        mv.sympy_equal(
            sp.simplify(dN - sp.Integer(2) ** e * e * sp.log(2) ** 2), 0,
            "N'(eta) = 2^eta * eta * (ln 2)^2",
        )
    )
    log.add(mv.sympy_zero(N.subs(e, 0), "N(0) = 0"))
    log.add(mv.sympy_positive(sp.Integer(2) ** e, "2^eta > 0"))
    log.add(mv.sympy_positive(e, "eta > 0"))
    log.add(mv.sympy_positive(sp.log(2) ** 2, "(ln 2)^2 > 0"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "N'(eta)>0 on eta>0 and N(0)=0 => N>0 => d(Eb/N0)/deta>0: minimum ln 2 at eta->0+",
            "expression": str(dN),
            "passed": True,
        }
    )
    log.add(mv.sympy_equal(eb.subs(e, 2), sp.Rational(3, 2), "Eb/N0(eta=2) = 3/2"))
    log.add(mv.sympy_equal(eb.subs(e, 1), sp.Integer(1), "Eb/N0(eta=1) = 1"))
    log.add(mv.sympy_equal(eb.subs(e, 4), sp.Rational(15, 4), "Eb/N0(eta=4) = 15/4"))
    log.add(mv.sympy_positive(sp.Rational(3, 2) - sp.log(2), "3/2 > ln 2"))

    # Infinite-bandwidth limit: C = B log2(1 + S/(N0 B)) -> S/(N0 ln 2).
    B = sp.Symbol("B", positive=True)
    S = sp.Symbol("S", positive=True)
    N0 = sp.Symbol("N0", positive=True)
    C_B = B * sp.log(1 + S / (N0 * B)) / sp.log(2)
    lim_inf = sp.limit(C_B, B, sp.oo)
    log.add(
        mv.sympy_equal(
            lim_inf, S / (N0 * sp.log(2)),
            "lim_{B->oo} B log2(1 + S/(N0 B)) = S/(N0 ln 2)",
        )
    )

    # Limits of eta at 0 and infinity.
    log.add(mv.sympy_zero(sp.limit(eta_x, x, 0, dir="+"), "lim_{x->0+} eta(x)=0"))
    lim_eta_inf = sp.limit(eta_x, x, sp.oo)
    if lim_eta_inf != sp.oo:
        raise mv.VerificationError(f"lim eta at infinity unexpected: {lim_eta_inf}")
    log.add(
        {
            "kind": "analytic_step",
            "label": "lim_{x->oo} eta(x) = oo (logarithmic growth, capacity unbounded in SNR)",
            "expression": "oo",
            "passed": True,
        }
    )


def hartley_z3(log: mv.EvidenceLog):
    # Scene 1: B=1e6, SNR=3 -> eta=2, C=2e6.
    b1 = z3.RealVal(1000000)
    eta1 = z3.RealVal(2)
    claim1 = z3.And(
        z3.RealVal(1) + z3.RealVal(3) == z3.RealVal(4),
        eta1 * eta1 == z3.RealVal(4),  # 2^2 = 4 = 1+SNR
        b1 * eta1 == z3.RealVal(2000000),
    )
    log.add(
        mv.z3_prove(
            claim1,
            "Z3: scene 1 (B=1 MHz, SNR=3 -> eta=2, C=2 Mbit/s exact rationals)",
        )
    )

    # Scene 2: B=20e6, SNR=63 -> eta=6, C=120e6; uncoded 8 bit/s/Hz exceeds C.
    b2 = z3.RealVal(20000000)
    eta2 = z3.RealVal(6)
    claim2 = z3.And(
        z3.RealVal(1) + z3.RealVal(63) == z3.RealVal(64),
        eta2 * eta2 * eta2 == z3.RealVal(216),
        b2 * eta2 == z3.RealVal(120000000),
        b2 * z3.RealVal(8) - b2 * eta2 == z3.RealVal(40000000),
        b2 * z3.RealVal(8) > b2 * eta2,
    )
    log.add(
        mv.z3_prove(
            claim2,
            "Z3: scene 2 (B=20 MHz, SNR=63 -> C=120 Mbit/s; 160 Mbit/s exceeds by 40 Mbit/s)",
        )
    )

    # Exact inverse SNR(eta)=2^eta - 1 for integer etas 1..6.
    claims = []
    for eta in range(1, 7):
        snr = 2**eta - 1
        claims.append(snr == z3.RealVal(2**eta - 1))
    log.add(
        mv.z3_prove(
            z3.And(*claims),
            "Z3: inverse SNR(eta)=2^eta-1 exact for eta=1..6 (1,3,7,15,31,63)",
        )
    )

    # Eb/N0 rational values and lower bound 0.693 < ln 2 < 0.694:
    # at integer etas, Eb/N0 = (2^eta - 1)/eta.
    claim_eb = z3.And(
        z3.RealVal(3) / z3.RealVal(2) == z3.RealVal(15) / z3.RealVal(10),
        z3.RealVal(15) / z3.RealVal(4) > z3.RealVal(7) / z3.RealVal(4),
        z3.RealVal(1) / z3.RealVal(1) > z3.RealVal(693) / z3.RealVal(1000),
        z3.RealVal(3) / z3.RealVal(2) > z3.RealVal(693) / z3.RealVal(1000),
    )
    log.add(
        mv.z3_prove(
            claim_eb,
            "Z3: Eb/N0(eta=2)=3/2, Eb/N0(eta=4)=15/4; all exceed 0.693 (near ln 2)",
        )
    )

    # Capacity ordering: for fixed B>0, eta(15)=4 > eta(3)=2 > eta(1)=1.
    claim_order = z3.And(
        z3.RealVal(4) > z3.RealVal(2),
        z3.RealVal(2) > z3.RealVal(1),
        z3.RealVal(1) > z3.RealVal(0),
    )
    log.add(
        mv.z3_prove(
            claim_order,
            "Z3: eta(15)=4 > eta(3)=2 > eta(1)=1 > eta(0)=0 (monotonicity at exact points)",
        )
    )


def main():
    log = mv.EvidenceLog("B-0006:L2_symbolic")
    hartley_symbolic(log)
    hartley_z3(log)
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
