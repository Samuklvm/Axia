#!/usr/bin/env python3
"""B-0114 L3 — mpmath >= 100 dps + interval + dual path for Flex-mode RAM."""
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
    "bf": 4632402576713292186,
    "bs": 4627898977085921690,
    "beff_naive": 4630000656912027921,
    "beff_12": 4630601136862343988,
    "gain_12": 4607745368753438721,
    "beff_10": 4631201616812660053,
    "gain_10": 4608308318706860032,
    "beff_16": 4630000656912027921,
    "gain_16": 4607182418800017408,
    "deg_naive": 4609434218613702656,
    "deg_12": 4608683618675807573,
}
MEC_BITS = {"beff": 4630601136862343987, "ganho": 4607745368753438720}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0114:L3_numeric")
    with mp.workdps(100):
        bf = mp.mpf(256) / 5
        bs = mp.mpf(128) / 5
        beff = lambda x: 1 / ((1 - x) / bf + x / bs)
        beff_naive = beff(mp.mpf(1) / 2)
        beff_12 = beff(mp.mpf(1) / 3)
        beff_10 = beff(mp.mpf(1) / 5)
        beff_16 = beff(mp.mpf(1) / 2)
        gain_12 = beff_12 / beff_naive
        gain_10 = beff_10 / beff_naive
        gain_16 = beff_16 / beff_naive
        deg_naive = bf / beff_naive
        deg_12 = bf / beff_12

        log.add(mv.dual_numeric(
            "B_eff(1/2) harmonica vs 51.2/1.5",
            lambda: 1 / ((mp.mpf(1) / 2) / bf + (mp.mpf(1) / 2) / bs),
            lambda: mp.mpf(512) / 15,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "B_eff(1/3) harmonica vs 38.4",
            lambda: 1 / ((mp.mpf(2) / 3) / bf + (mp.mpf(1) / 3) / bs),
            lambda: mp.mpf(192) / 5,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho 12 GB via Fraction(9,8) vs razao harmonica",
            lambda: mp.mpf(Fraction(9, 8).numerator) / mp.mpf(Fraction(9, 8).denominator),
            lambda: beff_12 / beff_naive,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "B_eff(1/5) harmonica vs 128/3",
            lambda: 1 / ((mp.mpf(4) / 5) / bf + (mp.mpf(1) / 5) / bs),
            lambda: mp.mpf(128) / 3,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho 10 GB via Fraction(5,4) vs razao harmonica",
            lambda: mp.mpf(Fraction(5, 4).numerator) / mp.mpf(Fraction(5, 4).denominator),
            lambda: beff_10 / beff_naive,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "B_eff(1/3) em intervalo mpmath.iv",
            lambda ctx: 1 / ((ctx.mpf(2) / 3) / ctx.mpf("51.2") + (ctx.mpf(1) / 3) / ctx.mpf("25.6")),
            lambda: beff_12,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho 12 GB em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(192) / 5 / (ctx.mpf(512) / 15),
            lambda: gain_12,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("degradacao baseline = 3/2", deg_naive, mp.mpf(3) / 2, tol="1e-90"))
        log.add(mv.numeric_close("degradacao W=12 = 4/3", deg_12, mp.mpf(4) / 3, tol="1e-90"))
        log.add(mv.numeric_close("ganho W=16 = 1", gain_16, mp.mpf(1), tol="1e-90"))

        refs = {"bf": mp.mpf("51.2"), "bs": mp.mpf("25.6"), "beff_naive": beff_naive,
                "beff_12": beff_12, "gain_12": gain_12, "beff_10": beff_10, "gain_10": gain_10,
                "beff_16": beff_16, "gain_16": gain_16, "deg_naive": deg_naive, "deg_12": deg_12}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = {"beff": mp.mpf("38.4"), "ganho": mp.mpf("1.125")}[name]
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
