#!/usr/bin/env python3
"""B-0075 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "cycles_base": 4692187861766635520,
    "cycles_axia": 4683180662511894528,
    "speedup": 4616189618054758400,
    "amort_base": 4638144666238189568,
    "amort_axia": 4629137466983448576,
    "flushes_axia": 4652218415073722368
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0075:L3_numeric")
    with mp.workdps(100):
        W = mp.mpf(4096); L = mp.mpf(1024); cm = mp.mpf(120)
        cycles_base = W * cm
        cycles_axia = L * cm
        speedup = cycles_base / cycles_axia
        amort_base = cycles_base / W
        amort_axia = cycles_axia / W
        flushes_axia = L
        refs = {"cycles_base": cycles_base, "cycles_axia": cycles_axia, "speedup": speedup,
                "amort_base": amort_base, "amort_axia": amort_axia, "flushes_axia": flushes_axia}
        log.add(mv.dual_numeric("cycles_base = 4096*120 vs 491520", lambda: W * cm, lambda: mp.mpf(491520), tol="1e-95"))
        log.add(mv.dual_numeric("cycles_axia = 1024*120 vs 122880", lambda: L * cm, lambda: mp.mpf(122880), tol="1e-95"))
        log.add(mv.dual_numeric("speedup = W/L vs 4", lambda: cycles_base / cycles_axia, lambda: mp.mpf(4), tol="1e-95"))
        log.add(mv.dual_numeric("amort_base = cm vs 120", lambda: cycles_base / W, lambda: mp.mpf(120), tol="1e-95"))
        log.add(mv.dual_numeric("amort_axia = cm/4 vs 30", lambda: cycles_axia / W, lambda: mp.mpf(30), tol="1e-95"))
        log.add(mv.dual_numeric("flushes_axia = 1024", lambda: L, lambda: mp.mpf(1024), tol="1e-95"))
        log.add(mv.interval_bracket("speedup em intervalo", lambda ctx: ctx.mpf(4096) / ctx.mpf(1024), lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("amort_axia em intervalo", lambda ctx: ctx.mpf(122880) / ctx.mpf(4096), lambda: amort_axia, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("cycles_axia em intervalo", lambda ctx: ctx.mpf(1024) * ctx.mpf(120), lambda: cycles_axia, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("economia = 368640 ciclos", cycles_base - cycles_axia, mp.mpf(368640), tol="1e-90"))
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
