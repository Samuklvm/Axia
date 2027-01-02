#!/usr/bin/env python3
"""B-0005 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for Shannon entropy,
plus exact check of the f64 bit patterns emitted by the real Axia programs.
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
    "ln2": 4604418534313441775,
    "h_dyadic": 4610560118520545280,
    "kraft": 4607182418800017408,
    "fixed_len": 4611686018427387904,
    "gap_fixed": 4598175219545276416,
    "h_09": 4602120293440014284,
    "gap_single": 4602958082038963226,
    "h2": 4606623893067384780,
    "l2_huff": 4608488462691954852,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def h_bin09_log():
    return -(
        mp.mpf("0.9") * mp.log(mp.mpf("0.9"))
        + mp.mpf("0.1") * mp.log(mp.mpf("0.1"))
    ) / mp.log(2)


def h_bin09_atanh():
    # ln(0.9) = 2 atanh(-1/19); ln(0.1) = -ln(10) = -2 atanh(9/11);
    # ln(2) = 2 atanh(1/3).
    l09 = 2 * mp.atanh(-mp.mpf(1) / mp.mpf(19))
    l01 = -2 * mp.atanh(mp.mpf(9) / mp.mpf(11))
    l2 = 2 * mp.atanh(mp.mpf(1) / mp.mpf(3))
    return -(mp.mpf("0.9") * l09 + mp.mpf("0.1") * l01) / l2


def main():
    log = mv.EvidenceLog("B-0005:L3_numeric")
    with mp.workdps(100):
        h_pos = []
        for p, l in (("0.5", 1), ("0.25", 2), ("0.125", 3), ("0.125", 3)):
            h_pos.append(-mp.mpf(p) * mp.log(mp.mpf(p)) / mp.log(2))
        h_dy_log = sum(h_pos)
        h_dy_exact = mp.mpf(7) / 4
        kraft = mp.mpf(1) / 2 + mp.mpf(1) / 4 + mp.mpf(1) / 8 + mp.mpf(1) / 8
        fixed = mp.mpf(2)
        gap_fixed = fixed - h_dy_exact
        h09 = h_bin09_log()
        h2 = 2 * h09
        l2_huff = mp.mpf("0.81") * 1 + mp.mpf("0.09") * 2 + mp.mpf("0.09") * 3 + mp.mpf("0.01") * 3
        gap_single = 1 - h09

    # 1) Dyadic entropy two paths: logs vs exact rational exponents.
    log.add(
        mv.dual_numeric(
            "H_dyadic: -sum p log2 p vs sum p*l exact",
            lambda: sum(
                -mp.mpf(p) * mp.log(mp.mpf(p)) / mp.log(2)
                for p in ("0.5", "0.25", "0.125", "0.125")
            ),
            lambda: mp.mpf(7) / 4,
            tol="1e-80",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval H_dyadic [bits]",
            lambda ctx: -(
                ctx.mpf("0.5") * ctx.log(ctx.mpf("0.5"))
                + ctx.mpf("0.25") * ctx.log(ctx.mpf("0.25"))
                + ctx.mpf("0.125") * ctx.log(ctx.mpf("0.125"))
                + ctx.mpf("0.125") * ctx.log(ctx.mpf("0.125"))
            )
            / ctx.log(2),
            lambda: mp.mpf(7) / 4,
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 2) Biased binary entropy H(0.9): mp.log vs atanh reduction.
    log.add(
        mv.dual_numeric(
            "H(0.9): mp.log vs atanh series",
            h_bin09_log,
            h_bin09_atanh,
            tol="1e-85",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval H(0.9) [bits]",
            lambda ctx: -(
                ctx.mpf("0.9") * ctx.log(ctx.mpf("0.9"))
                + ctx.mpf("0.1") * ctx.log(ctx.mpf("0.1"))
            )
            / ctx.log(2),
            lambda: h_bin09_log(),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 3) Exact identities/inequalities of both scenes.
    with mp.workdps(100):
        checks = [
            ("H_dyadic = 7/4", abs(h_dy_log - h_dy_exact) < mp.mpf("1e-80")),
            ("Kraft dyadic = 1", abs(kraft - 1) < mp.mpf("1e-90")),
            ("L dyadic = H = 7/4", abs(h_dy_exact - mp.mpf("1.75")) == 0),
            ("fixed gap = 1/4", abs(gap_fixed - mp.mpf("0.25")) == 0),
            ("0 < H(0.9) < 1", 0 < h09 < 1),
            ("H(0.9) < 1 < 2", h09 < 1),
            ("single-symbol gap = 1 - H > 0", gap_single > 0),
            ("gap_single approx 0.5310044", abs(gap_single - mp.mpf("0.5310044064107188")) < mp.mpf("1e-15")),
            ("2H(0.9) = 0.937991187...", abs(h2 - mp.mpf("0.9379911871785624")) < mp.mpf("1e-15")),
            ("block-2 Huffman L2 = 1.29", abs(l2_huff - mp.mpf("1.29")) < mp.mpf("1e-90")),
            ("H^2 <= L2", h2 <= l2_huff),
            ("L2 < H^2 + 1", l2_huff < h2 + 1),
            ("L2/2 = 0.645 bits/symbol", abs(l2_huff / 2 - mp.mpf("0.645")) < mp.mpf("1e-90")),
            ("L2/2 >= H(0.9)", l2_huff / 2 >= h09),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"scene check failed: {label}")
        log.add(
            {
                "kind": "exact_scene_checks",
                "label": "14 exact scene identities/inequalities",
                "passed": True,
            }
        )

        # 4) Axia f64 bit patterns versus 100-digit references.
        refs = {
            "ln2": mp.log(2),
            "h_dyadic": h_dy_exact,
            "kraft": mp.mpf(1),
            "fixed_len": mp.mpf(2),
            "gap_fixed": mp.mpf("0.25"),
            "h_09": h_bin09_log(),
            "gap_single": gap_single,
            "h2": h2,
            "l2_huff": mp.mpf("1.29"),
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
                "H_dyadic_bits": mp.nstr(h_dy_exact, 30),
                "H_0_9_bits": mp.nstr(h_bin09_log(), 30),
                "gap_single_symbol_bits": mp.nstr(gap_single, 30),
                "H_block2_bits": mp.nstr(h2, 30),
                "L2_huffman_bits": mp.nstr(l2_huff, 30),
                "rate_block2_bits_per_symbol": mp.nstr(l2_huff / 2, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
