#!/usr/bin/env python3
"""B-0087 L3 - mpmath >= 100 dps + interval + dual path for HiDPI 4K two-pass blit wall."""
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
    "src": 4710664055159783424,
    "out": 4719671254414524416,
    "trafego_2pass": 4727008570384580608,
    "trafego_1pass": 4720835087472525312,
    "bw_2pass": 4753577908092534784,
    "bw_1pass": 4747508792885772288,
    "fps_2pass": 4633550182002954283,
    "fps_1pass": 4639633703614986063,
    "gain": 4613037098315599053,
    "tiles": 4656686830329004032,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0087:L3_numeric")
    with mp.workdps(100):
        src = mp.mpf(1920 * 1080 * 4)
        out = mp.mpf(3840 * 2160 * 4)
        T2 = src + 3 * out
        T1 = src + out
        bw = mp.mpf("6.4e9")
        bw2 = T2 * 60
        bw1 = T1 * 60
        fps2 = bw / T2
        fps1 = bw / T1
        gain = T2 / T1
        tiles = mp.mpf(34 * 60)

        log.add(mv.dual_numeric("src: 1920*1080*4 vs soma de 1080 linhas", lambda: mp.mpf(1920) * 1080 * 4, lambda: mp.fsum([mp.mpf(1920 * 4)] * 1080), tol="1e-90"))
        log.add(mv.dual_numeric("out: 3840*2160*4 vs 4*src", lambda: mp.mpf(3840) * 2160 * 4, lambda: 4 * src, tol="1e-90"))
        log.add(mv.dual_numeric("T_2pass: src+3*out vs 13*src", lambda: src + 3 * out, lambda: 13 * src, tol="1e-80"))
        log.add(mv.dual_numeric("T_1pass: src+out vs 5*src", lambda: src + out, lambda: 5 * src, tol="1e-80"))
        log.add(mv.dual_numeric("ganho: T2/T1 vs 13/5", lambda: T2 / T1, lambda: mp.mpf(13) / 5, tol="1e-95"))
        log.add(mv.dual_numeric("bw2: T2*60 vs 780*src", lambda: T2 * 60, lambda: 780 * src, tol="1e-70"))
        log.add(mv.dual_numeric("bw1: T1*60 vs 300*src", lambda: T1 * 60, lambda: 300 * src, tol="1e-70"))
        log.add(mv.dual_numeric("fps2: bw/T2 vs 62500/1053", lambda: bw / T2, lambda: mp.mpf(62500) / 1053, tol="1e-90"))
        log.add(mv.dual_numeric("fps1: bw/T1 vs 12500/81", lambda: bw / T1, lambda: mp.mpf(12500) / 81, tol="1e-90"))
        log.add(mv.dual_numeric("fps1/fps2 vs 13/5", lambda: fps1 / fps2, lambda: T2 / T1, tol="1e-90"))
        f_gain = Fraction(13, 5)
        log.add(mv.dual_numeric("ganho via Fraction 13/5 vs mpmath", lambda: mp.mpf(f_gain.numerator) / mp.mpf(f_gain.denominator), lambda: gain, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo fps 2 passes [fps]", lambda ctx: ctx.mpf(6400000000) / (ctx.mpf(1920 * 1080 * 4) + 3 * ctx.mpf(3840 * 2160 * 4)),
                                    lambda: fps2, tol="1e-25", iv_dps=60))
        log.add(mv.interval_bracket("intervalo fps 1 passe [fps]", lambda ctx: ctx.mpf(6400000000) / (ctx.mpf(1920 * 1080 * 4) + ctx.mpf(3840 * 2160 * 4)),
                                    lambda: fps1, tol="1e-25", iv_dps=60))

        checks = [
            ("src = 8294400", abs(src - 8294400) < mp.mpf("1e-80")),
            ("out = 33177600", abs(out - 33177600) < mp.mpf("1e-80")),
            ("T2 = 107827200", abs(T2 - 107827200) < mp.mpf("1e-70")),
            ("T1 = 41472000", abs(T1 - 41472000) < mp.mpf("1e-70")),
            ("bw2 = 6469632000", abs(bw2 - 6469632000) < mp.mpf("1e-60")),
            ("bw1 = 2488320000", abs(bw1 - 2488320000) < mp.mpf("1e-60")),
            ("bw2 > bw > bw1", bw2 > bw > bw1),
            ("fps2 < 60 <= fps1", fps2 < 60 <= fps1),
            ("ganho = 2.6", abs(gain - mp.mpf("2.6")) < mp.mpf("1e-95")),
            ("tiles = 2040", abs(tiles - 2040) < mp.mpf("1e-90")),
            ("area tiles >= 4K px", 2040 * 64 * 64 >= 3840 * 2160),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas a 100 dps", "passed": True})

        refs = {"src": src, "out": out, "trafego_2pass": T2, "trafego_1pass": T1, "bw_2pass": bw2,
                "bw_1pass": bw1, "fps_2pass": fps2, "fps_1pass": fps1, "gain": gain, "tiles": tiles}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "T2": mp.nstr(T2, 30), "T1": mp.nstr(T1, 30),
                 "bw2": mp.nstr(bw2, 30), "fps2": mp.nstr(fps2, 30), "fps1": mp.nstr(fps1, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
