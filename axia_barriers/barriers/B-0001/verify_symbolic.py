#!/usr/bin/env python3
"""B-0001 L2 — symbolic proof (SymPy + Z3) for Landauer's principle and the
reversible-erasure mechanism used by Axia.

Every algebraic step is asserted programmatically; no step is taken on trust.
"""

from __future__ import annotations

import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
from sympy.logic.boolalg import Equivalent, Xor, simplify_logic  # noqa: E402

import math_verifier as mv  # noqa: E402


def landauer_symbolic(log: mv.EvidenceLog):
    kb, T, Q = sp.symbols("k_B T Q", positive=True)
    d = sp.symbols("d", nonnegative=True)

    # 1) Entropy of an equiprobable source with N = 2^n states: S = k_B ln(N).
    for n in range(0, 9):
        N = sp.Integer(2) ** n
        S = kb * sp.log(N)
        log.add(mv.sympy_equal(S, n * kb * sp.log(2), f"S(2^{n}) = {n} kB ln2"))

    # 2) Erasing one bit: Delta S_system = S_after - S_before = -kB ln 2.
    delta_sys = kb * sp.log(1) - kb * sp.log(2)
    log.add(mv.sympy_equal(delta_sys, -kb * sp.log(2), "Delta S_system (1 bit)"))

    # 3) Second law: Delta S_system + Q/T >= 0  <=>  Q >= kB T ln 2.
    #    With Q = kB T ln 2 + d (d >= 0), the universe entropy is d/T >= 0.
    universe = delta_sys + (kb * T * sp.log(2) + d) / T
    log.add(mv.sympy_equal(universe, d / T, "Delta S_universe = d/T"))
    log.add(mv.sympy_ge_zero(universe, "Delta S_universe >= 0"))
    # Tightness: d = 0 gives exactly zero entropy production.
    log.add(
        mv.sympy_zero(
            universe.subs(d, 0), "reversible limit yields zero entropy production"
        )
    )

    # 4) Energy bound: Q_min = kB T ln 2; derivative w.r.t. T and linearity in n.
    E1 = kb * T * sp.log(2)
    log.add(mv.sympy_equal(sp.diff(E1, T), kb * sp.log(2), "dE/dT = kB ln2"))
    log.add(mv.sympy_positive(sp.diff(E1, T), "dE/dT > 0"))
    log.add(mv.sympy_zero(sp.diff(E1, T, 2), "d2E/dT2 = 0"))
    n = sp.Symbol("n", integer=True, nonnegative=True)
    i = sp.Symbol("i", integer=True, positive=True)
    log.add(
        mv.sympy_equal(
            sp.summation(E1, (i, 1, n)), n * E1, "n-bit erasure bound is linear"
        )
    )

    # 5) Dimensionless energy-temperature ratio: E/(kB T) = ln 2.
    log.add(mv.sympy_equal(E1 / (kb * T), sp.log(2), "E/(kB T) = ln 2"))

    # 6) Reversible map F(x,m) = (m, x XOR m) and inverse G(u,v) = (u XOR v, u).
    x, m, u, v = sp.symbols("x m u v")
    F0, F1 = m, Xor(x, m)
    G0, G1 = Xor(u, v), u
    comp1 = Equivalent(G0.subs({u: F0, v: F1}), x)
    comp2 = Equivalent(G1.subs({u: F0, v: F1}), m)
    comp3 = Equivalent(F0.subs({x: G0, m: G1}), u)
    comp4 = Equivalent(F1.subs({x: G0, m: G1}), v)
    for idx, expr in enumerate((comp1, comp2, comp3, comp4), 1):
        reduced = simplify_logic(expr)
        if reduced != sp.true:
            raise mv.VerificationError(f"Boolean inverse check {idx} failed: {reduced}")
        log.add({"kind": "sympy_bool", "label": f"F/G inverse component {idx}", "result": "true"})

    # 7) F(x, 0) = (0, x): reversible erasure moves the bit to the memory.
    log.add(mv.sympy_zero(F0.subs(m, 0), "F(x,0) first component = 0"))
    log.add(mv.sympy_equal(F1.subs(m, 0), Xor(x, 0), "F(x,0) second component = x"))
    log.add(
        {
            "kind": "sympy_bool",
            "label": "F(x,0) = (0,x)",
            "result": str(simplify_logic(Equivalent(Xor(x, 0), x))),
            "passed": simplify_logic(Equivalent(Xor(x, 0), x)) is sp.true,
        }
    )
    if log.records[-1]["passed"] is not True:
        raise mv.VerificationError("F(x,0) second component is not x")

    # 8) GF(2) linear representation [[0,1],[1,1]] has determinant 1 mod 2.
    M = sp.Matrix([[0, 1], [1, 1]])
    log.add(mv.sympy_equal(M.det(), sp.Integer(-1), "det(M) = -1"))
    if int(M.det()) % 2 != 1:
        raise mv.VerificationError("M is not invertible over GF(2)")
    log.add({"kind": "sympy_gf2", "label": "det(M) = 1 mod 2 => invertible", "result": "1"})


def landauer_z3(log: mv.EvidenceLog):
    # Z3 integer model of 2-bit state s = 2*x + m.
    def F(s):
        x = s / 2
        m = s % 2
        return 2 * m + (x + m) % 2

    s1, s2 = z3.Ints("s1 s2")
    in_domain = lambda s: z3.And(s >= 0, s <= 3)  # noqa: E731

    # Injectivity of the reversible erase map over the 4 states.
    claim_inj = z3.ForAll(
        [s1, s2],
        z3.Implies(z3.And(in_domain(s1), in_domain(s2), s1 != s2), F(s1) != F(s2)),
    )
    log.add(mv.z3_prove(claim_inj, "F injective on {0,1,2,3}"))

    # Register contents x' = F(s)/2 must be 0 for the two inputs (x, m=0): s=0,2.
    # Note: constants must be z3 IntVal, otherwise Python float division leaks in.
    log.add(mv.z3_prove(F(z3.IntVal(0)) / 2 == 0, "F(0) clears register"))
    log.add(mv.z3_prove(F(z3.IntVal(2)) / 2 == 0, "F(2) clears register"))
    log.add(mv.z3_prove(F(z3.IntVal(2)) % 2 == 1, "F(2) stores original bit in memory"))

    # Irreversible erase E(s) = s % 2 collides: produce a concrete witness.
    E = lambda s: s % 2  # noqa: E731
    witness = z3.And(
        in_domain(s1), in_domain(s2), s1 != s2, E(s1) == E(s2), E(s1) == 0
    )
    model = mv.z3_check_sat(witness, "irreversible erase collision witness")
    log.add(model)

    # No injective function from 4 states to 2 outputs exists (pigeonhole).
    f = z3.Function("f", z3.IntSort(), z3.IntSort())
    vals = [f(z3.IntVal(i)) for i in range(4)]
    impossible = z3.And(
        [z3.And(v >= 0, v <= 1) for v in vals] + [z3.Distinct(*vals)]
    )
    log.add(mv.z3_refute(impossible, "pigeonhole: no injective f: 4 states -> 2 outputs"))

    # Same shape with 4 outputs is satisfiable (e.g. identity permutation).
    possible = z3.And(
        [z3.And(v >= 0, v <= 3) for v in vals] + [z3.Distinct(*vals)]
    )
    log.add(mv.z3_check_sat(possible, "bijection 4 states -> 4 outputs exists"))

    # General one-bit erasure from 2 inputs to 1 output cannot be injective.
    g = z3.Function("g", z3.IntSort(), z3.IntSort())
    pair = [g(z3.IntVal(0)), g(z3.IntVal(1))]
    impossible1 = z3.And(
        z3.And(pair[0] >= 0, pair[0] <= 0),
        z3.And(pair[1] >= 0, pair[1] <= 0),
        z3.Distinct(*pair),
    )
    log.add(mv.z3_refute(impossible1, "pigeonhole: no injective erasure 2 states -> 1 state"))


def main():
    log = mv.EvidenceLog("B-0001:L2_symbolic")
    landauer_symbolic(log)
    landauer_z3(log)
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
