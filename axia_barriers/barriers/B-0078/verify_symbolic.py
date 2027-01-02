#!/usr/bin/env python3
"""B-0078 L2 — symbolic proof (SymPy + Z3)."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0078:L2_symbolic")
    n, e, S, T = sp.symbols("n e S T", positive=True)
    naive = 2 * e * n**3
    tiled = (n / T)**3 * (2 * e * T**2)
    log.add(mv.sympy_equal(sp.simplify(tiled - naive / T), 0, "V_tiled = V_naive / T"))
    log.add(mv.sympy_equal(sp.simplify(naive / tiled), T, "speedup = T"))
    ws = 2 * e * T**2
    log.add(mv.sympy_equal(sp.simplify(ws / T**2 - 2 * e), 0, "working set = 2 e T^2"))
    log.add(mv.sympy_equal(sp.simplify((2 * n**3) / naive), 1 / e, "AI_base = 1/e"))
    log.add(mv.sympy_equal(sp.simplify((2 * n**3) / tiled), T / e, "AI_tiled = T/e"))
    vals = {n: 256, e: 4, S: 65536, T: 64}
    naive_v = sp.simplify(naive.subs(vals))
    tiled_v = sp.simplify(tiled.subs(vals))
    ws_v = sp.simplify(ws.subs(vals))
    log.add(mv.sympy_equal(naive_v, 134217728, "V_naive = 134217728 B"))
    log.add(mv.sympy_equal(tiled_v, 2097152, "V_tiled = 2097152 B"))
    log.add(mv.sympy_equal(sp.simplify(naive_v / tiled_v), 64, "ganho 64x"))
    log.add(mv.sympy_equal(ws_v, 32768, "working set 32768 B"))
    log.add(mv.sympy_equal(sp.simplify(ws_v / 65536), sp.Rational(1, 2), "50% do scratchpad"))
    log.add(mv.sympy_equal(sp.simplify((2 * n**3).subs(vals) / naive_v), sp.Rational(1, 4), "AI base 1/4"))
    log.add(mv.sympy_equal(sp.simplify((2 * n**3).subs(vals) / tiled_v), 16, "AI tiled 16"))
    log.add(mv.sympy_equal(2 * 256**2 * 4, 524288, "matrizes completas 512 KiB"))
    log.add(mv.sympy_equal(sp.simplify(524288 / 65536), 8, "512 KiB = 8x scratchpad"))
    log.add(mv.sympy_equal(sp.simplify(sp.sqrt(sp.Rational(65536, 8)) - sp.sqrt(8192)), 0, "T_max^2 = 8192"))
    if not (90**2 <= 8192 < 91**2):
        raise mv.VerificationError("T_max diferente de 90")
    log.add({"kind": "exact_inequality", "label": "90^2=8100 <= 8192 < 8281=91^2 => T_max=90", "passed": True})
    log.add(mv.z3_prove(z3.And(z3.IntVal(2 * 90 * 90 * 4) <= z3.IntVal(65536), z3.IntVal(2 * 91 * 91 * 4) > z3.IntVal(65536), z3.IntVal(2 * 64 * 64 * 4) <= z3.IntVal(65536), z3.IntVal(2 * 64 * 64 * 4) < z3.IntVal(65536)), "Z3: T=64 e T_max=90 cabem; 91 nao cabe"))
    log.add(mv.z3_prove(z3.And(z3.IntVal(4 * 4 * 4) == z3.IntVal(64), z3.IntVal(4 * 4 * 4) * z3.IntVal(2 * 64 * 64 * 4) == z3.IntVal(2097152), z3.IntVal(2 * 4 * 256 * 256 * 256) == z3.IntVal(134217728)), "Z3: contagens exatas 4^3 blocos, 2 MiB, 128 MiB"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
