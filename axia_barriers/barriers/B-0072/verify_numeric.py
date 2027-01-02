#!/usr/bin/env python3
"""B-0072 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "t_base": 4629137507515845222,
    "t_axia": 4594577527990150751,
    "speedup": 4641234175806131772,
    "hit_rate": 4607137382803743703,
    "guardas": 4549444686310058816,
    "custo_recomp_base": 4629137466983448576,
    "custo_recomp_axia": 4594572339843380020
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0072:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(1200); K = mp.mpf(6); G = mp.mpf(8)
        cg = mp.mpf(15) * mp.mpf("1e-9"); Cr = mp.mpf("0.025")
        guardas = N * G * cg
        custo_recomp_base = N * Cr
        custo_recomp_axia = K * Cr
        t_base = guardas + custo_recomp_base
        t_axia = guardas + custo_recomp_axia
        speedup = t_base / t_axia
        hit_rate = (N - K) / N
        refs = {"t_base": t_base, "t_axia": t_axia, "speedup": speedup, "hit_rate": hit_rate,
                "guardas": guardas, "custo_recomp_base": custo_recomp_base, "custo_recomp_axia": custo_recomp_axia}
        log.add(mv.dual_numeric("t_base = guardas + N*Cr vs 30.000144", lambda: guardas + N * Cr, lambda: mp.mpf("30.000144"), tol="1e-95"))
        log.add(mv.dual_numeric("t_axia = guardas + K*Cr vs 0.150144", lambda: guardas + K * Cr, lambda: mp.mpf("0.150144"), tol="1e-95"))
        log.add(mv.dual_numeric("speedup = 30000144/150144", lambda: t_base / t_axia, lambda: mp.mpf(30000144) / mp.mpf(150144), tol="1e-95"))
        log.add(mv.dual_numeric("hit_rate = 1194/1200", lambda: hit_rate, lambda: mp.mpf("0.995"), tol="1e-95"))
        log.add(mv.interval_bracket("hit_rate em intervalo", lambda ctx: ctx.mpf(1194) / ctx.mpf(1200), lambda: hit_rate, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("speedup em intervalo", lambda ctx: ctx.mpf(30000144) / ctx.mpf(150144), lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("economia de 29.85 s", t_base - t_axia, mp.mpf("29.85"), tol="1e-90"))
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
