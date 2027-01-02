#!/usr/bin/env python3
"""B-0105 L3 — mpmath >= 100 dps + interval + dual path for particle fill-rate collapse."""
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
    "frag": 4727110763762679807,
    "tempo": 4588040318943841851,
    "fps": 4625841365404317392,
    "overdraw": 4632618520796987391,
    "frag_lim": 4719561303251746816,
    "tempo_lim": 4580379587891293581,
    "fps_lim": 4633786751901499392,
    "ganho": 4614696893581099007,
    "d_estrela": 4606332207022573368,
    "d_c": 4606402270757462235,
    "ganho_025": 4623704092835839999,
    "sqrt3": 4610479282544200874,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0105:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(2000)
        r = mp.mpf(1) / 16
        H = mp.mpf(1080)
        W = mp.mpf(1920)
        R = mp.mpf("2e9")
        fps_alvo = mp.mpf(60)
        d = mp.mpf("0.5")
        Lmax = mp.mpf(128)
        coef = 3 * r * r * H * H
        budget = R / fps_alvo
        frag = N * coef / (d * d)
        tempo = frag / R
        fps = 1 / tempo
        overdraw = frag / (W * H)
        frag_lim = N * Lmax * Lmax
        tempo_lim = frag_lim / R
        fps_lim = 1 / tempo_lim
        ganho = frag / frag_lim
        dstar = mp.sqrt(N * coef * fps_alvo / R)
        dc = r * H * mp.sqrt(3) / Lmax
        sqrt3 = mp.sqrt(3)
        gain025 = (N * coef / (mp.mpf("0.25") ** 2)) / frag_lim

        log.add(mv.dual_numeric("area coef 3*r^2*H^2", lambda: 3 * r * r * H * H, lambda: mp.mpf("13668.75"), tol="1e-95"))
        log.add(mv.dual_numeric("F(0.5): N*C/d^2 vs 109350000", lambda: N * coef / (d * d), lambda: mp.mpf(109350000), tol="1e-90"))
        log.add(mv.dual_numeric("tempo F/R vs 0.054675", lambda: frag / R, lambda: mp.mpf("0.054675"), tol="1e-95"))
        log.add(mv.dual_numeric("fps 1/tempo vs 40000/2187", lambda: 1 / tempo, lambda: mp.mpf(40000) / 2187, tol="1e-90"))
        log.add(mv.dual_numeric("overdraw F/(W*H) vs 3375/64", lambda: frag / (W * H), lambda: mp.mpf(3375) / 64, tol="1e-90"))
        log.add(mv.dual_numeric("F_clamp = N*128^2", lambda: N * Lmax * Lmax, lambda: mp.mpf(32768000), tol="1e-90"))
        log.add(mv.dual_numeric("tempo_lim vs 0.016384", lambda: frag_lim / R, lambda: mp.mpf("0.016384"), tol="1e-95"))
        log.add(mv.dual_numeric("fps_lim vs 61.03515625", lambda: 1 / tempo_lim, lambda: mp.mpf("61.03515625"), tol="1e-95"))
        log.add(mv.dual_numeric("ganho(0.5) vs 54675/16384", lambda: frag / frag_lim, lambda: mp.mpf(54675) / 16384, tol="1e-90"))
        log.add(mv.dual_numeric("d*: sqrt(C*60/R) vs 81*sqrt(5)/200", lambda: dstar, lambda: mp.mpf(81) * mp.sqrt(5) / 200, tol="1e-90"))
        log.add(mv.dual_numeric("d_c: r*H*sqrt3/128 vs 135*sqrt(3)/256", lambda: dc, lambda: mp.mpf(135) * mp.sqrt(3) / 256, tol="1e-90"))
        log.add(mv.dual_numeric("ganho(0.25) vs 4*ganho(0.5)", lambda: gain025, lambda: 4 * (mp.mpf(109350000) / 32768000), tol="1e-90"))

        log.add(mv.interval_bracket(
            "intervalo d* = sqrt(6561/8000)",
            lambda ctx: ctx.sqrt(ctx.mpf(6561) / ctx.mpf(8000)),
            lambda: dstar,
            tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo d_c = (135/256)*sqrt(3)",
            lambda ctx: (ctx.mpf(135) / ctx.mpf(256)) * ctx.sqrt(ctx.mpf(3)),
            lambda: dc,
            tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo fps_lim = 9765625/160000",
            lambda ctx: ctx.mpf(2000000000) / (ctx.mpf(2000) * ctx.mpf(128) * ctx.mpf(128)),
            lambda: fps_lim,
            tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo ganho(0.5) = 54675/16384",
            lambda ctx: ctx.mpf(109350000) / ctx.mpf(32768000),
            lambda: ganho,
            tol="1e-50", iv_dps=60,
        ))
        # Fraction third path.
        gf = Fraction(109350000, 32768000)
        log.add(mv.dual_numeric(
            "ganho via Fraction vs mpmath",
            lambda: mp.mpf(gf.numerator) / mp.mpf(gf.denominator),
            lambda: ganho,
            tol="1e-95",
        ))
        # Budget inequalities at 100 digits.
        if not (frag > budget and frag_lim < budget and dstar < dc):
            raise mv.VerificationError("budget/boundary inequalities failed")
        log.add({"kind": "inequalities", "label": "F(0.5)=109.35M > R/60 > 32.768M=F_clamp; d* < d_c", "passed": True})

        refs = {
            "frag": frag, "tempo": tempo, "fps": fps, "overdraw": overdraw,
            "frag_lim": frag_lim, "tempo_lim": tempo_lim, "fps_lim": fps_lim,
            "ganho": ganho, "d_estrela": dstar, "d_c": dc, "ganho_025": gain025, "sqrt3": sqrt3,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia B-0105 conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
