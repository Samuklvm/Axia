#!/usr/bin/env python3
"""B-0102 L3 - mpmath >= 100 dps + interval + dual path for Z-buffer precision."""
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
    "r16_10": 4579948969400313273,
    "r16_100": 4609550184500193656,
    "r16_500": 4630565071471645286,
    "r24_500": 4594536274452681318,
    "rrev_500": 4535989397383806976,
    "ratio_16_24": 4643211215818981376,
    "ratio_16_rev": 4701758079695323152,
    "thresh": 4612947270592214794,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0102:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(1) / 10
        f = mp.mpf(1000)
        z10, z100, z500 = mp.mpf(10), mp.mpf(100), mp.mpf(500)

        def res16(z):
            return z * z * (f - n) / (f * n * 65535)

        def deriv(z):
            return n * f / ((f - n) * z * z)

        r16_10 = res16(z10)
        r16_100 = res16(z100)
        r16_500 = res16(z500)
        r24_500 = r16_500 / 256
        ulp500 = mp.mpf(1) / mp.mpf(2) ** 37
        rrev_500 = ulp500 / deriv(z500)
        ratio_16_24 = r16_500 / r24_500
        ratio_16_rev = r16_500 / rrev_500
        thresh = mp.sqrt(mp.mpf(21845) / mp.mpf(3333))

        log.add(mv.dual_numeric("r16_10 vs 99990/6553500", lambda: r16_10,
                                lambda: mp.mpf(99990) / mp.mpf(6553500), tol="1e-95"))
        log.add(mv.dual_numeric("r16_100 vs 9999000/6553500", lambda: r16_100,
                                lambda: mp.mpf(9999000) / mp.mpf(6553500), tol="1e-95"))
        log.add(mv.dual_numeric("r16_500 vs 249975000/6553500", lambda: r16_500,
                                lambda: mp.mpf(249975000) / mp.mpf(6553500), tol="1e-95"))
        log.add(mv.dual_numeric("r24_500 vs r16_500/256", lambda: r24_500,
                                lambda: r16_500 / mp.mpf(256), tol="1e-95"))
        log.add(mv.dual_numeric("rrev_500 vs 2499750/2^37", lambda: rrev_500,
                                lambda: mp.mpf(2499750) / mp.mpf(2) ** 37, tol="1e-95"))
        log.add(mv.dual_numeric("ratio_16_24 vs 256", lambda: ratio_16_24,
                                lambda: mp.mpf(256), tol="1e-95"))
        log.add(mv.dual_numeric("ratio_16_rev via rrev vs fracao", lambda: ratio_16_rev,
                                lambda: (mp.mpf(249975000) / mp.mpf(6553500)) / (mp.mpf(2499750) / mp.mpf(2) ** 37),
                                tol="1e-85"))
        log.add(mv.dual_numeric("thresh vs sqrt(21845/3333)", lambda: thresh,
                                lambda: mp.sqrt(mp.mpf(21845) / mp.mpf(3333)), tol="1e-95"))
        frac = Fraction(2499750, 2**37)
        log.add(mv.dual_numeric("rrev_500 Fraction vs mpmath",
                                lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
                                lambda: rrev_500, tol="1e-100"))
        log.add(mv.interval_bracket("r16_500 em intervalo",
                                    lambda ctx: ctx.mpf(500) * ctx.mpf(500) * (ctx.mpf(1000) - ctx.mpf("0.1")) / (ctx.mpf(1000) * ctx.mpf("0.1") * ctx.mpf(65535)),
                                    lambda: r16_500, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("rrev_500 em intervalo",
                                    lambda ctx: (ctx.mpf(1) / (ctx.mpf(2) ** 37)) / ((ctx.mpf("0.1") * ctx.mpf(1000)) / ((ctx.mpf(1000) - ctx.mpf("0.1")) * ctx.mpf(500) * ctx.mpf(500))),
                                    lambda: rrev_500, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("thresh em intervalo",
                                    lambda ctx: ctx.sqrt(ctx.mpf(21845) / ctx.mpf(3333)),
                                    lambda: thresh, tol="1e-30", iv_dps=60))

        refs = {
            "r16_10": r16_10, "r16_100": r16_100, "r16_500": r16_500,
            "r24_500": r24_500, "rrev_500": rrev_500, "ratio_16_24": ratio_16_24,
            "ratio_16_rev": ratio_16_rev, "thresh": thresh,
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
        log.add(mv.numeric_close("r16 cresce 100x ao decuplicar z",
                                 mp.mpf(1) if abs(r16_100 / r16_10 - 100) < mp.mpf("1e-90") else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
