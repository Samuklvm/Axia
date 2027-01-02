#!/usr/bin/env python3
"""B-0088 L2 — symbolic proof (SymPy + Z3) for the backdrop filter fill-rate wall."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0088:L2_symbolic")
    W, H, F, r, K = sp.symbols("W H F r K", positive=True)
    N = W * H
    taps = 2 * (2 * r + 1)
    t = N * taps / F

    log.add(mv.sympy_equal(taps - (4 * r + 2), 0, "k(r) = 4r + 2 taps/pixel"))
    log.add(mv.sympy_positive(sp.diff(t, r), "dt/dr = 4WH/F > 0 (monotono em r)"))
    log.add(mv.sympy_equal(sp.diff(t, r), 4 * N / F, "derivada exata 4WH/F"))

    vals = {W: sp.Integer(1920), H: sp.Integer(1080), F: sp.Integer(8) * 10**9}
    t24 = sp.simplify(t.subs(vals).subs(r, 24))
    t15 = sp.simplify(t.subs(vals).subs(r, 15))
    t16 = sp.simplify(t.subs(vals).subs(r, 16))
    budget = sp.Rational(1, 60)
    log.add(mv.sympy_equal(t24 * 1000, sp.Rational(254016, 10000), "t(24) = 25.4016 ms"))
    log.add(mv.sympy_ge_zero(budget - t15, "t(15) = 16.0704 ms <= 1/60 s"))
    log.add(mv.sympy_positive(t16 - budget, "t(16) = 17.1072 ms > 1/60 s"))

    k_max = sp.simplify((F / (60 * N)).subs(vals))
    log.add(mv.sympy_ge_zero(k_max - 64, "k_max > 64 taps"))
    log.add(mv.sympy_ge_zero(65 - k_max, "k_max < 65 taps"))

    k_amort = sp.simplify((1 + taps / K).subs({r: 24, K: 30}))
    log.add(mv.sympy_equal(k_amort, sp.Rational(64, 15), "k_amort = 1 + 98/30 = 64/15"))
    gain = sp.simplify((taps / (1 + taps / K)).subs({r: 24, K: 30}))
    log.add(mv.sympy_equal(gain, sp.Rational(735, 32), "ganho = 735/32 = 22.96875"))
    t_amort_ms = sp.simplify(t.subs(vals).subs(r, 24) * (1 + sp.Integer(98) / 30) / 98 * 1000)
    log.add(mv.sympy_equal(t_amort_ms, sp.Rational(3456, 3125), "t_amort = 1.10592 ms"))
    log.add(mv.sympy_ge_zero(budget * 1000 - t_amort_ms, "cache amortizado cabe em 60 fps"))

    # Z3: integer radius boundary for the 1080p/8e9 scenario.
    rz = z3.Int("r")
    px = 2073600
    fill = 8000000000
    fits = (4 * rz + 2) * px * 60 <= fill
    log.add(mv.z3_prove(z3.Implies(z3.And(rz >= 0, fits), rz <= 15),
                        "Z3: (4r+2)*N*60 <= F e r>=0 => r <= 15"))
    log.add(mv.z3_prove(z3.Implies(rz == 15, fits), "Z3: r=15 cabe em 60 fps"))
    log.add(mv.z3_prove(z3.Implies(rz == 16, z3.Not(fits)), "Z3: r=16 nao cabe em 60 fps"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
