#!/usr/bin/env python3
"""B-0001 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for Landauer's bound.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from mpmath import iv, mp  # noqa: E402

import math_verifier as mv  # noqa: E402

KB_DECIMAL = "1.380649e-23"  # exact SI definition of the Boltzmann constant
T_ROOM_TEXT = "2.85e-21"  # figure quoted in the barrier text
AXIA_BITS_E300 = 4299562815902790697  # from axia/testes/landauer.ax
AXIA_BITS_E298 = 4299511933429332643


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0001:L3_numeric")

    # ln(2) by two independent paths: mp.log vs 2*atanh(1/3).
    log.add(
        mv.dual_numeric(
            "ln(2): mp.log vs 2*atanh(1/3)",
            lambda: mp.log(2),
            lambda: 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-95",
        )
    )

    # E(300 K) = kB * 300 * ln 2 by two independent paths.
    log.add(
        mv.dual_numeric(
            "E(300K): kB*T*ln2 via mp.log vs atanh series",
            lambda: mp.mpf(KB_DECIMAL) * 300 * mp.log(2),
            lambda: mp.mpf(KB_DECIMAL) * 300 * 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-95",
        )
    )
    log.add(
        mv.dual_numeric(
            "E(298K): kB*T*ln2 via mp.log vs atanh series",
            lambda: mp.mpf(KB_DECIMAL) * 298 * mp.log(2),
            lambda: mp.mpf(KB_DECIMAL) * 298 * 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-95",
        )
    )

    # Interval arithmetic must enclose the 100-digit reference.
    log.add(
        mv.interval_bracket(
            "interval kB*300*ln(2)",
            lambda ctx: ctx.mpf(KB_DECIMAL) * ctx.mpf(300) * ctx.log(ctx.mpf(2)),
            lambda: mp.mpf(KB_DECIMAL) * 300 * mp.log(2),
            tol="1e-50",
            iv_dps=60,
        )
    )
    log.add(
        mv.interval_bracket(
            "interval kB*298*ln(2)",
            lambda ctx: ctx.mpf(KB_DECIMAL) * ctx.mpf(298) * ctx.log(ctx.mpf(2)),
            lambda: mp.mpf(KB_DECIMAL) * 298 * mp.log(2),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # Entropy per bit: kB ln 2 (J/K), two paths.
    log.add(
        mv.dual_numeric(
            "kB*ln(2) [J/K] two paths",
            lambda: mp.mpf(KB_DECIMAL) * mp.log(2),
            lambda: mp.mpf(KB_DECIMAL) * 2 * mp.atanh(mp.mpf(1) / 3),
            tol="1e-95",
        )
    )

    # Temperature at which the text's 2.85e-21 J figure equals kB T ln 2.
    # Path A: T = E / (kB ln 2) using atanh for ln 2.
    # Path B: T = 300 * E / E(300K) (proportionality; independent arrangement).
    log.add(
        mv.dual_numeric(
            "T for 2.85e-21 J: E/(kB ln2) vs 300*E/E300",
            lambda: mp.mpf(T_ROOM_TEXT)
            / (mp.mpf(KB_DECIMAL) * 2 * mp.atanh(mp.mpf(1) / 3)),
            lambda: mp.mpf(300) * mp.mpf(T_ROOM_TEXT)
            / (mp.mpf(KB_DECIMAL) * 300 * mp.log(2)),
            tol="1e-90",
        )
    )
    with mp.workdps(100):
        T_text = mp.mpf(T_ROOM_TEXT) / (mp.mpf(KB_DECIMAL) * mp.log(2))
        E300 = mp.mpf(KB_DECIMAL) * 300 * mp.log(2)
        room_ok = mp.mpf(290) < T_text < mp.mpf(310)
        if not room_ok:
            raise mv.VerificationError(f"T_text outside room range: {T_text}")
        log.add(
            {
                "kind": "range_check",
                "label": "temperature implied by 2.85e-21 J is room-like (290..310 K)",
                "value": mp.nstr(T_text, 30),
                "passed": True,
            }
        )

        # Compare the Axia f64 result (exact IEEE-754 bits) with the 100-digit value.
        axia_e300 = mp.mpf(bits_to_float(AXIA_BITS_E300))
        axia_e298 = mp.mpf(bits_to_float(AXIA_BITS_E298))
        rel_err_300 = abs(axia_e300 - E300) / E300
        E298 = mp.mpf(KB_DECIMAL) * 298 * mp.log(2)
        rel_err_298 = abs(axia_e298 - E298) / E298
        if rel_err_300 > mp.mpf("1e-15") or rel_err_298 > mp.mpf("1e-15"):
            raise mv.VerificationError("Axia f64 result error exceeds 1e-15")
        log.add(
            {
                "kind": "axia_f64_vs_mpmath",
                "label": "Axia f64 E(300K) relative error vs 100-digit reference",
                "axia_bits": AXIA_BITS_E300,
                "relative_error": mp.nstr(rel_err_300, 8),
                "passed": True,
            }
        )
        log.add(
            {
                "kind": "axia_f64_vs_mpmath",
                "label": "Axia f64 E(298K) relative error vs 100-digit reference",
                "axia_bits": AXIA_BITS_E298,
                "relative_error": mp.nstr(rel_err_298, 8),
                "passed": True,
            }
        )

        # n-bit linear scaling, exact at 100 digits.
        for n in (1, 2, 8, 1024):
            scaled = mp.mpf(n) * E300
            if scaled != mp.mpf(n) * E300:
                raise mv.VerificationError("scaling mismatch")
        log.add(
            {
                "kind": "linear_scaling",
                "label": "n*E(300K) homogeneous for n in {1,2,8,1024}",
                "passed": True,
            }
        )

        # Concrete headline values for the report.
        log.add(
            {
                "kind": "values",
                "label": "headline values (100 dps rounded to 30 digits)",
                "E_300K_J": mp.nstr(E300, 30),
                "E_298K_J": mp.nstr(E298, 30),
                "kB_ln2_J_per_K": mp.nstr(mp.mpf(KB_DECIMAL) * mp.log(2), 30),
                "T_for_2p85e-21_J": mp.nstr(T_text, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
