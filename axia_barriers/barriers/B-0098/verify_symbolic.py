#!/usr/bin/env python3
"""B-0098 L2 - symbolic proof (SymPy + Z3) for global heap lock contention."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0098:L2_symbolic")
    T, A, tl, W, ta = sp.symbols("T A tl W ta", positive=True)
    base = W / T + T * A * tl
    single = W + A * tl
    mech = W / T + A * ta

    log.add(mv.sympy_equal(base - single, (T - 1) * (A * tl - W / T),
                           "F_base - F_single = (T-1)(A*tl - W/T)"))
    log.add(mv.sympy_equal(base - mech, A * (T * tl - ta),
                           "F_base - F_mec = A*(T*tl - ta)"))
    log.add(mv.sympy_equal(sp.diff(base, T), A * tl - W / T**2,
                           "dF_base/dT = A*tl - W/T^2"))
    log.add(mv.sympy_equal(sp.diff(mech, T), -W / T**2, "dF_mec/dT = -W/T^2 < 0"))
    log.add(mv.sympy_positive(W / T**2, "trabalho paralelo decresce com T"))
    log.add(mv.sympy_equal(sp.diff(single, A), tl, "monothread cresce A*tl"))

    vals = {T: sp.Integer(8), A: sp.Integer(50000), tl: sp.Rational(1, 10**7),
            W: sp.Rational(8, 1000), ta: sp.Rational(2, 10**9)}
    base_sc = sp.simplify(base.subs(vals))
    single_sc = sp.simplify(single.subs(vals))
    mech_sc = sp.simplify(mech.subs(vals))
    serial_sc = sp.simplify((T * A * tl).subs(vals))
    fps_base = sp.simplify(1 / base_sc)
    fps_mech = sp.simplify(1 / mech_sc)
    scaling = sp.simplify(single_sc / base_sc)
    speed = sp.simplify(base_sc / mech_sc)
    speed_single = sp.simplify(single_sc / mech_sc)

    log.add(mv.sympy_equal(serial_sc, sp.Rational(4, 100), "40 ms serializados"))
    log.add(mv.sympy_equal(base_sc, sp.Rational(41, 1000), "F_base = 41 ms"))
    log.add(mv.sympy_equal(single_sc, sp.Rational(13, 1000), "F_single = 13 ms"))
    log.add(mv.sympy_equal(mech_sc, sp.Rational(11, 10000), "F_mec = 1,1 ms"))
    log.add(mv.sympy_positive(base_sc - single_sc, "escalonamento negativo: 8 threads pior que 1"))
    log.add(mv.sympy_ge_zero(fps_base - sp.Rational(2439, 100), "fps_base >= 24,39"))
    log.add(mv.sympy_positive(sp.Rational(2440, 100) - fps_base, "fps_base < 24,40"))
    log.add(mv.sympy_ge_zero(fps_mech - sp.Rational(909, 1), "fps_mech >= 909"))
    log.add(mv.sympy_positive(sp.Rational(910, 1) - fps_mech, "fps_mech < 910"))
    log.add(mv.sympy_ge_zero(speed - 37, "speedup >= 37"))
    log.add(mv.sympy_positive(sp.Rational(373, 10) - speed, "speedup < 37,3"))
    log.add(mv.sympy_positive(sp.Rational(318, 1000) - scaling, "scaling < 0,318"))
    log.add(mv.sympy_ge_zero(scaling - sp.Rational(316, 1000), "scaling >= 0,316"))
    log.add(mv.sympy_positive(speed_single - sp.Rational(118, 10), "speedup vs monothread > 11,8"))

    # Z3: scaling/negative scaling boundary and arena win condition.
    Tz, Az, tlz, Wz, taz = z3.Reals("Tz Az tlz Wz taz")
    basez = Wz / Tz + Tz * Az * tlz
    mechz = Wz / Tz + Az * taz
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Tz >= 1, Az > 0, tlz > 0, taz > 0, Tz * tlz > taz),
                   basez > mechz),
        "Z3: T*tl > ta => baseline > arena"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Tz >= 1, Az > 0, tlz > 0, taz > 0, Tz * tlz == taz),
                   basez == mechz),
        "Z3: T*tl == ta => empate"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Tz >= 1, Az > 0, tlz > 0, Wz > 0, taz > 0),
                   mechz >= Az * taz),
        "Z3: custo de arena nunca abaixo de A*ta"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Tz > 1, Az > 0, tlz > 0, Wz > 0, Az * tlz > Wz / Tz),
                   basez > Wz + Az * tlz),
        "Z3: escalonamento negativo quando A*tl > W/T"))
    log.add(mv.z3_prove(
        z3.RealVal(41) / 1000 > z3.RealVal(11) / 10000,
        "Z3: cena 41 ms baseline > 1,1 ms arena"))
    log.add(mv.z3_prove(
        z3.RealVal(13) / 1000 / (z3.RealVal(41) / 1000) < z3.RealVal(1),
        "Z3: cena escalonamento 13/41 < 1"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
