#!/usr/bin/env python3
"""B-0077 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "cycles_base": 4699837507758456832,
    "cycles_axia": 4680921166116814848,
    "speedup": 4625853592255157589,
    "saved": 4699450960701816832,
    "cycles_per_sample_base": 4640009437958897664,
    "cycles_per_sample_axia": 4621256167635550208,
    "soft_div_share": 4604725909912360774
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0077:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(10000); soft = mp.mpf(165); ci = mp.mpf(9)
        cycles_base = n * soft
        cycles_axia = n * ci
        speedup = cycles_base / cycles_axia
        saved = cycles_base - cycles_axia
        cycles_per_sample_base = soft
        cycles_per_sample_axia = ci
        soft_div_share = mp.mpf(120) / mp.mpf(165)
        M = 4908534053
        pot35 = 2**35
        ok = sum(1 for x in range(10000) if (x * M) // pot35 == x // 7)
        refs = {"cycles_base": cycles_base, "cycles_axia": cycles_axia, "speedup": speedup,
                "saved": saved, "cycles_per_sample_base": cycles_per_sample_base,
                "cycles_per_sample_axia": cycles_per_sample_axia, "soft_div_share": soft_div_share}
        log.add(mv.dual_numeric("cycles_base = 10000*165 vs 1650000", lambda: n * 165, lambda: mp.mpf(1650000), tol="1e-95"))
        log.add(mv.dual_numeric("cycles_axia = 10000*9 vs 90000", lambda: n * 9, lambda: mp.mpf(90000), tol="1e-95"))
        log.add(mv.dual_numeric("speedup = 165/9 vs 55/3", lambda: cycles_base / cycles_axia, lambda: mp.mpf(55) / mp.mpf(3), tol="1e-95"))
        log.add(mv.dual_numeric("saved = 1560000", lambda: cycles_base - cycles_axia, lambda: mp.mpf(1560000), tol="1e-95"))
        log.add(mv.dual_numeric("cycles_per_sample_base = 165", lambda: cycles_base / n, lambda: mp.mpf(165), tol="1e-95"))
        log.add(mv.dual_numeric("cycles_per_sample_axia = 9", lambda: cycles_axia / n, lambda: mp.mpf(9), tol="1e-95"))
        log.add(mv.dual_numeric("soft_div_share = 120/165 vs 8/11", lambda: soft_div_share, lambda: mp.mpf(8) / mp.mpf(11), tol="1e-95"))
        log.add(mv.dual_numeric("10000/10000 identidades magicas", lambda: mp.mpf(ok), lambda: mp.mpf(10000), tol="1e-95"))
        log.add(mv.interval_bracket("speedup em intervalo", lambda ctx: ctx.mpf(165) / ctx.mpf(9), lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("soft_div_share em intervalo", lambda ctx: ctx.mpf(120) / ctx.mpf(165), lambda: soft_div_share, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("cycles_base em intervalo", lambda ctx: ctx.mpf(10000) * ctx.mpf(165), lambda: cycles_base, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("identidade 7M = 2^35+3", mp.mpf(7 * M - pot35), mp.mpf(3), tol="1e-90"))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref) if ref != 0 else abs(val - ref)
            if err > mp.mpf(BITS_TOL):
                raise mv.VerificationError(
                    f"Axia f64 {name} relative error {mp.nstr(err, 6)} > {BITS_TOL}"
                )
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
