#!/usr/bin/env python3
"""B-0087 L2 - symbolic proof (SymPy + Z3) for HiDPI 4K two-pass blit bandwidth wall."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0087:L2_symbolic")
    src, B = sp.symbols("src B", positive=True)
    out = 4 * src
    T1 = src + out
    T2 = src + 3 * out
    gain = T2 / T1
    fps1 = B / T1
    fps2 = B / T2
    log.add(mv.sympy_equal(sp.simplify(T2 - 13 * src), 0, "T_2passes = src + 3*(4src) = 13*src"))
    log.add(mv.sympy_equal(sp.simplify(T1 - 5 * src), 0, "T_1passe = src + 4src = 5*src"))
    log.add(mv.sympy_equal(sp.simplify(gain - sp.Rational(13, 5)), 0, "ganho de trafego = 13/5 = 2.6"))
    log.add(mv.sympy_equal(sp.simplify(fps1 / fps2 - sp.Rational(13, 5)), 0, "fps_1passe / fps_2passes = 13/5"))
    log.add(mv.sympy_positive(sp.diff(fps1, B), "fps cresce com a banda B"))
    log.add(mv.sympy_positive(sp.diff(fps2, B), "fps dois passes cresce com B"))
    log.add(mv.sympy_equal(sp.simplify(60 * T2 - 780 * src), 0, "demanda 2 passes a 60 fps = 780*src B/s"))
    log.add(mv.sympy_equal(sp.simplify(60 * T1 - 300 * src), 0, "demanda 1 passe a 60 fps = 300*src B/s"))
    log.add(mv.sympy_positive(sp.simplify(T2 / T1 - 1), "dois passes trafegam mais que um passe"))

    # Exact scenario: 1080p RGBA8 -> 4K RGBA8, B = 6.4 GB/s.
    srcv = sp.Integer(1920 * 1080 * 4)
    outv = sp.Integer(3840 * 2160 * 4)
    T2v = srcv + 3 * outv
    T1v = srcv + outv
    Bv = sp.Integer(6400000000)
    log.add(mv.sympy_equal(srcv, 8294400, "src 1080p RGBA8 = 8294400 B"))
    log.add(mv.sympy_equal(outv, 33177600, "out 4K RGBA8 = 33177600 B"))
    log.add(mv.sympy_equal(outv, 4 * srcv, "saida 4K tem 4x os bytes da origem 1080p"))
    log.add(mv.sympy_equal(T2v, 107827200, "trafego 2 passes = 107827200 B/frame"))
    log.add(mv.sympy_equal(T1v, 41472000, "trafego 1 passe = 41472000 B/frame"))
    log.add(mv.sympy_equal(60 * T2v, 6469632000, "demanda 2 passes a 60 fps = 6.469632 GB/s"))
    log.add(mv.sympy_equal(60 * T1v, 2488320000, "demanda 1 passe a 60 fps = 2.48832 GB/s"))
    log.add(mv.sympy_positive(60 * T2v - Bv, "2 passes a 60 fps excedem 6.4 GB/s em 69.632 MB/s"))
    log.add(mv.sympy_positive(Bv - 60 * T1v, "1 passe a 60 fps cabe em 6.4 GB/s com folga"))
    fps2v = sp.simplify(sp.Rational(Bv, T2v))
    fps1v = sp.simplify(sp.Rational(Bv, T1v))
    log.add(mv.sympy_equal(fps2v, sp.Rational(62500, 1053), "fps 2 passes = 62500/1053 = 59.3542..."))
    log.add(mv.sympy_equal(fps1v, sp.Rational(12500, 81), "fps 1 passe = 12500/81 = 154.3209..."))
    log.add(mv.sympy_positive(sp.Integer(60) - fps2v, "fps 2 passes < 60 (parede)"))
    log.add(mv.sympy_positive(fps1v - 60, "fps 1 passe > 60 (quebra)"))
    log.add(mv.sympy_equal(sp.Integer(34) * 60, 2040, "tiles 64x64: ceil(2160/64)*ceil(3840/64) = 34*60 = 2040"))
    log.add(mv.sympy_ge_zero(2040 * 64 * 64 - 3840 * 2160, "area dos tiles cobre 4K"))

    # Z3 proofs.
    srcz, Bz = z3.Reals("srcz Bz")
    log.add(mv.z3_prove(
        z3.Implies(srcz > 0, z3.And(13 * srcz > 5 * srcz, srcz + 3 * (4 * srcz) == 13 * srcz, srcz + 4 * srcz == 5 * srcz)),
        "Z3: T_2passes = 13*src > T_1passe = 5*src para src > 0",
    ))
    log.add(mv.z3_prove(
        z3.Implies(z3.And(srcz > 0, Bz >= 300 * srcz, Bz < 780 * srcz),
                   z3.And(Bz / (5 * srcz) >= 60, Bz / (13 * srcz) < 60)),
        "Z3: se 300*src <= B < 780*src entao fps_1passe >= 60 > fps_2passes (parede exata)",
    ))
    log.add(mv.z3_prove(
        z3.And(13 * 8294400 == 107827200, 5 * 8294400 == 41472000,
               60 * 107827200 == 6469632000, 60 * 41472000 == 2488320000,
               2488320000 < 6400000000, 6400000000 < 6469632000),
        "Z3: cena inteira: 2.48832 GB/s < 6.4 GB/s < 6.469632 GB/s => 2 passes falham, 1 passe passa",
    ))
    log.add(mv.z3_prove(
        z3.And(12500 * 1053 * 5 == 62500 * 81 * 13, 62500 * 81 == 5062500, 12500 * 1053 == 13162500),
        "Z3: fps1/fps2 = (12500/81)/(62500/1053) = 13/5 = 2.6 exato",
    ))
    log.add(mv.z3_prove(
        z3.And(34 * 60 == 2040, 2040 * 64 * 64 == 8355840, 8355840 >= 3840 * 2160),
        "Z3: 2040 tiles 64x64 cobrem 8.2944M pixels de 4K",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
