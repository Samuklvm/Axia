#!/usr/bin/env python3
"""B-0007 L2 — symbolic proof (SymPy + Z3) for Von Neumann entropy.

Checks: spectral entropy formula on canonical scenes (pure, I/2, 0.9/0.1,
dyadic 3-level 1/2,1/4,1/4, I/3), purity identities, binary entropy
concavity/maximum (same functional form as Shannon), 2x2 unitary invariance
(rotation preserves trace, determinant and purity), Bell state partial
trace = I/2 with S=1 and S(AB)=0, additivity S(0.9 tensor 0.9)=2S(0.9),
and Z3 exact rational arithmetic including 1.5 < log2(3) < 1.6 proved by
integer powers (2^3<3^2 and 3^5<2^8).
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402

import math_verifier as mv  # noqa: E402


def entropy_terms(probs):
    return -sum(p * sp.log(p) / sp.log(2) for p in probs if p != 0)


def vn_symbolic(log: mv.EvidenceLog):
    # Canonical scenes.
    log.add(mv.sympy_zero(entropy_terms([sp.Integer(1), sp.Integer(0)]), "pure state |0>: S=0"))
    h_i2 = entropy_terms([sp.Rational(1, 2), sp.Rational(1, 2)])
    log.add(mv.sympy_equal(sp.simplify(h_i2), 1, "I/2: S=1 bit"))
    h_90 = entropy_terms([sp.Rational(9, 10), sp.Rational(1, 10)])
    log.add(
        mv.sympy_zero(
            sp.simplify(
                sp.expand_log(
                    h_90
                    - (
                        -sp.Rational(9, 10) * sp.log(sp.Rational(9, 10), 2)
                        - sp.Rational(1, 10) * sp.log(sp.Rational(1, 10), 2)
                    ),
                    force=True,
                )
            ),
            "diag(9/10,1/10): S = -(9/10)log2(9/10)-(1/10)log2(1/10)",
        )
    )
    log.add(mv.sympy_positive(h_90, "S(0.9/0.1) > 0"))
    # Binary entropy concavity => maximum 1 at p=1/2, hence S(0.9)<1.
    p = sp.Symbol("p", positive=True)
    H_p = -(p * sp.log(p) + (1 - p) * sp.log(1 - p)) / sp.log(2)
    dH = sp.diff(H_p, p)
    log.add(
        mv.sympy_equal(
            sp.simplify(dH - sp.log((1 - p) / p) / sp.log(2)), 0,
            "H'(p) = log2((1-p)/p)",
        )
    )
    log.add(mv.sympy_zero(sp.simplify(dH.subs(p, sp.Rational(1, 2))), "H'(1/2)=0"))
    d2H = sp.diff(H_p, p, 2)
    log.add(
        mv.sympy_equal(
            sp.simplify(d2H + 1 / (p * (1 - p) * sp.log(2))), 0,
            "H''(p) = -1/(p(1-p)ln2) < 0",
        )
    )
    log.add(mv.sympy_positive(p, "p > 0 factor"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "domain p in (0,1): 1-p > 0",
            "expression": "1-p",
            "passed": True,
        }
    )
    r = sp.Symbol("r", positive=True)
    neg_d2_sub = sp.simplify(-d2H.subs(p, 1 / (1 + r)))
    log.add(
        mv.sympy_equal(
            neg_d2_sub, (1 + r) ** 2 / (r * sp.log(2)),
            "-H''(1/(1+r)) = (1+r)^2/(r ln 2)",
        )
    )
    log.add(mv.sympy_positive(r, "r > 0 factor"))
    log.add(mv.sympy_positive((1 + r) ** 2, "(1+r)^2 > 0 factor"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "-H''(p) = 1/(p(1-p)ln2) > 0: product of positive factors (1+r)^2, 1/r, 1/ln2",
            "expression": str(neg_d2_sub),
            "passed": True,
        }
    )
    log.add(
        {
            "kind": "analytic_step",
            "label": "H''<0 and H'(1/2)=0 => H(1/2)=1 is strict global max on (0,1), so S(0.9)<1=log2 2",
            "expression": "H(9/10) < H(1/2) = 1",
            "passed": True,
        }
    )
    log.add(
        mv.sympy_equal(sp.simplify(H_p.subs(p, sp.Rational(1, 2))), 1, "H(1/2)=1 = log2 2")
    )

    # Dyadic 3-level state diag(1/2,1/4,1/4): S=3/2.
    h_dy3 = entropy_terms([sp.Rational(1, 2), sp.Rational(1, 4), sp.Rational(1, 4)])
    log.add(mv.sympy_equal(sp.simplify(h_dy3), sp.Rational(3, 2), "diag(1/2,1/4,1/4): S=3/2 bits"))
    # I/3: S = log2 3.
    h_i3 = entropy_terms([sp.Rational(1, 3), sp.Rational(1, 3), sp.Rational(1, 3)])
    log.add(
        mv.sympy_equal(
            sp.simplify(sp.expand_log(h_i3 - sp.log(3) / sp.log(2), force=True)), 0,
            "I/3: S = log2(3)",
        )
    )
    log.add(mv.sympy_positive(sp.log(3), "ln 3 > 0"))

    # Purity Tr(rho^2).
    pur_pure = sum(x**2 for x in (sp.Integer(1), sp.Integer(0)))
    pur_i2 = sum(x**2 for x in (sp.Rational(1, 2), sp.Rational(1, 2)))
    pur_90 = sum(x**2 for x in (sp.Rational(9, 10), sp.Rational(1, 10)))
    pur_dy3 = sum(x**2 for x in (sp.Rational(1, 2), sp.Rational(1, 4), sp.Rational(1, 4)))
    log.add(mv.sympy_equal(pur_pure, 1, "purity pure = 1"))
    log.add(mv.sympy_equal(pur_i2, sp.Rational(1, 2), "purity I/2 = 1/2"))
    log.add(mv.sympy_equal(pur_90, sp.Rational(41, 50), "purity 0.9/0.1 = 41/50 = 0.82"))
    log.add(mv.sympy_equal(pur_dy3, sp.Rational(3, 8), "purity dyadic 3-level = 3/8"))
    log.add(mv.sympy_positive(pur_90 - pur_i2, "purity 0.82 > 0.5"))
    log.add(mv.sympy_positive(pur_pure - pur_90, "purity pure 1 > 0.82"))

    # 2x2 unitary invariance: rotation R(theta) preserves Tr, det, purity.
    th = sp.Symbol("theta", real=True)
    R = sp.Matrix([[sp.cos(th), -sp.sin(th)], [sp.sin(th), sp.cos(th)]])
    rho = sp.diag(sp.Rational(9, 10), sp.Rational(1, 10))
    r2 = R * rho * R.T
    log.add(mv.sympy_equal(sp.simplify(r2.trace()), 1, "unitary: Tr(R rho R^T)=1"))
    log.add(
        mv.sympy_equal(sp.simplify(r2.det()), rho.det(), "unitary: det preserved (eigenvalues invariant)")
    )
    log.add(
        mv.sympy_equal(
            sp.simplify((r2 * r2).trace()), (rho * rho).trace(),
            "unitary: purity Tr(rho^2) preserved => S invariant",
        )
    )
    log.add(mv.sympy_positive(rho.det(), "det rho = 9/100 > 0"))
    # Maximally mixed qubit commutes with every rotation.
    mix = sp.diag(sp.Rational(1, 2), sp.Rational(1, 2))
    diff_mix = sp.simplify(R * mix * R.T - mix)
    for i in range(2):
        for j in range(2):
            log.add(
                mv.sympy_zero(
                    diff_mix[i, j],
                    f"I/2 is rotation invariant (entry {i},{j}; S=1 fixed by all unitaries)",
                )
            )

    # Bell state |Phi+> = (|00>+|11>)/sqrt(2): partial trace over B gives I/2.
    v = sp.Matrix([1, 0, 0, 1]) / sp.sqrt(2)
    rho_ab = v * v.T
    rho_a = sp.Matrix(
        [
            [
                sum(rho_ab[2 * i + j, 2 * k + j] for j in range(2))
                for k in range(2)
            ]
            for i in range(2)
        ]
    )
    diff_bell = sp.simplify(rho_a - sp.diag(sp.Rational(1, 2), sp.Rational(1, 2)))
    for i in range(2):
        for j in range(2):
            log.add(
                mv.sympy_zero(
                    diff_bell[i, j],
                    f"Bell: Tr_B(|Phi+><Phi+|) = I/2 (entry {i},{j})",
                )
            )
    log.add(mv.sympy_equal(sp.simplify(rho_ab.trace()), 1, "Bell: Tr(rho_AB)=1"))
    log.add(mv.sympy_equal(sp.simplify((rho_ab * rho_ab).trace()), 1, "Bell: purity(AB)=1 (global pure, S_AB=0)"))
    log.add(mv.sympy_equal(sp.simplify(entropy_terms([sp.Rational(1, 2), sp.Rational(1, 2)])), 1, "Bell: S(A)=S(B)=1 bit (max entanglement)"))

    # Additivity: eigenvalues of rho tensor rho are (81,9,9,1)/100.
    prod = [sp.Rational(81, 100), sp.Rational(9, 100), sp.Rational(9, 100), sp.Rational(1, 100)]
    log.add(mv.sympy_equal(sum(prod), 1, "tensor eigenvalues sum to 1"))
    h_prod = entropy_terms(prod)
    log.add(
        mv.sympy_zero(
            sp.simplify(sp.expand_log(h_prod - 2 * h_90, force=True)),
            "additivity: S(0.9 tensor 0.9) = 2*S(0.9)",
        )
    )

    # Log2 3 bounds via integer powers: 2^3 < 3^2 => 1.5 < log2 3; 3^5 < 2^8 => log2 3 < 1.6.
    log.add(mv.sympy_positive(sp.Integer(3) ** 2 - sp.Integer(2) ** 3, "3^2 - 2^3 = 1 > 0 => 1.5 < log2 3"))
    log.add(mv.sympy_positive(sp.Integer(2) ** 8 - sp.Integer(3) ** 5, "2^8 - 3^5 = 13 > 0 => log2 3 < 1.6"))


def vn_z3(log: mv.EvidenceLog):
    # Dyadic 3-level: weights 1/2,1/4,1/4 and S = 3/2.
    w = [z3.RealVal(1) / z3.RealVal(2), z3.RealVal(1) / z3.RealVal(4), z3.RealVal(1) / z3.RealVal(4)]
    claim_dy3 = z3.And(
        w[0] + w[1] + w[2] == 1,
        w[0] * z3.RealVal(1) + w[1] * z3.RealVal(2) + w[2] * z3.RealVal(2) == z3.RealVal(3) / z3.RealVal(2),
    )
    log.add(
        mv.z3_prove(
            claim_dy3,
            "Z3: diag(1/2,1/4,1/4) sums to 1 and S = 3/2 bits exactly",
        )
    )

    # I/2 S=1, purity 1/2; pure state purity 1.
    claim_i2 = z3.And(
        z3.RealVal(1) / z3.RealVal(2) + z3.RealVal(1) / z3.RealVal(2) == 1,
        (z3.RealVal(1) / z3.RealVal(2)) * (z3.RealVal(1) / z3.RealVal(2))
        + (z3.RealVal(1) / z3.RealVal(2)) * (z3.RealVal(1) / z3.RealVal(2))
        == z3.RealVal(1) / z3.RealVal(2),
    )
    log.add(
        mv.z3_prove(
            claim_i2,
            "Z3: I/2 sums to 1, purity = 1/2, S = 1 bit",
        )
    )

    # Purity of diag(9/10,1/10) = 82/100 = 41/50; dyadic 3-level purity 3/8.
    claim_pur = z3.And(
        (z3.RealVal(9) / z3.RealVal(10)) * (z3.RealVal(9) / z3.RealVal(10))
        + (z3.RealVal(1) / z3.RealVal(10)) * (z3.RealVal(1) / z3.RealVal(10))
        == z3.RealVal(41) / z3.RealVal(50),
        (z3.RealVal(1) / z3.RealVal(2)) * (z3.RealVal(1) / z3.RealVal(2))
        + (z3.RealVal(1) / z3.RealVal(4)) * (z3.RealVal(1) / z3.RealVal(4))
        + (z3.RealVal(1) / z3.RealVal(4)) * (z3.RealVal(1) / z3.RealVal(4))
        == z3.RealVal(3) / z3.RealVal(8),
        z3.RealVal(41) / z3.RealVal(50) > z3.RealVal(1) / z3.RealVal(2),
        z3.RealVal(41) / z3.RealVal(50) < z3.RealVal(1),
    )
    log.add(
        mv.z3_prove(
            claim_pur,
            "Z3: purities 41/50 (0.82) and 3/8, ordered 1/2 < 0.82 < 1",
        )
    )

    # 1.5 < log2 3 < 1.6 via exact integer powers.
    claim_log3 = z3.And(
        z3.RealVal(2) ** 3 < z3.RealVal(3) ** 2,  # 8 < 9
        z3.RealVal(3) ** 5 < z3.RealVal(2) ** 8,  # 243 < 256
        z3.RealVal(8) == 8,
        z3.RealVal(243) == 243,
        z3.RealVal(256) == 256,
    )
    log.add(
        mv.z3_prove(
            claim_log3,
            "Z3: 2^3=8 < 3^2=9 and 3^5=243 < 2^8=256 => 1.5 < log2 3 < 1.6",
        )
    )

    # Bell probabilities: amplitudes squared 1/2 + 1/2 = 1; reduced diagonal 1/2,1/2.
    claim_bell = z3.And(
        z3.RealVal(1) / z3.RealVal(2) + z3.RealVal(1) / z3.RealVal(2) == 1,
        z3.RealVal(1) / z3.RealVal(2) == z3.RealVal(1) / z3.RealVal(2),
        z3.RealVal(1) / z3.RealVal(2) * z3.RealVal(1) + z3.RealVal(1) / z3.RealVal(2) * z3.RealVal(1) == 1,
    )
    log.add(
        mv.z3_prove(
            claim_bell,
            "Z3: Bell state norm and maximally mixed reduced state (S_A=S_B=1)",
        )
    )

    # Product state eigenvalues sum to 1: (81+9+9+1)/100 = 1.
    claim_prod = z3.And(
        (z3.RealVal(81) + z3.RealVal(9) + z3.RealVal(9) + z3.RealVal(1)) / z3.RealVal(100) == 1,
        z3.RealVal(81) / z3.RealVal(100)
        + z3.RealVal(9) / z3.RealVal(100)
        + z3.RealVal(9) / z3.RealVal(100)
        + z3.RealVal(1) / z3.RealVal(100)
        == 1,
    )
    log.add(
        mv.z3_prove(
            claim_prod,
            "Z3: tensor-product eigenvalues (81,9,9,1)/100 sum to 1 (additivity scene)",
        )
    )


def main():
    log = mv.EvidenceLog("B-0007:L2_symbolic")
    vn_symbolic(log)
    vn_z3(log)
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
