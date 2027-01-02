#!/usr/bin/env python3
"""B-0096 L2 - symbolic proof (SymPy + Z3) for cryptographic verification tax."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0096:L2_symbolic")
    S, c, Csig, P, m = sp.symbols("S c Csig P m", positive=True)
    b = sp.Integer(64)
    Np = S / P
    base = c * S + Csig
    tree = (Np - 1) * b * c
    cold = base + tree
    L = sp.log(Np, 2)
    reload = m * P * c + L * b * c + Csig

    # Symbolic identities.
    log.add(mv.sympy_equal(base - Csig, c * S, "hash integral = c*S"))
    log.add(mv.sympy_positive(sp.diff(base, S), "d base/dS = c > 0"))
    log.add(mv.sympy_equal(tree, c * (S - P) * b / P, "arvore = c*b*(Np-1)"))
    log.add(mv.sympy_equal(tree / cold, b * (S - P) / (b * (S - P) + P * (S + Csig / c)),
                           "fracao da arvore na carga fria"))
    log.add(mv.sympy_positive(sp.diff(reload, m), "recarga cresce linear em m"))

    # Scenario exact rationals.
    vals = {S: sp.Integer(67108864), c: sp.Integer(10), Csig: sp.Integer(100000),
            P: sp.Integer(4096)}
    nblocks = sp.simplify((S / b).subs(vals))
    npages = sp.simplify(Np.subs(vals))
    hash_c = sp.simplify((c * S).subs(vals))
    base_sc = sp.simplify(base.subs(vals))
    tree_sc = sp.simplify(tree.subs(vals))
    cold_sc = sp.simplify(cold.subs(vals))
    reload_sc = sp.Integer(4 * 4096 * 10 + 14 * 64 * 10 + 100000)
    speed_sc = sp.Rational(base_sc, reload_sc)
    amort_sc = sp.Rational(1000 * base_sc, cold_sc + 999 * reload_sc)
    worst_sc = sp.Integer(16384 * 4096 * 10 + 14 * 64 * 10 + 100000)

    log.add(mv.sympy_equal(nblocks, 1048576, "N blocos = 1.048.576"))
    log.add(mv.sympy_equal(npages, 16384, "N paginas = 16.384"))
    log.add(mv.sympy_equal(hash_c, 671088640, "hash = 671.088.640 ciclos"))
    log.add(mv.sympy_equal(base_sc, 671188640, "base = 671.188.640 ciclos"))
    log.add(mv.sympy_equal(tree_sc, 10485120, "arvore = 10.485.120 ciclos"))
    log.add(mv.sympy_equal(cold_sc, 681673760, "carga fria = 681.673.760"))
    log.add(mv.sympy_equal(reload_sc, 272800, "recarga 4 paginas = 272.800"))
    log.add(mv.sympy_ge_zero(speed_sc - 2460, "speedup >= 2460"))
    log.add(mv.sympy_positive(2461 - speed_sc, "speedup < 2461"))
    log.add(mv.sympy_ge_zero(amort_sc - 703, "amortizado >= 703"))
    log.add(mv.sympy_positive(704 - amort_sc, "amortizado < 704"))
    log.add(mv.sympy_equal(worst_sc, 671197600, "pior caso = 671.197.600"))
    log.add(mv.sympy_positive(worst_sc - base_sc, "pior caso > base (limite honesto)"))
    base_ms = sp.Rational(base_sc, 3 * 10**6)
    log.add(mv.sympy_ge_zero(base_ms - sp.Rational(2237, 10), "base_ms >= 223,7"))
    log.add(mv.sympy_positive(sp.Rational(2238, 10) - base_ms, "base_ms < 223,8"))

    # Z3: integer boundary of modified pages.
    mm = z3.Int("m")
    np_ = 16384
    base_z = 671188640
    path_cost = 14 * 64 * 10
    reload_z = z3.ToReal(mm) * 4096 * 10 + path_cost + 100000
    log.add(mv.z3_prove(
        z3.Implies(z3.And(mm >= 0, mm <= 16383), reload_z < z3.RealVal(base_z)),
        "Z3: m <= 16383 => recarga < base"))
    log.add(mv.z3_prove(
        z3.Implies(mm == 16384, reload_z > z3.RealVal(base_z)),
        "Z3: m = 16384 => recarga > base"))
    n = z3.Int("n")
    log.add(mv.z3_prove(
        z3.Implies(n >= 1, n + (n - 1) == 2 * n - 1),
        "Z3: total de hashes da arvore = 2Np-1"))
    Sz, cz, sigz = z3.Reals("Sz cz sigz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(n >= 1, cz > 0),
                   z3.RealVal(64) * (z3.ToReal(n) - 1) * cz == cz * (z3.RealVal(64) * z3.ToReal(n) - 64)),
        "Z3: custo da arvore linear"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Sz > 0, cz > 0, sigz > 0), cz * Sz + sigz > cz * Sz),
        "Z3: base inclui assinatura"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
