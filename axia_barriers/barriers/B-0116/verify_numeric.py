#!/usr/bin/env python3
"""B-0116 L3 — mpmath >= 100 dps + interval + dual path for mobile shader stack."""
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
    "d_hw": 4620693217682128896,
    "d_target": 4634204016564240384,
    "ratio": 4620693217682128896,
    "frame_bytes": 4625196817309499392,
    "threads": 4629700416936869888,
    "local_mem": 4674736413210574848,
    "per_thread": 4652218415073722368,
    "mem64": 4674736413210574848,
    "mem65": 4674806781954752512,
    "sum": 4656792383445270528,
    "total_ops": 4679310381582123008,
    "base_max": 4630263366890291200,
}
MEC_BITS = {"sum": 4656792383445270528, "bytes_total": 4674736413210574848}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0116:L3_numeric")
    with mp.workdps(100):
        D = mp.mpf(64)
        T = mp.mpf(32)
        F = mp.mpf(16)
        L = mp.mpf(32768)
        S64 = D * (D + 1) / 2
        S8 = mp.mpf(8) * 9 / 2
        mem64 = D * T * F
        mem65 = (D + 1) * T * F
        per_thread = D * F
        capacity = L / (T * F)
        ratio = D / 8
        total_ops = S64 * T

        log.add(mv.dual_numeric(
            "capacidade via L/(T*F) vs 64",
            lambda: mp.mpf(32768) / (mp.mpf(32) * 16),
            lambda: mp.mpf(64),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "S(64) via forma fechada vs soma iterativa mpmath.fsum",
            lambda: D * (D + 1) / 2,
            lambda: mp.fsum(range(1, 65)),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "total de adicoes via 32*2080 vs 66560",
            lambda: T * S64,
            lambda: mp.mpf(66560),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "memoria 64 frames via 64*32*16 vs 32768",
            lambda: D * T * F,
            lambda: mp.mpf(32768),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao de profundidade via Fraction(64,8) vs 8",
            lambda: mp.mpf(Fraction(64, 8).numerator) / mp.mpf(Fraction(64, 8).denominator),
            lambda: mp.mpf(64) / 8,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "capacidade 64 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(32768) / (ctx.mpf(32) * ctx.mpf(16)),
            lambda: capacity,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "S(64)=2080 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(64) * ctx.mpf(65) / 2,
            lambda: S64,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("mem65 = 33280", mem65, mp.mpf(33280), tol="1e-90"))
        log.add(mv.numeric_close("mem65 - mem64 = 512", mem65 - mem64, mp.mpf(512), tol="1e-90"))
        log.add(mv.numeric_close("S(8) = 36", S8, mp.mpf(36), tol="1e-90"))
        log.add(mv.numeric_close("por thread 1024 B", per_thread, mp.mpf(1024), tol="1e-90"))

        refs = {"d_hw": mp.mpf(8), "d_target": D, "ratio": ratio, "frame_bytes": F, "threads": T,
                "local_mem": L, "per_thread": per_thread, "mem64": mem64, "mem65": mem65,
                "sum": S64, "total_ops": total_ops, "base_max": S8}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = {"sum": S64, "bytes_total": mem64}[name]
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
