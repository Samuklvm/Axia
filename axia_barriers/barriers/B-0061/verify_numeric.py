#!/usr/bin/env python3
"""B-0061 L3 — mpmath >= 100 dps + intervals + dual path for BAR chunk transfer."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t64": 4599055117708377316,
    "t4m": 4595286436364903408,
    "th64": 4749825437964991936,
    "th4m": 4753423961588686093,
    "eff4m": 4607073793628107845,
    "eff_rebar": 4607181989323766831,
    "c_min": 4696609298669633536,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0061:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf(1073741824)
        B = mp.mpf("6.4e9")
        L = mp.mpf(8) / 10**6
        dma = S / B
        t64 = dma + 16384 * L
        t4m = dma + 256 * L
        t1m = dma + 1024 * L
        t512 = dma + 2048 * L
        t_rebar = dma + L
        th64 = S / t64
        th4m = S / t4m
        eff4m = dma / t4m
        eff_rebar = dma / t_rebar
        c_min = mp.mpf((1073741824 + 1103 - 1) // 1103)
        if not ((1073741824 + 1103 - 1) // 1103 == 973475):
            raise mv.VerificationError("c_min integer division mismatch")

        log.add(mv.dual_numeric("t64 via dma+16384L vs 0.29884416", lambda: t64,
                                lambda: mp.mpf("0.29884416"), tol="1e-95"))
        log.add(mv.dual_numeric("t4m via dma+256L vs 0.16982016", lambda: t4m,
                                lambda: mp.mpf("0.16982016"), tol="1e-95"))
        log.add(mv.dual_numeric("t_rebar via dma+L vs 0.16778016", lambda: t_rebar,
                                lambda: mp.mpf("0.16778016"), tol="1e-95"))
        log.add(mv.dual_numeric("th64 via S/t64 vs S/0.29884416", lambda: th64,
                                lambda: S / mp.mpf("0.29884416"), tol="1e-80"))
        log.add(mv.dual_numeric("th4m via S/t4m vs S/0.16982016", lambda: th4m,
                                lambda: S / mp.mpf("0.16982016"), tol="1e-80"))
        log.add(mv.dual_numeric("eff4m via dma/t4m vs 1-overhead", lambda: eff4m,
                                lambda: 1 - (256 * L) / t4m, tol="1e-95"))
        log.add(mv.dual_numeric("eff_rebar via dma/(dma+L) vs 1/(1+L/dma)", lambda: eff_rebar,
                                lambda: 1 / (1 + L / dma), tol="1e-95"))
        log.add(mv.dual_numeric("c_min via ceil(S/1103) vs 973475", lambda: c_min,
                                lambda: mp.mpf(973475), tol="1e-95"))
        log.add(mv.interval_bracket(
            "t4m em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(1073741824) / (ctx.mpf(64) * ctx.mpf(10**8)) + ctx.mpf(256) * ctx.mpf(8) / ctx.mpf(10**6),
            lambda: t4m, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "th4m em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(1073741824) / (ctx.mpf(1073741824) / (ctx.mpf(64) * ctx.mpf(10**8)) + ctx.mpf(256) * ctx.mpf(8) / ctx.mpf(10**6)),
            lambda: th4m, tol="1e-30", iv_dps=60,
        ))
        if not (eff4m + 256 * L / t4m - 1 < mp.mpf("1e-95")):
            raise mv.VerificationError("eff+overhead != 1")
        if not (1024 * L / t1m < mp.mpf("0.05") < 2048 * L / t512):
            raise mv.VerificationError("5% boundary broken")
        refs = {"t64": t64, "t4m": t4m, "th64": th64, "th4m": th4m, "eff4m": eff4m,
                "eff_rebar": eff_rebar, "c_min": c_min}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.dual_numeric("limiar de 5%: 1103*L*B vs 56.473.600",
                                lambda: mp.mpf(1103) * L * B, lambda: mp.mpf(56473600), tol="1e-80"))
        log.add(mv.numeric_close("1103 cabe em 5% e 1104 excede",
                                 mp.mpf(1) if (1103 * L * B <= S / 19 < 1104 * L * B) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
