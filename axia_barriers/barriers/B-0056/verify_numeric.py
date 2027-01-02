#!/usr/bin/env python3
"""B-0056 L3 — mpmath >= 100 dps + intervals + dual path for DWM/Wayland copy overhead."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_full": 4574300255855931769,
    "r_full": 4600843714013764193,
    "d_max": 4605716451560200970,
    "t_damage": 4558239379073070673,
    "r_damage": 4584942217099699948,
    "d_eff": 4590669220166325589,
    "b_req": 4757559669193441280,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0056:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf(33177600)
        c = mp.mpf(2)
        B = mp.mpf("1e10")
        Hz = mp.mpf(60)
        rmax = mp.mpf(1) / 3
        t_full = c * S / B
        r_full = t_full * Hz
        d_max = rmax / r_full
        d_eff = mp.mpf(1) / 12
        t_damage = c * S * d_eff / B
        r_damage = t_damage * Hz
        b_req = c * S * Hz / rmax

        log.add(mv.dual_numeric("t_full via c*S/B vs 663552/10^8", lambda: t_full,
                                lambda: mp.mpf(663552) / 10**8, tol="1e-95"))
        log.add(mv.dual_numeric("r_full via t_full*60 vs 3981312/10^7", lambda: r_full,
                                lambda: mp.mpf(3981312) / 10**7, tol="1e-95"))
        log.add(mv.dual_numeric("d_max via rmax/r_full vs (1/3)/r_full", lambda: d_max,
                                lambda: (mp.mpf(1) / 3) / (mp.mpf(663552) / 10**8 * 60), tol="1e-95"))
        log.add(mv.dual_numeric("t_damage via c*S*(1/12)/B vs t_full/12", lambda: t_damage,
                                lambda: t_full / 12, tol="1e-95"))
        log.add(mv.dual_numeric("r_damage via t_damage*60 vs r_full/12", lambda: r_damage,
                                lambda: r_full / 12, tol="1e-95"))
        log.add(mv.dual_numeric("b_req via c*S*Hz/rmax vs 3*c*S*Hz", lambda: b_req,
                                lambda: 3 * c * S * Hz, tol="1e-70"))
        log.add(mv.dual_numeric("d_eff 48/576 vs 1/12", lambda: mp.mpf(48) / 576,
                                lambda: mp.mpf(1) / 12, tol="1e-95"))
        log.add(mv.interval_bracket(
            "d_max em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(1) / ctx.mpf(3)) / ((ctx.mpf(2) * ctx.mpf(33177600) / ctx.mpf(10000000000)) * ctx.mpf(60)),
            lambda: d_max, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "r_damage em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(2) * ctx.mpf(33177600) / ctx.mpf(10000000000)) / ctx.mpf(12) * ctx.mpf(60),
            lambda: r_damage, tol="1e-30", iv_dps=60,
        ))
        refs = {"t_full": t_full, "r_full": r_full, "d_max": d_max, "t_damage": t_damage,
                "r_damage": r_damage, "d_eff": d_eff, "b_req": b_req}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.dual_numeric("12x em bytes (66355200/5529600)", lambda: mp.mpf(66355200) / 5529600,
                                lambda: mp.mpf(12), tol="1e-95"))
        log.add(mv.numeric_close("r_damage <= 1/3 e r_full > 1/3",
                                 mp.mpf(1) if (r_damage <= rmax and r_full > rmax) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
