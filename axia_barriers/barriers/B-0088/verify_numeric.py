#!/usr/bin/env python3
"""B-0088 L3 — mpmath >= 100 dps + interval + dual path for the backdrop fill-rate wall."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_base_ms": 4598340952011563650,
    "t_blur_ms": 4627843132450542295,
    "fps_blur": 4630737314300056207,
    "max_taps_60": 4634225156145824620,
    "t_r15_ms": 4625216633147859822,
    "t_amort_ms": 4607659440072548491,
    "gain_cached": 4627158346053451776,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0088:L3_numeric")
    with mp.workdps(100):
        px = mp.mpf(1920) * mp.mpf(1080)
        fill = mp.mpf(8000000000)
        taps = mp.mpf(98)
        t_base_s = px / fill
        t_base_ms = t_base_s * 1000
        t_blur_s = px * taps / fill
        t_blur_ms = t_blur_s * 1000
        fps_blur = 1 / t_blur_s
        max_taps = fill / 60 / px
        t_r15_ms = px * 62 / fill * 1000
        t_r16_ms = px * 66 / fill * 1000
        t_amort_s = px * (1 + mp.mpf(98) / 30) / fill
        t_amort_ms = t_amort_s * 1000
        gain = t_blur_s / t_amort_s

        log.add(mv.dual_numeric("t_blur_ms via formula vs 25.4016 exato",
                                lambda: t_blur_ms, lambda: mp.mpf(254016) / 10000, tol="1e-95"))
        log.add(mv.dual_numeric("t_base_ms vs 0.2592 exato",
                                lambda: t_base_ms, lambda: mp.mpf(2592) / 10000, tol="1e-95"))
        log.add(mv.dual_numeric("ganho cache vs 735/32",
                                lambda: gain, lambda: mp.mpf(735) / 32, tol="1e-95"))
        log.add(mv.dual_numeric("t_amort_ms vs 1.10592 exato",
                                lambda: t_amort_ms, lambda: mp.mpf(110592) / 100000, tol="1e-95"))
        log.add(mv.dual_numeric("fps blur vs 1000/t_blur_ms",
                                lambda: fps_blur, lambda: mp.mpf(1000) / t_blur_ms, tol="1e-90"))
        log.add(mv.interval_bracket(
            "t_blur_ms em intervalo iv",
            lambda ctx: ctx.mpf(2073600) * ctx.mpf(98) / ctx.mpf(8000000000) * ctx.mpf(1000),
            lambda: t_blur_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "ganho 735/32 em intervalo iv",
            lambda ctx: ctx.mpf(735) / ctx.mpf(32),
            lambda: gain, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "t_amort_ms em intervalo iv",
            lambda ctx: ctx.mpf(2073600) * (ctx.mpf(1) + ctx.mpf(98) / ctx.mpf(30)) / ctx.mpf(8000000000) * ctx.mpf(1000),
            lambda: t_amort_ms, tol="1e-30", iv_dps=60))

        refs = {
            "t_base_ms": t_base_ms,
            "t_blur_ms": t_blur_ms,
            "fps_blur": fps_blur,
            "max_taps_60": max_taps,
            "t_r15_ms": t_r15_ms,
            "t_amort_ms": t_amort_ms,
            "gain_cached": gain,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})

        ok = mp.mpf(1) if (t_r15_ms <= 1000 / 60 and t_r16_ms > 1000 / 60 and t_amort_ms <= 1000 / 60) else mp.mpf(0)
        log.add(mv.numeric_close("fronteira r=15/16 e cache sob 60 fps", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
