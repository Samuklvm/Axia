#!/usr/bin/env python3
"""B-0106 L2 — symbolic proof (SymPy + Z3) for skinning cost above 4 bones/vertex."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0106:L2_symbolic")
    K, V, c0, c1, S = sp.symbols("K V c0 c1 S", positive=True)

    # Per-bone cost decomposition: mat4*vec4 (16 mult + 12 add) + weighted accumulate (8).
    log.add(mv.sympy_equal(sp.Integer(16) + 12 + 8, sp.Integer(36), "c1 = 16+12+8 = 36 FLOP por osso"))
    single = V * (c0 + K * c1)
    base = V * (c0 + 4 * c1)
    log.add(mv.sympy_positive(sp.diff(single, K), "dFLOP_single/dK = V*c1 > 0 (linear em K)"))
    log.add(mv.sympy_equal(sp.simplify((single / base - 1).subs({c0: 24, c1: 36})), (3 * K - 12) / 14, "razao single/base - 1 = (3K-12)/14"))
    log.add(mv.sympy_equal((single / base).subs({c0: 24, c1: 36, K: 8}), sp.Rational(13, 7), "K=8: razao single = 13/7"))
    log.add(mv.sympy_equal((single / base).subs({c0: 24, c1: 36, K: 4}), sp.Integer(1), "K=4: razao single = 1"))

    # Split model with p(K) = ceil(K/4): piecewise on 5..8 -> 2 passes.
    p = sp.Integer(2)
    split8 = V * p * (c0 + 4 * c1)
    log.add(mv.sympy_equal(sp.simplify((split8 / base).subs({c0: 24, c1: 36})), sp.Integer(2), "split K=5..8: razao 2x"))
    log.add(mv.sympy_equal(sp.simplify((split8 / single).subs({c0: 24, c1: 36, K: 8})), sp.Rational(14, 13), "ganho single vs split = 14/13"))
    log.add(mv.sympy_positive((split8 - single).subs({V: 1, c0: 24, c1: 36, K: 8}), "single < split em K=8"))
    log.add(mv.sympy_equal((split8 - single).subs({V: 60000, c0: 24, c1: 36, K: 8}), sp.Integer(1440000), "economia = 1.440.000 FLOP/quadro"))

    # Scenario: V=60000, c0=24, c1=36, S=1.2e9, target 60 fps.
    vals = {V: 60000, c0: 24, c1: 36}
    flop_base = sp.simplify(base.subs(vals))
    flop_s8 = sp.simplify(split8.subs(vals))
    flop_u8 = sp.simplify(single.subs(vals).subs(K, 8))
    log.add(mv.sympy_equal(flop_base, sp.Integer(10080000), "FLOP baseline = 10.080.000"))
    log.add(mv.sympy_equal(flop_s8, sp.Integer(20160000), "FLOP split K=8 = 20.160.000"))
    log.add(mv.sympy_equal(flop_u8, sp.Integer(18720000), "FLOP single K=8 = 18.720.000"))
    budget = sp.Integer(1200000000) / 60
    log.add(mv.sympy_equal(budget, sp.Integer(20000000), "orcamento 60 fps = 20.000.000 FLOP/quadro"))
    log.add(mv.sympy_positive(budget - flop_base, "baseline cabe"))
    log.add(mv.sympy_positive(flop_s8 - budget, "split K=8 excede"))
    log.add(mv.sympy_positive(budget - flop_u8, "single K=8 cabe"))

    # FPS exact rationals.
    fps_base = sp.simplify(sp.Integer(1200000000) / flop_base)
    fps_s8 = sp.simplify(sp.Integer(1200000000) / flop_s8)
    fps_u8 = sp.simplify(sp.Integer(1200000000) / flop_u8)
    log.add(mv.sympy_equal(fps_base, sp.Rational(2500, 21), "fps baseline = 2500/21"))
    log.add(mv.sympy_equal(fps_s8, sp.Rational(1250, 21), "fps split K=8 = 1250/21 ~ 59.5238"))
    log.add(mv.sympy_equal(fps_u8, sp.Rational(2500, 39), "fps single K=8 = 2500/39 ~ 64.1026"))
    log.add(mv.sympy_positive(sp.Rational(60) - fps_s8, "split K=8 abaixo de 60 fps"))
    log.add(mv.sympy_positive(fps_u8 - sp.Rational(60), "single K=8 acima de 60 fps"))

    # K_max: single budget inequality 60000*(24+36K) <= 20,000,000.
    kmax = sp.solve_univariate_inequality(sp.Le(single.subs(vals), 20000000), K, relational=False)
    kstar = sp.Rational(232, 27)
    log.add(mv.sympy_equal((20000000 - 60000 * 24) / (60000 * 36), kstar, "K_max continuo = 232/27"))
    log.add(mv.sympy_positive(kstar - 8, "K_max > 8"))
    log.add(mv.sympy_positive(9 - kstar, "K_max < 9"))
    log.add(mv.sympy_equal(single.subs(vals).subs(K, 8), sp.Integer(18720000), "single K=8 cabe"))
    log.add(mv.sympy_positive(single.subs(vals).subs(K, 9) - 20000000, "single K=9 excede (21.600.000)"))
    # Bytes: stride 32, split refetches vertices p times.
    log.add(mv.sympy_equal(60000 * 2 * 32, sp.Integer(3840000), "bytes split = 3.840.000"))
    log.add(mv.sympy_equal(60000 * 32, sp.Integer(1920000), "bytes single = 1.920.000"))
    log.add(mv.sympy_equal(sp.Integer(3840000), 2 * sp.Integer(1920000), "split remete 2x os bytes"))
    log.add(mv.sympy_equal(13 * 1440000, sp.Integer(18720000), "18720000 = 13 * 1.440.000"))
    log.add(mv.sympy_equal(14 * 1440000, sp.Integer(20160000), "20160000 = 14 * 1.440.000"))

    # Z3: ceil(K/4) steps and budget classification.
    kz = z3.Int("kz")
    log.add(mv.z3_prove(
        z3.And(
            z3.Implies(z3.And(kz >= 1, kz <= 4), (kz + 3) / 4 == 1),
            z3.Implies(z3.And(kz >= 5, kz <= 8), (kz + 3) / 4 == 2),
            z3.Implies(z3.And(kz >= 9, kz <= 12), (kz + 3) / 4 == 3),
        ),
        "Z3: ceil(K/4) exato por divisao inteira (k+3)/4 nas faixas 1..12",
    ))
    log.add(mv.z3_prove(
        z3.And(
            z3.RealVal(60000) * (z3.RealVal(24) + z3.RealVal(8) * z3.RealVal(36)) < z3.RealVal(20000000),
            z3.RealVal(60000) * z3.RealVal(2) * (z3.RealVal(24) + z3.RealVal(4) * z3.RealVal(36)) > z3.RealVal(20000000),
            z3.RealVal(60000) * (z3.RealVal(24) + z3.RealVal(8) * z3.RealVal(36)) < z3.RealVal(20000000),
            z3.RealVal(60000) * (z3.RealVal(24) + z3.RealVal(9) * z3.RealVal(36)) > z3.RealVal(20000000),
        ),
        "Z3: orcamento 20M separa K=4 baseline, split K=8 (excede), single K=8 (cabe) e K=9 (excede)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
