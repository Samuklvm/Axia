#!/usr/bin/env python3
"""B-0045 L3 — mpmath >=100 dps + exact Fraction + interval + pinned Axia bits."""
from __future__ import annotations
import math
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "mse_base": 4587860566580355248,
    "mse_dqt": 4583341490417257288,
    "ratio": 4611695088921986033,
    "bpe_base": 4613937818241073152,
    "bpe_dqt": 4614219293217783808,
    "budget": 4614219293217783808,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def weights_mp(n=512):
    w = []
    for i in range(n):
        a = (mp.mpf(i % 64) - mp.mpf("31.5")) / 32
        b = mp.mpf("0.25") * mp.mpf((i * 7) % 11 - 5) / 5
        w.append(a + b)
    return w


def quant_mse_mp(weights, g, dqt):
    n = len(weights)
    scales = []
    for gi in range(0, n, g):
        mx = max(abs(weights[i]) for i in range(gi, gi + g))
        scales.append(mx / mp.mpf("1.5"))
    if dqt:
        ss = max(scales)
        reused = []
        for s in scales:
            code = int(mp.floor(s / ss * 255 + mp.mpf("0.5")))
            code = max(1, min(255, code))
            reused.append(ss * mp.mpf(code) / 255)
        scales = reused
    mse = mp.mpf(0)
    for gi in range(0, n, g):
        s = scales[gi // g]
        for i in range(gi, gi + g):
            wi = weights[i]
            u = wi / s + mp.mpf("1.5")
            if u < 0:
                u = mp.mpf(0)
            if u > 3:
                u = mp.mpf(3)
            k = int(mp.floor(u + mp.mpf("0.5")))
            if k > 3:
                k = 3
            rec = (mp.mpf(k) - mp.mpf("1.5")) * s
            e = wi - rec
            mse += e * e
    return mse / n


def quant_mse_fraction(weights, g, dqt):
    n = len(weights)
    scales = []
    for gi in range(0, n, g):
        mx = max(abs(weights[i]) for i in range(gi, gi + g))
        scales.append(mx / Fraction(3, 2))
    if dqt:
        ss = max(scales)
        reused = []
        for s in scales:
            code = math.floor(s / ss * 255 + Fraction(1, 2))
            code = max(1, min(255, code))
            reused.append(ss * code / 255)
        scales = reused
    mse = Fraction(0)
    for gi in range(0, n, g):
        s = scales[gi // g]
        for i in range(gi, gi + g):
            wi = weights[i]
            u = wi / s + Fraction(3, 2)
            if u < 0:
                u = Fraction(0)
            if u > 3:
                u = Fraction(3)
            k = math.floor(u + Fraction(1, 2))
            if k > 3:
                k = 3
            rec = (Fraction(k) - Fraction(3, 2)) * s
            e = wi - rec
            mse += e * e
    return mse / n


def fraction_to_mp(fr: Fraction):
    return mp.mpf(fr.numerator) / mp.mpf(fr.denominator)


def main():
    log = mv.EvidenceLog("B-0045:L3_numeric")
    with mp.workdps(100):
        w_mp = weights_mp(512)
        mb = quant_mse_mp(w_mp, 64, False)
        md = quant_mse_mp(w_mp, 8, True)
        ratio = mb / md
        bpe_base = mp.mpf(2) + mp.mpf(64) / 64
        bpe_dqt = mp.mpf(2) + mp.mpf(64) / 512 + mp.mpf(8) / 8
        budget = mp.mpf(25) / 8
        refs = {
            "mse_base": mb,
            "mse_dqt": md,
            "ratio": ratio,
            "bpe_base": bpe_base,
            "bpe_dqt": bpe_dqt,
            "budget": budget,
        }
        w_fr = [
            (Fraction(i % 64) - Fraction(63, 2)) / 32
            + Fraction(1, 4) * Fraction((i * 7) % 11 - 5) / 5
            for i in range(512)
        ]
        mb_fr = quant_mse_fraction(w_fr, 64, False)
        md_fr = quant_mse_fraction(w_fr, 8, True)
        ratio_fr = mb_fr / md_fr

        log.add(mv.dual_numeric(
            "MSE baseline mpmath 100dps vs Fraction exato",
            lambda: mb,
            lambda: fraction_to_mp(mb_fr),
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "MSE dqt mpmath 100dps vs Fraction exato",
            lambda: md,
            lambda: fraction_to_mp(md_fr),
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "razao MSE mpmath vs Fraction exato",
            lambda: ratio,
            lambda: fraction_to_mp(ratio_fr),
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "bpe dqt g=8 (2+64/512+8/8) vs 25/8",
            lambda: bpe_dqt,
            lambda: budget,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "bpe baseline g=64 = 3.0 em intervalo",
            lambda ctx: ctx.mpf(2) + ctx.mpf(64) / ctx.mpf(64),
            lambda: bpe_base,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "bpe dqt g=8 = 3.125 em intervalo",
            lambda ctx: ctx.mpf(2) + ctx.mpf(64) / ctx.mpf(512) + ctx.mpf(8) / ctx.mpf(8),
            lambda: bpe_dqt,
            tol="1e-30", iv_dps=60,
        ))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
            "rel_errors": rel,
            "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
