#!/usr/bin/env python3
"""B-0099 L3 - mpmath >= 100 dps + interval + dual path for RGBA8 expansion."""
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
    "rgba8_bytes": 4724276009111650304,
    "astc_bytes": 4706261610602168320,
    "ratio_astc": 4625196817309499392,
    "mem16_rgba": 4742290407621132288,
    "mem16_astc": 4724276009111650304,
    "upload16_rgba_ms": 4638926383047110030,
    "upload16_astc_ms": 4620911984537628046,
    "decode_cycles": 4708715857994317824,
    "decode_ms": 4612046306397577544,
    "decode_pct": 4623485449451098603,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0099:L3_numeric")
    with mp.workdps(100):
        W = mp.mpf(4096)
        H = mp.mpf(4096)
        T = mp.mpf(16)
        bw = mp.mpf(8) * mp.mpf(10) ** 9
        P = mp.mpf(1920) * mp.mpf(1080)
        rgba8 = W * H * 4
        astc = (W / 8) * (H / 8) * 16
        etc2 = (W / 4) * (H / 4) * 8
        bc7 = (W / 4) * (H / 4) * 16
        ratio = rgba8 / astc
        mem16_rgba = T * rgba8
        mem16_astc = T * astc
        up16_rgba = mem16_rgba / bw * 1000
        up16_astc = mem16_astc / bw * 1000
        blocks = P / 64
        dec_cycles = blocks * 200
        dec_ms = dec_cycles / (mp.mpf(3) * mp.mpf(10) ** 9) * 1000
        dec_pct = dec_ms / (mp.mpf(1000) / 60) * 100

        log.add(mv.dual_numeric("rgba8_bytes via 4WH vs 2^26", lambda: rgba8,
                                lambda: mp.mpf(2) ** 26, tol="1e-95"))
        log.add(mv.dual_numeric("astc_bytes via blocos 8x8 vs 2^22", lambda: astc,
                                lambda: mp.mpf(2) ** 22, tol="1e-95"))
        log.add(mv.dual_numeric("ratio ASTC 16x", lambda: ratio, lambda: mp.mpf(16), tol="1e-95"))
        log.add(mv.dual_numeric("ratio ETC2 8x", lambda: rgba8 / etc2, lambda: mp.mpf(8), tol="1e-95"))
        log.add(mv.dual_numeric("ratio BC7 4x", lambda: rgba8 / bc7, lambda: mp.mpf(4), tol="1e-95"))
        log.add(mv.dual_numeric("upload16_rgba_ms direto vs fracao", lambda: up16_rgba,
                                lambda: mp.mpf(1073741824) / mp.mpf(8000000), tol="1e-90"))
        log.add(mv.dual_numeric("upload16_astc_ms direto vs fracao", lambda: up16_astc,
                                lambda: mp.mpf(67108864) / mp.mpf(8000000), tol="1e-90"))
        log.add(mv.dual_numeric("decode_ms direto vs 54/25", lambda: dec_ms,
                                lambda: mp.mpf(54) / mp.mpf(25), tol="1e-90"))
        log.add(mv.dual_numeric("decode_pct direto vs 324/25", lambda: dec_pct,
                                lambda: mp.mpf(324) / mp.mpf(25), tol="1e-90"))
        frac = Fraction(6480000, 1)
        log.add(mv.dual_numeric("decode_cycles Fraction vs mpmath",
                                lambda: mp.mpf(frac.numerator), lambda: dec_cycles, tol="1e-90"))
        log.add(mv.interval_bracket("ratio em intervalo",
                                    lambda ctx: (ctx.mpf(4096) * ctx.mpf(4096) * 4) / ((ctx.mpf(4096) / 8) * (ctx.mpf(4096) / 8) * 16),
                                    lambda: ratio, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("upload16_rgba_ms em intervalo",
                                    lambda ctx: ctx.mpf(16) * ctx.mpf(4096) * ctx.mpf(4096) * 4 / (ctx.mpf(8) * ctx.mpf(10) ** 9) * 1000,
                                    lambda: up16_rgba, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("decode_pct em intervalo",
                                    lambda ctx: (ctx.mpf(1920 * 1080) / 64 * 200) / (ctx.mpf(3) * ctx.mpf(10) ** 9) * 1000 / (ctx.mpf(1000) / 60) * 100,
                                    lambda: dec_pct, tol="1e-30", iv_dps=60))

        refs = {
            "rgba8_bytes": rgba8, "astc_bytes": astc, "ratio_astc": ratio,
            "mem16_rgba": mem16_rgba, "mem16_astc": mem16_astc,
            "upload16_rgba_ms": up16_rgba, "upload16_astc_ms": up16_astc,
            "decode_cycles": dec_cycles, "decode_ms": dec_ms, "decode_pct": dec_pct,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            v = mp.mpf(bits_to_float(bits))
            err = abs(v - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("orçamento de decodificação < 60 Hz",
                                 mp.mpf(1) if dec_pct < mp.mpf(100) else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
