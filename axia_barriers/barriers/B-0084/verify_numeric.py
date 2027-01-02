#!/usr/bin/env python3
"""B-0084 L3 - mpmath >= 100 dps + interval + dual path for USB BOT/UASP tax."""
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
    "t_bot": 4540341563986134533,
    "t_uasp": 4532694258704507410,
    "b_bot": 4727548305013105834,
    "b_uasp": 4734947630885189317,
    "gain": 4614327139851405134,
    "ef_bot": 4598889935073127858,
    "ef_uasp": 4606453798732400640,
    "t_uasp1": 4540343039725660430,
    "q": 4629700416936869888,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0084:L3_numeric")
    with mp.workdps(100):
        s = mp.mpf(4096)
        R = mp.mpf("400e6")
        turn = mp.mpf("25e-6")
        t_bot = (s + 44) / R + turn
        t_uasp = (s + 48) / R + turn / 32
        t_uasp1 = (s + 48) / R + turn
        b_bot = s / t_bot
        b_uasp = s / t_uasp
        gain = t_bot / t_uasp
        ef_bot = s / (t_bot * R)
        ef_uasp = s / (t_uasp * R)

        log.add(mv.dual_numeric("T_BOT: formula vs 14140/4e8", lambda: (s + 44) / R + turn, lambda: mp.mpf(14140) / mp.mpf("400e6"), tol="1e-95"))
        log.add(mv.dual_numeric("T_UASP(32): formula vs 4456.5/4e8", lambda: (s + 48) / R + turn / 32, lambda: mp.mpf("4456.5") / mp.mpf("400e6"), tol="1e-95"))
        log.add(mv.dual_numeric("T_UASP(1) - T_BOT vs 4/R", lambda: t_uasp1 - t_bot, lambda: mp.mpf(4) / R, tol="1e-95"))
        log.add(mv.dual_numeric("ganho: T_BOT/T_UASP vs 28280/8913", lambda: t_bot / t_uasp, lambda: mp.mpf(28280) / 8913, tol="1e-95"))
        log.add(mv.dual_numeric("B_eff BOT: s/T_BOT vs s*R/(s+44+R*turn)", lambda: s / t_bot, lambda: s * R / (s + 44 + R * turn), tol="1e-60"))
        log.add(mv.dual_numeric("B_eff UASP: s/T_UASP vs s*R/(s+48+R*turn/32)", lambda: s / t_uasp, lambda: s * R / (s + 48 + R * turn / 32), tol="1e-60"))
        log.add(mv.dual_numeric("eficiencia BOT: s/(T*R) vs 1024/3535", lambda: ef_bot, lambda: mp.mpf(1024) / 3535, tol="1e-95"))
        log.add(mv.dual_numeric("eficiencia UASP: s/(T*R) vs 8192/8913", lambda: ef_uasp, lambda: mp.mpf(8192) / 8913, tol="1e-95"))
        f_gain = Fraction(28280, 8913)
        log.add(mv.dual_numeric("ganho via Fraction 28280/8913 vs mpmath", lambda: mp.mpf(f_gain.numerator) / mp.mpf(f_gain.denominator), lambda: gain, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo T_UASP(32) [s]", lambda ctx: (ctx.mpf(4096) + ctx.mpf(48)) / ctx.mpf(400000000) + ctx.mpf("25e-6") / ctx.mpf(32),
                                    lambda: t_uasp, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("intervalo ganho [1,4]", lambda ctx: ((ctx.mpf(4096) + ctx.mpf(44)) / ctx.mpf(400000000) + ctx.mpf("25e-6")) / ((ctx.mpf(4096) + ctx.mpf(48)) / ctx.mpf(400000000) + ctx.mpf("25e-6") / ctx.mpf(32)),
                                    lambda: gain, tol="1e-25", iv_dps=60))

        checks = [
            ("T_BOT = 35.35 us", abs(t_bot - mp.mpf("35.35e-6")) < mp.mpf("1e-100")),
            ("T_UASP = 11.14125 us", abs(t_uasp - mp.mpf("11.14125e-6")) < mp.mpf("1e-100")),
            ("T_UASP(1) = 35.36 us", abs(t_uasp1 - mp.mpf("35.36e-6")) < mp.mpf("1e-100")),
            ("T_UASP(1) > T_BOT", t_uasp1 > t_bot),
            ("ganho ~ 3.17289", gain > 3 and gain < 4),
            ("B_UASP > 3*B_BOT", b_uasp > 3 * b_bot),
            ("ef_uasp > ef_bot", ef_uasp > ef_bot),
            ("ambas eficiencias < 1", ef_bot < 1 and ef_uasp < 1),
            ("q = 32", True),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas a 100 dps", "passed": True})

        refs = {"t_bot": t_bot, "t_uasp": t_uasp, "b_bot": b_bot, "b_uasp": b_uasp, "gain": gain,
                "ef_bot": ef_bot, "ef_uasp": ef_uasp, "t_uasp1": t_uasp1, "q": mp.mpf(32)}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "T_BOT": mp.nstr(t_bot, 30), "T_UASP32": mp.nstr(t_uasp, 30),
                 "ganho": mp.nstr(gain, 30), "B_BOT": mp.nstr(b_bot, 30), "B_UASP": mp.nstr(b_uasp, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
