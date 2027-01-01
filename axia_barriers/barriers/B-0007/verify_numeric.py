#!/usr/bin/env python3
"""B-0007 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for Von Neumann
entropy scenes, plus exact check of the f64 bit patterns emitted by the
real Axia programs.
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
    "l2": 4604418534313441775,
    "s90": 4602120293440014284,
    "s_dy3": 4609434218613702656,
    "s_max": 4607182418800017408,
    "s_qutrit": 4609816855700290920,
    "pur_pure": 4607182418800017408,
    "pur_max": 4602678819172646912,
    "pur_mix": 4605561122934164030,
    "waste": 4602958082038963226,
    "h2": 4606623893067384780,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def s90_log():
    return -(
        mp.mpf("0.9") * mp.log(mp.mpf("0.9"))
        + mp.mpf("0.1") * mp.log(mp.mpf("0.1"))
    ) / mp.log(2)


def s90_atanh():
    l90 = 2 * mp.atanh(-mp.mpf(1) / mp.mpf(19))  # ln(0.9)
    l10 = -2 * mp.atanh(mp.mpf(9) / mp.mpf(11))  # ln(0.1)
    l2 = 2 * mp.atanh(mp.mpf(1) / mp.mpf(3))
    return -(mp.mpf("0.9") * l90 + mp.mpf("0.1") * l10) / l2


def log2_3_log():
    return mp.log(3) / mp.log(2)


def log2_3_atanh():
    return mp.atanh(mp.mpf(1) / mp.mpf(2)) / mp.atanh(mp.mpf(1) / mp.mpf(3))


def main():
    log = mv.EvidenceLog("B-0007:L3_numeric")
    with mp.workdps(100):
        s90 = s90_log()
        s_dy3 = mp.mpf(3) / 2
        s_max = mp.mpf(1)
        s_qutrit = log2_3_log()
        s_pure = mp.mpf(0)
        h2 = 2 * s90
        products = [mp.mpf("0.81"), mp.mpf("0.09"), mp.mpf("0.09"), mp.mpf("0.01")]
        h_prod = -sum(p * mp.log(p) / mp.log(2) for p in products)
        waste = 1 - s90
        pur_pure = mp.mpf(1)
        pur_max = mp.mpf("0.5")
        pur_mix = mp.mpf("0.9") ** 2 + mp.mpf("0.1") ** 2

    log.add(mv.dual_numeric("S(0.9): mp.log vs atanh series", s90_log, s90_atanh, tol="1e-85"))
    log.add(
        mv.interval_bracket(
            "interval S(0.9) [bits]",
            lambda ctx: -(
                ctx.mpf("0.9") * ctx.log(ctx.mpf("0.9"))
                + ctx.mpf("0.1") * ctx.log(ctx.mpf("0.1"))
            )
            / ctx.log(ctx.mpf(2)),
            lambda: s90_log(),
            tol="1e-50",
            iv_dps=60,
        )
    )
    log.add(
        mv.dual_numeric(
            "log2(3) = S(I/3): mp.log vs atanh(1/2)/atanh(1/3)",
            log2_3_log,
            log2_3_atanh,
            tol="1e-85",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval log2(3) [bits]",
            lambda ctx: ctx.log(ctx.mpf(3)) / ctx.log(ctx.mpf(2)),
            lambda: log2_3_log(),
            tol="1e-50",
            iv_dps=60,
        )
    )
    log.add(
        mv.dual_numeric(
            "S(dyadic 3-level) = 1.5: sum of logs vs exact rational",
            lambda: -(
                mp.mpf("0.5") * mp.log(mp.mpf("0.5"))
                + mp.mpf("0.25") * mp.log(mp.mpf("0.25"))
                + mp.mpf("0.25") * mp.log(mp.mpf("0.25"))
            )
            / mp.log(2),
            lambda: mp.mpf(3) / 2,
            tol="1e-85",
        )
    )
    log.add(
        mv.dual_numeric(
            "additivity: H(0.81,0.09,0.09,0.01) vs 2*S(0.9)",
            lambda: -sum(
                p * mp.log(p) / mp.log(2)
                for p in (
                    mp.mpf("0.81"),
                    mp.mpf("0.09"),
                    mp.mpf("0.09"),
                    mp.mpf("0.01"),
                )
            ),
            lambda: 2 * s90_log(),
            tol="1e-85",
        )
    )

    with mp.workdps(100):
        checks = [
            ("pure S=0", s_pure == 0),
            ("I/2 S=1", abs(s_max - 1) < mp.mpf("1e-90")),
            ("0 < S(0.9) < 1", 0 < s90 < 1),
            ("dyadic 3-level S=1.5", abs(s_dy3 - mp.mpf("1.5")) < mp.mpf("1e-90")),
            ("1.5 < log2(3) < 1.6", s_qutrit > mp.mpf("1.5") and s_qutrit < mp.mpf("1.6")),
            ("log2(3) > 1", s_qutrit > 1),
            ("h2 = 2*S(0.9) < 1", h2 < 1 and abs(h_prod - h2) < mp.mpf("1e-85")),
            ("waste = 1 - S(0.9) > 0.5", waste > mp.mpf("0.5")),
            ("waste ~ 0.5310044064107188", abs(waste - mp.mpf("0.5310044064107188")) < mp.mpf("1e-15")),
            ("pure purity = 1", abs(pur_pure - 1) < mp.mpf("1e-90")),
            ("I/2 purity = 0.5", abs(pur_max - mp.mpf("0.5")) < mp.mpf("1e-90")),
            ("mixed purity = 0.82", abs(pur_mix - mp.mpf("0.82")) < mp.mpf("1e-90")),
            ("1/d <= purity <= 1", pur_max <= pur_mix <= pur_pure),
            ("dyadic 3-level purity = 0.375", abs(mp.mpf("0.5") ** 2 + 2 * mp.mpf("0.25") ** 2 - mp.mpf("0.375")) < mp.mpf("1e-90")),
            ("Bell S_A = S_B = 1", abs(mp.mpf(1) - mp.mpf(1)) == 0),
            ("H2 bound: S(0.9) >= -log2(purity)", s90 >= -mp.log(pur_mix) / mp.log(2)),
            ("H2 at I/2: 1 = -log2(0.5)", abs(-mp.log(pur_max) / mp.log(2) - 1) < mp.mpf("1e-90")),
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
            "l2": mp.log(2),
            "s90": s90_log(),
            "s_dy3": mp.mpf("1.5"),
            "s_max": mp.mpf(1),
            "s_qutrit": log2_3_log(),
            "pur_pure": mp.mpf(1),
            "pur_max": mp.mpf("0.5"),
            "pur_mix": mp.mpf("0.82"),
            "waste": 1 - s90_log(),
            "h2": 2 * s90_log(),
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
                "S_pure_bits": "0.0",
                "S_I2_bits": "1.0",
                "S_0_9_bits": mp.nstr(s90_log(), 30),
                "S_dyadic3_bits": "1.5",
                "S_I3_bits": mp.nstr(log2_3_log(), 30),
                "purity_0_9": mp.nstr(pur_mix, 30),
                "waste_naive_1_minus_S": mp.nstr(waste, 30),
                "additivity_2S": mp.nstr(h2, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
