#!/usr/bin/env python3
"""B-0092 L3 — mpmath >= 100 dps + interval + dual path for UTF-16 vs UTF-8 waste."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "u16": 4710986074627768320,
    "u8": 4706740173038157824,
    "ratio": 4611220128810763370,
    "saved": 4706187943323107328,
    "saved_pct": 4631849862213569443,
    "payload_ratio": 4610184818551597739,
    "avg_u8": 4630601136862343987,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0092:L3_numeric")
    with mp.workdps(100):
        u16 = mp.mpf(100000) * (64 + 24)
        u8 = mp.mpf(85000) * 40 + mp.mpf(10000) * 72 + mp.mpf(5000) * 104
        ratio = u16 / u8
        saved = u16 - u8
        saved_pct = saved / u16 * 100
        payload16 = mp.mpf(100000) * 64
        payload8 = mp.mpf(85000) * 32 + mp.mpf(10000) * 64 + mp.mpf(5000) * 96
        payload_ratio = payload16 / payload8
        avg_u8 = payload8 / 100000

        log.add(mv.dual_numeric("u16 via grupos vs 8.8e6", lambda: u16, lambda: mp.mpf(8800000), tol="1e-95"))
        log.add(mv.dual_numeric("u8 via grupos vs 4.64e6", lambda: u8, lambda: mp.mpf(4640000), tol="1e-95"))
        log.add(mv.dual_numeric("ratio vs 55/29", lambda: ratio, lambda: mp.mpf(55) / 29, tol="1e-95"))
        log.add(mv.dual_numeric("saved vs 4.16e6", lambda: saved, lambda: mp.mpf(4160000), tol="1e-95"))
        log.add(mv.dual_numeric("saved_pct vs 520/11", lambda: saved_pct, lambda: mp.mpf(520) / 11, tol="1e-95"))
        log.add(mv.dual_numeric("payload_ratio vs 5/3", lambda: payload_ratio, lambda: mp.mpf(5) / 3, tol="1e-95"))
        log.add(mv.dual_numeric("avg_u8 vs 192/5", lambda: avg_u8, lambda: mp.mpf(192) / 5, tol="1e-95"))
        log.add(mv.interval_bracket(
            "ratio em intervalo iv",
            lambda ctx: (ctx.mpf(100000) * ctx.mpf(88)) / (ctx.mpf(85000) * ctx.mpf(40) + ctx.mpf(10000) * ctx.mpf(72) + ctx.mpf(5000) * ctx.mpf(104)),
            lambda: ratio, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "saved_pct em intervalo iv",
            lambda ctx: (ctx.mpf(8800000) - ctx.mpf(4640000)) / ctx.mpf(8800000) * ctx.mpf(100),
            lambda: saved_pct, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "payload_ratio em intervalo iv",
            lambda ctx: ctx.mpf(6400000) / ctx.mpf(3840000),
            lambda: payload_ratio, tol="1e-30", iv_dps=60))

        refs = {
            "u16": u16,
            "u8": u8,
            "ratio": ratio,
            "saved": saved,
            "saved_pct": saved_pct,
            "payload_ratio": payload_ratio,
            "avg_u8": avg_u8,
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

        ok = mp.mpf(1) if (u16 > u8 and ratio > 1.8 and saved_pct > 47.0) else mp.mpf(0)
        log.add(mv.numeric_close("UTF-16 desperdica >47% no corpus misto", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
