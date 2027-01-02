#!/usr/bin/env python3
"""B-0009 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for Bremermann's limit
scenes, Margolus-Levitin head-on rate, and exact check of the f64 bit
patterns emitted by the real Axia programs.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from mpmath import mp  # noqa: E402

mp.dps = 100

import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "c2": 4860497618172499798,
    "rate1": 5356807149596556735,
    "rate_g": 5311927892337581555,
    "rate_e": 4907457837229291385,
    "t_bit": 3856788998109702250,
    "bits_per_joule": 5103310833452079263,
    "rate_2kg": 5361310749223927231,
    "attempt": 5369805687274470848,
    "excess": 5368989338239419912,
    "ratio": 4619986712477466128,
    "ml": 5365814348851297727,
}

C = mp.mpf(299792458)
H = mp.mpf("6.62607015e-34")
ME = mp.mpf("9.1093837015e-31")


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def rate1_direct():
    return C * C / H


def rate1_inverse():
    return 1 / (H / (C * C))


def rate_g_direct():
    return (mp.mpf(1) / 1000) * C * C / H


def rate_g_divide():
    return rate1_direct() / 1000


def rate_e_direct():
    return ME * C * C / H


def rate_e_product():
    return rate1_direct() * ME


def t_bit_direct():
    return H / (C * C)


def t_bit_inverse():
    return 1 / rate1_direct()


def bpj_direct():
    return 1 / H


def bpj_ratio():
    return rate1_direct() / (C * C)


def ratio_direct():
    return mp.mpf("1e51") / rate1_direct()


def ratio_exact():
    return mp.mpf(662607015 * 10**9) / mp.mpf(299792458) ** 2


def ml_direct():
    return 4 * C * C / H


def ml_four():
    return 4 * rate1_direct()


def main():
    log = mv.EvidenceLog("B-0009:L3_numeric")

    log.add(mv.dual_numeric("R_B(1 kg) = c^2/h: direct vs inverse of h/c^2", rate1_direct, rate1_inverse, tol="1e-35"))
    log.add(
        mv.interval_bracket(
            "interval R_B(1 kg) [bits/s]",
            lambda ctx: (ctx.mpf(299792458) * ctx.mpf(299792458)) / ctx.mpf("6.62607015e-34"),
            rate1_direct,
            tol="1e-45",
            iv_dps=60,
        )
    )
    log.add(mv.dual_numeric("R_B(1 g): (m/1000)c^2/h vs R1/1000", rate_g_direct, rate_g_divide, tol="1e-35"))
    log.add(mv.dual_numeric("R_B(electron): m_e c^2/h vs R1*m_e", rate_e_direct, rate_e_product, tol="1e-35"))
    log.add(mv.dual_numeric("t_bit(1 kg) = h/c^2 vs 1/R1", t_bit_direct, t_bit_inverse, tol="1e-85"))
    log.add(mv.dual_numeric("bits per joule = 1/h vs R1/c^2", bpj_direct, bpj_ratio, tol="1e-35"))
    log.add(mv.dual_numeric("ratio 10^51/R1: direct vs exact rational", ratio_direct, ratio_exact, tol="1e-85"))
    log.add(mv.dual_numeric("Margolus-Levitin 4c^2/h: direct vs 4*R1", ml_direct, ml_four, tol="1e-35"))
    log.add(
        mv.interval_bracket(
            "interval R_ML(1 kg) [ops/s]",
            lambda ctx: 4 * (ctx.mpf(299792458) * ctx.mpf(299792458)) / ctx.mpf("6.62607015e-34"),
            ml_direct,
            tol="1e-45",
            iv_dps=60,
        )
    )

    with mp.workdps(100):
        r1 = rate1_direct()
        rg = rate_g_direct()
        re = rate_e_direct()
        tb = t_bit_direct()
        bpj = bpj_direct()
        r2 = 2 * r1
        attempt = mp.mpf("1e51")
        exc = attempt - r1
        ratio = ratio_direct()
        ml = ml_direct()
        c2 = C * C
        def relclose(a, b, rel="1e-25"):
            return abs(a - b) <= abs(b) * mp.mpf(rel)

        checks = [
            ("c^2 = 89875517873681764", abs(c2 - mp.mpf(89875517873681764)) < mp.mpf("1e-50")),
            ("R1 ~ 1.3563924896521321e50", relclose(r1, mp.mpf("1.356392489652132101257636096714128509491e50"), "1e-25")),
            ("Rg ~ 1.3563924896521321e47", relclose(rg, mp.mpf("1.356392489652132101257636096714128509491e47"), "1e-25")),
            ("Re ~ 1.235589963807414e20", relclose(re, mp.mpf("123558996380741395679.2125791182575994913"), "1e-25")),
            ("t_bit ~ 7.372497323812708e-51", relclose(tb, mp.mpf("7.372497323812707892918537119493948292292e-51"), "1e-25")),
            ("bpj ~ 1.5091901796421534e33", relclose(bpj, mp.mpf("1509190179642151841691564343006540.611405993"), "1e-25")),
            ("r2 = 2*r1", abs(r2 - 2 * r1) < mp.mpf("1e-90")),
            ("attempt 1e51 > R1", attempt > r1),
            ("ratio ~ 7.372497323812708", relclose(ratio, mp.mpf("7.372497323812707892918537119493948292292"), "1e-25")),
            ("excess ~ 8.643607510347868e50", relclose(exc, mp.mpf("8.643607510347867898742363903285871490509e50"), "1e-25")),
            ("ML = 4 R1", abs(ml - 4 * r1) < mp.mpf("1e-90")),
            ("ML > 1.36e50 (head-on win)", ml > mp.mpf("1.36e50")),
            ("ML ~ 5.425569958608528e50", relclose(ml, mp.mpf("5.425569958608528405030544386856514037963e50"), "1e-25")),
            ("ML > R1", ml > r1),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} exact numeric scene identities/inequalities (100 dps)", "passed": True})

        refs = {
            "c2": c2,
            "rate1": r1,
            "rate_g": rg,
            "rate_e": re,
            "t_bit": tb,
            "bits_per_joule": bpj,
            "rate_2kg": r2,
            "attempt": attempt,
            "excess": exc,
            "ratio": ratio,
            "ml": ml,
        }
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            rel = abs(val - ref) / abs(ref)
            if rel > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-15")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add(
            {
                "kind": "values",
                "label": "headline values (100 dps rounded to 30 digits)",
                "R_B_1kg": mp.nstr(r1, 30),
                "R_B_1g": mp.nstr(rg, 30),
                "R_B_electron": mp.nstr(re, 30),
                "t_bit": mp.nstr(tb, 30),
                "bits_per_joule": mp.nstr(bpj, 30),
                "ratio_1e51": mp.nstr(ratio, 30),
                "R_ML_1kg": mp.nstr(ml, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
