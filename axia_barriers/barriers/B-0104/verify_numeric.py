#!/usr/bin/env python3
"""B-0104 L3 — mpmath >= 100 dps + interval + dual path for texture bleeding."""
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
    "frac_bleed": 4593390144941195264,
    "frac_segura": 4606091703265263616,
    "razao_mem": 4608378687451037696,
    "overhead": 4598456694521987072,
    "bytes0": 4670232813583204352,
    "bytes1": 4671429082234224640,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0104:L3_numeric")
    S, C, R, G = 16, 4, 4, 1
    with mp.workdps(100):
        total = mp.mpf(C * R * S * S)
        bleed_samples = mp.mpf(C * R * (2 * S - 1))
        frac_bleed = bleed_samples / total
        frac_safe = 1 - frac_bleed
        p = S + 2 * G
        bytes0 = mp.mpf(C * R * S * S * 4)
        bytes1 = mp.mpf(C * R * p * p * 4)
        razao = bytes1 / bytes0
        overhead = razao - 1

        log.add(mv.dual_numeric(
            "bleed 2D: contagem/total vs (2S-1)/S^2",
            lambda: bleed_samples / total,
            lambda: mp.mpf(2 * S - 1) / mp.mpf(S * S),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "fracao segura: 1-bleed vs ((S-1)/S)^2",
            lambda: 1 - frac_bleed,
            lambda: mp.mpf(S - 1) ** 2 / mp.mpf(S) ** 2,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao de memoria: bytes1/bytes0 vs ((S+2G)/S)^2",
            lambda: bytes1 / bytes0,
            lambda: (mp.mpf(p) / mp.mpf(S)) ** 2,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "overhead: razao-1 vs 4G(S+G)/S^2",
            lambda: razao - 1,
            lambda: mp.mpf(4 * G * (S + G)) / mp.mpf(S * S),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "bytes do atlas: 4*C*R*(S+2G)^2 vs 5184*4",
            lambda: mp.mpf(C * R * p * p) * 4,
            lambda: mp.mpf(5184) * 4,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "intervalo bleed 31/256",
            lambda ctx: ctx.mpf(31) / ctx.mpf(256),
            lambda: frac_bleed,
            tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo razao 81/64",
            lambda ctx: (ctx.mpf(18) / ctx.mpf(16)) ** 2,
            lambda: razao,
            tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo bytes1 20736",
            lambda ctx: ctx.mpf(4) * (ctx.mpf(4) * ctx.mpf(18)) ** 2,
            lambda: bytes1,
            tol="1e-50", iv_dps=60,
        ))
        # Exact rational third path (Fraction -> mp.mpf).
        frac_exact = Fraction(31, 256)
        log.add(mv.dual_numeric(
            "31/256 via Fraction vs contagem",
            lambda: mp.mpf(frac_exact.numerator) / mp.mpf(frac_exact.denominator),
            lambda: frac_bleed,
            tol="1e-95",
        ))

        refs = {
            "frac_bleed": frac_bleed,
            "frac_segura": frac_safe,
            "razao_mem": razao,
            "overhead": overhead,
            "bytes0": bytes0,
            "bytes1": bytes1,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits f64 do teste Axia B-0104 conferem com referencias de 100 digitos",
            "rel_errors": rel,
            "passed": True,
        })
        # Bounds: bleed strictly between 0 and 1; padded ratio > 1; gutter saves all bleed.
        log.add(mv.numeric_close(
            "0 < bleed < 1 e razao > 1",
            mp.mpf(1) if (0 < frac_bleed < 1 and razao > 1 and frac_bleed * total == bleed_samples) else mp.mpf(0),
            mp.mpf(1),
            tol="1e-90",
        ))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
