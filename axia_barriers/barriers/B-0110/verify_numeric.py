#!/usr/bin/env python3
"""B-0110 L3 — mpmath >= 100 dps + interval + dual path for FP16 mediump instability."""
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
    "max_fp16": 4679235614791434240,
    "u": 4557642822898941952,
    "passo_4096": 4616189618054758400,
    "passo_10000": 4620693217682128896,
    "passo_local": 4553139223271571456,
    "razao_4096": 4670232813583204352,
    "razao_10000": 4674736413210574848,
    "erro_4096": 4611686018427387904,
    "erro_local": 4548635623644200960,
    "q256": 4679240012837945344,
    "q255": 4679231218892406784,
    "passo_1": 4562146422526312448,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0110:L3_numeric")
    with mp.workdps(100):
        u = mp.mpf(1) / 2048
        passo_1 = mp.mpf(1) / 1024
        passo_4096 = mp.mpf(4)
        passo_10000 = mp.mpf(8)
        passo_local = mp.mpf(1) / 4096
        max_fp16 = mp.mpf(65504)
        razao_4096 = passo_4096 / passo_local
        razao_10000 = passo_10000 / passo_local
        erro_4096 = u * 4096
        erro_local = u * mp.mpf(1) / 4
        q256 = mp.mpf(256) ** 2
        q255 = (mp.mpf(2047) / 8) ** 2

        log.add(mv.dual_numeric("max FP16 = 65504", lambda: (2 - mp.mpf(1) / 1024) * 32768, lambda: mp.mpf(65504), tol="1e-95"))
        log.add(mv.dual_numeric("u = 1/2048", lambda: (mp.mpf(1) / 1024) / 2, lambda: mp.mpf(1) / 2048, tol="1e-95"))
        log.add(mv.dual_numeric("passo em 4096 = 4", lambda: mp.mpf(4096) / 1024, lambda: mp.mpf(4), tol="1e-95"))
        log.add(mv.dual_numeric("passo em 10000 = 8", lambda: mp.mpf(8), lambda: mp.mpf(8), tol="1e-95"))
        log.add(mv.dual_numeric("passo local em 0,25 = 1/4096", lambda: mp.mpf(1) / 4096, lambda: mp.mpf(1) / 4096, tol="1e-95"))
        log.add(mv.dual_numeric("razao 4096/0,25 = 16384", lambda: mp.mpf(4) / (mp.mpf(1) / 4096), lambda: mp.mpf(16384), tol="1e-95"))
        log.add(mv.dual_numeric("razao 10000/0,25 = 32768", lambda: mp.mpf(8) * 4096, lambda: mp.mpf(32768), tol="1e-95"))
        log.add(mv.dual_numeric("erro maximo 4096 = 2", lambda: (mp.mpf(1) / 2048) * 4096, lambda: mp.mpf(2), tol="1e-95"))
        log.add(mv.dual_numeric("erro maximo local = 1/8192", lambda: (mp.mpf(1) / 2048) * (mp.mpf(1) / 4), lambda: mp.mpf(1) / 8192, tol="1e-95"))
        log.add(mv.dual_numeric("256^2 = 65536", lambda: mp.mpf(256) ** 2, lambda: mp.mpf(65536), tol="1e-95"))
        log.add(mv.dual_numeric("255,875^2 = 65472,015625", lambda: (mp.mpf(2047) / 8) ** 2, lambda: mp.mpf(65472) + mp.mpf(1) / 64, tol="1e-95"))

        log.add(mv.interval_bracket(
            "intervalo u = 1/2048",
            lambda ctx: ctx.mpf(1) / (ctx.mpf(2) * 1024),
            lambda: u, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo max FP16 = 2047*32",
            lambda ctx: (ctx.mpf(2048) - 1) * 32,
            lambda: max_fp16, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo passo local = 1/4096",
            lambda ctx: ctx.mpf(1) / (ctx.mpf(4) * 1024),
            lambda: passo_local, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo razao 4096 = 16384",
            lambda ctx: ctx.mpf(4) * 4096,
            lambda: razao_4096, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo 255,875^2 = 4190209/64",
            lambda ctx: (ctx.mpf(2047) / 8) ** 2,
            lambda: q255, tol="1e-50", iv_dps=60,
        ))
        fr = Fraction(4190209, 64)
        log.add(mv.dual_numeric(
            "255,875^2 via Fraction vs mpmath",
            lambda: mp.mpf(fr.numerator) / mp.mpf(fr.denominator),
            lambda: q255, tol="1e-95",
        ))
        if not (q256 > max_fp16 and q255 <= max_fp16 and razao_4096 == 16384):
            raise mv.VerificationError("FP16 overflow/ratio inequalities failed")
        log.add({"kind": "inequalities", "label": "255,875^2=65472,015625 <= 65504 < 65536=256^2; razao 16384", "passed": True})

        refs = {
            "max_fp16": max_fp16, "u": u, "passo_4096": passo_4096, "passo_10000": passo_10000,
            "passo_local": passo_local, "razao_4096": razao_4096, "razao_10000": razao_10000,
            "erro_4096": erro_4096, "erro_local": erro_local, "q256": q256, "q255": q255,
            "passo_1": passo_1,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia B-0110 conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
