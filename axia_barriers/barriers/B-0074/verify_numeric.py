#!/usr/bin/env python3
"""B-0074 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "cap_base": 4764189814503243776,
    "cap_axia": 4767015692530614272,
    "demand": 4766596262130614272,
    "util_base": 4609434218613702656,
    "util_axia": 4606619468846596096,
    "tx_base": 4739574664366391296,
    "tx_axia": 4730567465111650304,
    "backlog": 4714851545194168320,
    "folga_axia": 4749001294021132288
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0074:L3_numeric")
    with mp.workdps(100):
        beat = mp.mpf(64); freq = mp.mpf("1e9"); a = mp.mpf(1); burst = mp.mpf(4)
        masters = mp.mpf(4); per_master = mp.mpf("12e9")
        demand = masters * per_master
        cap_base = beat * freq / (a + 1)
        cap_axia = beat * freq * burst / (a + burst)
        util_base = demand / cap_base
        util_axia = demand / cap_axia
        tx_base = demand / beat
        tx_axia = demand / (beat * burst)
        backlog = (demand - cap_base) * mp.mpf("1e-3")
        folga_axia = cap_axia - demand
        refs = {"cap_base": cap_base, "cap_axia": cap_axia, "demand": demand, "util_base": util_base,
                "util_axia": util_axia, "tx_base": tx_base, "tx_axia": tx_axia, "backlog": backlog, "folga_axia": folga_axia}
        log.add(mv.dual_numeric("cap_base = 64e0*1e9/2 vs 32e9", lambda: beat * freq / 2, lambda: mp.mpf("32e9"), tol="1e-95"))
        log.add(mv.dual_numeric("cap_axia = 64e0*1e9*4/5 vs 51.2e9", lambda: beat * freq * 4 / 5, lambda: mp.mpf("51200000000"), tol="1e-95"))
        log.add(mv.dual_numeric("util_base = 48/32 vs 3/2", lambda: demand / cap_base, lambda: mp.mpf(3) / mp.mpf(2), tol="1e-95"))
        log.add(mv.dual_numeric("util_axia = 48/51.2 vs 15/16", lambda: demand / cap_axia, lambda: mp.mpf(15) / mp.mpf(16), tol="1e-95"))
        log.add(mv.dual_numeric("tx_base = 750e6", lambda: demand / beat, lambda: mp.mpf("750e6"), tol="1e-95"))
        log.add(mv.dual_numeric("tx_axia = 187.5e6", lambda: demand / (beat * 4), lambda: mp.mpf("187.5e6"), tol="1e-95"))
        log.add(mv.dual_numeric("backlog = 16e6", lambda: (demand - cap_base) / 1000, lambda: mp.mpf("16e6"), tol="1e-95"))
        log.add(mv.dual_numeric("folga_axia = 3.2e9", lambda: cap_axia - demand, lambda: mp.mpf("3.2e9"), tol="1e-95"))
        log.add(mv.interval_bracket("util_axia em intervalo", lambda ctx: (ctx.mpf(48) * ctx.mpf(1000000000)) / (ctx.mpf(64) * ctx.mpf(1000000000) * ctx.mpf(4) / ctx.mpf(5)), lambda: util_axia, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("tx_axia em intervalo", lambda ctx: (ctx.mpf(48) * ctx.mpf(1000000000)) / (ctx.mpf(256)), lambda: tx_axia, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("folga_axia em intervalo", lambda ctx: ctx.mpf(64) * ctx.mpf(1000000000) * ctx.mpf(4) / ctx.mpf(5) - ctx.mpf(48) * ctx.mpf(1000000000), lambda: folga_axia, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("backlog positivo", mp.mpf(1) if backlog > 0 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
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
