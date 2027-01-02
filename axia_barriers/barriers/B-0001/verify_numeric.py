#!/usr/bin/env python3
"""B-0001 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for Koomey's limit
meeting the Landauer floor.

Illustrative baseline E0 = 1e10 operations/joule; T = 300 K unless stated.
Also compares the exact f64 bit patterns emitted by the real Axia programs.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from mpmath import mp  # noqa: E402

import math_verifier as mv  # noqa: E402

KB = "1.380649e-23"
TAU = "1.57"
E0_TEXT = "1e10"
AXIA_BITS = {
    "e_land_300": 4299562815902790697,
    "cap_300": 4914238432316911405,
    "t_cross": 4632934687723343880,
    "e36": 4918670073461211136,
    "e64": 5044770863027585024,
    "ratio64": 4737664858023475431,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def ln_atanh(r):
    # ln(r) = 2 atanh((r-1)/(r+1)); independent of mp.log.
    return 2 * mp.atanh((r - 1) / (r + 1))


def main():
    log = mv.EvidenceLog("B-0001:L3_numeric")
    with mp.workdps(100):
        kb = mp.mpf(KB)
        ln2 = mp.log(2)
        e0 = mp.mpf(E0_TEXT)
        tau = mp.mpf(TAU)
        e_land_300 = kb * 300 * ln2
        cap_300 = 1 / e_land_300
        ratio = cap_300 / e0
        n_star = mp.log(ratio) / ln2
        n_star_alt = ln_atanh(ratio) / (2 * mp.atanh(mp.mpf(1) / 3))
        t_star = tau * n_star

    # 1) Landauer energy and ceiling at 300 K by two paths.
    log.add(
        mv.dual_numeric(
            "Landauer energy kB*300*ln2: mp.log vs atanh(1/3)",
            lambda: mp.mpf(KB) * 300 * mp.log(2),
            lambda: mp.mpf(KB) * 300 * 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-95",
        )
    )
    log.add(
        mv.dual_numeric(
            "Landauer ceiling 1/(kB*300*ln2): mp.log vs atanh(1/3)",
            lambda: 1 / (mp.mpf(KB) * 300 * mp.log(2)),
            lambda: 1 / (mp.mpf(KB) * 300 * 2 * mp.atanh(mp.mpf(1) / 3)),
            tol="1e-75",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval E_L(300K) [ops/J]",
            lambda ctx: 1
            / (ctx.mpf(KB) * ctx.mpf(300) * ctx.log(ctx.mpf(2))),
            lambda: 1 / (mp.mpf(KB) * 300 * mp.log(2)),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 2) Continuous doublings n* = log2(E_L/E0) by two paths.
    log.add(
        mv.dual_numeric(
            "n* = ln(E_L/E0)/ln2: mp.log vs atanh reduction",
            lambda: mp.log(
                (1 / (mp.mpf(KB) * 300 * mp.log(2))) / mp.mpf(E0_TEXT)
            )
            / mp.log(2),
            lambda: ln_atanh(
                (1 / (mp.mpf(KB) * 300 * mp.log(2))) / mp.mpf(E0_TEXT)
            )
            / (2 * mp.atanh(mp.mpf(1) / 3)),
            tol="1e-88",
        )
    )
    with mp.workdps(100):
        log.add(
            {
                "kind": "value",
                "label": "n* doublings (35 < n* < 36, so integer n=36)",
                "n_star_30dps": mp.nstr(n_star, 30),
                "passed": bool(35 < n_star < 36),
            }
        )
        if not (35 < n_star < 36):
            raise mv.VerificationError("n* not between 35 and 36")

    # 3) Crossing time t* = tau * n* and its interval.
    log.add(
        mv.dual_numeric(
            "t* = 1.57*log2(E_L/E0): mp.log vs atanh reduction",
            lambda: mp.mpf(TAU)
            * mp.log((1 / (mp.mpf(KB) * 300 * mp.log(2))) / mp.mpf(E0_TEXT))
            / mp.log(2),
            lambda: mp.mpf(TAU)
            * ln_atanh((1 / (mp.mpf(KB) * 300 * mp.log(2))) / mp.mpf(E0_TEXT))
            / (2 * mp.atanh(mp.mpf(1) / 3)),
            tol="1e-88",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval t* [years]",
            lambda ctx: ctx.mpf(TAU)
            * ctx.log(
                (1 / (ctx.mpf(KB) * ctx.mpf(300) * ctx.log(ctx.mpf(2))))
                / ctx.mpf(E0_TEXT)
            )
            / ctx.log(ctx.mpf(2)),
            lambda: mp.mpf(TAU)
            * mp.log((1 / (mp.mpf(KB) * 300 * mp.log(2))) / mp.mpf(E0_TEXT))
            / mp.log(2),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 4) Doubling boundary: E0*2^35 < E_L < E0*2^36; 2^36 vs exp(36 ln2).
    log.add(
        mv.dual_numeric(
            "E0*2^36: exact integer doubling vs exp(36 ln2)",
            lambda: mp.mpf(E0_TEXT) * mp.power(2, 36),
            lambda: mp.mpf(E0_TEXT) * mp.exp(36 * mp.log(2)),
            tol="1e-80",
        )
    )
    with mp.workdps(100):
        e35 = e0 * mp.power(2, 35)
        e36 = e0 * mp.power(2, 36)
        if not (e35 < cap_300 < e36):
            raise mv.VerificationError("ceiling not between E0*2^35 and E0*2^36")
        log.add(
            {
                "kind": "boundary_check",
                "label": "E0*2^35 < E_L(300K) < E0*2^36",
                "e35": mp.nstr(e35, 30),
                "e36": mp.nstr(e36, 30),
                "passed": True,
            }
        )

    # 5) Naive extrapolation at 100 years: E0*2^(100/1.57) exceeds E_L hugely.
    log.add(
        mv.dual_numeric(
            "naive E(100y) = E0*2^(100/1.57): mp.power vs exp(ln2*.../...)",
            lambda: mp.mpf(E0_TEXT) * mp.power(2, mp.mpf(100) / mp.mpf(TAU)),
            lambda: mp.mpf(E0_TEXT)
            * mp.exp(mp.log(2) * mp.mpf(100) / mp.mpf(TAU)),
            tol="1e-65",
        )
    )
    with mp.workdps(100):
        naive_100 = e0 * mp.power(2, mp.mpf(100) / tau)
        naive_ratio = naive_100 / cap_300
        if not (naive_ratio > mp.mpf("1e8")):
            raise mv.VerificationError("naive 100-year extrapolation not far above cap")
        log.add(
            {
                "kind": "extrapolation",
                "label": "naive 100-year efficiency / Landauer ceiling > 1e8",
                "naive_ratio_30dps": mp.nstr(naive_ratio, 30),
                "passed": True,
            }
        )

    # 6) Temperature ordering of the ceiling: E_L(77) > E_L(300) > E_L(1000).
    caps = {}
    with mp.workdps(100):
        for temp in (77, 300, 1000):
            caps[temp] = 1 / (kb * temp * mp.log(2))
        if not (caps[77] > caps[300] > caps[1000] > 0):
            raise mv.VerificationError("ceiling ordering with temperature failed")
        log.add(
            mv.interval_bracket(
                "interval E_L(77K) [ops/J]",
                lambda ctx: 1
                / (ctx.mpf(KB) * ctx.mpf(77) * ctx.log(ctx.mpf(2))),
                lambda: 1 / (mp.mpf(KB) * 77 * mp.log(2)),
                tol="1e-50",
                iv_dps=60,
            )
        )
        log.add(
            {
                "kind": "temperature_ordering",
                "label": "E_L(77K) > E_L(300K) > E_L(1000K)",
                "cap_77": mp.nstr(caps[77], 20),
                "cap_300": mp.nstr(caps[300], 20),
                "cap_1000": mp.nstr(caps[1000], 20),
                "passed": True,
            }
        )

    # 7) Axia f64 bit patterns versus 100-digit references.
    with mp.workdps(100):
        kb = mp.mpf(KB)
        ln2 = mp.log(2)
        e0 = mp.mpf(E0_TEXT)
        cap = 1 / (kb * 300 * ln2)
        refs = {
            "e_land_300": kb * 300 * ln2,
            "cap_300": cap,
            "t_cross": mp.mpf(TAU) * mp.log(cap / e0) / ln2,
            "e36": e0 * mp.power(2, 36),
            "e64": e0 * mp.power(2, 64),
            "ratio64": e0 * mp.power(2, 64) / cap,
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
                "E_L_300_ops_per_J": mp.nstr(cap, 30),
                "E_L_77_ops_per_J": mp.nstr(1 / (kb * 77 * ln2), 30),
                "E_L_1000_ops_per_J": mp.nstr(1 / (kb * 1000 * ln2), 30),
                "n_star": mp.nstr(mp.log(cap / e0) / ln2, 30),
                "t_star_years": mp.nstr(mp.mpf(TAU) * mp.log(cap / e0) / ln2, 30),
                "naive_100y_ratio": mp.nstr(
                    e0 * mp.power(2, mp.mpf(100) / mp.mpf(TAU)) / cap, 30
                ),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
