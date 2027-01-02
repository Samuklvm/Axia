#!/usr/bin/env python3
"""B-0037 L2 — symbolic proof of the cold-load wall and progressive first-token gain."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0037:L2_symbolic")
    S, L, R, o, k = sp.symbols("S L R o k", positive=True)
    Sl = S / L
    u = Sl / R + o
    Tcold = L * u
    Tio = S / R
    Tfirst = k * u
    G = Tcold / Tfirst

    log.add(mv.sympy_equal(sp.simplify(Sl - S / L), 0, "S_l = S/L"))
    log.add(mv.sympy_equal(sp.simplify(u - (S / (L * R) + o)), 0, "u = S_l/R + o = S/(LR) + o"))
    log.add(mv.sympy_equal(sp.simplify(Tcold - (S / R + L * o)), 0, "T_cold = L*u = S/R + L*o"))
    log.add(mv.sympy_equal(sp.simplify(Tcold - (Tio + L * o)), 0, "T_cold = T_io + L*o"))
    log.add(mv.sympy_equal(sp.simplify(G - L / k), 0, "G = T_cold/T_first = L/k independente de S,R,o"))
    log.add(mv.sympy_equal(sp.simplify(Tfirst - k * (S / (L * R) + o)), 0, "T_first = k*u"))
    log.add(mv.sympy_equal(sp.simplify(Tcold - Tfirst - (L - k) * u), 0, "T_cold - T_first = (L-k)u"))
    log.add(mv.sympy_positive(sp.diff(u, o), "du/do = 1 > 0"))
    log.add(mv.sympy_equal(sp.diff(u, R) + Sl / R ** 2, 0, "du/dR = -S_l/R^2 < 0"))
    log.add(mv.sympy_positive(-sp.diff(Tcold, R), "dT_cold/dR = -S/R^2 < 0"))
    log.add(mv.sympy_equal(sp.diff(Tcold, L), o, "dT_cold/dL = o > 0 (mais camadas, mais overhead)"))
    log.add(mv.sympy_equal(sp.diff(Tcold, o), L, "dT_cold/do = L > 0"))
    log.add(mv.sympy_equal(sp.diff(Tcold, S), 1 / R, "dT_cold/dS = 1/R"))
    log.add(mv.sympy_positive(Tcold - Tio, "T_cold > T_io = S/R (piso fisico)"))
    delta = sp.Symbol("delta", positive=True)
    log.add(mv.sympy_positive(sp.simplify((Tcold - Tfirst).subs(L, k + delta)), "T_first < T_cold para L = k + delta"))
    log.add(mv.sympy_ge_zero(sp.simplify((G - 1).subs(L, k + delta)), "G = L/k >= 1 para L = k + delta"))

    # Cena exata: S=7516192768, L=32, R=5e8, o=0.012, k=2.
    sc = {S: sp.Integer(7516192768), L: 32, R: sp.Integer(500000000), o: sp.Rational(12, 1000), k: 2}
    log.add(mv.sympy_equal(Sl.subs(sc), 234881024, "S_l = 234881024 B"))
    log.add(mv.sympy_equal(Tio.subs(sc), sp.Rational(15032385536, 1000000000), "T_io = 15.032385536 s"))
    log.add(mv.sympy_equal(sp.simplify(u.subs(sc)), sp.Rational(481762048, 1000000000), "u = 0.481762048 s"))
    log.add(mv.sympy_equal(sp.simplify(Tcold.subs(sc)), sp.Rational(15416385536, 1000000000), "T_cold = 15.416385536 s"))
    log.add(mv.sympy_equal(sp.simplify(Tfirst.subs(sc)), sp.Rational(963524096, 1000000000), "T_first = 0.963524096 s"))
    log.add(mv.sympy_equal(sp.simplify(G.subs(sc)), 16, "G = 16x"))
    log.add(mv.sympy_equal(sp.simplify((L * o).subs(sc)), sp.Rational(384, 1000), "overhead total 0.384 s"))
    log.add(mv.sympy_equal(sp.simplify((Tcold - Tio - L * o).subs(sc)), 0, "15.416385536 = 15.032385536 + 0.384"))
    log.add(mv.sympy_equal(sp.simplify((Tfirst / u).subs(sc)), 2, "T_first = 2 unidades (embedding + camada 0)"))

    Lz, kz, uz, Sz, Rz, oz = z3.Reals("Lz kz uz Sz Rz oz")
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Lz > 0, Rz > 0, uz == Sz / (Lz * Rz) + oz),
            Lz * uz == Sz / Rz + Lz * oz,
        ),
        "Z3: T_cold = L*u = S/R + L*o",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Lz > 0, kz > 0, uz > 0, kz < Lz),
            kz * uz < Lz * uz,
        ),
        "Z3: k < L e u > 0 => T_first < T_cold",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Lz >= 0, oz >= 0, Sz >= 0, Rz > 0),
            Sz / Rz <= Sz / Rz + Lz * oz,
        ),
        "Z3: piso S/R <= S/R + L*o = T_cold",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Lz > 0, kz > 0, uz > 0, z3.Or(kz == 2, kz == 1)),
            (Lz * uz) / (kz * uz) == Lz / kz,
        ),
        "Z3: G = (L*u)/(k*u) = L/k",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
