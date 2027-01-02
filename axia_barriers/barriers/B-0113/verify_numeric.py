#!/usr/bin/env python3
"""B-0113 L3 — mpmath >= 100 dps + interval + dual path for audio resampling."""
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
    "ratio_out_in": 4607580696318084187,
    "naive_sample": 4648277765399773184,
    "poly_sample": 4634204016564240384,
    "speedup": 4621256167635550208,
    "naive_s": 4722690513344397312,
    "poly_s": 4708355080741453824,
    "table_build": 4680365912744787968,
    "poly_10s": 4723526142181507072,
    "gain_10s": 4621249421231314799,
    "wasapi_frames": 4647151865492930560,
    "pipewire_frames": 4652218415073722368,
    "latency_pw_ms": 4626698017185289557,
}
MEC_BITS = {"poly_s": 4708355080741453824, "table_build": 4680365912744787968}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0113:L3_numeric")
    with mp.workdps(100):
        L = mp.mpf(32)
        caval = mp.mpf(16)
        naive_sample = L * caval + 2 * L
        poly_sample = 2 * L
        speedup = naive_sample / poly_sample
        naive_s = mp.mpf(48000) * 2 * naive_sample
        poly_s = mp.mpf(48000) * 2 * poly_sample
        table = mp.mpf(160) * 32 * 16
        poly_10s = poly_s * 10 + table
        naive_10s = naive_s * 10
        gain_10s = naive_10s / poly_10s
        latency_pw = mp.mpf(1024) * 1000 / 48000
        ratio = mp.mpf(48000) / 44100

        log.add(mv.dual_numeric(
            "razao 48000/44100 via Fraction(160,147) vs 48000/44100",
            lambda: mp.mpf(Fraction(160, 147).numerator) / mp.mpf(Fraction(160, 147).denominator),
            lambda: mp.mpf(48000) / 44100,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ingenuo por amostra via 32*16+64 vs 576",
            lambda: mp.mpf(32) * 16 + mp.mpf(32) * 2,
            lambda: mp.mpf(576),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho 10 s via Fraction(552960000,61521920) vs formula",
            lambda: mp.mpf(Fraction(552960000, 61521920).numerator) / mp.mpf(Fraction(552960000, 61521920).denominator),
            lambda: (mp.mpf(48000) * 2 * 576 * 10) / (mp.mpf(48000) * 2 * 64 * 10 + mp.mpf(81920)),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "latencia PipeWire via 64/3 vs 1024*1000/48000",
            lambda: mp.mpf(64) / 3,
            lambda: mp.mpf(1024) * 1000 / 48000,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "ganho 10 s em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(552960000)) / ctx.mpf(61521920),
            lambda: gain_10s,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "latencia PipeWire ms em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(1024) * 1000 / ctx.mpf(48000),
            lambda: latency_pw,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("ingenuo 10 s = 552960000", naive_10s, mp.mpf(552960000), tol="1e-90"))
        log.add(mv.numeric_close("polifase 10 s = 61521920", poly_10s, mp.mpf(61521920), tol="1e-90"))
        log.add(mv.numeric_close("speedup = 9", speedup, mp.mpf(9), tol="1e-90"))

        refs = {"ratio_out_in": ratio, "naive_sample": naive_sample, "poly_sample": poly_sample,
                "speedup": speedup, "naive_s": naive_s, "poly_s": poly_s, "table_build": table,
                "poly_10s": poly_10s, "gain_10s": gain_10s, "wasapi_frames": mp.mpf(480),
                "pipewire_frames": mp.mpf(1024), "latency_pw_ms": latency_pw}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = refs[name]
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
