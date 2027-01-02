#!/usr/bin/env python3
"""B-0004 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for the thermal barrier
(Dark Silicon), plus exact check of the f64 bit patterns emitted by the real
Axia programs.

Illustrative scene: A=1 cm^2, R_th_area=0.5 cm^2*K/W, T_amb=298.15 K,
T_jmax=373.15 K, P_core=2.5 W, N=100 cores, C_th=1 J/K.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from mpmath import mp  # noqa: E402

import math_verifier as mv  # noqa: E402

T_AMB = "298.15"
T_JMAX = "373.15"
R_AREA = "0.5"
A = "1"
P_CORE = "2.5"
N_CORES = 100
C_TH = "1"

AXIA_BITS = {
    "delta_t": 4634978072750194688,
    "q_max": 4639481672377565184,
    "p_all": 4643000109586448384,
    "t_j_all": 4646151749716305510,
    "f_ativa": 4603579539098121011,
    "f_escura": 4600877379321698714,
    "t_j_60": 4645272140414084710,
    "t_star": 4601924833115168887,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0004:L3_numeric")
    with mp.workdps(100):
        t_amb = mp.mpf(T_AMB)
        t_jmax = mp.mpf(T_JMAX)
        r_area = mp.mpf(R_AREA)
        area = mp.mpf(A)
        p_core = mp.mpf(P_CORE)
        n_total = mp.mpf(N_CORES)
        c_th = mp.mpf(C_TH)
        d_t = t_jmax - t_amb
        q_max = d_t / r_area
        p_max = q_max * area
        p_all = n_total * p_core
        r_th = r_area / area
        t_j_all = t_amb + p_all * r_th
        f_ativa = p_max / p_all
        f_dark = 1 - f_ativa
        n_max = int(mp.floor(p_max / p_core))
        t_j_60 = t_amb + n_max * p_core * r_th
        tau = r_th * c_th
        t_star = tau * mp.log(mp.mpf("2.5"))

    # 1) Heat flux ceiling q_max = dT / R_area by two paths.
    log.add(
        mv.dual_numeric(
            "q_max = (373.15-298.15)/0.5: direct vs 2*dT",
            lambda: (mp.mpf(T_JMAX) - mp.mpf(T_AMB)) / mp.mpf(R_AREA),
            lambda: 2 * (mp.mpf(T_JMAX) - mp.mpf(T_AMB)) / mp.mpf(A),
            tol="1e-90",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval q_max [W/cm^2]",
            lambda ctx: (ctx.mpf(T_JMAX) - ctx.mpf(T_AMB)) / ctx.mpf(R_AREA),
            lambda: (mp.mpf(T_JMAX) - mp.mpf(T_AMB)) / mp.mpf(R_AREA),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 2) P_max = q_max*A = dT/R_th by two paths.
    log.add(
        mv.dual_numeric(
            "P_max: q_max*A vs dT*A/R_area",
            lambda: ((mp.mpf(T_JMAX) - mp.mpf(T_AMB)) / mp.mpf(R_AREA)) * mp.mpf(A),
            lambda: ((mp.mpf(T_JMAX) - mp.mpf(T_AMB)) * mp.mpf(A)) / mp.mpf(R_AREA),
            tol="1e-90",
        )
    )

    # 3) Active and dark fractions by two paths.
    log.add(
        mv.dual_numeric(
            "f_ativa = P_max/P_all: direct vs dT*A/(R_area*N*P_core)",
            lambda: (((mp.mpf(T_JMAX) - mp.mpf(T_AMB)) / mp.mpf(R_AREA)) * mp.mpf(A))
            / (mp.mpf(N_CORES) * mp.mpf(P_CORE)),
            lambda: ((mp.mpf(T_JMAX) - mp.mpf(T_AMB)) * mp.mpf(A))
            / (mp.mpf(R_AREA) * mp.mpf(N_CORES) * mp.mpf(P_CORE)),
            tol="1e-90",
        )
    )
    log.add(
        mv.dual_numeric(
            "f_dark = 1 - f_ativa vs (P_all-P_max)/P_all",
            lambda: 1 - (mp.mpf("150") / mp.mpf("250")),
            lambda: (mp.mpf("250") - mp.mpf("150")) / mp.mpf("250"),
            tol="1e-90",
        )
    )

    # 4) Transient crossing time t* = tau*ln(2.5), two paths + interval.
    log.add(
        mv.dual_numeric(
            "t* = 0.5*ln(2.5): mp.log vs 0.5*2*atanh(3/7)",
            lambda: mp.mpf("0.5") * mp.log(mp.mpf("2.5")),
            lambda: mp.mpf("0.5") * 2 * mp.atanh(mp.mpf(3) / mp.mpf(7)),
            tol="1e-90",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval t* [s]",
            lambda ctx: ctx.mpf("0.5") * ctx.log(ctx.mpf("2.5")),
            lambda: mp.mpf("0.5") * mp.log(mp.mpf("2.5")),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 5) Exact rational identities and inequalities of the scene.
    with mp.workdps(100):
        checks = [
            ("delta T = 75 K", abs(d_t - 75) < mp.mpf("1e-90")),
            ("q_max = 150 W/cm^2", abs(q_max - 150) < mp.mpf("1e-90")),
            ("P_max = 150 W", abs(p_max - 150) < mp.mpf("1e-90")),
            ("P_all = 250 W", abs(p_all - 250) < mp.mpf("1e-90")),
            ("P_all > P_max (100 W over budget)", p_all > p_max),
            ("T_j(all-on) = 423.15 K", abs(t_j_all - mp.mpf("423.15")) < mp.mpf("1e-90")),
            ("T_j(all-on) > T_jmax (50 K over)", t_j_all > t_jmax),
            ("f_ativa = 0.6", abs(f_ativa - mp.mpf("0.6")) < mp.mpf("1e-90")),
            ("f_dark = 0.4", abs(f_dark - mp.mpf("0.4")) < mp.mpf("1e-90")),
            ("0 < f_ativa < 1", 0 < f_ativa < 1),
            ("0 < f_dark < 1", 0 < f_dark < 1),
            ("f_ativa + f_dark = 1", abs(f_ativa + f_dark - 1) < mp.mpf("1e-90")),
            ("N_max = 60", n_max == 60),
            ("60 cores fit budget", 60 * p_core <= p_max),
            ("61 cores exceed budget", 61 * p_core > p_max),
            ("T_j(60) = 373.15 K", abs(t_j_60 - t_jmax) < mp.mpf("1e-90")),
            ("tau = 0.5 s", abs(tau - mp.mpf("0.5")) < mp.mpf("1e-90")),
            ("t* < 1 s", 0 < t_star < 1),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"scene check failed: {label}")
        log.add(
            {
                "kind": "exact_scene_checks",
                "label": "18 exact scene identities/inequalities",
                "passed": True,
            }
        )
        # Transient verification at t*: T(t*) = T_jmax exactly by construction.
        t_at_star = t_amb + p_all * r_th * (1 - mp.exp(-t_star / tau))
        if abs(t_at_star - t_jmax) > mp.mpf("1e-90"):
            raise mv.VerificationError("transient T(t*) != T_jmax")
        if not (t_amb < t_at_star <= t_j_all):
            raise mv.VerificationError("transient ordering failed")
        log.add(
            {
                "kind": "transient_crossing",
                "label": "T(t*) = 373.15 K with all-on power; T(0)=298.15 < T(t*) < T_eq=423.15",
                "t_star_30dps": mp.nstr(t_star, 30),
                "passed": True,
            }
        )

        # 6) Axia f64 bit patterns versus 100-digit references.
        refs = {
            "delta_t": d_t,
            "q_max": q_max,
            "p_all": p_all,
            "t_j_all": t_j_all,
            "f_ativa": f_ativa,
            "f_escura": f_dark,
            "t_j_60": t_j_60,
            "t_star": t_star,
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
                "delta_T_K": mp.nstr(d_t, 30),
                "q_max_W_per_cm2": mp.nstr(q_max, 30),
                "P_max_W": mp.nstr(p_max, 30),
                "P_all_W": mp.nstr(p_all, 30),
                "T_j_all_on_K": mp.nstr(t_j_all, 30),
                "f_ativa": mp.nstr(f_ativa, 30),
                "f_dark": mp.nstr(f_dark, 30),
                "N_max": n_max,
                "t_star_s": mp.nstr(t_star, 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
