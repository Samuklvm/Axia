#!/usr/bin/env python3
"""B-0086 L2 - symbolic proof (SymPy + Z3) for YUV-to-RGB CPU conversion cost."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0086:L2_symbolic")
    px, cpp, clk, cf, ci = sp.symbols("px cpp clk cf ci", positive=True)
    cycles = px * cpp
    t_frame = cycles / clk
    fps = clk / (px * cpp)
    cpp_star = clk / (60 * px)
    log.add(mv.sympy_equal(sp.simplify(sp.diff(cycles, px) - cpp), 0, "ciclos por frame lineares em px: d/dpx = cpp"))
    log.add(mv.sympy_equal(sp.simplify(fps - clk / (px * cpp)), 0, "fps = clk/(px*cpp)"))
    log.add(mv.sympy_positive(-sp.diff(clk / (px * cpp), cpp), "d fps/d cpp = -clk/(px*cpp^2) < 0"))
    log.add(mv.sympy_equal(sp.simplify((clk / (px * cpp) - 60) - 60 * (cpp_star - cpp) / cpp), 0,
                           "fps - 60 = 60*(cpp* - cpp)/cpp: fps >= 60 sse cpp <= cpp*"))
    log.add(mv.sympy_positive(sp.diff(clk / (px * cpp), clk), "fps cresce com o clock"))
    log.add(mv.sympy_equal(sp.simplify(cf / ci - (clk / (px * ci)) / (clk / (px * cf))), 0, "ganho = fps(ci)/fps(cf) = cf/ci"))
    yuv, rgb = sp.Rational(3, 2) * px, 3 * px
    log.add(mv.sympy_equal(sp.simplify(rgb / yuv), 2, "RGB24 = 2x bytes de YUV420p"))

    # Exact 4K scenario.
    pxv = sp.Integer(3840 * 2160)
    clkv = sp.Integer(2500000000)
    log.add(mv.sympy_equal(pxv, 8294400, "px = 3840*2160 = 8.2944M"))
    log.add(mv.sympy_equal(yuv.subs(px, pxv), 12441600, "YUV420p = 12.4416 MB"))
    log.add(mv.sympy_equal(rgb.subs(px, pxv), 24883200, "RGB24 = 24.8832 MB"))
    cfv, civ = sp.Integer(12), sp.Rational(3, 2)
    cyc_f = pxv * cfv
    cyc_i = pxv * civ
    t_f = sp.simplify(cyc_f / clkv)
    t_i = sp.simplify(cyc_i / clkv)
    fps_f = sp.simplify(1 / t_f)
    fps_i = sp.simplify(1 / t_i)
    log.add(mv.sympy_equal(cyc_f, 99532800, "float: 99.5328M ciclos/frame"))
    log.add(mv.sympy_equal(cyc_i, 12441600, "inteiro fixo: 12.4416M ciclos/frame"))
    log.add(mv.sympy_equal(t_f, sp.Rational(3981312, 10**8), "t_float = 0.03981312 s"))
    log.add(mv.sympy_equal(t_i, sp.Rational(497664, 10**8), "t_fixo = 0.00497664 s"))
    log.add(mv.sympy_equal(fps_f, sp.Rational(390625, 15552), "fps_float = 390625/15552 = 25.1173..."))
    log.add(mv.sympy_equal(fps_i, sp.Rational(390625, 1944), "fps_fixo = 390625/1944 = 200.9387..."))
    log.add(mv.sympy_equal(sp.simplify(fps_i / fps_f), 8, "ganho = 8x"))
    log.add(mv.sympy_positive(sp.Integer(60) - fps_f, "float escalar < 60 fps em 4K"))
    log.add(mv.sympy_positive(fps_i - 60, "inteiro fixo > 60 fps em 4K"))
    budget = sp.simplify(clkv / (60 * pxv))
    log.add(mv.sympy_positive(budget - civ, "cpp* > ci = 1.5"))
    log.add(mv.sympy_positive(cfv - budget, "cpp* < cf = 12"))
    log.add(mv.sympy_equal(sp.simplify((clkv / (pxv * budget)) - 60), 0, "fps(cpp*) = 60"))
    # Exact fixed-point BT.601 sample arithmetic.
    r128 = (298 * 112 + 128) // 256
    r200 = (298 * (200 - 16) + 128) // 256
    soma = sum((298 * (128 + i - 16) + 128) // 256 for i in range(16))
    log.add({"kind": "fx_bt601", "label": "BT.601 fixo Q8: amostras cinza", "Y128": r128, "Y200": r200, "soma_Y128_143": soma,
             "passed": bool(r128 == 130 and r200 == 214 and soma == 2227)})
    if not (r128 == 130 and r200 == 214 and soma == 2227):
        raise mv.VerificationError("BT.601 fixed-point sample arithmetic mismatch")

    # Z3: integer threshold checks for the scenario.
    log.add(mv.z3_prove(
        z3.And(60 * 8294400 * 12 == 5971968000, 2500000000 < 60 * 8294400 * 12,
               90 * 8294400 == 746496000, 90 * 8294400 < 2500000000),
        "Z3: 4K a 2.5 GHz: 12 ciclos/px -> 60*px*12 > clk (fps<60); 1.5 ciclos/px -> 60*px*1.5 < clk (fps>60)",
    ))
    log.add(mv.z3_prove(
        z3.And(2 * 60 * 8294400 * 3 < 4 * 2500000000, 60 * 8294400 * 12 > 2500000000),
        "Z3: orcamento cpp* = clk/(60*px) entre 3/2 e 12 (2*60*px*3/2 < 2*clk e 60*px*12 > clk)",
    ))
    log.add(mv.z3_prove(
        z3.And(24883200 == 2 * 12441600, 12441600 * 2 == 24883200, 8294400 * 3 == 24883200),
        "Z3: bytes YUV420p = 3/2 px e RGB24 = 3 px = 2x YUV",
    ))
    cppz, clkz, pxz = z3.Reals("cppz clkz pxz")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(cppz > 0, clkz > 0, pxz > 0, 60 * pxz * cppz > clkz),
                   clkz / (pxz * cppz) < 60),
        "Z3: se 60*px*cpp > clk entao fps = clk/(px*cpp) < 60",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
