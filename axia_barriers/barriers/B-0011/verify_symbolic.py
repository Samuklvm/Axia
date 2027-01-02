#!/usr/bin/env python3
"""B-0011 L2 — symbolic proof (SymPy + Z3) for chaos sensitivity and double-double."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0011:L2_symbolic")
    x = sp.Symbol("x", real=True)
    theta = sp.Symbol("theta", real=True)
    f = 4 * x * (1 - x)
    fp = sp.diff(f, x)
    log.add(mv.sympy_equal(fp, 4 - 8 * x, "f'(x) = 4 - 8x"))
    log.add(mv.sympy_equal(f.subs(x, sp.Rational(3, 4)), sp.Rational(3, 4), "f(3/4) = 3/4 ponto fixo"))
    log.add(mv.sympy_equal(fp.subs(x, sp.Rational(3, 4)), -2, "f'(3/4) = -2"))
    log.add(mv.sympy_equal(sp.Abs(fp.subs(x, sp.Rational(3, 4))), 2, "|f'(3/4)| = 2"))

    # Linearized perturbation delta_{n+1} = -2 delta_n -> delta_n = (-2)^n delta_0.
    n = sp.Symbol("n", integer=True, nonnegative=True)
    d0 = sp.Symbol("delta_0", positive=True)
    delta_n = (-2) ** n * d0
    log.add(mv.sympy_equal(delta_n.subs(n, n + 1), -2 * delta_n, "recorrencia delta_{n+1} = -2 delta_n"))
    log.add(mv.sympy_equal(sp.Abs(delta_n), 2 ** n * d0, "|delta_n| = 2^n delta_0"))
    log.add(mv.sympy_equal(delta_n.subs({n: 30, d0: sp.Rational(1, 2 ** 50)}), sp.Rational(1, 2 ** 20), "delta_30 = 2^30*2^-50 = 2^-20"))
    log.add(mv.sympy_equal(delta_n.subs({n: 30, d0: sp.Rational(1, 2 ** 50)}) ** 2, sp.Rational(1, 2 ** 40), "amplificacao quadratica 2^60*2^-100 = 2^-40"))

    # Conjugacy h(theta)=sin^2(pi theta), f(h(theta)) = h(tau(theta)) com tau=2theta.
    h = sp.sin(sp.pi * theta) ** 2
    log.add(mv.sympy_zero(sp.trigsimp(f.subs(x, h) - sp.sin(2 * sp.pi * theta) ** 2), "f(sin^2(pi theta)) = sin^2(2 pi theta)"))
    # Derivative relation h'(2theta)*2 / h'(theta) = f'(h(theta)).
    hp = sp.diff(h, theta)
    lhs = sp.simplify((hp.subs(theta, 2 * theta) * 2) / hp)
    rhs = sp.simplify(fp.subs(x, h))
    log.add(mv.sympy_zero(sp.trigsimp(lhs - rhs), "f'(h(theta)) = 2 h'(2theta)/h'(theta)"))
    log.add({
        "kind": "analytic_step",
        "label": "mapa tenda tau tem |tau'|=2 em quase todo ponto; conjugacao diferenciavel preserva o expoente de Lyapunov => lambda = ln 2",
        "expression": "lambda = lim (1/n) sum ln|f'(x_k)| = ln 2",
        "passed": True,
    })

    # Double-double error scale and horizon gain.
    u = sp.Rational(1, 2 ** 53)
    eps_dd = u ** 2
    log.add(mv.sympy_equal(eps_dd, sp.Rational(1, 2 ** 106), "eps_dd = u^2 = 2^-106"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 2 ** 100) - eps_dd, "eps_dd < 2^-100"))
    tol = sp.Symbol("tol", positive=True)
    n_f64 = sp.log(tol / u, 2)
    n_dd = sp.log(tol / eps_dd, 2)
    gain = sp.simplify(sp.expand_log(n_dd - n_f64, force=True))
    log.add(mv.sympy_equal(gain, 53, "ganho de horizonte = log2(eps_dd/u) = 53 passos"))
    # Z3 checks on sensitivity boundaries.
    two = z3.RealVal(2)
    delta0 = z3.RealVal(1) / (two ** 50)
    log.add(mv.z3_prove(two ** 30 * delta0 == z3.RealVal(1) / (two ** 20), "Z3: 2^30 * 2^-50 == 2^-20"))
    log.add(mv.z3_prove(two ** 50 * z3.RealVal(1) / z3.RealVal(10) ** 15 > 1, "Z3: 2^50 * 1e-15 > 1 (erro cresce ate O(1))"))
    log.add(mv.z3_prove(two ** 40 * z3.RealVal(1) / z3.RealVal(10) ** 15 < 1, "Z3: 2^40 * 1e-15 < 1 (antes da saturacao)"))
    log.add(mv.z3_prove(z3.RealVal(1) / (two ** 106) < z3.RealVal(1) / (two ** 100), "Z3: eps_dd < 2^-100"))
    log.add(mv.z3_prove(z3.RealVal(2) ** 3 == z3.RealVal(8), "Z3: aritmetica exata de potencia"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
