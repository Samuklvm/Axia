#!/usr/bin/env python3
"""B-0042 L3 — mpmath >=100 dps + interval + dual path for L1D LUT factorization."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "speedup": 4616713292430034039,
    "taxa_base": 4607182418800017408,
    "taxa_fac": 4584664420663164928,
    "tmax": 4648805530981105664,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0042:L3_numeric")
    with mp.workdps(100):
        rho_base = mp.mpf(1024) / 1024
        rho_fac = mp.mpf(64) / 2048
        lat_base = 1 + rho_base * 11
        lat_fac = 2 * (1 + rho_fac * 11)
        speedup = lat_base / lat_fac
        refs = {
            "speedup": speedup,
            "taxa_base": rho_base,
            "taxa_fac": rho_fac,
            "tmax": mp.mpf(3) * 255 - 384 + mp.mpf(2) * 255 - 255,
        }
        log.add(mv.dual_numeric(
            "speedup por latencias vs 192/43",
            lambda: lat_base / lat_fac,
            lambda: mp.mpf(192) / 43,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "taxa fatorada 64/2048 vs 1/32",
            lambda: mp.mpf(64) / 2048,
            lambda: mp.mpf(1) / 32,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "T[65535] por A+B vs 636",
            lambda: (mp.mpf(3) * 255 - 384) + (mp.mpf(2) * 255 - 255),
            lambda: mp.mpf(636),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "speedup 192/43 em intervalo",
            lambda ctx: ctx.mpf(192) / ctx.mpf(43),
            lambda: mp.mpf(192) / 43,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "latencia fatorada 43/16 em intervalo",
            lambda ctx: ctx.mpf(2) * (ctx.mpf(1) + (ctx.mpf(64) / ctx.mpf(2048)) * ctx.mpf(11)),
            lambda: mp.mpf(43) / 16,
            tol="1e-30", iv_dps=60,
        ))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
