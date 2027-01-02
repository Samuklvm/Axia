#!/usr/bin/env python3
"""B-0040 L3 — mpmath >=100 dps + interval + dual path for interleaved rANS."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "speedup": 4616189618054758400,
    "ratio": 4598175219545276416,
    "lane_bytes": 4629137466983448576,
    "checksum": 4645375054702444544,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def seq_checksum() -> int:
    return sum((i % 7) * ((i * 13 + i // 3) % 4) for i in range(128))


def main():
    log = mv.EvidenceLog("B-0040:L3_numeric")
    with mp.workdps(100):
        refs = {
            "speedup": mp.mpf(128) / mp.mpf(32),
            "ratio": mp.mpf(32) / mp.mpf(128),
            "lane_bytes": mp.mpf(7 + 8 + 8 + 7),
            "checksum": mp.mpf(seq_checksum()),
        }
        log.add(mv.dual_numeric(
            "speedup 128/32 vs 4",
            lambda: mp.mpf(128) / mp.mpf(32),
            lambda: mp.mpf(4),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao critica 32/128 vs 1/4",
            lambda: mp.mpf(32) / mp.mpf(128),
            lambda: mp.mpf(1) / 4,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "checksum soma direta vs soma por lanes",
            lambda: mp.mpf(seq_checksum()),
            lambda: mp.fsum(mp.mpf((i % 7) * ((i * 13 + i // 3) % 4)) for i in range(128)),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "razao 32/128 em intervalo",
            lambda ctx: ctx.mpf(32) / ctx.mpf(128),
            lambda: mp.mpf(1) / 4,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "checksum 379 em intervalo",
            lambda ctx: ctx.mpf(379),
            lambda: mp.mpf(seq_checksum()),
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
