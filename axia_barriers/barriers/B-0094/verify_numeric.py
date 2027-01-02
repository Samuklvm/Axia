#!/usr/bin/env python3
"""B-0094 L3 — mpmath >= 100 dps + interval + dual path for block decompression amplification."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "big_amp": 4674736413210574848,
    "small_amp": 4625196817309499392,
    "big_lat_ms": 4643429982674480526,
    "small_lat_ms": 4593890386773405070,
    "amp_gain": 4656722014701092864,
    "comp_big": 4744992567397554586,
    "comp_small": 4745292807372712619,
    "overhead": 4724576249086808336,
    "pct": 4616377268039232170,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0094:L3_numeric")
    with mp.workdps(100):
        B = mp.mpf(134217728)
        b = mp.mpf(65536)
        r = mp.mpf(4096)
        D = mp.mpf(500000000)
        S = mp.mpf(8589934592)
        big_amp = B / r
        small_amp = b / r
        amp_gain = big_amp / small_amp
        big_lat = B / D * 1000
        small_lat = b / D * 1000
        comp_big = S / 5
        comp_small = S / (mp.mpf(48) / 10)
        overhead = comp_small - comp_big
        pct = overhead / comp_big * 100

        log.add(mv.dual_numeric("amp grande vs 32768", lambda: big_amp, lambda: mp.mpf(32768), tol="1e-95"))
        log.add(mv.dual_numeric("amp micro vs 16", lambda: small_amp, lambda: mp.mpf(16), tol="1e-95"))
        log.add(mv.dual_numeric("amp gain vs 2048", lambda: amp_gain, lambda: mp.mpf(2048), tol="1e-95"))
        log.add(mv.dual_numeric("lat grande vs 268.435456", lambda: big_lat, lambda: mp.mpf("268.435456"), tol="1e-95"))
        log.add(mv.dual_numeric("lat micro vs 0.131072", lambda: small_lat, lambda: mp.mpf("0.131072"), tol="1e-95"))
        log.add(mv.dual_numeric("comp big vs S/5", lambda: comp_big, lambda: S / 5, tol="1e-95"))
        log.add(mv.dual_numeric("comp small vs 5S/24", lambda: comp_small, lambda: S * 5 / 24, tol="1e-95"))
        log.add(mv.dual_numeric("overhead vs S/120", lambda: overhead, lambda: S / 120, tol="1e-90"))
        log.add(mv.dual_numeric("pct vs 25/6", lambda: pct, lambda: mp.mpf(25) / 6, tol="1e-90"))
        log.add(mv.interval_bracket(
            "lat grande em intervalo iv",
            lambda ctx: ctx.mpf(134217728) / ctx.mpf(500000000) * ctx.mpf(1000),
            lambda: big_lat, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "overhead em intervalo iv",
            lambda ctx: ctx.mpf(8589934592) / (ctx.mpf(48) / ctx.mpf(10)) - ctx.mpf(8589934592) / ctx.mpf(5),
            lambda: overhead, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "pct em intervalo iv",
            lambda ctx: (ctx.mpf(8589934592) / (ctx.mpf(48) / ctx.mpf(10)) - ctx.mpf(8589934592) / ctx.mpf(5)) / (ctx.mpf(8589934592) / ctx.mpf(5)) * ctx.mpf(100),
            lambda: pct, tol="1e-30", iv_dps=60))

        refs = {
            "big_amp": big_amp,
            "small_amp": small_amp,
            "big_lat_ms": big_lat,
            "small_lat_ms": small_lat,
            "amp_gain": amp_gain,
            "comp_big": comp_big,
            "comp_small": comp_small,
            "overhead": overhead,
            "pct": pct,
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

        ok = mp.mpf(1) if (amp_gain == 2048 and big_lat / small_lat == 2048 and overhead > 0
                           and abs(pct - mp.mpf(25) / 6) < mp.mpf("1e-80")) else mp.mpf(0)
        log.add(mv.numeric_close("ganho 2048x em amp e latencia; overhead positivo 25/6%", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
