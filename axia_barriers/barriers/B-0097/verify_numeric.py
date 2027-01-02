#!/usr/bin/env python3
"""B-0097 L3 - mpmath >= 100 dps + interval + dual path for FUSE/OverlayFS."""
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
    "t_base": 4614306753122547343,
    "t_mech": 4588447444350156144,
    "speedup": 4632940658964423235,
    "switches_base": 4695119159766286336,
    "switches_mech": 4668097562002063360,
    "fps_base": 4674417324193519706,
    "fps_mech": 4700220320060926398,
    "switch_ratio": 4634204016564240384,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0097:L3_numeric")
    with mp.workdps(100):
        F = mp.mpf(100000)
        q = mp.mpf(4)
        N = F * q
        b = mp.mpf(4096)
        cs = mp.mpf("0.000003")
        bw = mp.mpf(10) ** 10
        ovl = mp.mpf("0.0000015")
        batch = mp.mpf(64)
        ovl_c = mp.mpf("0.00000005")
        switches_base = 2 * N
        t_base = switches_base * cs + N * b / bw + N * ovl
        batches = N / batch
        switches_mech = 2 * batches
        t_mech = switches_mech * cs + N * ovl_c
        speedup = t_base / t_mech
        fps_base = F / t_base
        fps_mech = F / t_mech
        switch_ratio = switches_base / switches_mech

        log.add(mv.dual_numeric("t_base direto vs fracao 9887/3125", lambda: t_base,
                                lambda: mp.mpf(9887) / mp.mpf(3125), tol="1e-90"))
        log.add(mv.dual_numeric("t_mech direto vs 23/400", lambda: t_mech,
                                lambda: mp.mpf(23) / mp.mpf(400), tol="1e-90"))
        log.add(mv.dual_numeric("speedup direto vs fracao", lambda: speedup,
                                lambda: (mp.mpf(9887) / mp.mpf(3125)) / (mp.mpf(23) / mp.mpf(400)), tol="1e-80"))
        log.add(mv.dual_numeric("fps_base files/t_base vs 100000*3125/9887", lambda: fps_base,
                                lambda: mp.mpf(100000) * 3125 / mp.mpf(9887), tol="1e-80"))
        log.add(mv.dual_numeric("fps_mech files/t_mech vs 100000*400/23", lambda: fps_mech,
                                lambda: mp.mpf(40000000) / mp.mpf(23), tol="1e-80"))
        frac = Fraction(40000000, 23)
        log.add(mv.dual_numeric("fps_mech Fraction vs mpmath",
                                lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
                                lambda: fps_mech, tol="1e-80"))
        log.add(mv.interval_bracket("t_base em intervalo",
                                    lambda ctx: ctx.mpf(800000) * ctx.mpf("0.000003") + ctx.mpf(400000) * ctx.mpf(4096) / ctx.mpf(10000000000) + ctx.mpf(400000) * ctx.mpf("0.0000015"),
                                    lambda: t_base, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("speedup em intervalo",
                                    lambda ctx: ctx.mpf(9887) / ctx.mpf(3125) / (ctx.mpf(23) / ctx.mpf(400)),
                                    lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("t_mech em intervalo",
                                    lambda ctx: ctx.mpf(12500) * ctx.mpf("0.000003") + ctx.mpf(400000) * ctx.mpf("0.00000005"),
                                    lambda: t_mech, tol="1e-30", iv_dps=60))

        refs = {
            "t_base": t_base, "t_mech": t_mech, "speedup": speedup,
            "switches_base": switches_base, "switches_mech": switches_mech,
            "fps_base": fps_base, "fps_mech": fps_mech, "switch_ratio": switch_ratio,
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
        log.add(mv.numeric_close("batch 64 reduz trocas exatamente 64x",
                                 mp.mpf(1) if switch_ratio == 64 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
