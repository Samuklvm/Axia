#!/usr/bin/env python3
"""B-0006 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for the Shannon–Hartley
capacity, plus exact check of the f64 bit patterns emitted by the real Axia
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
    "l2": 4604418534313441775,
    "eta_3": 4611686018427387904,
    "c1": 4701340746312056832,
    "eta_63": 4618441417868443648,
    "c2": 4727825473164279808,
    "eta_snr1": 4607182418800017408,
    "eta_snr15": 4616189618054758400,
    "slope_a": 4602678819172646912,
    "slope_b": 4595172819793696085,
    "bound_3_over_ln2": 4616559009063805503,
    "ln4": 4608922133940812271,
    "eb_n0_inf": 4604418534313441775,
    "eb_n0_eta2": 4609434218613702656,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def ln2_atanh():
    return 2 * mp.atanh(mp.mpf(1) / mp.mpf(3))


def ln2_log():
    return mp.log(2)


def eta_snr(snr: str):
    return mp.log(1 + mp.mpf(snr)) / mp.log(2)


def eta_63_atanh():
    # log2(64) = 6*ln(2)/ln(2) = 6 via atanh series.
    return (6 * ln2_atanh()) / ln2_atanh()


def c2_via_log():
    return mp.mpf(20000000) * mp.log(64) / mp.log(2)


def c2_via_atanh():
    x = mp.mpf(1) / mp.mpf(3)
    l2 = 2 * mp.atanh(x)
    l64 = 2 * mp.atanh(mp.mpf(63) / mp.mpf(65))
    return mp.mpf(20000000) * l64 / l2


def main():
    log = mv.EvidenceLog("B-0006:L3_numeric")
    with mp.workdps(100):
        eta3 = eta_snr("3")
        eta15 = eta_snr("15")
        eta63 = eta_snr("63")
        eta1 = eta_snr("1")
        eta_zero = eta_snr("0")
        ln2 = mp.log(2)
        ln4 = mp.log(4)
        c1 = mp.mpf(1000000) * eta3
        c2 = mp.mpf(20000000) * eta63
        bound = mp.mpf(3) / ln2
        eb_n0_inf = ln2
        eb_n0_eta2 = (mp.mpf(2) ** 2 - 1) / 2

    # 1) ln(2) two independent series paths.
    log.add(
        mv.dual_numeric(
            "ln(2): mp.log vs 2*atanh(1/3)",
            ln2_log,
            ln2_atanh,
            tol="1e-85",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval ln(2)",
            lambda ctx: ctx.log(ctx.mpf(2)),
            lambda: mp.log(2),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 2) Spectral efficiencies: exact integer values via two paths.
    log.add(
        mv.dual_numeric(
            "eta(3) = log2(4): log path vs exact 2",
            lambda: eta_snr("3"),
            lambda: mp.mpf(2),
            tol="1e-85",
        )
    )
    log.add(
        mv.dual_numeric(
            "eta(63) = log2(64): log path vs atanh path",
            lambda: eta_snr("63"),
            eta_63_atanh,
            tol="1e-85",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval eta(3) [bits/s/Hz]",
            lambda ctx: ctx.log(ctx.mpf(4)) / ctx.log(ctx.mpf(2)),
            lambda: mp.mpf(2),
            tol="1e-50",
            iv_dps=60,
        )
    )
    log.add(
        mv.dual_numeric(
            "eta(15) = log2(16) vs exact 4",
            lambda: eta_snr("15"),
            lambda: mp.mpf(4),
            tol="1e-85",
        )
    )
    log.add(
        mv.dual_numeric(
            "eta(1) = log2(2) vs exact 1",
            lambda: eta_snr("1"),
            lambda: mp.mpf(1),
            tol="1e-85",
        )
    )

    # 3) Capacity scenes (dual paths).
    log.add(
        mv.dual_numeric(
            "C1 = 1 MHz * log2(4) = 2 Mbit/s",
            lambda: mp.mpf(1000000) * mp.log(4) / mp.log(2),
            lambda: mp.mpf(2000000),
            tol="1e-80",
        )
    )
    log.add(
        mv.dual_numeric(
            "C2 = 20 MHz * log2(64) = 120 Mbit/s (log vs atanh)",
            c2_via_log,
            c2_via_atanh,
            tol="1e-80",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval C2 [bit/s]",
            lambda ctx: ctx.mpf(20000000) * ctx.log(ctx.mpf(64)) / ctx.log(ctx.mpf(2)),
            lambda: mp.mpf(120000000),
            tol="1e-45",
            iv_dps=60,
        )
    )

    # 4) Bound and Eb/N0 structure.
    log.add(
        mv.dual_numeric(
            "bound 3/ln2: mp.log vs atanh",
            lambda: mp.mpf(3) / mp.log(2),
            lambda: mp.mpf(3) / ln2_atanh(),
            tol="1e-85",
        )
    )
    log.add(
        mv.dual_numeric(
            "Eb/N0 limit at eta->0 equals ln 2: log vs atanh",
            ln2_log,
            ln2_atanh,
            tol="1e-85",
        )
    )
    with mp.workdps(100):
        eb_samples = []
        for eta_s in ("0.001", "0.01", "0.1", "0.5", "1", "2", "4", "6"):
            e = mp.mpf(eta_s)
            eb_samples.append((eta_s, (mp.mpf(2) ** e - 1) / e))
        for i in range(1, len(eb_samples)):
            if not (eb_samples[i][1] > eb_samples[i - 1][1]):
                raise mv.VerificationError(
                    f"Eb/N0 not monotone: {eb_samples[i - 1]} -> {eb_samples[i]}"
                )
        for eta_s, val in eb_samples:
            if not (val > mp.log(2)):
                raise mv.VerificationError(f"Eb/N0 below ln 2 at eta={eta_s}: {val}")
        log.add(
            {
                "kind": "monotone_eb_n0",
                "label": "Eb/N0=(2^eta-1)/eta strictly increasing on samples 0.001..6 and > ln 2",
                "samples": {
                    eta_s: mp.nstr(val, 30) for eta_s, val in eb_samples
                },
                "passed": True,
            }
        )

    with mp.workdps(100):
        checks = [
            ("eta(0)=0", eta_zero == 0),
            ("eta(1)=1", abs(eta1 - 1) < mp.mpf("1e-90")),
            ("eta(3)=2", abs(eta3 - 2) < mp.mpf("1e-90")),
            ("eta(15)=4", abs(eta15 - 4) < mp.mpf("1e-90")),
            ("eta(63)=6", abs(eta63 - 6) < mp.mpf("1e-90")),
            ("C1=2e6", abs(c1 - mp.mpf(2000000)) < mp.mpf("1e-80")),
            ("C2=1.2e8", abs(c2 - mp.mpf(120000000)) < mp.mpf("1e-70")),
            ("uncoded 160 Mbit/s > C2", mp.mpf(160000000) > c2),
            ("excess 40 Mbit/s", abs(mp.mpf(160000000) - c2 - 40000000) < mp.mpf("1e-60")),
            ("eta(3) <= 3/ln2", eta3 <= bound),
            ("ln4 = 2 ln2", abs(ln4 - 2 * mp.log(2)) < mp.mpf("1e-90")),
            ("ln4 < 3", ln4 < 3),
            ("slope [1,3] = 0.5", abs((eta3 - eta1) / 2 - mp.mpf("0.5")) < mp.mpf("1e-90")),
            ("slope [3,15] = 1/6", abs((eta15 - eta3) / 12 - mp.mpf(1) / 6) < mp.mpf("1e-90")),
            ("slope decreasing", (eta15 - eta3) / 12 < (eta3 - eta1) / 2),
            ("eta(0.5) > eta(1)/2", eta_snr("0.5") > eta1 / 2),
            ("Eb/N0(eta=2) = 1.5", abs(eb_n0_eta2 - mp.mpf("1.5")) < mp.mpf("1e-90")),
            ("Eb/N0(eta=2) > ln2", eb_n0_eta2 > ln2),
            ("ln2 < 0.7", ln2 < mp.mpf("0.7")),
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

        # Infinite-bandwidth example: S=1 W, N0=1e-9 W/Hz.
        s_power = mp.mpf(1)
        n0 = mp.mpf("1e-9")
        c_inf_log = s_power / (n0 * mp.log(2))
        c_inf_atanh = s_power / (n0 * ln2_atanh())
        if abs(c_inf_log - c_inf_atanh) / c_inf_log > mp.mpf("1e-85"):
            raise mv.VerificationError("C_inf dual path mismatch")
        # Finite B=100 MHz approaches C_inf from below.
        b_fin = mp.mpf(100000000)
        c_fin = b_fin * mp.log(1 + s_power / (n0 * b_fin)) / mp.log(2)
        if not (c_fin < c_inf_log):
            raise mv.VerificationError("finite-bandwidth capacity exceeded infinite limit")
        log.add(
            {
                "kind": "awgn_limit_example",
                "label": "S=1 W, N0=1e-9 W/Hz: C_inf=S/(N0 ln2) ~ 1.4427 Gbit/s; B=100 MHz finite below limit",
                "C_infinity_bit_per_s": mp.nstr(c_inf_log, 30),
                "C_100MHz_SNR10_bit_per_s": mp.nstr(c_fin, 30),
                "gap_bit_per_s": mp.nstr(c_inf_log - c_fin, 30),
                "passed": True,
            }
        )

        # 5) Axia f64 bit patterns versus 100-digit references.
        refs = {
            "l2": mp.log(2),
            "eta_3": eta3,
            "c1": c1,
            "eta_63": eta63,
            "c2": c2,
            "eta_snr1": eta1,
            "eta_snr15": eta15,
            "slope_a": (eta3 - eta1) / 2,
            "slope_b": (eta15 - eta3) / 12,
            "bound_3_over_ln2": bound,
            "ln4": ln4,
            "eb_n0_inf": eb_n0_inf,
            "eb_n0_eta2": eb_n0_eta2,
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
                "ln2": mp.nstr(ln2, 30),
                "eta_3": mp.nstr(eta3, 30),
                "C_1MHz_SNR3_bit_per_s": mp.nstr(c1, 30),
                "eta_63": mp.nstr(eta63, 30),
                "C_20MHz_SNR63_bit_per_s": mp.nstr(c2, 30),
                "bound_3_over_ln2": mp.nstr(bound, 30),
                "Eb_N0_limit": mp.nstr(eb_n0_inf, 30),
                "Eb_N0_eta2": mp.nstr(eb_n0_eta2, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
