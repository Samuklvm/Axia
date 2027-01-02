#!/usr/bin/env python3
"""B-0073 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "t_star": 4648088805481610563,
    "t_base": 4652765945850719008,
    "f_base": 4603833722207475063,
    "f_axia": 4605509936109966830,
    "usable_base": 4664320101771916243,
    "usable_axia": 4666150045615792129,
    "remaining_axia": 4651633372238577680,
    "t_ss_axia": 4644937888879240806,
    "t_ss_base": 4645360101344306790,
    "e_need": 4665518107723300864
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0073:L3_numeric")
    with mp.workdps(100):
        P = mp.mpf(8); Ps = mp.mpf(6); R = mp.mpf(10); tau = mp.mpf(400)
        V = mp.mpf("3.7"); Iref = mp.mpf(1); alpha = mp.mpf("0.4")
        E0 = mp.mpf(11000); Ntask = mp.mpf(10000); rate = mp.mpf(10); duty = mp.mpf("0.7")
        T_amb = mp.mpf("298.15")
        t_star = tau * mp.log(P / (P - Ps))
        tasks_before = rate * t_star
        t_throttle = (Ntask - tasks_before) / (rate * Ps / P)
        t_base = t_star + t_throttle
        I_base = P / V
        I_axia = duty * P / V
        x_base = -alpha * (I_base - Iref)
        x_axia = -alpha * (I_axia - Iref)
        f_base = mp.exp(x_base)
        f_axia = mp.exp(x_axia)
        e_need = Ntask * P / rate
        usable_base = E0 * f_base
        usable_axia = E0 * f_axia
        remaining_axia = usable_axia - e_need
        t_ss_axia = T_amb + duty * P * R
        t_ss_base = T_amb + P * R

        def exp_series(x, terms=140):
            s = mp.mpf(0); term = mp.mpf(1)
            for k in range(terms):
                s += term
                term = term * x / (k + 1)
            return s

        refs = {"t_star": t_star, "t_base": t_base, "f_base": f_base, "f_axia": f_axia,
                "usable_base": usable_base, "usable_axia": usable_axia, "remaining_axia": remaining_axia,
                "t_ss_axia": t_ss_axia, "t_ss_base": t_ss_base, "e_need": e_need}
        log.add(mv.dual_numeric("t_star = 400 ln 4 vs 800 ln 2", lambda: 400 * mp.log(4), lambda: 800 * mp.log(2), tol="1e-95"))
        log.add(mv.dual_numeric("t_base via throttle vs (4000 - 400 ln4)/3", lambda: t_base, lambda: (mp.mpf(4000) - 400 * mp.log(4)) / 3, tol="1e-95"))
        log.add(mv.dual_numeric("f_base exp vs serie de Taylor", lambda: f_base, lambda: exp_series(x_base), tol="1e-95"))
        log.add(mv.dual_numeric("f_axia exp vs serie de Taylor", lambda: f_axia, lambda: exp_series(x_axia), tol="1e-95"))
        log.add(mv.dual_numeric("usable_axia E0*f vs serie", lambda: usable_axia, lambda: E0 * exp_series(x_axia), tol="1e-90"))
        log.add(mv.dual_numeric("remaining_axia", lambda: remaining_axia, lambda: E0 * exp_series(x_axia) - 8000, tol="1e-90"))
        log.add(mv.interval_bracket("t_star em intervalo", lambda ctx: ctx.mpf(400) * ctx.log(ctx.mpf(4)), lambda: t_star, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("f_base em intervalo", lambda ctx: ctx.exp(-ctx.mpf("0.4") * (ctx.mpf(8) / ctx.mpf("3.7") - 1)), lambda: f_base, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("usable_axia em intervalo", lambda ctx: ctx.mpf(11000) * ctx.exp(-ctx.mpf("0.4") * (ctx.mpf("5.6") / ctx.mpf("3.7") - 1)), lambda: usable_axia, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("baseline sem bateria: usable_base < 8000", mp.mpf(1) if usable_base < e_need else mp.mpf(0), mp.mpf(1), tol="1e-90"))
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
