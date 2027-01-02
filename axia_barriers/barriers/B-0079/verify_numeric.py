#!/usr/bin/env python3
"""B-0079 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "t_base": 4585694844257907300,
    "t_axia": 4580384199577312020,
    "speedup": 4612454925680841393,
    "dispatch_base": 4582574750436065023,
    "dispatch_axia": 4566758108544739836,
    "frac_base": 4603804719079489538,
    "frac_axia": 4593451932131204899,
    "compute_total": 4579454656614222738
}
BITS_TOL = '1e-12'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0079:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(96); g = mp.mpf(12); B = mp.mpf(8)
        d = mp.mpf("0.0002"); s = mp.mpf("0.00005"); c = mp.mpf("0.00015")
        p = d + s
        t_base = N * (p + c)
        t_axia = B * p + N * c
        speedup = t_base / t_axia
        dispatch_base = N * p
        dispatch_axia = B * p
        frac_base = dispatch_base / t_base
        frac_axia = dispatch_axia / t_axia
        compute_total = N * c
        refs = {"t_base": t_base, "t_axia": t_axia, "speedup": speedup, "dispatch_base": dispatch_base,
                "dispatch_axia": dispatch_axia, "frac_base": frac_base, "frac_axia": frac_axia, "compute_total": compute_total}
        log.add(mv.dual_numeric("t_base = 96*(0,00025+0,00015) vs 0.0384", lambda: N * (p + c), lambda: mp.mpf("0.0384"), tol="1e-95"))
        log.add(mv.dual_numeric("t_axia = 8*0,00025+96*0,00015 vs 0.0164", lambda: B * p + N * c, lambda: mp.mpf("0.0164"), tol="1e-95"))
        log.add(mv.dual_numeric("speedup = 96/41", lambda: t_base / t_axia, lambda: mp.mpf(96) / mp.mpf(41), tol="1e-95"))
        log.add(mv.dual_numeric("dispatch_base = 0.024", lambda: dispatch_base, lambda: mp.mpf("0.024"), tol="1e-95"))
        log.add(mv.dual_numeric("dispatch_axia = 0.002", lambda: dispatch_axia, lambda: mp.mpf("0.002"), tol="1e-95"))
        log.add(mv.dual_numeric("frac_base = 5/8", lambda: frac_base, lambda: mp.mpf(5) / mp.mpf(8), tol="1e-95"))
        log.add(mv.dual_numeric("frac_axia = 5/41", lambda: frac_axia, lambda: mp.mpf(5) / mp.mpf(41), tol="1e-95"))
        log.add(mv.dual_numeric("compute_total = 0.0144", lambda: compute_total, lambda: mp.mpf("0.0144"), tol="1e-95"))
        log.add(mv.interval_bracket("speedup em intervalo", lambda ctx: ctx.mpf(96) / ctx.mpf(41), lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("frac_axia em intervalo", lambda ctx: ctx.mpf(5) / ctx.mpf(41), lambda: frac_axia, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("frac_base em intervalo", lambda ctx: ctx.mpf(5) / ctx.mpf(8), lambda: frac_base, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("overhead 12x menor: 96*p == 12*(8*p)", dispatch_base, 12 * dispatch_axia, tol="1e-90"))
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
