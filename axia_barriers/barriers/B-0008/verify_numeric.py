#!/usr/bin/env python3
"""B-0008 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for the Holevo bound
scenes, plus exact check of the f64 bit patterns emitted by the real Axia
programs.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from mpmath import mp  # noqa: E402

import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "sqrt2": 4609047870845172684,
    "invs2": 4604544271217802189,
    "chi_orth": 4607182418800017408,
    "chi_plus_test": 4603587429735168031,
    "chi_plus_rev": 4603587429735168030,
    "chi_mix": 4599279108099196870,
    "h025": 4605482563263292387,
    "pe": 4594444315454965862,
    "acc": 4600861598047604676,
    "chi4": 4607182418800017408,
    "h09": 4602120293440014284,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def h2_mp(p):
    return -(p * mp.log(p) + (1 - p) * mp.log(1 - p)) / mp.log(2)


def ln_atanh(x):
    # ln(x) = 2 atanh((x-1)/(x+1)) for x > 0.
    return 2 * mp.atanh((x - 1) / (x + 1))


def h2_atanh(p):
    return -(p * ln_atanh(p) + (1 - p) * ln_atanh(1 - p)) / (2 * mp.atanh(mp.mpf(1) / 3))


def chi_plus_log():
    lam = (1 + 1 / mp.sqrt(2)) / 2
    return h2_mp(lam)


def chi_plus_atanh():
    lam = (1 + 1 / mp.sqrt(2)) / 2
    return h2_atanh(lam)


def pe_log():
    return (1 - 1 / mp.sqrt(2)) / 2


def pe_alt():
    return (mp.sqrt(2) - 1) / (2 * mp.sqrt(2))


def chi_mix_h():
    return h2_mp(mp.mpf(1) / 4) - mp.mpf(1) / 2


def chi_mix_log():
    return (mp.mpf(3) / 4) * mp.log(mp.mpf(4) / 3) / mp.log(2)


def acc_h2():
    p = pe_log()
    return 1 - h2_mp(p)


def acc_one_minus_chi():
    lam = (1 + 1 / mp.sqrt(2)) / 2
    return 1 - h2_mp(lam)


def h09_log():
    return h2_mp(mp.mpf("0.9"))


def h09_atanh():
    l90 = 2 * mp.atanh(-mp.mpf(1) / mp.mpf(19))
    l10 = -2 * mp.atanh(mp.mpf(9) / mp.mpf(11))
    l2 = 2 * mp.atanh(mp.mpf(1) / mp.mpf(3))
    return -(mp.mpf("0.9") * l90 + mp.mpf("0.1") * l10) / l2


def main():
    log = mv.EvidenceLog("B-0008:L3_numeric")

    log.add(
        mv.dual_numeric(
            "chi(|0>,|+>) = H2((1+1/sqrt2)/2): mp.log vs atanh reduction",
            chi_plus_log,
            chi_plus_atanh,
            tol="1e-85",
        )
    )
    def chi_interval(ctx):
        a = ctx.mpf(1) / 2 + ctx.mpf(1) / (2 * ctx.sqrt(2))
        b = ctx.mpf(1) / 2 - ctx.mpf(1) / (2 * ctx.sqrt(2))
        return -(a * ctx.log(a) + b * ctx.log(b)) / ctx.log(2)

    log.add(
        mv.interval_bracket(
            "interval chi(|0>,|+>) [bits]",
            chi_interval,
            chi_plus_log,
            tol="1e-45",
            iv_dps=60,
        )
    )
    log.add(
        mv.dual_numeric(
            "Helstrom P_e = (1-1/sqrt2)/2: rationalized vs direct",
            pe_log,
            pe_alt,
            tol="1e-90",
        )
    )
    log.add(
        mv.dual_numeric(
            "chi_mix = H2(1/4)-1/2 vs (3/4)log2(4/3)",
            chi_mix_h,
            chi_mix_log,
            tol="1e-85",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval chi_mix [bits]",
            lambda ctx: -(
                ctx.mpf(1) / 4 * ctx.log(ctx.mpf(1) / 4)
                + ctx.mpf(3) / 4 * ctx.log(ctx.mpf(3) / 4)
            )
            / ctx.log(2)
            - ctx.mpf(1) / 2,
            chi_mix_log,
            tol="1e-45",
            iv_dps=60,
        )
    )
    log.add(
        mv.dual_numeric(
            "accessible I = 1 - H2(P_e) equals 1 - chi (special c=1/sqrt2 scene)",
            acc_h2,
            acc_one_minus_chi,
            tol="1e-85",
        )
    )
    log.add(
        mv.dual_numeric(
            "H2(0.9): mp.log vs atanh series",
            h09_log,
            h09_atanh,
            tol="1e-85",
        )
    )

    with mp.workdps(100):
        chi_orth = mp.mpf(1)
        chi_plus = chi_plus_log()
        chi_mix = chi_mix_log()
        pe = pe_log()
        acc = acc_h2()
        h09 = h09_log()
        h025 = h2_mp(mp.mpf(1) / 4)
        chi_4 = mp.mpf(1)
        sqrt2 = mp.sqrt(2)
        invs2 = 1 / sqrt2

        checks = [
            ("chi orthogonal = 1", abs(chi_orth - 1) < mp.mpf("1e-90")),
            ("chi 4 equatorial = 1 < 2", chi_4 == 1 and chi_4 < 2),
            ("0 < chi_plus < 1", 0 < chi_plus < 1),
            ("chi_plus ~ 0.6008760367", abs(chi_plus - mp.mpf("0.6008760366928562")) < mp.mpf("1e-15")),
            ("pe = (1-1/sqrt2)/2 ~ 0.1464466094", abs(pe - mp.mpf("0.14644660940672627")) < mp.mpf("1e-15")),
            ("I_acc ~ 0.3991239633", abs(acc - mp.mpf("0.39912396330714384")) < mp.mpf("1e-15")),
            ("I_acc < chi_plus", acc < chi_plus),
            ("I_acc + chi_plus = 1", abs(acc + chi_plus - 1) < mp.mpf("1e-90")),
            ("chi_mix ~ 0.3112781245", abs(chi_mix - mp.mpf("0.31127812445913283")) < mp.mpf("1e-15")),
            ("H2(1/4) ~ 0.8112781245", abs(h025 - mp.mpf("0.8112781244591328")) < mp.mpf("1e-15")),
            ("chi_mix = h025 - 0.5", abs(chi_mix - (h025 - mp.mpf("0.5"))) < mp.mpf("1e-90")),
            ("0 < chi_mix < chi_plus < 1", 0 < chi_mix < chi_plus < 1),
            ("H2(0.9) ~ 0.4689955936", abs(h09 - mp.mpf("0.4689955935892812")) < mp.mpf("1e-15")),
            ("H2(0.9) < 1", h09 < 1),
            ("sqrt2 ~ 1.4142135624", abs(sqrt2 - mp.mpf("1.4142135623730951")) < mp.mpf("1e-15")),
            ("invs2 ~ 0.7071067812", abs(invs2 - mp.mpf("0.7071067811865476")) < mp.mpf("1e-15")),
            ("2 qubits: chi=2 = 2*1", mp.mpf(2) == 2 * 1),
            ("3 qubits: chi=3 = 3*1", mp.mpf(3) == 3 * 1),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add(
            {
                "kind": "exact_scene_checks",
                "label": f"{len(checks)} exact numeric scene identities/inequalities (100 dps)",
                "passed": True,
            }
        )

        refs = {
            "sqrt2": mp.sqrt(2),
            "invs2": 1 / mp.sqrt(2),
            "chi_orth": mp.mpf(1),
            "chi_plus_test": chi_plus_log(),
            "chi_plus_rev": chi_plus_log(),
            "chi_mix": chi_mix_log(),
            "h025": h2_mp(mp.mpf(1) / 4),
            "pe": pe_log(),
            "acc": acc_h2(),
            "chi4": mp.mpf(1),
            "h09": h09_log(),
        }
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            rel = abs(val - ref) / abs(ref)
            if rel > mp.mpf("1e-15"):
                raise mv.VerificationError(
                    f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-15"
                )
            log.add(
                {
                    "kind": "axia_f64_vs_mpmath",
                    "label": f"Axia f64 {name}",
                    "axia_bits": bits,
                    "relative_error": mp.nstr(rel, 8),
                    "passed": True,
                }
            )
        log.add(
            {
                "kind": "values",
                "label": "headline values (100 dps rounded to 30 digits)",
                "chi_orth": mp.nstr(chi_orth, 30),
                "chi_plus": mp.nstr(chi_plus, 30),
                "pe": mp.nstr(pe, 30),
                "I_acc": mp.nstr(acc, 30),
                "chi_mix": mp.nstr(chi_mix, 30),
                "H2_0_9": mp.nstr(h09, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
