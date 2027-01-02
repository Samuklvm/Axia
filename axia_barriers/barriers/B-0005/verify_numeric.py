#!/usr/bin/env python3
"""B-0005 L3 — mpmath >=100 dps + interval + dual path for Amdahl's law."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "s16": 4621336589057467536,
    "s64": 4624871255890653326,
    "s256": 4625933769975796378,
    "limite": 4626322717216342011,
    "ef16": 4603322190547985552,
    "p_req": 4645058395353645163,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0005:L3_numeric")
    with mp.workdps(100):
        f = mp.mpf(19) / 20
        s = mp.mpf(1) / 20

        def S(p):
            return 1 / (s + f / p)

        s16 = S(16)
        s64 = S(64)
        s256 = S(256)
        limite = 1 / s
        ef16 = s16 / 16
        p_req = 19 * f / (1 - 19 * s)

        log.add(mv.dual_numeric("S(16): 1/(s+f/16) vs 64/7",
                                lambda: S(16), lambda: mp.mpf(64) / 7, tol="1e-95"))
        log.add(mv.dual_numeric("S(64): 1/(s+f/64) vs 1280/83",
                                lambda: S(64), lambda: mp.mpf(1280) / 83, tol="1e-95"))
        log.add(mv.dual_numeric("S(256): 1/(s+f/256) vs 1024/55",
                                lambda: S(256), lambda: mp.mpf(1024) / 55, tol="1e-95"))
        log.add(mv.dual_numeric("limite 1/s vs 20", lambda: 1 / s, lambda: mp.mpf(20), tol="1e-95"))
        log.add(mv.dual_numeric("E(16)=S(16)/16 vs 4/7",
                                lambda: S(16) / 16, lambda: mp.mpf(4) / 7, tol="1e-95"))
        log.add(mv.dual_numeric("p(19)=T f/(1-T s) vs 361",
                                lambda: 19 * f / (1 - 19 * s), lambda: mp.mpf(361), tol="1e-90"))
        log.add(mv.dual_numeric("S(361) vs 19",
                                lambda: S(mp.mpf(361)), lambda: mp.mpf(19), tol="1e-95"))
        log.add(mv.interval_bracket(
            "S(16) em intervalo [64/7]",
            lambda ctx: 1 / ((ctx.mpf(1) / 20) + (ctx.mpf(19) / 20) / 16),
            lambda: s16,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "limite 20 em intervalo",
            lambda ctx: 1 / (ctx.mpf(1) / 20),
            lambda: limite,
            tol="1e-30", iv_dps=60,
        ))
        refs = {
            "s16": s16, "s64": s64, "s256": s256,
            "limite": limite, "ef16": ef16, "p_req": p_req,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            tol = mp.mpf("1e-12") if name == "p_req" else mp.mpf("1e-15")
            if err > tol:
                raise mv.VerificationError(f"Axia f64 {name} erro relativo {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits",
                 "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})

        # Boundary checks: S(p) <= min(p, 1/s) for p=1..512 in 100-dps.
        ok = all(mp.mpf(1) <= S(mp.mpf(p)) <= min(mp.mpf(p), limite)
                 for p in (1, 2, 3, 4, 16, 64, 256, 512))
        log.add(mv.numeric_close("S(p) entre 1 e min(p,1/s) em pontos fronteira",
                                 mp.mpf(1) if ok else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
