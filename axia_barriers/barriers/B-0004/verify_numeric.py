#!/usr/bin/env python3
"""B-0004 L3 — mpmath >= 100 dps + interval + dual path for the memory wall."""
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
    "i0": 4598175219545276416,
    "ridge": 4616189618054758400,
    "p0": 4753347607248502784,
    "p16": 4771362005757984768,
    "speedup": 4625196817309499392,
    "n_exato": 4629489310704336896,
    "i16": 4616189618054758400,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0004:L3_numeric")
    with mp.workdps(100):
        F = mp.mpf("1e11")
        B = mp.mpf("2.5e10")
        w = mp.mpf(8)
        q = mp.mpf(2)
        I0 = q / w
        ridge = F / B
        I16 = q * 16 / w
        P0 = B * I0
        P16 = B * I16
        sp_ = P16 / P0
        N = B * mp.mpf("80e-9") / mp.mpf(64)
        log.add(mv.dual_numeric("P(1) via B*q/w vs 6.25e9", lambda: P0, lambda: mp.mpf(625) * 10**7, tol="1e-95"))
        log.add(mv.dual_numeric("P(16) via B*q*16/w vs F", lambda: P16, lambda: F, tol="1e-95"))
        log.add(mv.dual_numeric("ganho P(16)/P(1) vs 16", lambda: sp_, lambda: mp.mpf(16), tol="1e-95"))
        log.add(mv.dual_numeric(
            "N Little racional vs mpmath",
            lambda: mp.mpf(25 * 80) / mp.mpf(64),
            lambda: N,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "N em intervalo [31,32]",
            lambda ctx: ctx.mpf(25000000000) * ctx.mpf("8e-8") / ctx.mpf(64),
            lambda: N,
            tol="1e-30", iv_dps=60,
        ))
        # Dual path with exact Fraction converted to mp.mpf.
        frac = Fraction(25 * 10**9 * 80, 10**9 * 64)
        log.add(mv.dual_numeric(
            "N via Fraction vs mpmath",
            lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
            lambda: N,
            tol="1e-95",
        ))
        # Axia f64 pinned bits match 100-digit references.
        refs = {"i0": I0, "ridge": ridge, "p0": P0, "p16": P16, "speedup": sp_, "n_exato": N, "i16": I16}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("31 linhas < B e 32 linhas >= B", mp.mpf(1) if 31 * 64 / mp.mpf("80e-9") < B and 32 * 64 / mp.mpf("80e-9") >= B else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
