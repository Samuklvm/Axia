#!/usr/bin/env python3
"""B-0089 L3 — mpmath >= 100 dps + interval + dual path for DOM layout thrashing."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "layout_ns": 4692333547057315840,
    "per_iter_ns": 4692339044615454720,
    "thrash_ms": 4641245394581634154,
    "batch_ms": 4603831740677253759,
    "speedup": 4644313808880618659,
    "budget_ms": 4625384467293973163,
    "max_upd": 4629841154425225216,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0089:L3_numeric")
    with mp.workdps(100):
        layout = mp.mpf(500000)
        per_iter = mp.mpf(500320)
        thrash_ms = mp.mpf(200128000) / 1000000
        batch_ms = mp.mpf(628000) / 1000000
        speedup = mp.mpf(200128000) / 628000
        budget_ms = mp.mpf(1000) / 60
        max_upd = mp.mpf(33)

        log.add(mv.dual_numeric("thrash_ms formula vs 200.128 exato",
                                lambda: mp.mpf(400) * per_iter / 1000000,
                                lambda: mp.mpf(200128) / 1000, tol="1e-95"))
        log.add(mv.dual_numeric("batch_ms formula vs 0.628 exato",
                                lambda: (mp.mpf(400) * 50 + layout + mp.mpf(400) * 250 + mp.mpf(400) * 20) / 1000000,
                                lambda: mp.mpf(628) / 1000, tol="1e-95"))
        log.add(mv.dual_numeric("ganho vs 50032/157",
                                lambda: speedup, lambda: mp.mpf(50032) / 157, tol="1e-95"))
        log.add(mv.dual_numeric("orcamento de quadro vs 50/3 ms",
                                lambda: budget_ms, lambda: mp.mpf(50) / 3, tol="1e-95"))
        log.add(mv.dual_numeric("max_upd via 33 exato",
                                lambda: mp.mpf(33), lambda: mp.floor(budget_ms * 1000000 / per_iter), tol="1e-95"))
        log.add(mv.interval_bracket(
            "thrash_ms em intervalo iv",
            lambda ctx: ctx.mpf(400) * (ctx.mpf(500000) + ctx.mpf(50) + ctx.mpf(250) + ctx.mpf(20)) / ctx.mpf(1000000),
            lambda: thrash_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "ganho em intervalo iv",
            lambda ctx: ctx.mpf(200128000) / ctx.mpf(628000),
            lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "batch_ms em intervalo iv",
            lambda ctx: (ctx.mpf(400) * ctx.mpf(50) + ctx.mpf(500000) + ctx.mpf(400) * ctx.mpf(250) + ctx.mpf(400) * ctx.mpf(20)) / ctx.mpf(1000000),
            lambda: batch_ms, tol="1e-30", iv_dps=60))

        refs = {
            "layout_ns": layout,
            "per_iter_ns": per_iter,
            "thrash_ms": thrash_ms,
            "batch_ms": batch_ms,
            "speedup": speedup,
            "budget_ms": budget_ms,
            "max_upd": max_upd,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})

        ok = mp.mpf(1) if (33 * per_iter <= budget_ms * 1000000 < 34 * per_iter) else mp.mpf(0)
        log.add(mv.numeric_close("33 cabem e 34 estouram o orcamento", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
