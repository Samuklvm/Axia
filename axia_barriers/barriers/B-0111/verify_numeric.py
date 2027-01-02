#!/usr/bin/env python3
"""B-0111 L3 — mpmath >= 100 dps + interval + dual path for tessellation emulation."""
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
    "vertices": 4643791757958447104,
    "triangulos": 4647714815446351872,
    "H": 4659554356654243840,
    "E": 4676743021931266048,
    "M": 4670446118838992896,
    "ratio_eh": 4624182967393385710,
    "ratio_mh": 4617477517948197085,
    "gain_em": 4613398226117887037,
}
MEC_BITS = {"M": 4670446118838992896, "batch_tri": 4669388388653072384}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0111:L3_numeric")
    with mp.workdps(100):
        V = mp.mpf(289)
        Tri = mp.mpf(512)
        H = V * 8 + Tri * 2
        E = V * 8 + Tri * (4 + 12 + 3 * 4 * 6)
        M = V * 8 + Tri * (1 + 4 + 3 * 4 * 2)
        ratio_eh = E / H
        ratio_mh = M / H
        gain_em = E / M

        log.add(mv.dual_numeric(
            "E via decomposicao emulado vs 289*8+512*88",
            lambda: V * 8 + Tri * 4 + Tri * 12 + Tri * 3 * 4 * 6,
            lambda: mp.mpf(289) * 8 + mp.mpf(512) * 88,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "M via 2312+512*29 vs 17160",
            lambda: V * 8 + Tri * 29,
            lambda: mp.mpf(17160),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "E/H via Fraction(47368,3336) vs mpmath",
            lambda: mp.mpf(Fraction(47368, 3336).numerator) / mp.mpf(Fraction(47368, 3336).denominator),
            lambda: E / H,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "E/M via Fraction(47368,17160) vs mpmath",
            lambda: mp.mpf(Fraction(47368, 17160).numerator) / mp.mpf(Fraction(47368, 17160).denominator),
            lambda: E / M,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "E/H em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(47368) / ctx.mpf(3336),
            lambda: ratio_eh,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "E/M em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(47368) / ctx.mpf(17160),
            lambda: gain_em,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("E-M = 30208", E - M, mp.mpf(30208), tol="1e-90"))
        log.add(mv.numeric_close("H = 3336", H, mp.mpf(3336), tol="1e-90"))

        refs = {"vertices": V, "triangulos": Tri, "H": H, "E": E, "M": M,
                "ratio_eh": ratio_eh, "ratio_mh": ratio_mh, "gain_em": gain_em}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = M if name == "M" else mp.mpf(14848)
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
