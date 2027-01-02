#!/usr/bin/env python3
"""B-0098 L3 - mpmath >= 100 dps + interval + dual path for heap lock contention."""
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
    "base_frame": 4586069543746904523,
    "base_fps": 4627558461016535140,
    "single_frame": 4578647611560997946,
    "scaling_vs_single": 4599383502372131915,
    "mech_frame": 4562715677519212079,
    "mech_fps": 4651207664020988648,
    "speedup": 4630442487330016163,
    "speedup_over_single": 4622842662958828451,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0098:L3_numeric")
    with mp.workdps(100):
        T = mp.mpf(8)
        A = mp.mpf(50000)
        tl = mp.mpf("0.0000001")
        W = mp.mpf("0.008")
        ta = mp.mpf("0.000000002")
        base = W / T + T * A * tl
        single = W + A * tl
        mech = W / T + A * ta
        base_fps = 1 / base
        single_fps = 1 / single
        mech_fps = 1 / mech
        scaling = single / base
        speedup = base / mech
        speed_single = single / mech

        log.add(mv.dual_numeric("base_frame direto vs 41/1000", lambda: base,
                                lambda: mp.mpf(41) / 1000, tol="1e-90"))
        log.add(mv.dual_numeric("single_frame direto vs 13/1000", lambda: single,
                                lambda: mp.mpf(13) / 1000, tol="1e-90"))
        log.add(mv.dual_numeric("mech_frame direto vs 11/10000", lambda: mech,
                                lambda: mp.mpf(11) / 10000, tol="1e-90"))
        log.add(mv.dual_numeric("base_fps vs 1000/41", lambda: base_fps,
                                lambda: mp.mpf(1000) / mp.mpf(41), tol="1e-90"))
        log.add(mv.dual_numeric("mech_fps vs 10000/11", lambda: mech_fps,
                                lambda: mp.mpf(10000) / mp.mpf(11), tol="1e-90"))
        log.add(mv.dual_numeric("speedup vs 410/11", lambda: speedup,
                                lambda: mp.mpf(410) / mp.mpf(11), tol="1e-90"))
        log.add(mv.dual_numeric("scaling vs 13/41", lambda: scaling,
                                lambda: mp.mpf(13) / mp.mpf(41), tol="1e-90"))
        log.add(mv.dual_numeric("speedup_over_single vs 130/11", lambda: speed_single,
                                lambda: mp.mpf(130) / mp.mpf(11), tol="1e-90"))
        frac = Fraction(410, 11)
        log.add(mv.dual_numeric("speedup Fraction vs mpmath",
                                lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
                                lambda: speedup, tol="1e-90"))
        log.add(mv.interval_bracket("base_frame em intervalo",
                                    lambda ctx: ctx.mpf("0.008") / ctx.mpf(8) + ctx.mpf(8) * ctx.mpf(50000) * ctx.mpf("0.0000001"),
                                    lambda: base, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("mech_frame em intervalo",
                                    lambda ctx: ctx.mpf("0.008") / ctx.mpf(8) + ctx.mpf(50000) * ctx.mpf("0.000000002"),
                                    lambda: mech, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("speedup em intervalo",
                                    lambda ctx: ctx.mpf(410) / ctx.mpf(11),
                                    lambda: speedup, tol="1e-30", iv_dps=60))

        refs = {
            "base_frame": base, "base_fps": base_fps, "single_frame": single,
            "scaling_vs_single": scaling, "mech_frame": mech, "mech_fps": mech_fps,
            "speedup": speedup, "speedup_over_single": speed_single,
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
        log.add(mv.numeric_close("escalonamento negativo (base > single)",
                                 mp.mpf(1) if base > single else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
