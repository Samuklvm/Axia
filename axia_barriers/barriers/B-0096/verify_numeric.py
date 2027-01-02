#!/usr/bin/env python3
"""B-0096 L3 - mpmath >= 100 dps + interval + dual path for verification tax."""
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
    "base_cycles": 4738913546761404416,
    "base_ms": 4642075800181426087,
    "tree_cycles": 4711890766538997760,
    "cold_cycles": 4739001502322917376,
    "reload_cycles": 4688430280778711040,
    "speedup": 4657628823534947879,
    "amort_speedup": 4649398421617736051,
    "worst_reload": 4738913621923332096,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0096:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf(67108864)
        block = mp.mpf(64)
        page = mp.mpf(4096)
        c = mp.mpf(10)
        sig = mp.mpf(100000)
        f_hz = mp.mpf(3) * mp.mpf(10) ** 9
        n_pages = S / page
        tree_cycles = (n_pages - 1) * block * c
        base_cycles = S * c + sig
        cold_cycles = base_cycles + tree_cycles
        reload_cycles = mp.mpf(4) * page * c + mp.mpf(14) * block * c + sig
        speedup = base_cycles / reload_cycles
        amort_speedup = (1000 * base_cycles) / (cold_cycles + 999 * reload_cycles)
        base_ms = base_cycles / f_hz * 1000
        worst_reload = n_pages * page * c + mp.mpf(14) * block * c + sig

        log.add(mv.dual_numeric("base_ms via ciclos/f*1000 vs racional", lambda: base_ms,
                                lambda: mp.mpf(671188640) / mp.mpf(3000000), tol="1e-90"))
        log.add(mv.dual_numeric("tree_cycles via (S/P-1)*b*c vs 16383*640",
                                lambda: tree_cycles, lambda: mp.mpf(16383) * 640, tol="1e-90"))
        log.add(mv.dual_numeric("speedup direto vs fracao", lambda: speedup,
                                lambda: mp.mpf(671188640) / mp.mpf(272800), tol="1e-90"))
        log.add(mv.dual_numeric("amortizado 1000 cargas", lambda: amort_speedup,
                                lambda: mp.mpf(671188640000) / mp.mpf(954200960), tol="1e-80"))
        val = Fraction(671188640, 272800)
        log.add(mv.dual_numeric("speedup Fraction vs mpmath",
                                lambda: mp.mpf(val.numerator) / mp.mpf(val.denominator),
                                lambda: speedup, tol="1e-90"))
        log.add(mv.interval_bracket(
            "base_ms em intervalo", lambda ctx: ctx.mpf(671188640) / ctx.mpf(3000000) * ctx.mpf(1000) / ctx.mpf(1000),
            lambda: base_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "speedup em intervalo", lambda ctx: ctx.mpf(671188640) / ctx.mpf(272800),
            lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "reload_cycles em intervalo", lambda ctx: ctx.mpf(4) * ctx.mpf(4096) * ctx.mpf(10) + ctx.mpf(14) * ctx.mpf(64) * ctx.mpf(10) + ctx.mpf(100000),
            lambda: reload_cycles, tol="1e-30", iv_dps=60))

        refs = {
            "base_cycles": base_cycles, "base_ms": base_ms, "tree_cycles": tree_cycles,
            "cold_cycles": cold_cycles, "reload_cycles": reload_cycles, "speedup": speedup,
            "amort_speedup": amort_speedup, "worst_reload": worst_reload,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            v = mp.mpf(bits_to_float(bits))
            err = abs(v - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("limite honesto worst_reload > base_cycles",
                                 mp.mpf(1) if worst_reload > base_cycles else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
