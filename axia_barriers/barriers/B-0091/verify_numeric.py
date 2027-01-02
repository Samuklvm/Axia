#!/usr/bin/env python3
"""B-0091 L3 — mpmath >= 100 dps + interval + dual path for Mojo/IPC overhead."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "per_msg_us": 4618190117009236374,
    "base_ms": 4625571291618515248,
    "budget_ms": 4625384467293973163,
    "batch_ms": 4621808083769884462,
    "shm_ms": 4595653203753948938,
    "batch_speedup": 4610499065152986541,
    "shm_speedup": 4636475519626295377,
    "excess_ms": 4604153597930623136,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0091:L3_numeric")
    with mp.workdps(100):
        cf = mp.mpf(5) / 2
        cs = mp.mpf(1) / 1250
        per_msg = cf + mp.mpf(4096) * cs
        base_us = mp.mpf(3000) * per_msg
        base_ms = base_us / 1000
        budget_ms = mp.mpf(1000) / 60
        batch_us = mp.mpf(60) * cf + mp.mpf(3000) * mp.mpf(4096) * cs
        batch_ms = batch_us / 1000
        shm_us = mp.mpf(60) * (cf + mp.mpf(1) / 2)
        shm_ms = shm_us / 1000
        batch_speedup = base_us / batch_us
        shm_speedup = base_us / shm_us
        excess_ms = base_ms - budget_ms

        log.add(mv.dual_numeric("per_msg_us vs 5.7768", lambda: per_msg, lambda: mp.mpf(7221) / 1250, tol="1e-95"))
        log.add(mv.dual_numeric("base_ms vs 17.3304", lambda: base_ms, lambda: mp.mpf(21663) / 1250, tol="1e-95"))
        log.add(mv.dual_numeric("batch_ms vs 9.9804", lambda: batch_ms, lambda: mp.mpf(24951) / 2500, tol="1e-95"))
        log.add(mv.dual_numeric("shm_ms vs 0.18", lambda: shm_ms, lambda: mp.mpf(9) / 50, tol="1e-95"))
        log.add(mv.dual_numeric("batch_speedup vs 14442/8317",
                                lambda: batch_speedup, lambda: mp.mpf(14442) / 8317, tol="1e-95"))
        log.add(mv.dual_numeric("shm_speedup vs 2407/25",
                                lambda: shm_speedup, lambda: mp.mpf(2407) / 25, tol="1e-95"))
        log.add(mv.dual_numeric("excess_ms vs 2489/3750",
                                lambda: excess_ms, lambda: mp.mpf(2489) / 3750, tol="1e-95"))
        log.add(mv.interval_bracket(
            "base_ms em intervalo iv",
            lambda ctx: ctx.mpf(3000) * (ctx.mpf(5) / ctx.mpf(2) + ctx.mpf(4096) / ctx.mpf(1250)) / ctx.mpf(1000),
            lambda: base_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "batch_ms em intervalo iv",
            lambda ctx: (ctx.mpf(60) * ctx.mpf(5) / ctx.mpf(2) + ctx.mpf(3000) * ctx.mpf(4096) / ctx.mpf(1250)) / ctx.mpf(1000),
            lambda: batch_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "shm_speedup em intervalo iv",
            lambda ctx: (ctx.mpf(3000) * (ctx.mpf(5) / ctx.mpf(2) + ctx.mpf(4096) / ctx.mpf(1250))) / (ctx.mpf(60) * ctx.mpf(3)),
            lambda: shm_speedup, tol="1e-30", iv_dps=60))

        refs = {
            "per_msg_us": per_msg,
            "base_ms": base_ms,
            "budget_ms": budget_ms,
            "batch_ms": batch_ms,
            "shm_ms": shm_ms,
            "batch_speedup": batch_speedup,
            "shm_speedup": shm_speedup,
            "excess_ms": excess_ms,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            tol = mp.mpf("1e-14") if name == "excess_ms" else mp.mpf("1e-15")
            if err > tol:
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})

        ok = mp.mpf(1) if (base_ms > budget_ms and batch_ms <= budget_ms and shm_ms < batch_ms) else mp.mpf(0)
        log.add(mv.numeric_close("baseline>orcamento>=lote>shm", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
