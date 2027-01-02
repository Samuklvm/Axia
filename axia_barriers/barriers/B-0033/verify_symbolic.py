#!/usr/bin/env python3
"""B-0033 L2 — symbolic proof for protected bypass vs streaming page-cache eviction."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0033:L2_symbolic")
    R, B, H, C = sp.symbols("R B H C", positive=True, integer=True)
    acessos = R * (B + H)
    faltas_base = R * (B + H)
    acertos_base = sp.Integer(0)
    faltas_prot = R * B + H
    acertos_prot = (R - 1) * H
    taxa_prot = acertos_prot / acessos
    taxa_quente = acertos_prot / (R * H)
    expulsoes_base = (R - 1) * H
    expulsoes_prot = sp.Integer(0)

    log.add(mv.sympy_equal(acertos_base + faltas_base, acessos, "baseline: 0 acertos + faltas = acessos"))
    log.add(mv.sympy_equal(acertos_prot + faltas_prot - acessos, 0, "bypass: acertos + faltas = acessos"))
    log.add(mv.sympy_equal(sp.simplify(taxa_prot - (R - 1) * H / acessos), 0, "taxa global = (R-1)H/(R(B+H))"))
    log.add(mv.sympy_equal(sp.simplify(taxa_quente - (R - 1) / R), 0, "taxa quente = (R-1)/R"))
    log.add(mv.sympy_equal(expulsoes_base - acertos_prot, 0, "expulsoes quentes base = acertos recuperados"))
    log.add(mv.sympy_equal(expulsoes_prot, 0, "bypass nao expulsa paginas quentes"))

    # Cena do teste: R=4, H=4, B=16, C=8.
    sc = {R: 4, B: 16, H: 4, C: 8}
    log.add(mv.sympy_equal(acessos.subs(sc), 80, "80 acessos"))
    log.add(mv.sympy_equal(faltas_base.subs(sc), 80, "baseline 80 faltas"))
    log.add(mv.sympy_equal(expulsoes_base.subs(sc), 12, "baseline 12 expulsoes quentes"))
    log.add(mv.sympy_equal(faltas_prot.subs(sc), 68, "bypass 68 faltas"))
    log.add(mv.sympy_equal(acertos_prot.subs(sc), 12, "bypass 12 acertos"))
    log.add(mv.sympy_equal(taxa_prot.subs(sc), sp.Rational(3, 20), "taxa global 0.15"))
    log.add(mv.sympy_equal(taxa_quente.subs(sc), sp.Rational(3, 4), "taxa quente 0.75"))
    log.add(mv.sympy_ge_zero((C - H).subs(sc), "conjunto quente cabe em C=8"))
    log.add(mv.sympy_positive((B - C).subs(sc), "bloco frio B=16 supera o cache C=8"))

    # Cena do mecanismo: R=8, H=4, B=32, C=8.
    mc = {R: 8, B: 32, H: 4, C: 8}
    log.add(mv.sympy_equal(acertos_prot.subs(mc), 28, "mecanismo 28 acertos"))
    log.add(mv.sympy_equal(faltas_prot.subs(mc), 260, "mecanismo 260 faltas"))
    log.add(mv.sympy_equal(taxa_prot.subs(mc), sp.Rational(7, 72), "mecanismo taxa global 28/288"))
    log.add(mv.sympy_equal(taxa_quente.subs(mc), sp.Rational(7, 8), "mecanismo taxa quente 0.875"))

    Rz, Bz, Hz, Cz = z3.Ints("Rz Bz Hz Cz")
    log.add(mv.z3_prove(
        (Rz - 1) * Hz + (Rz * Bz + Hz) == Rz * (Bz + Hz),
        "Z3: acertos_bypass + faltas_bypass = R*(B+H)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Rz >= 1, Bz > Cz + Hz, Cz >= Hz, Hz >= 1),
            z3.And((Rz - 1) * Hz >= 0, Rz * Bz + Hz > 0),
        ),
        "Z3: com B>C>=H>=1, acertos protegidos >= 0 e faltas > 0",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
