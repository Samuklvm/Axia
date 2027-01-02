#!/usr/bin/env python3
"""B-0108 L3 — mpmath >= 100 dps + interval + dual path for occlusion query sync stall."""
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
    "t_sync": 4627448617123184640,
    "t_async": 4621256167635550208,
    "fps_sync": 4631060879324304725,
    "fps_async": 4637519166289943666,
    "speedup": 4613187218303178069,
    "idle_frac": 4603804719079489536,
    "gpu_util": 4600427019358961664,
    "excess": 4619942617744233812,
    "budget_ms": 4625384467293973163,
    "stall_total": 4624633867356078080,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0108:L3_numeric")
    with mp.workdps(100):
        G = mp.mpf(9)
        l = mp.mpf("1.25")
        Q = mp.mpf(12)
        t_sync = G + Q * l
        t_async = G
        fps_sync = mp.mpf(1000) / t_sync
        fps_async = mp.mpf(1000) / t_async
        speedup = t_sync / t_async
        stall_total = Q * l
        idle_frac = stall_total / t_sync
        gpu_util = G / t_sync
        budget_ms = mp.mpf(1000) / 60
        excess = t_sync - budget_ms

        log.add(mv.dual_numeric("T_sync(12) = 24 ms", lambda: G + Q * l, lambda: mp.mpf(24), tol="1e-95"))
        log.add(mv.dual_numeric("T_async = 9 ms", lambda: G, lambda: mp.mpf(9), tol="1e-95"))
        log.add(mv.dual_numeric("fps_sync = 125/3", lambda: mp.mpf(1000) / t_sync, lambda: mp.mpf(125) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("fps_async = 1000/9", lambda: mp.mpf(1000) / t_async, lambda: mp.mpf(1000) / 9, tol="1e-90"))
        log.add(mv.dual_numeric("speedup = 8/3", lambda: t_sync / t_async, lambda: mp.mpf(8) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("idle_frac = 5/8", lambda: stall_total / t_sync, lambda: mp.mpf(5) / 8, tol="1e-95"))
        log.add(mv.dual_numeric("gpu_util = 3/8", lambda: G / t_sync, lambda: mp.mpf(3) / 8, tol="1e-95"))
        log.add(mv.dual_numeric("excess = 22/3 ms", lambda: t_sync - mp.mpf(1000) / 60, lambda: mp.mpf(22) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("budget = 50/3 ms", lambda: mp.mpf(1000) / 60, lambda: mp.mpf(50) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("stall_total = 15 ms", lambda: Q * l, lambda: mp.mpf(15), tol="1e-95"))
        log.add(mv.dual_numeric("Q_max continuo = 92/15", lambda: (mp.mpf(50) / 3 - 9) / l, lambda: mp.mpf(92) / 15, tol="1e-90"))

        log.add(mv.interval_bracket(
            "intervalo fps_sync = 125/3",
            lambda ctx: ctx.mpf(1000) / (ctx.mpf(9) + ctx.mpf(12) * ctx.mpf("1.25")),
            lambda: fps_sync, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo fps_async = 1000/9",
            lambda ctx: ctx.mpf(1000) / ctx.mpf(9),
            lambda: fps_async, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo speedup = 8/3",
            lambda ctx: (ctx.mpf(9) + ctx.mpf(12) * ctx.mpf("1.25")) / ctx.mpf(9),
            lambda: speedup, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo excess = 22/3",
            lambda ctx: ctx.mpf(24) - ctx.mpf(1000) / 60,
            lambda: excess, tol="1e-50", iv_dps=60,
        ))
        fr = Fraction(22, 3)
        log.add(mv.dual_numeric(
            "excesso 22/3 via Fraction vs mpmath",
            lambda: mp.mpf(fr.numerator) / mp.mpf(fr.denominator),
            lambda: excess, tol="1e-95",
        ))
        if not (t_sync > budget_ms > t_async and abs(idle_frac + gpu_util - 1) < mp.mpf("1e-98")):
            raise mv.VerificationError("budget/partition inequalities failed")
        log.add({"kind": "inequalities", "label": "T_async=9 < 50/3 < 24=T_sync; idle+util=1", "passed": True})

        refs = {
            "t_sync": t_sync, "t_async": t_async, "fps_sync": fps_sync, "fps_async": fps_async,
            "speedup": speedup, "idle_frac": idle_frac, "gpu_util": gpu_util,
            "excess": excess, "budget_ms": budget_ms, "stall_total": stall_total,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia B-0108 conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
