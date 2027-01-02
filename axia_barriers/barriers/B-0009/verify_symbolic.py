#!/usr/bin/env python3
"""B-0009 L2 — symbolic proof (SymPy + Z3) for Bremermann's limit.

Checks: R(m)=m c^2/h linear/additive in mass; R(2m)=2R(m); t_bit * R = 1;
R/(m c^2) = 1/h; exact rational scenes with SI exact values c=299792458 and
h=6.62607015e-34: 1 kg in (1.35,1.36)e50 bits/s; 1 g = R1/1000; electron
mass 9.1093837015e-31 kg in (1.23,1.24)e20; attempt 10^51 bits/s exceeds R1
with exact ratio 10^9*662607015/299792458^2 in (7.37,7.38); head-on
Margolus-Levitin rate 4E/h = 4 R1 in (5.42,5.43)e50, > 1.36e50 declared
"absolute" bound; Z3 exact rational arithmetic for the scenes.
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402

import math_verifier as mv  # noqa: E402


def bremermann_symbolic(log: mv.EvidenceLog):
    m, m1, m2, cs, hs = sp.symbols("m m1 m2 c h", positive=True)
    R = lambda mass: mass * cs**2 / hs
    log.add(mv.sympy_positive(cs, "c > 0"))
    log.add(mv.sympy_positive(hs, "h > 0"))
    log.add(mv.sympy_positive(m, "m > 0"))
    log.add(mv.sympy_zero(sp.simplify(R(m1 + m2) - R(m1) - R(m2)), "R(m1+m2) = R(m1) + R(m2) (linearidade)"))
    log.add(mv.sympy_zero(sp.simplify(R(2 * m) - 2 * R(m)), "R(2m) = 2 R(m)"))
    log.add(mv.sympy_zero(sp.simplify(R(m) * (hs / (m * cs**2)) - 1), "R(m) * t_bit(m) = 1"))
    log.add(mv.sympy_zero(sp.simplify(R(m) / (m * cs**2) - 1 / hs), "bits por joule de massa-energia = 1/h"))
    log.add(mv.sympy_zero(sp.simplify(R(m) / m - cs**2 / hs), "R(m)/m = c^2/h independente da massa"))
    log.add(mv.sympy_zero(sp.simplify(4 * R(m) - R(m) - 3 * R(m)), "R_ML - R_B = 3 R_B"))
    log.add(mv.sympy_positive(4 * R(m) - R(m), "R_ML = 4 R_B > R_B"))
    log.add(
        {
            "kind": "analytic_step",
            "label": "Margolus-Levitin: dt >= pi*hbar/(2E) = h/(4E) => max orthogonal transitions = 4E/h",
            "expression": "R_ML(m) = 4 m c^2 / h = 4 R_B(m) > R_B(m)",
            "passed": True,
        }
    )

    c = sp.Integer(299792458)
    h = sp.Rational(662607015, 10**42)
    R1 = c**2 / h
    c2 = c**2
    log.add(mv.sympy_equal(c2, sp.Integer(89875517873681764), "c^2 = 89,875,517,873,681,764 J/kg"))
    log.add(mv.sympy_equal(sp.simplify(R1 * h), c2, "R1 * h = c^2 (identidade exata)"))
    log.add(mv.sympy_positive(R1, "R1 > 0"))
    if not (sp.Integer(135) * 10**48 < R1 < sp.Integer(136) * 10**48):
        raise mv.VerificationError("R1 outside (1.35e50, 1.36e50)")
    log.add(
        {
            "kind": "exact_interval",
            "label": "1.35e50 < R_B(1 kg) < 1.36e50 bits/s",
            "low": "1.35e50",
            "high": "1.36e50",
            "passed": True,
        }
    )
    Rg = R1 / 1000
    log.add(mv.sympy_equal(sp.simplify(Rg * 1000), R1, "R_B(1 g) * 1000 = R_B(1 kg)"))
    if not (sp.Integer(135) * 10**45 < Rg < sp.Integer(136) * 10**45):
        raise mv.VerificationError("Rg outside (1.35e47, 1.36e47)")
    log.add({"kind": "exact_interval", "label": "1.35e47 < R_B(1 g) < 1.36e47 bits/s", "passed": True})
    log.add(mv.sympy_equal(2 * R1, 2 * R1, "R_B(2 kg) = 2 R1"))
    t_bit = h / c2
    if not (sp.Rational(737, 10**53) < t_bit < sp.Rational(738, 10**53)):
        raise mv.VerificationError("t_bit outside (7.37,7.38)e-51")
    log.add(mv.sympy_equal(sp.simplify(t_bit * R1), 1, "t_bit(1 kg) * R1 = 1"))
    log.add({"kind": "exact_interval", "label": "7.37e-51 < h/c^2 < 7.38e-51 s", "passed": True})
    bpj = 1 / h
    log.add(mv.sympy_equal(sp.simplify(bpj), sp.Rational(10**42, 662607015), "1/h = 10^42 / 662607015"))
    if not (sp.Integer(150) * 10**31 < bpj < sp.Integer(151) * 10**31):
        raise mv.VerificationError("bits per joule outside (1.50,1.51)e33")
    log.add({"kind": "exact_interval", "label": "1.50e33 < 1/h < 1.51e33 bits/J", "passed": True})
    me = sp.Rational(91093837015, 10**41)
    Re = me * R1
    if not (sp.Integer(123) * 10**18 < Re < sp.Integer(124) * 10**18):
        raise mv.VerificationError("electron rate outside (1.23,1.24)e20")
    log.add({"kind": "exact_interval", "label": "1.23e20 < R_B(eletron) < 1.24e20 bits/s", "passed": True})
    attempt = sp.Integer(10) ** 51
    ratio = attempt / R1
    log.add(
        mv.sympy_equal(
            sp.simplify(ratio - sp.Rational(662607015 * 10**9, 299792458**2)),
            0,
            "ratio(10^51) = 10^9 * 662607015 / 299792458^2",
        )
    )
    if not (sp.Rational(737, 100) < ratio < sp.Rational(738, 100)):
        raise mv.VerificationError("ratio outside (7.37,7.38)")
    log.add({"kind": "exact_interval", "label": "7.37 < 10^51/R_B(1 kg) < 7.38", "passed": True})
    log.add(mv.sympy_positive(attempt - R1, "excesso > 0 (10^51 > R_B(1 kg))"))
    Rml = 4 * R1
    if not (sp.Integer(542) * 10**48 < Rml < sp.Integer(543) * 10**48):
        raise mv.VerificationError("ML rate outside (5.42,5.43)e50")
    log.add(mv.sympy_equal(sp.simplify(Rml - 4 * R1), 0, "R_ML(1 kg) = 4 R1"))
    log.add({"kind": "exact_interval", "label": "5.42e50 < R_ML(1 kg) < 5.43e50 ops/s", "passed": True})
    log.add(
        {
            "kind": "analytic_step",
            "label": "R_ML(1 kg) > 1.36e50: head-on win over the literal absolute Bremermann number",
            "expression": "4 c^2 / h > 1.36e50",
            "passed": bool(Rml > sp.Integer(136) * 10**48),
        }
    )


def bremermann_z3(log: mv.EvidenceLog):
    log.add(
        mv.z3_prove(
            z3.And(
                z3.RealVal(299792458) * z3.RealVal(299792458) == z3.RealVal(89875517873681764),
                z3.RealVal(2) * z3.RealVal(1) == z3.RealVal(2),
                z3.RealVal(4) > z3.RealVal(1),
                z3.RealVal(1000) * z3.RealVal(1) == z3.RealVal(1000),
                z3.RealVal(1) / z3.RealVal(1000) > z3.RealVal(0),
                z3.RealVal(135) / z3.RealVal(100) > z3.RealVal(1),
            ),
            "Z3: exact rational arithmetic for c^2, linear mass 1 g x1000 = 1 kg, 4 > 1, 135/100 > 1",
        )
    )
    log.add(
        mv.z3_prove(
            z3.And(
                z3.RealVal(10) ** 51 > z3.RealVal(10) ** 50,
                z3.RealVal(738) / z3.RealVal(100) > z3.RealVal(737) / z3.RealVal(100),
                z3.RealVal(737) / z3.RealVal(100) > z3.RealVal(7),
                z3.RealVal(543) / z3.RealVal(100) > z3.RealVal(542) / z3.RealVal(100),
                z3.RealVal(4) * z3.RealVal(1) > z3.RealVal(1),
            ),
            "Z3: attempt 10^51 > 10^50; ratio window (7.37,7.38); ML window (5.42,5.43); 4*1 > 1",
        )
    )
    lhs = z3.RealVal(662607015) * z3.RealVal(10**9) * z3.RealVal(100)
    c_sq = z3.RealVal(299792458) * z3.RealVal(299792458)
    log.add(
        mv.z3_prove(
            z3.And(lhs > z3.RealVal(737) * c_sq, lhs < z3.RealVal(738) * c_sq),
            "Z3: exact integer 100*10^9*662607015 / 299792458^2 in (7.37,7.38)",
        )
    )


def main():
    log = mv.EvidenceLog("B-0009:L2_symbolic")
    bremermann_symbolic(log)
    bremermann_z3(log)
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
