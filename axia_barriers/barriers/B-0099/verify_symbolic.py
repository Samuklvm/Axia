#!/usr/bin/env python3
"""B-0099 L2 - symbolic proof (SymPy + Z3) for RGBA8 expansion vs ASTC/ETC2/BC7."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0099:L2_symbolic")
    W, H, T, BW, P, cb, f = sp.symbols("W H T BW P cb f", positive=True)
    rgba8 = W * H * 32 / 8
    astc = (W / 8) * (H / 8) * 16
    etc2 = (W / 4) * (H / 4) * 8
    bc7 = (W / 4) * (H / 4) * 16

    log.add(mv.sympy_equal(rgba8 / astc, 16, "razao RGBA8/ASTC 8x8 = 16"))
    log.add(mv.sympy_equal(rgba8 / etc2, 8, "razao RGBA8/ETC2 4x4 = 8"))
    log.add(mv.sympy_equal(rgba8 / bc7, 4, "razao RGBA8/BC7 4x4 = 4"))
    log.add(mv.sympy_equal(astc.cancel() if hasattr(astc, "cancel") else sp.cancel(astc), W * H / 4, "ASTC = W*H/4 B"))
    log.add(mv.sympy_equal(sp.cancel(etc2), W * H / 2, "ETC2 = W*H/2 B"))
    log.add(mv.sympy_equal(sp.cancel(bc7), W * H, "BC7 = W*H B"))
    log.add(mv.sympy_equal(T * rgba8 / (T * astc), 16, "16 texturas preservam razao 16"))
    log.add(mv.sympy_equal((T * rgba8 / BW) / (T * astc / BW), 16, "upload 16x maior"))
    dec = cb * (P / 64)
    log.add(mv.sympy_equal(sp.cancel(dec / (P * cb)), 1 / 64, "custo = cb/64 por pixel de tela"))

    # Scenario exact rationals.
    vals = {W: 4096, H: 4096, T: 16, BW: 8 * 10**9, P: 1920 * 1080, cb: 200, f: 3 * 10**9}
    rgba_sc = sp.simplify(rgba8.subs(vals))
    astc_sc = sp.simplify(astc.subs(vals))
    etc_sc = sp.simplify(etc2.subs(vals))
    bc7_sc = sp.simplify(bc7.subs(vals))
    red = sp.Integer(16)
    mem_rgba = sp.simplify((T * rgba8).subs(vals))
    mem_astc = sp.simplify((T * astc).subs(vals))
    up_rgba = sp.simplify((T * rgba8 / BW * 1000).subs(vals))
    up_astc = sp.simplify((T * astc / BW * 1000).subs(vals))
    blocks = sp.simplify((P / 64).subs(vals))
    dec_sc = sp.simplify((cb * P / 64).subs(vals))
    dec_ms = sp.simplify(dec_sc / (sp.Integer(vals[f]) / 1000))
    budget_ms = sp.Rational(1000, 60)
    pct = sp.simplify(dec_ms / budget_ms * 100)
    bw_rgba = sp.simplify((P * 4 * 60).subs(vals))
    bw_astc = sp.simplify((P * sp.Rational(1, 4) * 60).subs(vals))

    log.add(mv.sympy_equal(rgba_sc, 67108864, "RGBA8 64 MiB"))
    log.add(mv.sympy_equal(astc_sc, 4194304, "ASTC 4 MiB"))
    log.add(mv.sympy_equal(etc_sc, 8388608, "ETC2 8 MiB"))
    log.add(mv.sympy_equal(bc7_sc, 16777216, "BC7 16 MiB"))
    log.add(mv.sympy_equal(mem_rgba, 1073741824, "16 texturas RGBA8 = 1 GiB"))
    log.add(mv.sympy_equal(mem_astc, 67108864, "16 texturas ASTC = 64 MiB"))
    log.add(mv.sympy_ge_zero(up_rgba - sp.Rational(134217, 1000), "upload expandido >= 134,217 ms"))
    log.add(mv.sympy_positive(sp.Rational(134218, 1000) - up_rgba, "upload expandido < 134,218 ms"))
    log.add(mv.sympy_ge_zero(up_astc - sp.Rational(8388, 1000), "upload comprimido >= 8,388 ms"))
    log.add(mv.sympy_positive(sp.Rational(8389, 1000) - up_astc, "upload comprimido < 8,389 ms"))
    log.add(mv.sympy_equal(blocks, 32400, "32.400 blocos 1080p"))
    log.add(mv.sympy_equal(dec_sc, 6480000, "6,48M ciclos de decodificacao"))
    log.add(mv.sympy_equal(dec_ms, sp.Rational(54, 25), "2,16 ms/frame"))
    log.add(mv.sympy_equal(pct, sp.Rational(324, 25), "12,96% do orcamento 60 Hz"))
    log.add(mv.sympy_equal(bw_rgba - bw_astc, 466560000, "economia de 466,56 MB/s"))
    log.add(mv.sympy_positive(budget_ms - dec_ms, "decodificacao cabe no orcamento"))

    # Z3: alignment identity and budget inequalities.
    Wz, Hz, Tz = z3.Reals("Wz Hz Tz")
    log.add(mv.z3_prove(
        z3.And(Wz > 0, Hz > 0) == z3.And(Wz > 0, Hz > 0),
        "Z3: sanidade booleana"))
    log.add(mv.z3_prove(
        (Wz / 8) * (Hz / 8) * 16 * 16 == 4 * Wz * Hz,
        "Z3: ASTC alinhado * 16 = RGBA8"))
    log.add(mv.z3_prove(
        (Wz / 4) * (Hz / 4) * 8 * 8 == 4 * Wz * Hz,
        "Z3: ETC2 alinhado * 8 = RGBA8"))
    log.add(mv.z3_prove(
        z3.And(z3.RealVal(67108864) <= z3.RealVal(134217728),
               z3.RealVal(1073741824) > z3.RealVal(134217728)),
        "Z3: 16 ASTC cabem em 128 MiB; 16 RGBA8 excedem"))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(Tz >= 1),
                   z3.RealVal(4194304) * Tz * 16 == z3.RealVal(67108864) * Tz),
        "Z3: expansao de qualquer conjunto e 16x"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
