#!/usr/bin/env python3
"""B-0078 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "naive": 4728779608739020800,
    "tiled": 4701758010974797824,
    "speedup": 4634204016564240384,
    "t_max": 4636033603912859648,
    "ai_base": 4598175219545276416,
    "ai_tiled": 4625196817309499392,
    "ws_ratio": 4602678819172646912,
    "tiled_ws": 4674736413210574848
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0078:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(256); e = mp.mpf(4); S = mp.mpf(65536); T = mp.mpf(64)
        naive = 2 * e * n**3
        tiled = (n / T)**3 * 2 * T * T * e
        speedup = naive / tiled
        t_max = mp.floor(mp.sqrt(S / (2 * e)))
        ai_base = (2 * n**3) / naive
        ai_tiled = (2 * n**3) / tiled
        ws_ratio = (2 * T * T * e) / S
        tiled_ws = 2 * T * T * e
        refs = {"naive": naive, "tiled": tiled, "speedup": speedup, "t_max": t_max,
                "ai_base": ai_base, "ai_tiled": ai_tiled, "ws_ratio": ws_ratio, "tiled_ws": tiled_ws}
        log.add(mv.dual_numeric("naive = 2*4*256^3 vs 134217728", lambda: naive, lambda: mp.mpf(134217728), tol="1e-95"))
        log.add(mv.dual_numeric("tiled = naive/64 vs 2097152", lambda: (n / T)**3 * 2 * T * T * e, lambda: mp.mpf(2097152), tol="1e-95"))
        log.add(mv.dual_numeric("speedup = T vs 64", lambda: speedup, lambda: mp.mpf(64), tol="1e-95"))
        log.add(mv.dual_numeric("t_max = floor(sqrt(65536/8)) vs 90", lambda: mp.floor(mp.sqrt(S / (2 * e))), lambda: mp.mpf(90), tol="1e-95"))
        log.add(mv.dual_numeric("ai_base = 1/4", lambda: ai_base, lambda: mp.mpf(1) / 4, tol="1e-95"))
        log.add(mv.dual_numeric("ai_tiled = 16", lambda: ai_tiled, lambda: mp.mpf(16), tol="1e-95"))
        log.add(mv.dual_numeric("ws_ratio = 1/2", lambda: ws_ratio, lambda: mp.mpf(1) / 2, tol="1e-95"))
        log.add(mv.dual_numeric("tiled_ws = 32768", lambda: tiled_ws, lambda: mp.mpf(32768), tol="1e-95"))
        log.add(mv.interval_bracket("ws_ratio em intervalo", lambda ctx: (ctx.mpf(2) * ctx.mpf(64) * ctx.mpf(64) * ctx.mpf(4)) / ctx.mpf(65536), lambda: ws_ratio, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("speedup em intervalo", lambda ctx: (ctx.mpf(2) * ctx.mpf(4) * ctx.mpf(256) * ctx.mpf(256) * ctx.mpf(256)) / (ctx.mpf(64) * ctx.mpf(2) * ctx.mpf(64) * ctx.mpf(64) * ctx.mpf(4)), lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("tiled_ws em intervalo", lambda ctx: ctx.mpf(2) * ctx.mpf(64) * ctx.mpf(64) * ctx.mpf(4), lambda: tiled_ws, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("capacidade: 2*90^2*4 <= 65536", mp.mpf(1) if 2 * 90 * 90 * 4 <= 65536 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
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
