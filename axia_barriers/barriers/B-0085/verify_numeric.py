#!/usr/bin/env python3
"""B-0085 L3 - mpmath >= 100 dps + interval + dual path for AV1 software decode wall."""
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
    "ciclos": 4726343709447159808,
    "t_serial": 4586040720709289352,
    "fps_serial": 4627592114170135170,
    "s3": 4612630321575062363,
    "s4": 4613805359428503432,
    "fps3": 4633542256609506982,
    "fps4": 4634773134942756855,
    "t4": 4579150285337006531,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0085:L3_numeric")
    with mp.workdps(100):
        sb = mp.mpf(60 * 34)
        c_sb = mp.mpf(48000)
        clk = mp.mpf("2.4e9")
        ciclos = sb * c_sb
        t_serial = ciclos / clk
        fps_serial = 1 / t_serial
        p = mp.mpf(22) / 25
        ser = mp.mpf(3) / 25
        S = lambda T: 1 / (ser + p / T)
        s3, s4 = S(3), S(4)
        fps3 = fps_serial * s3
        fps4 = fps_serial * s4
        t4 = t_serial / s4
        r = mp.mpf(60) / fps_serial
        Tmin = p * r / (1 - r * ser)

        log.add(mv.dual_numeric("ciclos: 2040*48000 vs 60*34*48000", lambda: sb * c_sb, lambda: mp.mpf(60) * 34 * 48000, tol="1e-90"))
        log.add(mv.dual_numeric("t_serial: ciclos/2.4e9 vs 51/1250", lambda: ciclos / clk, lambda: mp.mpf(51) / 1250, tol="1e-95"))
        log.add(mv.dual_numeric("fps_serial: 1/t_serial vs 1250/51", lambda: 1 / t_serial, lambda: mp.mpf(1250) / 51, tol="1e-95"))
        log.add(mv.dual_numeric("S(3): formula vs 75/31", lambda: S(3), lambda: mp.mpf(75) / 31, tol="1e-95"))
        log.add(mv.dual_numeric("S(4): formula vs 50/17", lambda: S(4), lambda: mp.mpf(50) / 17, tol="1e-95"))
        log.add(mv.dual_numeric("fps(3): fps_serial*S3 vs 93750/1581", lambda: fps_serial * s3, lambda: mp.mpf(93750) / 1581, tol="1e-90"))
        log.add(mv.dual_numeric("fps(4): fps_serial*S4 vs 62500/867", lambda: fps_serial * s4, lambda: mp.mpf(62500) / 867, tol="1e-90"))
        log.add(mv.dual_numeric("t(4): t_serial/S4 vs 867/62500", lambda: t_serial / s4, lambda: mp.mpf(867) / 62500, tol="1e-95"))
        log.add(mv.dual_numeric("T_min continuo: p*r/(1-r*ser) vs 6732/2207", lambda: Tmin, lambda: mp.mpf(6732) / 2207, tol="1e-95"))
        f_s4 = Fraction(50, 17)
        log.add(mv.dual_numeric("S(4) via Fraction 50/17 vs mpmath", lambda: mp.mpf(f_s4.numerator) / mp.mpf(f_s4.denominator), lambda: s4, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo t_serial [s]", lambda ctx: (ctx.mpf(2040) * ctx.mpf(48000)) / ctx.mpf(2400000000),
                                    lambda: t_serial, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("intervalo fps(4) [fps]", lambda ctx: (ctx.mpf(2400000000) / (ctx.mpf(2040) * ctx.mpf(48000))) / (ctx.mpf(3) / 25 + (ctx.mpf(22) / 25) / 4),
                                    lambda: fps4, tol="1e-25", iv_dps=60))

        checks = [
            ("2040 superblocos", abs(sb - 2040) < mp.mpf("1e-90")),
            ("ciclos = 97.92M", abs(ciclos - 97920000) < mp.mpf("1e-80")),
            ("t_serial = 0.0408", abs(t_serial - mp.mpf("0.0408")) < mp.mpf("1e-100")),
            ("fps_serial = 24.5098", abs(fps_serial - mp.mpf(1250) / 51) < mp.mpf("1e-90")),
            ("fps3 < 60", fps3 < 60),
            ("fps4 >= 60", fps4 >= 60),
            ("T_min em (3,4)", 3 < Tmin < 4),
            ("t4 = 0.013872", abs(t4 - mp.mpf("0.013872")) < mp.mpf("1e-100")),
            ("S(4) < 4", s4 < 4),
            ("S(4) > S(3) > 1", s4 > s3 > 1),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas a 100 dps", "passed": True})

        refs = {"ciclos": ciclos, "t_serial": t_serial, "fps_serial": fps_serial, "s3": s3,
                "s4": s4, "fps3": fps3, "fps4": fps4, "t4": t4}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "fps_serial": mp.nstr(fps_serial, 30), "fps3": mp.nstr(fps3, 30),
                 "fps4": mp.nstr(fps4, 30), "t4": mp.nstr(t4, 30), "T_min": mp.nstr(Tmin, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
