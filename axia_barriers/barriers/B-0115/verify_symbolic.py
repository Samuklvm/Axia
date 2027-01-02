#!/usr/bin/env python3
"""B-0115 L2 — symbolic proof (SymPy + Z3) for MSI-X interrupt contention."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0115:L2_symbolic")
    rho, s = sp.symbols("rho s", positive=True)
    Wq = rho * s / (2 * (1 - rho))
    W = Wq + s
    log.add(mv.sympy_equal(W, s * (1 + rho / (2 * (1 - rho))), "W = s*(1 + rho/(2(1-rho)))"))
    log.add(mv.sympy_equal(W - s, Wq, "W - s = Wq >= 0"))
    log.add(mv.sympy_equal(sp.diff(W, rho), s / (2 * (1 - rho) ** 2), "dW/drho = s/(2(1-rho)^2)"))
    log.add(mv.sympy_positive(sp.diff(W, rho).subs(rho, sp.Rational(1, 2)), "dW/drho > 0 em rho=1/2"))
    log.add(mv.sympy_equal(sp.diff(Wq, rho), s / (2 * (1 - rho) ** 2), "dWq/drho = s/(2(1-rho)^2)"))

    # Scenario values in microseconds.
    def w_of(r, sv=4):
        return W.subs({rho: r, s: sv})
    w_base = w_of(sp.Rational(4, 5))
    w_bal = w_of(sp.Rational(2, 5))
    w_coal1 = w_of(sp.Rational(1, 5))
    w_mec = w_of(sp.Rational(1, 10))
    log.add(mv.sympy_equal(w_base, 12, "baseline W = 12 us"))
    log.add(mv.sympy_equal(w_of(sp.Rational(4, 5)) - 4, 8, "baseline Wq = 8 us"))
    log.add(mv.sympy_equal(w_bal, sp.Rational(16, 3), "balanceado W = 16/3 us"))
    log.add(mv.sympy_equal(w_coal1, sp.Rational(9, 2), "coalescido K=4 W = 9/2 us"))
    log.add(mv.sympy_equal(w_mec, sp.Rational(38, 9), "mecanismo W = 38/9 us"))
    log.add(mv.sympy_equal(w_mec - 4, sp.Rational(2, 9), "mecanismo Wq = 2/9 us"))
    gain_bal = sp.Rational(12) / w_bal
    gain_coal1 = sp.Rational(12) / w_coal1
    gain_mec = sp.Rational(12) / w_mec
    log.add(mv.sympy_equal(gain_bal, sp.Rational(9, 4), "ganho balanceado = 9/4"))
    log.add(mv.sympy_equal(gain_coal1, sp.Rational(8, 3), "ganho coalescido K=4 = 8/3"))
    log.add(mv.sympy_equal(gain_mec, sp.Rational(54, 19), "ganho mecanismo = 54/19"))
    log.add(mv.sympy_positive(w_base - w_bal, "12 > 16/3"))
    log.add(mv.sympy_positive(w_bal - w_coal1, "16/3 > 9/2"))
    log.add(mv.sympy_positive(w_coal1 - w_mec, "9/2 > 38/9"))
    log.add(mv.sympy_positive(w_mec - 4, "W_mec > s = 4 us"))

    # Z3: stability, overload boundary, monotonicity and ordering.
    log.add(mv.z3_prove(z3.RealVal(200000) * 4 / 1000000 == z3.RealVal(4) / 5, "Z3: rho_base = 0.8"))
    log.add(mv.z3_prove(z3.RealVal(25000) * 4 / 1000000 == z3.RealVal(1) / 10, "Z3: rho_mec = 0.1"))
    log.add(mv.z3_prove(z3.RealVal(500000) * 4 / 1000000 == 2, "Z3: 500k/s em 1 nucleo -> rho=2 (sobrecarga)"))
    log.add(mv.z3_prove(z3.RealVal(4) / 5 < 1, "Z3: baseline estavel"))
    log.add(mv.z3_prove(
        z3.RealVal(4) * (1 + (z3.RealVal(4) / 5) / (2 * (1 - z3.RealVal(4) / 5))) == 12,
        "Z3: W_base = 12 us",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(4) * (1 + (z3.RealVal(1) / 10) / (2 * (1 - z3.RealVal(1) / 10))) == z3.RealVal(38) / 9,
        "Z3: W_mec = 38/9 us",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(12) / (z3.RealVal(38) / 9) == z3.RealVal(54) / 19,
        "Z3: ganho = 54/19",
    ))
    r1, r2 = z3.Reals("r1 r2")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(r1 >= 0, r2 > r1, r2 < 1),
                   4 * r1 / (2 * (1 - r1)) < 4 * r2 / (2 * (1 - r2))),
        "Z3: W monotonico em rho para rho em [0,1)",
    ))
    lam = z3.Real("lam")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(lam >= 0, lam * 4 / 1000000 < 1), 4 + (lam * 4 / 1000000) * 4 / (2 * (1 - lam * 4 / 1000000)) >= 4),
        "Z3: W >= s sempre que estavel",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
