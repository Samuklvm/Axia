#!/usr/bin/env python3
"""B-0070 L2 — symbolic proof (SymPy + Z3): Imposto de Transposição de Layout de Tensores (NCHW vs NHWC / Blocked Layout)."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0070:L2_symbolic")

    N, C, H, W = 8, 64, 56, 56
    elem = N * C * H * W
    log.add(mv.sympy_equal(elem, 1_605_632, "8*64*56*56 = 1.605.632 elementos"))
    bytes_t = 4 * elem
    log.add(mv.sympy_equal(bytes_t, 6_422_528, "f32: 6.422.528 B por tensor"))
    layers = 12
    base = (layers - 1) * 2 * bytes_t
    axia = 1 * 2 * bytes_t
    log.add(mv.sympy_equal(base, 141_295_616, "baseline: 11 transposicoes = 141.295.616 B"))
    log.add(mv.sympy_equal(axia, 12_845_056, "Axia: 1 ingestao = 12.845.056 B"))
    log.add(mv.sympy_equal(base - axia, 128_450_560, "economia = 128.450.560 B"))
    log.add(mv.sympy_equal(sp.Rational(base, axia), 11, "razao = 11x"))
    log.add(mv.sympy_equal(C, 4 * 16, "C=64 = 4 canais por bloco * 16 grupos"))
    n, cg, r, h, w = sp.symbols("n cg r h w", integer=True, nonnegative=True)
    bidx = ((((n * 16 + cg) * H + h) * W + w) * 4 + r)
    log.add(mv.sympy_equal(bidx.subs({r: 0}), (((n * 16 + cg) * H + h) * W + w) * 4, "bloco base em multiplo de 4"))
    log.add(mv.sympy_equal(bidx - (((n * 16 + cg) * H + h) * W + w) * 4, r, "resto do bloco = r em 0..3"))

    n1, cg1, r1, h1, w1, n2, cg2, r2, h2, w2 = z3.Ints("n1 cg1 r1 h1 w1 n2 cg2 r2 h2 w2")
    b1 = (((n1 * 16 + cg1) * 56 + h1) * 56 + w1) * 4 + r1
    b2 = (((n2 * 16 + cg2) * 56 + h2) * 56 + w2) * 4 + r2
    bounds = z3.And(
        0 <= n1, n1 < 8, 0 <= cg1, cg1 < 16, 0 <= r1, r1 < 4, 0 <= h1, h1 < 56, 0 <= w1, w1 < 56,
        0 <= n2, n2 < 8, 0 <= cg2, cg2 < 16, 0 <= r2, r2 < 4, 0 <= h2, h2 < 56, 0 <= w2, w2 < 56,
    )
    log.add(mv.z3_prove(
        z3.Implies(z3.And(bounds, b1 == b2), z3.And(n1 == n2, cg1 == cg2, r1 == r2, h1 == h2, w1 == w2)),
        "Z3: layout bloqueado e injetivo em [8,64,56,56]",
    ))
    log.add(mv.z3_prove(
        z3.Implies(bounds, z3.And(0 <= b1, b1 < 1605632)),
        "Z3: indices bloqueados no intervalo [0, 1605632)",
    ))

    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
