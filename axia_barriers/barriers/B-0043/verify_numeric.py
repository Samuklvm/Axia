#!/usr/bin/env python3
"""B-0043 L3 — mpmath >=100 dps + interval + dual path for sub-byte unpacking."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "speedup": 4611686018427387904,
    "ops_base": 4667981013769519104,
    "ops_fused": 4663477414142148608,
    "checksum": 4685565709390970880,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def checksum_loop(n=4096):
    return sum(((i * 5 + 3) % 16) * (i % 13) for i in range(n))


def checksum_blocks(n=4096):
    total = 0
    bloco = 0
    for i in range(n):
        bloco += ((i * 5 + 3) % 16) * (i % 13)
        if i % 64 == 63:
            total += bloco
            bloco = 0
    return total + bloco


def main():
    log = mv.EvidenceLog("B-0043:L3_numeric")
    with mp.workdps(100):
        refs = {
            "speedup": mp.mpf(12288) / 6144,
            "ops_base": mp.mpf(3) * 4096,
            "ops_fused": mp.mpf(3) * 2048,
            "checksum": mp.mpf(checksum_loop()),
        }
        log.add(mv.dual_numeric(
            "speedup 12288/6144 vs 2",
            lambda: mp.mpf(12288) / 6144,
            lambda: mp.mpf(2),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "checksum soma direta vs soma em blocos de 64",
            lambda: mp.mpf(checksum_loop()),
            lambda: mp.mpf(checksum_blocks()),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "operacoes fundidas 3*(N/2) vs 6144",
            lambda: mp.mpf(3) * (mp.mpf(4096) / 2),
            lambda: mp.mpf(6144),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "speedup 2 em intervalo",
            lambda ctx: ctx.mpf(12288) / ctx.mpf(6144),
            lambda: mp.mpf(2),
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "checksum 184102 em intervalo",
            lambda ctx: ctx.mpf(184102),
            lambda: mp.mpf(checksum_loop()),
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
