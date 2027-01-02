#!/usr/bin/env python3
"""B-0095 L3 — mpmath >= 100 dps + interval + dual path for shared dictionary cache misses."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "hit": 4598175219545276416,
    "misses": 4673975551164153856,
    "base_ms": 4665518107723300864,
    "pin_ms": 4656539055966230938,
    "speedup": 4616160886956657152,
    "load_base": 4749505952678412288,
    "load_pin": 4705135710695325696,
    "load_ratio": 4651457553027301376,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0095:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(40000)
        K = mp.mpf(32)
        C = mp.mpf(8)
        cb = mp.mpf(5) / 100
        cl = mp.mpf(2) / 10
        d = mp.mpf(114688)
        hit = C / K
        misses = N * (1 - hit)
        base_ms = N * cb + misses * cl
        pin_ms = K * cl + N * cb
        speedup = base_ms / pin_ms
        load_base = misses * d
        load_pin = K * d
        load_ratio = load_base / load_pin
        cache_mem = C * d

        log.add(mv.dual_numeric("hit vs 1/4", lambda: hit, lambda: mp.mpf(1) / 4, tol="1e-95"))
        log.add(mv.dual_numeric("falhas vs 30000", lambda: misses, lambda: mp.mpf(30000), tol="1e-95"))
        log.add(mv.dual_numeric("base_ms vs 8000", lambda: base_ms, lambda: mp.mpf(8000), tol="1e-95"))
        log.add(mv.dual_numeric("pin_ms vs 10032/5", lambda: pin_ms, lambda: mp.mpf(10032) / 5, tol="1e-95"))
        log.add(mv.dual_numeric("speedup vs 2500/627", lambda: speedup, lambda: mp.mpf(2500) / 627, tol="1e-95"))
        log.add(mv.dual_numeric("load_base vs 3440640000", lambda: load_base, lambda: mp.mpf(3440640000), tol="1e-95"))
        log.add(mv.dual_numeric("load_pin vs 3670016", lambda: load_pin, lambda: mp.mpf(3670016), tol="1e-95"))
        log.add(mv.dual_numeric("load_ratio vs 1875/2", lambda: load_ratio, lambda: mp.mpf(1875) / 2, tol="1e-95"))
        log.add(mv.dual_numeric("cache_mem vs 917504", lambda: cache_mem, lambda: mp.mpf(917504), tol="1e-95"))
        log.add(mv.dual_numeric("memoria extra vs 21/8 MiB",
                                lambda: (load_pin - cache_mem) / (mp.mpf(1024) ** 2),
                                lambda: mp.mpf(21) / 8, tol="1e-95"))
        log.add(mv.interval_bracket(
            "base_ms em intervalo iv",
            lambda ctx: ctx.mpf(40000) * ctx.mpf(5) / ctx.mpf(100) + ctx.mpf(40000) * (ctx.mpf(1) - ctx.mpf(8) / ctx.mpf(32)) * ctx.mpf(2) / ctx.mpf(10),
            lambda: base_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "pin_ms em intervalo iv",
            lambda ctx: ctx.mpf(32) * ctx.mpf(2) / ctx.mpf(10) + ctx.mpf(40000) * ctx.mpf(5) / ctx.mpf(100),
            lambda: pin_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "speedup em intervalo iv",
            lambda ctx: (ctx.mpf(40000) * ctx.mpf(5) / ctx.mpf(100) + ctx.mpf(30000) * ctx.mpf(2) / ctx.mpf(10)) / (ctx.mpf(32) * ctx.mpf(2) / ctx.mpf(10) + ctx.mpf(40000) * ctx.mpf(5) / ctx.mpf(100)),
            lambda: speedup, tol="1e-30", iv_dps=60))

        refs = {
            "hit": hit,
            "misses": misses,
            "base_ms": base_ms,
            "pin_ms": pin_ms,
            "speedup": speedup,
            "load_base": load_base,
            "load_pin": load_pin,
            "load_ratio": load_ratio,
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

        ok = mp.mpf(1) if (speedup > 3 and speedup < 4 and load_ratio == mp.mpf(1875) / 2
                           and load_base > load_pin > 0) else mp.mpf(0)
        log.add(mv.numeric_close("ganho ~3,987x e razao de carga 937,5x", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
