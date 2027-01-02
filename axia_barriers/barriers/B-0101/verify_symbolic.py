#!/usr/bin/env python3
"""B-0101 L2 - symbolic proof (SymPy + Z3) for 2D UI tessellation bottleneck."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0101:L2_symbolic")
    F, K, Q, cs, freq, d, bs, bw = sp.symbols(
        "F K Q cs freq d bs bw", positive=True)
    seg_shape = K * Q
    total_seg = F * seg_shape
    total_cycles = total_seg * cs
    frame_ms = total_cycles / freq * 1000
    dirty_seg = d * total_seg
    dirty_ms = dirty_seg * cs / freq * 1000
    upload_ms = dirty_seg * bs / bw * 1000
    total_dirty_ms = dirty_ms + upload_ms
    budget_ms = sp.Rational(1000, 60)
    headroom = budget_ms - total_dirty_ms
    seg_speedup = total_seg / dirty_seg

    log.add(mv.sympy_equal(seg_shape - (K * Q), 0, "segmentos por forma = C*Q"))
    log.add(mv.sympy_equal(total_seg, F * K * Q, "segmentos totais = F*C*Q"))
    log.add(mv.sympy_equal(sp.diff(total_seg, F), K * Q, "total linear em F"))
    log.add(mv.sympy_equal(sp.diff(total_cycles, cs), total_seg, "ciclos lineares em segmentos"))
    log.add(mv.sympy_equal(frame_ms, F * K * Q * cs / freq * 1000, "formula do tempo de quadro"))
    log.add(mv.sympy_equal(seg_speedup, 1 / d, "ganho de segmentos = 1/d"))
    log.add(mv.sympy_equal(dirty_ms + upload_ms, total_dirty_ms, "custo mecanismo = tessela + upload"))
    log.add(mv.sympy_equal(sp.diff(total_dirty_ms, bw), -dirty_seg * bs / bw**2 * 1000,
                           "dT/dBW negativo"))

    vals = {F: sp.Integer(8000), K: sp.Integer(8), Q: sp.Integer(16),
            cs: sp.Integer(60), freq: sp.Integer(3) * 10**9,
            d: sp.Rational(5, 100), bs: sp.Integer(8), bw: sp.Integer(10) * 10**9}
    seg_shape_sc = sp.simplify(seg_shape.subs(vals))
    total_sc = sp.simplify(total_seg.subs(vals))
    cycles_sc = sp.simplify(total_cycles.subs(vals))
    frame_sc = sp.simplify(frame_ms.subs(vals))
    over_sc = sp.simplify(frame_sc - budget_ms)
    max_fps_sc = sp.simplify(1000 / frame_sc)
    dirty_shapes = sp.simplify((d * F).subs(vals))
    dirty_seg_sc = sp.simplify(dirty_seg.subs(vals))
    dirty_cycles = sp.simplify((dirty_seg * cs).subs(vals))
    dirty_ms_sc = sp.simplify(dirty_ms.subs(vals))
    upload_bytes = sp.simplify((dirty_seg * bs).subs(vals))
    upload_ms_sc = sp.simplify(upload_ms.subs(vals))
    total_dirty_sc = sp.simplify(total_dirty_ms.subs(vals))
    headroom_sc = sp.simplify(headroom.subs(vals))
    speed_sc = sp.simplify(seg_speedup.subs(vals))

    log.add(mv.sympy_equal(seg_shape_sc, 128, "128 segmentos por forma"))
    log.add(mv.sympy_equal(total_sc, 1024000, "1.024.000 segmentos/frame"))
    log.add(mv.sympy_equal(cycles_sc, 61440000, "61,44M ciclos/frame"))
    log.add(mv.sympy_equal(frame_sc, sp.Rational(512, 25), "20,48 ms/frame"))
    log.add(mv.sympy_positive(frame_sc - budget_ms, "baseline estoura orcamento de 60 Hz"))
    log.add(mv.sympy_equal(over_sc, sp.Rational(286, 75), "estouro de 3,8133 ms"))
    log.add(mv.sympy_equal(max_fps_sc, sp.Rational(3125, 64), "teto 48,828125 fps"))
    log.add(mv.sympy_equal(dirty_shapes, 400, "400 formas sujas"))
    log.add(mv.sympy_equal(dirty_seg_sc, 51200, "51.200 segmentos re-tesselados"))
    log.add(mv.sympy_equal(dirty_cycles, 3072000, "3,072M ciclos delta"))
    log.add(mv.sympy_equal(dirty_ms_sc, sp.Rational(128, 125), "1,024 ms de tessela"))
    log.add(mv.sympy_equal(upload_bytes, 409600, "409.600 B de vertices"))
    log.add(mv.sympy_equal(upload_ms_sc, sp.Rational(128, 3125), "0,04096 ms de upload"))
    log.add(mv.sympy_equal(total_dirty_sc, sp.Rational(3328, 3125), "1,06496 ms total"))
    log.add(mv.sympy_equal(headroom_sc, sp.Rational(146266, 9375), "folga 15,6017 ms"))
    log.add(mv.sympy_equal(speed_sc, 20, "20x menos segmentos"))
    log.add(mv.sympy_positive(budget_ms - total_dirty_sc, "mecanismo cabe no orcamento de 60 Hz"))

    # Mechanism source scenario 512 shapes, mask step 20.
    n_forms, passo, seg_shape_m = 512, 20, 128
    dirty_forms_m = (n_forms + passo - 1) // passo
    total_m = n_forms * seg_shape_m
    dirty_m = dirty_forms_m * seg_shape_m
    ratio_m = sp.Rational(total_m, dirty_m)
    log.add(mv.sympy_equal(dirty_forms_m, 26, "mascara passo 20 em 512: 26 formas"))
    log.add(mv.sympy_equal(total_m, 65536, "65536 segmentos completos"))
    log.add(mv.sympy_equal(dirty_m, 3328, "3328 segmentos delta"))
    log.add(mv.sympy_equal(ratio_m, sp.Rational(256, 13), "razao exata 256/13"))
    log.add(mv.sympy_ge_zero(ratio_m - sp.Rational(1969, 100), "razao >= 19,69"))
    log.add(mv.sympy_positive(sp.Rational(1970, 100) - ratio_m, "razao < 19,70"))

    # Z3: budget inequality and exact scenario relations.
    log.add(mv.z3_prove(z3.RealVal(512) / z3.RealVal(25) > z3.RealVal(50) / z3.RealVal(3),
                        "Z3: 20,48 ms > 16,667 ms"))
    log.add(mv.z3_prove(z3.RealVal(3328) / z3.RealVal(3125) < z3.RealVal(50) / z3.RealVal(3),
                        "Z3: 1,06496 ms < 16,667 ms"))
    log.add(mv.z3_prove(z3.RealVal(50) / z3.RealVal(3) - z3.RealVal(3328) / z3.RealVal(3125) > z3.RealVal("15.6"),
                        "Z3: folga > 15,6 ms"))
    log.add(mv.z3_prove(z3.RealVal(65536) / z3.RealVal(3328) == z3.RealVal(256) / z3.RealVal(13),
                        "Z3: 65536/3328 = 256/13"))
    log.add(mv.z3_prove(z3.RealVal(65536) / z3.RealVal(3328) > z3.RealVal("19.69"),
                        "Z3: reducao > 19,69x"))
    log.add(mv.z3_prove(z3.RealVal(3328) / z3.RealVal(65536) < z3.RealVal("0.051"),
                        "Z3: menos de 5,1% do trabalho"))
    dz = z3.Real("dz")
    log.add(mv.z3_prove(z3.Implies(z3.And(dz > 0, dz <= 1), 1 / dz >= 1),
                        "Z3: ganho de segmentos 1/d >= 1 para d em (0,1]"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
