#!/usr/bin/env python3
"""B-0112 L3 — mpmath >= 100 dps + interval + dual path for physics island sleep."""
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
    "total": 4652218415073722368,
    "awake_base": 4693524867906011136,
    "awake_mec": 4679354362047234048,
    "gain": 4621336589057467538,
    "gain_regime": 4625196817309499392,
    "asleep": 4651655465120301056,
    "active": 4634204016564240384,
}
MEC_BITS = {"awake_base": 4656159064747671552, "awake_mec": 4645392646888488960, "ratio": 4617374775851434846}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0112:L3_numeric")
    with mp.workdps(100):
        I = mp.mpf(64); b = mp.mpf(16); A = mp.mpf(4); Ts = mp.mpf(30); K = mp.mpf(600)
        total = I * b
        W_base = I * b * K
        W_mec = A * b * K + (I - A) * b * Ts
        gain = W_base / W_mec
        gain_regime = I / A
        asleep = (I - A) * b

        log.add(mv.dual_numeric(
            "W_base via I*b*K vs 614400",
            lambda: mp.mpf(64) * 16 * 600,
            lambda: mp.mpf(614400),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "W_mec via 4*16*600 + 60*16*30 vs 67200",
            lambda: mp.mpf(4) * 16 * 600 + mp.mpf(60) * 16 * 30,
            lambda: mp.mpf(67200),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho via Fraction(614400,67200)=64/7 vs mpmath",
            lambda: mp.mpf(Fraction(614400, 67200).numerator) / mp.mpf(Fraction(614400, 67200).denominator),
            lambda: W_base / W_mec,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho em regime via I/A vs 16",
            lambda: mp.mpf(64) / mp.mpf(4),
            lambda: mp.mpf(16),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "ganho 64/7 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(614400) / ctx.mpf(67200),
            lambda: gain,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "W_mec em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(4) * 16 * 600 + ctx.mpf(60) * 16 * 30,
            lambda: W_mec,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("W_base - W_mec = 547200", W_base - W_mec, mp.mpf(547200), tol="1e-90"))
        log.add(mv.numeric_close("960 corpos dormindo", asleep, mp.mpf(960), tol="1e-90"))

        refs = {"total": total, "awake_base": W_base, "awake_mec": W_mec, "gain": gain,
                "gain_regime": gain_regime, "asleep": asleep, "active": A * b}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        mec_refs = {"awake_base": mp.mpf(1920), "awake_mec": mp.mpf(380), "ratio": mp.mpf(1920) / 380}
        for name, bits in MEC_BITS.items():
            err = abs(mp.mpf(bits_to_float(bits)) - mec_refs[name]) / abs(mec_refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
