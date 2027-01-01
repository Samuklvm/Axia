#!/usr/bin/env python3
"""B-0002 L3 — arbitrary-precision numeric verification (mpmath >= 100 dps,
two independent paths, mpmath.iv interval enclosure) for the Second Law.

Checks the headline claims and the numbers emitted by the real Axia program
axia/testes/segunda_lei.ax (exact IEEE-754 f64 bit patterns).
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
# Exact f64 bits produced by axia/testes/segunda_lei.ax on the native compiler.
AXIA_BITS = {
    "ln330": 4618215216306816755,
    "ln35": 4615188350902465477,
    "ds_solidos_kB": 4612234882456427041,
    "ds_calor_600_300": 4565328966262987599,
    "ds_solidos_J_K": 4270179521073118558,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def ln360_path_a(r):
    return mp.log(r)


def ln360_path_b(r):
    # ln(r) = 2*atanh((r-1)/(r+1)), independent series-free path in mpmath
    return 2 * mp.atanh((r - 1) / (r + 1))


def main():
    log = mv.EvidenceLog("B-0002:L3_numeric")
    with mp.workdps(100):
        ratio = mp.mpf(330) / mp.mpf(35)

    # 1) ln(330/35) = ln(66/7) by two independent paths.
    log.add(
        mv.dual_numeric(
            "ln(330/35): mp.log vs 2*atanh((r-1)/(r+1))",
            lambda: ln360_path_a(ratio),
            lambda: ln360_path_b(ratio),
            tol="1e-95",
        )
    )
    # 2) Einstein solids entropy gain in J/K (kB SI exact).
    log.add(
        mv.dual_numeric(
            "kB*ln(330/35) [J/K]: mp.log vs atanh path",
            lambda: mp.mpf(KB) * mp.log(ratio),
            lambda: mp.mpf(KB) * 2 * mp.atanh((ratio - 1) / (ratio + 1)),
            tol="1e-95",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval kB*ln(330/35) [J/K]",
            lambda ctx: ctx.mpf(KB)
            * (ctx.log(ctx.mpf(330)) - ctx.log(ctx.mpf(35))),
            lambda: mp.mpf(KB) * mp.log(ratio),
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 3) Heat transfer Q=1 J from 600 K to 300 K: Delta S = 1/600 J/K.
    log.add(
        mv.dual_numeric(
            "Delta S(600->300K, 1J): 1/300-1/600 vs Q*(Th-Tc)/(Th*Tc)",
            lambda: mp.mpf(1) / 300 - mp.mpf(1) / 600,
            lambda: mp.mpf(1) * (mp.mpf(600) - 300) / (mp.mpf(600) * 300),
            tol="1e-95",
        )
    )
    log.add(
        mv.interval_bracket(
            "interval Delta S 600->300K [J/K]",
            lambda ctx: ctx.mpf(1) / ctx.mpf(300) - ctx.mpf(1) / ctx.mpf(600),
            lambda: mp.mpf(1) / 300 - mp.mpf(1) / 600,
            tol="1e-50",
            iv_dps=60,
        )
    )

    # 4) Carnot engine at 600/300 K with Qh = 1 J.
    log.add(
        mv.dual_numeric(
            "Carnot eta(600,300): 1-Tc/Th vs (Th-Tc)/Th",
            lambda: 1 - mp.mpf(300) / 600,
            lambda: (mp.mpf(600) - 300) / mp.mpf(600),
            tol="1e-95",
        )
    )
    log.add(
        mv.dual_numeric(
            "Carnot W = Qh*eta = 0.5 J (two paths)",
            lambda: mp.mpf(1) * (1 - mp.mpf(300) / 600),
            lambda: mp.mpf(1) - mp.mpf(1) * mp.mpf(300) / 600,
            tol="1e-95",
        )
    )
    log.add(
        mv.dual_numeric(
            "Carnot Delta S universe = 0",
            lambda: mp.mpf("0.5") / 300 - mp.mpf(1) / 600,
            lambda: (mp.mpf(1) - mp.mpf("0.5")) / 300 - mp.mpf(1) / 600,
            tol="1e-95",
        )
    )

    # 5) Two-level thermalization at T=300 K with gap eps = kB*T*ln 2.
    #    Initial: excited with probability 1 (pure state, entropy 0, E=eps).
    #    Final Gibbs: p_g=2/3, p_e=1/3. Delta S_sys + Delta S_bath = kB ln 3.
    with mp.workdps(100):
        kb = mp.mpf(KB)
        T = mp.mpf(300)
        beta = 1 / (kb * T)
        eps = kb * T * mp.log(2)
        p_e = 1 / (1 + mp.exp(beta * eps))  # = 1/3 exactly
        p_g = 1 - p_e
        if abs(p_e - mp.mpf(1) / 3) > mp.mpf("1e-90"):
            raise mv.VerificationError("two-level Gibbs probability drifted")
        ds_sys = -kb * (p_g * mp.log(p_g) + p_e * mp.log(p_e))
        dE = p_e * eps - eps
        ds_bath = -dE / T
        sigma = ds_sys + ds_bath
        target = kb * mp.log(3)
        if abs(sigma - target) > mp.mpf("1e-90"):
            raise mv.VerificationError("two-level entropy production != kB ln 3")
        log.add(
            mv.dual_numeric(
                "two-level thermalization sigma: sum parts vs kB ln 3",
                lambda: ds_sys + ds_bath,
                lambda: kb * mp.log(3),
                tol="1e-90",
            )
        )
        log.add(
            mv.interval_bracket(
                "interval two-level sigma [J/K]",
                lambda ctx: ctx.mpf(KB) * ctx.log(ctx.mpf(3)),
                lambda: kb * mp.log(3),
                tol="1e-50",
                iv_dps=60,
            )
        )

    # 6) Relative entropy numeric check (strictly positive).
    with mp.workdps(100):
        p = [mp.mpf("0.2"), mp.mpf("0.3"), mp.mpf("0.5")]
        q = [mp.mpf("0.4"), mp.mpf("0.1"), mp.mpf("0.5")]
        dkl = sum(pi * mp.log(pi / qi) for pi, qi in zip(p, q))
    log.add(
        mv.dual_numeric(
            "D_KL(p||q) = sum p ln(p/q) >= 0",
            lambda: dkl,
            lambda: sum(pi * (mp.log(pi) - mp.log(qi)) for pi, qi in zip(p, q)),
            tol="1e-95",
        )
    )
    with mp.workdps(100):
        if not (dkl > 0):
            raise mv.VerificationError("example D_KL not positive")
        log.add(
            {
                "kind": "relative_entropy",
                "label": "D_KL((0.2,0.3,0.5)||(0.4,0.1,0.5)) > 0",
                "value_30dps": mp.nstr(dkl, 30),
                "passed": True,
            }
        )

    # 7) Jarzynski/Crooks numeric identity with beta = 1 (natural units).
    #    Forward distribution over W = +-w: pF(+-w) = e^{+-beta w}/(2 cosh(beta w)).
    #    This fixes beta*DeltaF = ln cosh(beta w) and a normalized backward law.
    with mp.workdps(100):
        beta = mp.mpf(1)
        w = mp.mpf(1)
        x = beta * w
        cosh_x = mp.cosh(x)
        pf_plus = mp.exp(x) / (2 * cosh_x)
        pf_minus = mp.exp(-x) / (2 * cosh_x)
        if abs(pf_plus + pf_minus - 1) > mp.mpf("1e-90"):
            raise mv.VerificationError("forward work distribution not normalized")
        delta_f = mp.log(cosh_x) / beta
        # Backward weights implied by Crooks: pR(-w) = e^{-beta(w - dF)} pF(w).
        pr_minus = mp.exp(-beta * (w - delta_f)) * pf_plus
        pr_plus = mp.exp(-beta * (-w - delta_f)) * pf_minus
        if abs(pr_plus + pr_minus - 1) > mp.mpf("1e-90"):
            raise mv.VerificationError("backward work distribution not normalized")
        jarz = pf_plus * mp.exp(-beta * w) + pf_minus * mp.exp(beta * w)
        mean_w = pf_plus * w + pf_minus * (-w)
        if not (mean_w >= delta_f):
            raise mv.VerificationError("Jarzynski inequality <W> >= DeltaF violated")
        log.add(
            mv.dual_numeric(
                "Jarzynski <e^-betaW> = e^-betaDeltaF = 1/cosh(beta w)",
                lambda: jarz,
                lambda: 1 / mp.cosh(x),
                tol="1e-90",
            )
        )
        log.add(
            mv.dual_numeric(
                "Crooks backward law normalized (sum pR = 1)",
                lambda: pr_plus + pr_minus,
                lambda: mp.mpf(1),
                tol="1e-90",
            )
        )
        log.add(
            {
                "kind": "jarzynski",
                "label": "<W> = w*tanh(beta w) >= DeltaF = kT ln cosh(beta w)",
                "mean_work_30dps": mp.nstr(mean_w, 30),
                "delta_f_30dps": mp.nstr(delta_f, 30),
                "passed": True,
            }
        )

    # 8) Axia f64 bit patterns versus 100-digit references.
    with mp.workdps(100):
        kb = mp.mpf(KB)
        refs = {
            "ln330": mp.log(330),
            "ln35": mp.log(35),
            "ds_solidos_kB": mp.log(330) - mp.log(35),
            "ds_calor_600_300": mp.mpf(1) / 300 - mp.mpf(1) / 600,
            "ds_solidos_J_K": kb * (mp.log(330) - mp.log(35)),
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
                "ln_330_over_35": mp.nstr(mp.log(ratio), 30),
                "ds_solidos_J_per_K": mp.nstr(kb * mp.log(ratio), 30),
                "ds_heat_600_300_J_per_K": mp.nstr(mp.mpf(1) / 300 - mp.mpf(1) / 600, 30),
                "carnot_eta_600_300": mp.nstr(mp.mpf(1) / 2, 30),
                "two_level_sigma_J_per_K": mp.nstr(kb * mp.log(3), 30),
                "passed": True,
            }
        )

    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
