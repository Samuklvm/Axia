#!/usr/bin/env python3
"""B-0086 L3 - mpmath >= 100 dps + interval + dual path for YUV-to-RGB conversion cost."""
from __future__ import annotations
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "px": 4710664055159783424,
    "bytes_yuv": 4712941143740907520,
    "bytes_rgb": 4717444743368278016,
    "ciclos_float": 4726451942623019008,
    "ciclos_fixo": 4712941143740907520,
    "t_float": 4585898496312481051,
    "t_fixo": 4572387697430369563,
    "fps_float": 4627763122696120665,
    "fps_fixo": 4641273921578232153,
    "gain": 4620693217682128896,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0086:L3_numeric")
    with mp.workdps(100):
        px = mp.mpf(3840 * 2160)
        clk = mp.mpf("2.5e9")
        bytes_yuv = px * mp.mpf(3) / 2
        bytes_rgb = px * 3
        c_float = mp.mpf(12)
        c_fixo = mp.mpf(3) / 2
        ciclos_float = px * c_float
        ciclos_fixo = px * c_fixo
        t_float = ciclos_float / clk
        t_fixo = ciclos_fixo / clk
        fps_float = 1 / t_float
        fps_fixo = 1 / t_fixo
        gain = c_float / c_fixo
        cpp_budget = clk / (60 * px)

        log.add(mv.dual_numeric("px: 3840*2160 vs soma de 2160 linhas de 3840", lambda: mp.mpf(3840) * 2160, lambda: mp.fsum([mp.mpf(3840)] * 2160), tol="1e-90"))
        log.add(mv.dual_numeric("bytes YUV: (3/2)px vs px+px/2", lambda: px * 3 / 2, lambda: px + px / 2, tol="1e-90"))
        log.add(mv.dual_numeric("ciclos float: px*12 vs 99532800", lambda: px * 12, lambda: mp.mpf(99532800), tol="1e-80"))
        log.add(mv.dual_numeric("t_float: ciclos/clk vs 248832/6250000", lambda: ciclos_float / clk, lambda: mp.mpf(248832) / 6250000, tol="1e-95"))
        log.add(mv.dual_numeric("t_fixo: ciclos/clk vs 31104/6250000", lambda: ciclos_fixo / clk, lambda: mp.mpf(31104) / 6250000, tol="1e-95"))
        log.add(mv.dual_numeric("fps_float: 1/t vs 390625/15552", lambda: 1 / t_float, lambda: mp.mpf(390625) / 15552, tol="1e-90"))
        log.add(mv.dual_numeric("fps_fixo: 1/t vs 390625/1944", lambda: 1 / t_fixo, lambda: mp.mpf(390625) / 1944, tol="1e-90"))
        log.add(mv.dual_numeric("ganho: fps_fixo/fps_float vs cf/ci = 8", lambda: fps_fixo / fps_float, lambda: c_float / c_fixo, tol="1e-90"))
        log.add(mv.dual_numeric("cpp_budget: clk/(60*px) vs fracao exata", lambda: clk / (60 * px), lambda: mp.mpf(2500000000) / 497664000, tol="1e-95"))
        f_cpp = Fraction(625000, 124416)
        log.add(mv.dual_numeric("cpp_budget via Fraction 625000/124416 vs mpmath", lambda: mp.mpf(f_cpp.numerator) / mp.mpf(f_cpp.denominator), lambda: cpp_budget, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo t_float [s]", lambda ctx: (ctx.mpf(8294400) * ctx.mpf(12)) / ctx.mpf(2500000000),
                                    lambda: t_float, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("intervalo fps_fixo [fps]", lambda ctx: ctx.mpf(2500000000) / (ctx.mpf(8294400) * ctx.mpf(3) / ctx.mpf(2)),
                                    lambda: fps_fixo, tol="1e-25", iv_dps=60))

        checks = [
            ("px = 8294400", abs(px - 8294400) < mp.mpf("1e-80")),
            ("bytes_yuv = 12441600", abs(bytes_yuv - 12441600) < mp.mpf("1e-80")),
            ("bytes_rgb = 24883200", abs(bytes_rgb - 24883200) < mp.mpf("1e-80")),
            ("bytes_rgb = 2*bytes_yuv", bytes_rgb == 2 * bytes_yuv),
            ("t_float = 0.03981312", abs(t_float - mp.mpf("0.03981312")) < mp.mpf("1e-100")),
            ("t_fixo = 0.00497664", abs(t_fixo - mp.mpf("0.00497664")) < mp.mpf("1e-100")),
            ("fps_float < 60", fps_float < 60),
            ("fps_fixo >= 60", fps_fixo >= 60),
            ("ganho = 8", abs(gain - 8) < mp.mpf("1e-95")),
            ("budget em (1.5, 12)", c_fixo < cpp_budget < c_float),
            ("fps(cpp_budget) = 60", abs(clk / (px * cpp_budget) - 60) < mp.mpf("1e-80")),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas a 100 dps", "passed": True})

        refs = {"px": px, "bytes_yuv": bytes_yuv, "bytes_rgb": bytes_rgb, "ciclos_float": ciclos_float,
                "ciclos_fixo": ciclos_fixo, "t_float": t_float, "t_fixo": t_fixo, "fps_float": fps_float,
                "fps_fixo": fps_fixo, "gain": gain}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "t_float": mp.nstr(t_float, 30), "t_fixo": mp.nstr(t_fixo, 30),
                 "fps_float": mp.nstr(fps_float, 30), "fps_fixo": mp.nstr(fps_fixo, 30), "cpp_budget": mp.nstr(cpp_budget, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
