#!/usr/bin/env python3
"""B-0041 L3 — mpmath >=100 dps + interval + dual path for gather-free LUT."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "speedup": 4616752568008179712,
    "abs_vmin": 4593671619917905920,
    "vmax": 4593601251173728256,
    "soma_shift": 4620693217682128896,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0041:L3_numeric")
    with mp.workdps(100):
        codes = [(i * 73 + 19) % 256 for i in range(4096)]
        soma = mp.fsum((mp.mpf(c - 128)) / 1024 for c in codes)
        refs = {
            "speedup": mp.mpf(9) / 2,
            "abs_vmin": mp.mpf(1) / 8,
            "vmax": mp.mpf(127) / 1024,
            "soma_shift": soma + 10,
        }
        log.add(mv.dual_numeric(
            "speedup (8+1)/2 vs 9/2",
            lambda: (mp.mpf(8) + 1) / 2,
            lambda: mp.mpf(9) / 2,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "vmax 127/1024 vs 127*2^-10",
            lambda: mp.mpf(127) / 1024,
            lambda: mp.mpf(127) / (2 ** 10),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "soma do lote +10 via mpmath vs referencia -2+10",
            lambda: soma + 10,
            lambda: mp.mpf(8),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "vmin absoluto 1/8 vs 0.125",
            lambda: mp.mpf(128) / 1024,
            lambda: mp.mpf(1) / 8,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "vmax 127/1024 em intervalo",
            lambda ctx: ctx.mpf(127) / ctx.mpf(1024),
            lambda: mp.mpf(127) / 1024,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "speedup 9/2 em intervalo",
            lambda ctx: ctx.mpf(9) / ctx.mpf(2),
            lambda: mp.mpf(9) / 2,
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
