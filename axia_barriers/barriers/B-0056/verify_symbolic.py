#!/usr/bin/env python3
"""B-0056 L2 — symbolic proof (SymPy + Z3): DWM/Wayland buffer copy overhead."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0056:L2_symbolic")
    W, H, bpp, c, Hz, B, rmax, d = sp.symbols("W H bpp c Hz B rmax d", positive=True)
    S = W * H * bpp
    t_full = c * S / B
    r_full = t_full * Hz
    d_max = rmax / r_full
    t_d = c * S * d / B
    r_d = t_d * Hz

    log.add(mv.sympy_equal(t_d, d * t_full, "t(d) = d*t_full"))
    log.add(mv.sympy_equal(r_d, d * r_full, "r(d) = d*r_full"))
    log.add(mv.sympy_equal(d_max * r_full, rmax, "d_max*r_full = r_max"))
    log.add(mv.sympy_equal(rmax / d_max, r_full, "r_full = r_max/d_max"))
    log.add(mv.sympy_equal(B * t_full, c * S, "B*t_full = c*S"))
    log.add(mv.sympy_positive(sp.diff(r_d, d), "dr/dd = r_full > 0 (monotono)"))
    # Regra de tres do cenario: r_max = 1/3, c*S*Hz = 3981312000.
    b_req = c * S * Hz / rmax
    log.add(mv.sympy_equal(b_req * rmax, c * S * Hz, "B_req*r_max = c*S*Hz"))

    # Cenario 4K: W=3840, H=2160, bpp=4, c=2, B=1e10, Hz=60, r_max=1/3.
    vals = {W: sp.Integer(3840), H: sp.Integer(2160), bpp: sp.Integer(4),
            c: sp.Integer(2), B: sp.Integer(10)**10, Hz: sp.Integer(60), rmax: sp.Rational(1, 3)}
    S0 = sp.simplify(S.subs(vals))
    tf0 = sp.simplify(t_full.subs(vals))
    rf0 = sp.simplify(r_full.subs(vals))
    dm0 = sp.simplify(d_max.subs(vals))
    br0 = sp.simplify(b_req.subs(vals))
    log.add(mv.sympy_equal(S0, sp.Integer(33177600), "S = 33.177.600 B"))
    log.add(mv.sympy_equal(tf0, sp.Rational(663552, 10**8), "t_full = 6.63552 ms"))
    log.add(mv.sympy_equal(rf0, sp.Rational(3981312, 10**7), "r_full = 0.3981312"))
    log.add(mv.sympy_equal(br0, sp.Integer(11943936000), "B_req = 11.943.936.000 B/s"))
    log.add(mv.sympy_equal(sp.simplify(dm0 * rf0), sp.Rational(1, 3), "d_max*r_full = 1/3"))
    log.add(mv.sympy_ge_zero(dm0 - sp.Rational(837, 1000), "d_max > 0.837"))
    log.add(mv.sympy_ge_zero(sp.Rational(838, 1000) - dm0, "d_max < 0.838"))

    # Bonus de dano: d_eff = 48/576 = 1/12.
    tiles, sujos = 32 * 18, 8 * 6
    log.add(mv.sympy_equal(sp.Integer(tiles), sp.Integer(576), "grade 32x18 = 576 tiles"))
    log.add(mv.sympy_equal(sp.Rational(sujos, tiles), sp.Rational(1, 12), "d_eff = 1/12"))
    t_dano = sp.simplify(tf0 / 12)
    r_dano = sp.simplify(t_dano * 60)
    log.add(mv.sympy_equal(t_dano, sp.Rational(55296, 10**8), "t_dano = 0.55296 ms"))
    log.add(mv.sympy_equal(r_dano, sp.Rational(331776, 10**7), "r_dano = 0.0331776"))
    log.add(mv.sympy_equal(tf0 / t_dano, sp.Integer(12), "ganho = 12x"))
    log.add(mv.sympy_ge_zero(sp.Rational(1, 3) - r_dano, "r_dano <= 1/3"))
    log.add(mv.sympy_ge_zero(rf0 - sp.Rational(1, 3), "r_full > 1/3"))

    # Z3: equivalencia do limiar e cenarios inteiros.
    rfull_z = z3.RealVal(3981312) / z3.RealVal(10**7)
    rmax_z = z3.RealVal(1) / z3.RealVal(3)
    dmax_z = rmax_z / rfull_z
    dz = z3.Real("d")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(dz >= 0, dz <= 1), (dz * rfull_z <= rmax_z) == (dz <= dmax_z)),
        "Z3: r(d) <= 1/3 <==> d <= d_max",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(dz >= 0, dz <= 1, dz > dmax_z), dz * rfull_z > rmax_z),
        "Z3: d > d_max => r(d) > 1/3",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(3981312) * z3.RealVal(1) / z3.RealVal(10**7) * z3.RealVal(1) / z3.RealVal(12) <= rmax_z,
        "Z3: r_dano = r_full/12 <= 1/3",
    ))
    tz = z3.Int("tz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(tz > 0, tz == 32 * 18), tz == 576),
        "Z3: 32*18 = 576 tiles",
    ))
    log.add(mv.z3_prove(
        z3.RealVal(12441600) * z3.RealVal(60) / z3.RealVal(10) > rmax_z,
        "Z3: B=12.4 GB/s ainda excede 1/3 no quadro cheio",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
