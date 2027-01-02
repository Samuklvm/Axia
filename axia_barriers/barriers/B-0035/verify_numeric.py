#!/usr/bin/env python3
"""B-0035 L3 — mpmath >=100 dps + interval + dual path for MoE expert thrashing."""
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
    "hit_k3": 0,
    "hit_k4": 4606900943823306752,
    "bytes_k3": 4755801206503243776,
    "bytes_k4": 4733283208366391296,
    "ganho": 4629700416936869888,
    "expert_bytes": 4724276009111650304,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0035:L3_numeric")
    with mp.workdps(100):
        T = mp.mpf(128)
        W = mp.mpf(4)
        Se = mp.mpf("67108864")
        hit3 = mp.mpf(0)
        hit4 = (T - W) / T
        bytes3 = T * Se
        bytes4 = W * Se
        ganho = bytes3 / bytes4

        log.add(mv.dual_numeric("expert 64 MiB vs 67108864 B", lambda: Se, lambda: mp.mpf(64) * 1024 * 1024, tol="1e-95"))
        log.add(mv.dual_numeric("bytes K=3 128*64MiB vs 8589934592", lambda: bytes3, lambda: mp.mpf("8589934592"), tol="1e-95"))
        log.add(mv.dual_numeric("bytes K=4 4*64MiB vs 268435456", lambda: bytes4, lambda: mp.mpf("268435456"), tol="1e-95"))
        log.add(mv.dual_numeric("ganho 32x", lambda: ganho, lambda: mp.mpf(32), tol="1e-95"))
        log.add(mv.dual_numeric("hit K=4 = 124/128 = 0.96875", lambda: hit4, lambda: mp.mpf("0.96875"), tol="1e-95"))
        frac = Fraction(124, 128)
        log.add(mv.dual_numeric(
            "hit K=4 via Fraction vs mpmath",
            lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
            lambda: hit4,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "hit K=4 em intervalo",
            lambda ctx: (ctx.mpf(128) - ctx.mpf(4)) / ctx.mpf(128),
            lambda: hit4,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho 32 em intervalo",
            lambda ctx: (ctx.mpf(128) * ctx.mpf(67108864)) / (ctx.mpf(4) * ctx.mpf(67108864)),
            lambda: ganho,
            tol="1e-30", iv_dps=60,
        ))
        refs = {
            "hit_k3": hit3,
            "hit_k4": hit4,
            "bytes_k3": bytes3,
            "bytes_k4": bytes4,
            "ganho": ganho,
            "expert_bytes": Se,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name]) if refs[name] != 0 else abs(val)
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("penhasco 128-4 = 124", mp.mpf(128) - mp.mpf(4), mp.mpf(124), tol="1e-90"))
        log.add(mv.numeric_close("bytes K=3 = 32x bytes K=4", bytes3 / bytes4, mp.mpf(32), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
