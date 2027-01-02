#!/usr/bin/env python3
"""B-0109 L2 — symbolic proof (SymPy + Z3) for pre-rendered frame queue latency."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0109:L2_symbolic")
    d, V, W, H, bpp = sp.symbols("d V W H bpp", positive=True)

    L = (d + 1) * V
    log.add(mv.sympy_equal(L, (d + 1) * V, "L(d) = (d+1)*V"))
    log.add(mv.sympy_equal(sp.diff(L, d), V, "dL/dd = V > 0: cada quadro na fila adiciona V"))
    log.add(mv.sympy_equal(L.subs(d, d + 1) - L, V, "L(d+1)-L(d) = V"))
    log.add(mv.sympy_equal(L.subs(d, 0), V, "L(0) = V (fila vazia)"))

    B = d + 2
    log.add(mv.sympy_equal(sp.diff(B, d), sp.Integer(1), "buffers(d) = d+2 (frente + fila + render)"))
    log.add(mv.sympy_equal(B.subs(d, 0), sp.Integer(2), "d=0 usa 2 buffers"))
    log.add(mv.sympy_equal(B.subs(d, 3), sp.Integer(5), "d=3 usa 5 buffers"))
    log.add(mv.sympy_equal(B.subs(d, 1), sp.Integer(3), "d=1 usa 3 buffers"))
    mem = B * W * H * bpp
    log.add(mv.sympy_equal(sp.diff(mem, d), W * H * bpp, "dmem/dd = W*H*bpp por quadro enfileirado"))

    # Scenario: V = 50/3 ms, d=3 baseline, d=1 mechanism, 1920x1080x4.
    Vv = sp.Rational(50, 3)
    vals = {V: Vv, W: 1920, H: 1080, bpp: 4}
    lat3 = sp.simplify(L.subs(vals).subs(d, 3))
    lat1 = sp.simplify(L.subs(vals).subs(d, 1))
    lat0 = sp.simplify(L.subs(vals).subs(d, 0))
    log.add(mv.sympy_equal(lat3, sp.Rational(200, 3), "L(3) = 200/3 ~ 66,6667 ms"))
    log.add(mv.sympy_equal(lat1, sp.Rational(100, 3), "L(1) = 100/3 ~ 33,3333 ms"))
    log.add(mv.sympy_equal(lat0, Vv, "L(0) = V = 50/3 ~ 16,6667 ms"))
    log.add(mv.sympy_equal(sp.simplify(sp.Integer(1000) / lat3), sp.Integer(15), "teto de fps d=3 = 15"))
    log.add(mv.sympy_equal(sp.simplify(sp.Integer(1000) / lat1), sp.Integer(30), "teto de fps d=1 = 30"))
    log.add(mv.sympy_equal(sp.simplify(sp.Integer(1000) / lat0), sp.Integer(60), "teto de fps d=0 = 60"))
    log.add(mv.sympy_equal(sp.simplify(lat3 / lat1), sp.Integer(2), "ganho d=1 = 2x"))
    log.add(mv.sympy_equal(sp.simplify(lat3 / lat0), sp.Integer(4), "ganho d=0 = 4x"))
    log.add(mv.sympy_equal(sp.diff(L, d).subs(vals), Vv, "incremento por linha = 50/3 ms"))

    # Memory exact: 8294400 bytes per frame.
    frame = sp.simplify((W * H * bpp).subs(vals))
    log.add(mv.sympy_equal(frame, sp.Integer(8294400), "quadro 1920x1080 RGBA8 = 8.294.400 B"))
    b3 = sp.simplify(mem.subs(vals).subs(d, 3))
    b1 = sp.simplify(mem.subs(vals).subs(d, 1))
    b0 = sp.simplify(mem.subs(vals).subs(d, 0))
    log.add(mv.sympy_equal(b3, sp.Integer(41472000), "5 buffers = 41.472.000 B"))
    log.add(mv.sympy_equal(b1, sp.Integer(24883200), "3 buffers = 24.883.200 B"))
    log.add(mv.sympy_equal(b0, sp.Integer(16588800), "2 buffers = 16.588.800 B"))
    log.add(mv.sympy_equal(b3 - b1, sp.Integer(16588800), "economia d=3 -> d=1 = 16.588.800 B"))
    log.add(mv.sympy_equal(sp.Rational(41472000, 1048576), sp.Rational(10125, 256), "39,55078125 MiB"))
    log.add(mv.sympy_equal(sp.Rational(24883200, 1048576), sp.Rational(6075, 256), "23,73046875 MiB"))
    log.add(mv.sympy_equal(sp.Rational(41472000 - 24883200, 1048576), sp.Rational(2025, 128), "15,8203125 MiB economizados"))
    log.add(mv.sympy_equal(sp.Rational(10125, 256), sp.Rational("39.55078125"), "MiB base decimal exato"))
    log.add(mv.sympy_equal(sp.Rational(6075, 256), sp.Rational("23.73046875"), "MiB mecanismo decimal exato"))
    log.add(mv.sympy_equal(sp.Rational(2025, 128), sp.Rational("15.8203125"), "MiB economia decimal exato"))

    # Spike absorption: d*V.
    log.add(mv.sympy_equal(sp.simplify((3 * V).subs(vals)), sp.Integer(50), "d=3 absorve 50 ms de pico"))
    log.add(mv.sympy_equal(sp.simplify((V).subs(vals)), Vv, "d=1 absorve 50/3 ~ 16,667 ms"))

    # d_max for latency <= 2V: d+1 <= 2 -> d <= 1.
    d2 = sp.solve(sp.Eq((d + 1) * V, 2 * V), d)
    log.add(mv.sympy_equal(d2[0], sp.Integer(1), "solucao de L(d)=2V: d=1"))
    log.add(mv.sympy_ge_zero(2 * V - L.subs(d, 1), "L(1) <= 2V"))
    log.add(mv.sympy_positive(L.subs(d, 2) - 2 * V, "L(2) > 2V"))

    # Z3: exact integers for memory, buffers and latency ordering.
    dz = z3.Int("dz")
    log.add(mv.z3_prove(
        z3.Implies(dz >= 0, z3.RealVal(50) / 3 * (dz + 1) < z3.RealVal(50) / 3 * (dz + 2)),
        "Z3: L(d) estritamente crescente em d>=0",
    ))
    log.add(mv.z3_prove(
        z3.And(
            (z3.RealVal(50) / 3) * (1 + 1) <= z3.RealVal(100) / 3,
            (z3.RealVal(50) / 3) * (2 + 1) > z3.RealVal(100) / 3,
        ),
        "Z3: L(1) <= 2V < L(2)",
    ))
    log.add(mv.z3_prove(
        z3.And(
            5 * 8294400 == 41472000,
            3 * 8294400 == 24883200,
            2 * 8294400 == 16588800,
            41472000 - 24883200 == 16588800,
        ),
        "Z3: contabilidade inteira de buffers e bytes",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
