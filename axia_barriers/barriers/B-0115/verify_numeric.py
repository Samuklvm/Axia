#!/usr/bin/env python3
"""B-0115 L3 — mpmath >= 100 dps + interval + dual path for MSI-X contention."""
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
    "rho_base": 4605380978949069210,
    "wq_base": 4620693217682128897,
    "w_base": 4622945017495814145,
    "w_bal": 4617690817930548566,
    "gain_bal": 4612248968380809216,
    "w_coal1": 4616752568008179712,
    "rho_mec": 4591870180066957722,
    "wq_mec": 4597174419628082973,
    "w_mec": 4616439818034056761,
    "gain_mec": 4613582270902070219,
    "vec_per_core": 4629700416936869888,
    "lambda_core": 4672601161629433856,
}
MEC_BITS = {"w_mec": 4616439818034056761, "gain_mec": 4613582270902070218, "rho_mec": 4591870180066957722}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0115:L3_numeric")
    with mp.workdps(100):
        s = mp.mpf(4)
        w = lambda r: s * (1 + r / (2 * (1 - r)))
        rho_base = mp.mpf(4) / 5
        wq_base = rho_base * s / (2 * (1 - rho_base))
        w_base = wq_base + s
        w_bal = w(mp.mpf(2) / 5)
        gain_bal = w_base / w_bal
        w_coal1 = w(mp.mpf(1) / 5)
        rho_mec = mp.mpf(1) / 10
        wq_mec = rho_mec * s / (2 * (1 - rho_mec))
        w_mec = wq_mec + s
        gain_mec = w_base / w_mec

        log.add(mv.dual_numeric(
            "Wq baseline via 0.8*4/(2*0.2) vs 8",
            lambda: mp.mpf(4) / 5 * 4 / (2 * (mp.mpf(1) - mp.mpf(4) / 5)),
            lambda: mp.mpf(8),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "W balanceado via 4*(1+0.4/1.2) vs 16/3",
            lambda: 4 * (1 + (mp.mpf(2) / 5) / (2 * (1 - mp.mpf(2) / 5))),
            lambda: mp.mpf(16) / 3,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho mecanismo via Fraction(54,19) vs 12/W_mec",
            lambda: mp.mpf(Fraction(54, 19).numerator) / mp.mpf(Fraction(54, 19).denominator),
            lambda: mp.mpf(12) / w_mec,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "W coalescido 1 nucleo via 4*(1+0.2/1.6) vs 9/2",
            lambda: 4 * (1 + (mp.mpf(1) / 5) / (2 * (1 - mp.mpf(1) / 5))),
            lambda: mp.mpf(9) / 2,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "W_mec 38/9 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(4) * (1 + (ctx.mpf(1) / 10) / (2 * (1 - ctx.mpf(1) / 10))),
            lambda: w_mec,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho 54/19 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(12) / (ctx.mpf(4) * (1 + (ctx.mpf(1) / 10) / (2 * (1 - ctx.mpf(1) / 10)))),
            lambda: gain_mec,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("Wq_mec = 2/9", wq_mec, mp.mpf(2) / 9, tol="1e-90"))
        log.add(mv.numeric_close("ganho balanceado = 9/4", gain_bal, mp.mpf(9) / 4, tol="1e-90"))
        log.add(mv.numeric_close("lambda_core = 25000", mp.mpf(200000) / 2 / 4, mp.mpf(25000), tol="1e-90"))

        refs = {"rho_base": rho_base, "wq_base": wq_base, "w_base": w_base, "w_bal": w_bal,
                "gain_bal": gain_bal, "w_coal1": w_coal1, "rho_mec": rho_mec, "wq_mec": wq_mec,
                "w_mec": w_mec, "gain_mec": gain_mec, "vec_per_core": mp.mpf(32), "lambda_core": mp.mpf(25000)}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = refs[name]
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
