#!/usr/bin/env python3
"""B-0052 L2 — symbolic proof (SymPy + Z3) for the main-thread serialization bottleneck."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0052:L2_symbolic")
    # Sorted tasks: a >= b >= c >= 0. Parameterize with nonnegative da, db.
    c, da, db = sp.symbols("c da db", nonnegative=True)
    aa = c + db + da
    bb = c + db
    M1 = aa + bb + c
    M2 = sp.Max(aa, bb + c)
    M3 = sp.Max(aa, bb, c)
    log.add(mv.sympy_equal(sp.expand(M1 - (3 * c + 2 * db + da)), 0, "M1 = 3c + 2db + da"))
    log.add(mv.sympy_positive(sp.expand(M1 - M2).subs({c: 1, db: 1, da: 0}), "exemplo M1 > M2 (5 > 3)"))
    log.add(mv.sympy_positive(sp.expand(M2 - M3).subs({c: 1, db: 1, da: 0}), "exemplo M2 > M3 (3 > 2)"))
    log.add(mv.sympy_equal(sp.expand(bb + c - aa), c - da, "b+c-a = c-da"))
    log.add(mv.sympy_equal(sp.simplify(M3 - aa), 0, "M3 = a, pois com a>=b>=c temos Max(a,b,c)=a"))

    # Exact scenario.
    a_v, b_v, c_v = sp.Rational(11, 2), sp.Integer(4), sp.Rational(7, 2)
    m1 = sp.simplify(a_v + b_v + c_v)
    m2 = sp.Max(a_v, b_v + c_v)
    m3 = sp.Max(a_v, b_v, c_v)
    log.add(mv.sympy_equal(m1, 13, "M1 = 13 ms"))
    log.add(mv.sympy_equal(m2, sp.Rational(15, 2), "M2 = 7.5 ms"))
    log.add(mv.sympy_equal(m3, sp.Rational(11, 2), "M3 = 5.5 ms"))
    serial = sp.Integer(3) + sp.Rational(1, 2) + sp.Rational(1, 2)
    log.add(mv.sympy_equal(serial, 4, "T_s = 3 + 0.5 + 0.5 = 4 ms"))
    t1 = serial + 13
    t2 = serial + sp.Rational(15, 2)
    t3 = serial + sp.Rational(11, 2)
    log.add(mv.sympy_equal(t1, 17, "T(1) = 17 ms"))
    log.add(mv.sympy_equal(t2, sp.Rational(23, 2), "T(2) = 11.5 ms"))
    log.add(mv.sympy_equal(t3, sp.Rational(19, 2), "T(3) = 9.5 ms"))
    log.add(mv.sympy_positive(t1 - t3, "T(3) < T(1)"))
    log.add(mv.sympy_equal(t1 / t3, sp.Rational(34, 19), "ganho G(3) = 34/19"))
    log.add(mv.sympy_equal(t1 / serial, sp.Rational(17, 4), "Amdahl = 17/4 = 4.25"))
    log.add(mv.sympy_equal((t1 / t3) / 3, sp.Rational(34, 57), "eficiencia E(3) = 34/57"))
    fps_b = sp.Integer(1000) / t1
    fps_3 = sp.Integer(1000) / t3
    log.add(mv.sympy_equal(fps_b, sp.Rational(1000, 17), "FPS base = 1000/17"))
    log.add(mv.sympy_equal(fps_3, sp.Rational(2000, 19), "FPS 3 = 2000/19"))
    log.add(mv.sympy_equal(fps_3 / fps_b, sp.Rational(34, 19), "ganho de FPS = 34/19"))
    limit = sp.Rational(1000, 60)
    log.add(mv.sympy_positive(t1 - limit, "T(1) > 1000/60 (perde 60 Hz)"))
    log.add(mv.sympy_positive(limit - t3, "T(3) < 1000/60 (cabe em 60 Hz)"))
    log.add(mv.sympy_equal(serial + m3, t3, "T(3) = T_s + a = 9.5 ms (plato em W=3 e W=4)"))
    log.add(mv.sympy_positive(sp.Rational(17, 4) - sp.Rational(34, 19), "Amdahl 4.25 > ganho real 1.789"))

    # Z3: monotonicity, plateau and bounds for sorted tasks a>=b>=c>=0 and ts>0.
    az, bz, cz, tsz = z3.Reals("az bz cz tsz")
    def zmax(x, y):
        return z3.If(x >= y, x, y)
    m1z = az + bz + cz
    m2z = zmax(az, bz + cz)
    m3z = zmax(zmax(az, bz), cz)
    hyp = z3.And(az >= bz, bz >= cz, cz >= 0, tsz > 0)
    log.add(mv.z3_prove(
        z3.Implies(hyp, z3.And(m3z <= m2z, m2z <= m1z)),
        "Z3: makespan LPT monotono nao crescente M3 <= M2 <= M1",
    ))
    log.add(mv.z3_prove(
        z3.Implies(hyp, m3z == az),
        "Z3: para W>=3, makespan = tarefa mais longa a",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(hyp, az <= bz + cz), m2z == bz + cz),
        "Z3: para W=2 e a <= b+c, makespan = b+c",
    ))
    log.add(mv.z3_prove(
        z3.Implies(hyp, tsz + m3z >= tsz + az),
        "Z3: piso T(W) >= T_s + a",
    ))
    log.add(mv.z3_prove(
        z3.Implies(hyp, z3.And(tsz + m3z >= tsz, tsz + m2z >= tsz)),
        "Z3: tempo serial nunca desaparece",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(17) > z3.RealVal(1000) / z3.RealVal(60),
            z3.RealVal(19) / z3.RealVal(2) < z3.RealVal(1000) / z3.RealVal(60),
            z3.RealVal(34) / z3.RealVal(19) > z3.RealVal(1),
            z3.RealVal(17) / z3.RealVal(4) == z3.RealVal(425) / z3.RealVal(100),
            z3.RealVal(34) / z3.RealVal(57) < z3.RealVal(3) / z3.RealVal(5),
        ),
        "Z3: 17 ms perde 60 Hz, 9.5 ms cabe; ganho 34/19 > 1; Amdahl 4.25; eficiencia < 0.6",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
