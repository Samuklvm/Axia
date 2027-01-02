#!/usr/bin/env python3
"""B-0065 L2 — symbolic proof (SymPy + Z3): Degradação de Estabilidade Física sob Baixa Taxa de Sub-Steps em CPUs Lentas."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0065:L2_symbolic")

    w, h, u = sp.symbols("omega h u", positive=True)
    M = sp.Matrix([[1 - h**2 * w**2, h], [-h * w**2, 1]])
    log.add(mv.sympy_equal(M.det(), 1, "Euler semi-implicito: det(M)=1 (simpletico)"))
    log.add(mv.sympy_equal(M.trace(), 2 - h**2 * w**2, "tr(M)=2-(wh)^2"))
    tr_u = 2 - u**2
    log.add(mv.sympy_equal((M.trace() - tr_u).subs(u, h * w), 0, "traco em u=w*h"))
    log.add(mv.sympy_equal(sp.factor(tr_u**2 - 4), u**2 * (u - 2) * (u + 2), "discriminante = u^2(u-2)(u+2)"))
    log.add(mv.sympy_equal(sp.Rational(2) - sp.Rational(10, 3)**2, sp.Rational(-82, 9), "u=10/3 -> tr=-82/9"))
    lam = sp.Symbol("lambda")
    poly = lam**2 - sp.Rational(-82, 9) * lam + 1
    log.add(mv.sympy_equal(poly, (lam + 9) * (lam + sp.Rational(1, 9)), "polinomio caracteristico (lam+9)(lam+1/9)"))
    log.add(mv.sympy_equal(poly.subs(lam, -9), 0, "lam=-9 e raiz (|lam|>1 instavel)"))
    log.add(mv.sympy_equal(poly.subs(lam, sp.Rational(-1, 9)), 0, "lam=-1/9 e raiz"))
    log.add(mv.sympy_equal(sp.Abs(-9), 9, "raio espectral = 9 > 1"))

    # Midpoint implicito: M_mid = (I-hA/2)^-1 (I+hA/2), A=[[0,1],[-w^2,0]].
    A = sp.Matrix([[0, 1], [-w**2, 0]])
    I = sp.eye(2)
    Mmid = (I - h * A / 2).inv() * (I + h * A / 2)
    G = sp.diag(w**2, 1)
    log.add(mv.sympy_equal(Mmid.det(), 1, "midpoint: det(M_mid)=1"))
    ident = sp.simplify(Mmid.T * G * Mmid - G)
    log.add(mv.sympy_equal(ident[0, 0], 0, "midpoint: (M^T G M-G)[0,0]=0"))
    log.add(mv.sympy_equal(ident[0, 1], 0, "midpoint: (M^T G M-G)[0,1]=0"))
    log.add(mv.sympy_equal(ident[1, 0], 0, "midpoint: (M^T G M-G)[1,0]=0"))
    log.add(mv.sympy_equal(ident[1, 1], 0, "midpoint: (M^T G M-G)[1,1]=0 (energia preservada)"))
    # E0 = 1/2 v^2 + 1/2 w^2 x^2; energia invariante pela identidade acima.
    x, v = sp.symbols("x v", real=True)
    E = sp.Rational(1, 2) * v**2 + sp.Rational(1, 2) * w**2 * x**2
    y = sp.Matrix([x, v])
    y2 = Mmid * y
    E2 = sp.Rational(1, 2) * y2[1]**2 + sp.Rational(1, 2) * w**2 * y2[0]**2
    log.add(mv.sympy_equal(sp.simplify(E2 - E), 0, "energia preservada em forma fechada"))

    z3_u = z3.RealVal(10) / z3.RealVal(3)
    log.add(mv.z3_prove(2 - z3_u * z3_u == z3.RealVal(-82) / z3.RealVal(9), "Z3: tr=-82/9 com u=10/3"))
    log.add(mv.z3_prove(z3.RealVal(82) / z3.RealVal(9) > 2, "Z3: |tr|>2 => fora da estabilidade"))
    lz = z3.Real("lam")
    log.add(mv.z3_prove(
        z3.Implies(lz == z3.RealVal(-9), lz * lz + (z3.RealVal(82) / z3.RealVal(9)) * lz + 1 == 0),
        "Z3: lam=-9 satisfaz a caracteristica",
    ))
    log.add(mv.z3_prove(z3.RealVal(9) * z3.RealVal(9) == 81, "Z3: rho^2=81"))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
