#!/usr/bin/env python3
"""B-0036 L3 — mpmath >=100 dps + interval + dual path for Zipf MoE loading."""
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
    "h64": 4617027164753941799,
    "h8": 4613302489007926242,
    "cobertura": 4603335599775039324,
    "cauda": 4601365257967862088,
    "faltas": 4646401254241567048,
    "bytes_cauda": 4763494844553199944,
    "bytes_total": 4751297606875873280,
    "razao_total": 4619379656477344072,
    "distintos": 4634141191061356956,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0036:L3_numeric")
    with mp.workdps(100):
        H64 = sum(mp.mpf(1) / r for r in range(1, 65))
        H64_alt = mp.digamma(65) + mp.euler
        H8 = sum(mp.mpf(1) / r for r in range(1, 9))
        cov = H8 / H64
        tail = 1 - cov
        T = mp.mpf(1024)
        Se = mp.mpf(64 * 1024 * 1024)
        faltas = T * tail
        bytes_cauda = faltas * Se
        bytes_total = 64 * Se
        razao = bytes_cauda / bytes_total
        distintos = sum(1 - (1 - (mp.mpf(1) / r) / H64) ** 1024 for r in range(1, 65))

        def hfrac(n):
            return sum(Fraction(1, r) for r in range(1, n + 1))
        h64f = hfrac(64)
        h8f = hfrac(8)
        covf = h8f / h64f
        faltasf = Fraction(1024) * (1 - covf)
        bytes_cauda_f = faltasf * (64 * 1024 * 1024)
        def fmp(q):
            return mp.mpf(q.numerator) / mp.mpf(q.denominator)
        log.add(mv.dual_numeric("H_64 soma vs digamma+gamma", lambda: H64, lambda: H64_alt, tol="1e-95"))
        log.add(mv.dual_numeric("H_8 = 761/280 vs soma", lambda: H8, lambda: mp.mpf(761) / 280, tol="1e-95"))
        log.add(mv.dual_numeric("cobertura H8/H64 mp vs fracao exata", lambda: cov, lambda: fmp(covf), tol="1e-95"))
        log.add(mv.dual_numeric("faltas 1024*q8 vs fracao exata", lambda: faltas, lambda: fmp(faltasf), tol="1e-95"))
        log.add(mv.dual_numeric("bytes cauda vs fracao exata", lambda: bytes_cauda, lambda: fmp(bytes_cauda_f), tol="1e-95"))
        frac = Fraction(64 * 64 * 1024 * 1024, 1)
        log.add(mv.dual_numeric(
            "bytes_total via Fraction vs mpmath",
            lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
            lambda: bytes_total,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "cobertura top-8 em intervalo",
            lambda ctx: sum(ctx.mpf(1) / ctx.mpf(r) for r in range(1, 9)) / sum(ctx.mpf(1) / ctx.mpf(r) for r in range(1, 65)),
            lambda: cov,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "faltas 1024*q8 em intervalo",
            lambda ctx: ctx.mpf(1024) * (ctx.mpf(1) - sum(ctx.mpf(1) / ctx.mpf(r) for r in range(1, 9)) / sum(ctx.mpf(1) / ctx.mpf(r) for r in range(1, 65))),
            lambda: faltas,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.dual_numeric("cobertura top-16 vs H16/H64", lambda: sum(mp.mpf(1) / r for r in range(1, 17)) / H64, lambda: fmp(hfrac(16) / h64f), tol="1e-95"))
        log.add(mv.dual_numeric("faltas top-32 vs fracao exata", lambda: 1024 * (1 - sum(mp.mpf(1) / r for r in range(1, 33)) / H64), lambda: fmp(Fraction(1024) * (1 - hfrac(32) / h64f)), tol="1e-95"))

        refs = {
            "h64": H64,
            "h8": H8,
            "cobertura": cov,
            "cauda": tail,
            "faltas": faltas,
            "bytes_cauda": bytes_cauda,
            "bytes_total": bytes_total,
            "razao_total": razao,
            "distintos": distintos,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("cauda excede passada completa", mp.mpf(1) if bytes_cauda > bytes_total else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("razao da cauda ~6.8333", razao, mp.mpf("6.833323284954822"), tol="1e-12"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
