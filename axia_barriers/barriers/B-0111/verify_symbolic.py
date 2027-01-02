#!/usr/bin/env python3
"""B-0111 L2 — symbolic proof (SymPy + Z3) for software tessellation/GS emulation."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0111:L2_symbolic")
    T, G = sp.symbols("T G", positive=True, integer=True)
    cv, ct, cg, ce, cr, cl, cg2, ce2 = sp.symbols("cv ct cg ce cr cl cg2 ce2", positive=True)
    V = (T + 1) ** 2
    Tri = 2 * T ** 2
    H = V * cv + Tri * cr
    E = V * cv + Tri * (ct + cg + 3 * G * ce)
    M = V * cv + Tri * (cl + cg2 + 3 * G * ce2)

    log.add(mv.sympy_equal(V - (T ** 2 + 2 * T + 1), 0, "V=(T+1)^2 expandido"))
    log.add(mv.sympy_equal(Tri, 2 * T ** 2, "Tri=2T^2"))

    vals = {T: 16, G: 4, cv: 8, ct: 4, cg: 12, ce: 6, cr: 2, cl: 1, cg2: 4, ce2: 2}
    Vv = V.subs(vals)
    Triv = Tri.subs(vals)
    Hv = H.subs(vals)
    Ev = E.subs(vals)
    Mv = M.subs(vals)
    log.add(mv.sympy_equal(Vv, 289, "V(16) = 289 vertices"))
    log.add(mv.sympy_equal(Triv, 512, "Tri(16) = 512 triangulos"))
    log.add(mv.sympy_equal(Hv, 3336, "H = 3336 ciclos (hardware)"))
    log.add(mv.sympy_equal(Ev, 47368, "E = 47368 ciclos (emulacao)"))
    log.add(mv.sympy_equal(Mv, 17160, "M = 17160 ciclos (mecanismo)"))

    # Exact cost decomposition identities.
    log.add(mv.sympy_equal(Ev - (Vv * 8 + Triv * 4 + Triv * 12 + Triv * 3 * 4 * 6), 0,
                           "E = V*cv + Tri*(ct+cg+3Gce)"))
    log.add(mv.sympy_equal(Mv - (Vv * 8 + Triv * (1 + 4 + 3 * 4 * 2)), 0,
                           "M = 2312 + 512*29"))
    log.add(mv.sympy_equal(Ev - Mv, 30208, "E - M = 30208 ciclos"))
    log.add(mv.sympy_equal(Ev - Mv, Triv * ((4 - 1) + (12 - 4) + 3 * 4 * (6 - 2)), "diferenca exata por triangulo"))

    # Ratio identities in exact rationals.
    reh = sp.Rational(int(Ev), int(Hv))
    rmh = sp.Rational(int(Mv), int(Hv))
    gem = sp.Rational(int(Ev), int(Mv))
    log.add(mv.sympy_equal(reh, sp.Rational(5921, 417), "E/H = 5921/417"))
    log.add(mv.sympy_equal(rmh, sp.Rational(1430, 278), "M/H = 1430/278"))
    log.add(mv.sympy_equal(gem, sp.Rational(11842, 4290), "E/M = 11842/4290"))
    log.add(mv.sympy_positive(reh - 14, "E/H > 14"))
    log.add(mv.sympy_positive(rmh - 5, "M/H > 5"))
    log.add(mv.sympy_positive(gem - 2, "E/M > 2"))

    # Z3: general cost inequality under monotone cost reductions.
    Tri_z, G_z = z3.Ints("Tri_z G_z")
    ctz, cgz, cez, clz, cg2z, ce2z = z3.Reals("ctz cgz cez clz cg2z ce2z")
    diff = Tri_z * ((ctz - clz) + (cgz - cg2z) + 3 * G_z * (cez - ce2z))
    claim = z3.Implies(
        z3.And(Tri_z > 0, G_z > 0, ctz >= clz, cgz >= cg2z, cez >= ce2z,
               z3.Or(ctz > clz, cgz > cg2z, cez > ce2z)),
        diff > 0,
    )
    log.add(mv.z3_prove(claim, "Z3: reducao de custos por primitiva implica E-M>0"))

    # Z3 quadratic vertex/triangle counts are exact and increasing.
    tz = z3.Int("tz")
    log.add(mv.z3_prove(z3.Implies(tz >= 1, (tz + 1) * (tz + 1) == tz * tz + 2 * tz + 1),
                        "Z3: V(T)=T^2+2T+1"))
    log.add(mv.z3_prove(z3.Implies(z3.And(tz >= 1, tz < 16), 2 * tz * tz < 512),
                        "Z3: Tri(T) < Tri(16) para T<16"))
    # Z3 concrete scenario ordering.
    log.add(mv.z3_prove(z3.And(z3.IntVal(47368) > z3.IntVal(17160), z3.IntVal(17160) > z3.IntVal(3336)),
                        "Z3: E > M > H no cenario T=16,G=4"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
