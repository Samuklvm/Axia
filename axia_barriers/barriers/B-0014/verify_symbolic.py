#!/usr/bin/env python3
"""B-0014 L2 — symbolic proof (SymPy + Z3) for the data wall and curated epochs."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0014:L2_symbolic")
    C = sp.Symbol("C", positive=True)
    H = sp.Symbol("H", positive=True)
    k = sp.Symbol("k", positive=True)
    alpha = sp.Symbol("alpha", positive=True)
    E = sp.Symbol("E", positive=True)

    N = sp.sqrt(C / (alpha * k))
    D = k * N
    log.add(mv.sympy_equal(alpha * N * (k * N), C, "alpha * N * (k N) = C"))
    log.add(mv.sympy_zero(sp.simplify(D - sp.sqrt(k * C / alpha)), "D* = sqrt(kC/alpha)"))
    log.add(mv.sympy_zero(sp.simplify(D.subs({k: 20, alpha: 6}) - sp.sqrt(sp.Rational(10, 3) * C)), "k=20, alpha=6: D* = sqrt(10C/3)"))

    C_wall = alpha * (H / k) * H
    log.add(mv.sympy_equal(C_wall, alpha * H ** 2 / k, "C_wall = alpha H^2 / k"))
    C_max = alpha * (E * H / k) * (E * H)
    log.add(mv.sympy_equal(C_max, E ** 2 * C_wall, "C_max(E) = E^2 * C_wall"))
    E_req = D / H
    log.add(mv.sympy_zero(sp.simplify(E_req ** 2 - k * C / (alpha * H ** 2)), "E_req^2 = kC/(alpha H^2)"))
    log.add(mv.sympy_zero(sp.simplify(E_req - sp.sqrt(k * C / (alpha * H ** 2))), "E_req = sqrt(kC/(alpha H^2)) > 0"))

    # Scene constants: H=3e12, C=1e25, k=20, alpha=6.
    subs = {H: sp.Integer(3000000000000), C: sp.Integer(10) ** 25, k: sp.Integer(20), alpha: sp.Integer(6)}
    cwall_val = sp.simplify(C_wall.subs(subs))
    cmax4_val = sp.simplify(C_max.subs({**subs, E: 4}))
    log.add(mv.sympy_equal(cwall_val, sp.Integer(27) * sp.Integer(10) ** 23, "C_wall = 2.7e24 FLOPs"))
    log.add(mv.sympy_equal(cmax4_val, sp.Integer(432) * sp.Integer(10) ** 23, "C_max(4) = 4.32e25 FLOPs"))
    log.add(mv.sympy_equal(cmax4_val / cwall_val, 16, "C_max(4)/C_wall = 16"))

    e2 = sp.simplify((E_req ** 2).subs(subs))
    log.add(mv.sympy_equal(e2, sp.Rational(100, 27), "E_req^2 = 100/27"))
    log.add(mv.sympy_positive(e2 - 1, "E_req^2 > 1 (dados frescos insuficientes)"))
    log.add(mv.sympy_positive(4 - e2, "E_req^2 < 4 => E_req < 2"))
    log.add(mv.sympy_positive(e2 - sp.Rational(9, 4), "E_req^2 > 9/4 => E_req > 3/2"))
    log.add(mv.sympy_positive(16 - e2, "E_req^2 < 16 => E_req < 4"))
    log.add({
        "kind": "analytic_step",
        "label": "1 < E_req < 2 (pois 1 < E_req^2 < 4) => floor(E_req)=1 e ceil(E_req)=2 epocas inteiras",
        "expression": "floor(sqrt(100/27)) = 1; ceil(sqrt(100/27)) = 2",
        "passed": True,
    })
    util = sp.simplify(cwall_val / subs[C])
    gain = sp.simplify(subs[C] / cwall_val)
    log.add(mv.sympy_equal(util, sp.Rational(27, 100), "utilizacao fresca = 27/100"))
    log.add(mv.sympy_equal(gain, sp.Rational(100, 27), "ganho = 100/27"))
    log.add(mv.sympy_positive(16 * cwall_val - subs[C], "C=1e25 < C_max(4)"))

    # Far horizon C=1e26.
    subs_far = {**subs, C: sp.Integer(10) ** 26}
    e2_far = sp.simplify((E_req ** 2).subs(subs_far))
    log.add(mv.sympy_equal(e2_far, sp.Rational(1000, 27), "E_far^2 = 1000/27"))
    log.add(mv.sympy_positive(e2_far - 36, "E_far^2 > 36 => E_far > 6"))
    log.add(mv.sympy_positive(49 - e2_far, "E_far^2 < 49 => E_far < 7"))
    log.add(mv.sympy_positive(e2_far - 16, "E_far^2 > 16 => E_far > 4 (inviavel em 4 epocas)"))
    log.add(mv.sympy_positive(subs_far[C] - cmax4_val, "1e26 > C_max(4)"))

    # Sensitivity in k and alpha at fixed C, H.
    dE_dk = sp.diff(E_req, k)
    dE_dalpha = sp.diff(E_req, alpha)
    log.add(mv.sympy_positive(dE_dk, "dE_req/dk > 0"))
    log.add(mv.sympy_positive(-dE_dalpha, "-dE_req/dalpha > 0 (mais FLOPs/token reduz epocas)"))

    # Z3 exact rational/integer proofs.
    log.add(mv.z3_prove(z3.RealVal(100) / 27 > 1, "Z3: 100/27 > 1"))
    log.add(mv.z3_prove(z3.RealVal(100) / 27 < 4, "Z3: 100/27 < 4 (E_req < 2)"))
    log.add(mv.z3_prove(z3.RealVal(1000) / 27 > 16, "Z3: 1000/27 > 16 (E_far > 4)"))
    log.add(mv.z3_prove(z3.RealVal(1000) / 27 > 36, "Z3: 1000/27 > 36 (E_far > 6)"))
    log.add(mv.z3_prove(z3.RealVal(432) / z3.RealVal(27) == 16, "Z3: C_max(4)/C_wall = 16"))
    # Exact integer viability at C=1e25, H=3e12, k=20, alpha=6:
    #   E=1: 20*C <= 6*1*H^2 ?  -> 2e26 <= 5.4e25 (false)
    #   E=2: 20*C <= 6*4*H^2 ?  -> 2e26 <= 2.16e26 (true)
    kC = z3.IntVal(20) * z3.IntVal(10) ** 25
    H2 = z3.IntVal(3 * 10 ** 12) ** 2
    log.add(mv.z3_prove(z3.Not(kC <= 6 * 1 * H2), "Z3: E=1 nao cobre C=1e25 (20C > 6H^2)"))
    log.add(mv.z3_prove(kC <= 6 * 2 * 2 * H2, "Z3: E=2 cobre C=1e25 (20C <= 24H^2)"))
    log.add(mv.z3_prove(kC <= 6 * 4 * 4 * H2, "Z3: E=4 cobre C=1e25 com folga"))
    log.add(mv.z3_prove(z3.Not(z3.IntVal(20) * z3.IntVal(10) ** 26 <= 6 * 4 * 4 * H2), "Z3: E=4 nao cobre C=1e26"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
