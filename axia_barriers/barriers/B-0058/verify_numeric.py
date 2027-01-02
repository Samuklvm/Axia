#!/usr/bin/env python3
"""B-0058 L3 — mpmath >= 100 dps + intervals + dual path for TBDR tile spill."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "b_max": 4638707616191610880,
    "overflow": 4683743612465315840,
    "spill": 4733248023994302464,
    "dram": 4737751623621672960,
    "t_spill": 4581822743088458545,
    "t_dram_fit": 4554755810606000020,
    "t_fit_total": 4556261064922414720,
    "gain": 4634237376561480165,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0058:L3_numeric")
    with mp.workdps(100):
        T = mp.mpf(32)
        C = mp.mpf(131072)
        b = mp.mpf(256)
        tiles = mp.mpf(2040)
        Bd = mp.mpf(25) * 10**9
        b_max = C / (T * T)
        overflow = T * T * b - C
        spill = tiles * overflow
        dram = 2 * spill
        t_spill = dram / Bd
        t_dram_fit = mp.mpf(8294400) / Bd
        t_fit_total = t_dram_fit + mp.mpf(4080) * mp.mpf(20) / 10**9
        gain = dram / mp.mpf(8294400)

        log.add(mv.dual_numeric("b_max via C/T^2 vs 128", lambda: b_max, lambda: mp.mpf(128), tol="1e-95"))
        log.add(mv.dual_numeric("overflow via T^2*b-C vs 131072", lambda: overflow, lambda: mp.mpf(131072), tol="1e-95"))
        log.add(mv.dual_numeric("spill via 2040*overflow vs 2040*131072", lambda: spill,
                                lambda: tiles * mp.mpf(131072), tol="1e-95"))
        log.add(mv.dual_numeric("dram via 2*spill vs 534773760", lambda: dram, lambda: mp.mpf(534773760), tol="1e-95"))
        log.add(mv.dual_numeric("t_spill via dram/B vs 0.0213909504", lambda: t_spill,
                                lambda: mp.mpf("0.0213909504"), tol="1e-95"))
        log.add(mv.dual_numeric("t_dram_fit via 8294400/B vs 0.000331776", lambda: t_dram_fit,
                                lambda: mp.mpf("0.000331776"), tol="1e-95"))
        log.add(mv.dual_numeric("t_fit via t_dram+4080*20ns vs 0.000413376", lambda: t_fit_total,
                                lambda: mp.mpf("0.000413376"), tol="1e-95"))
        log.add(mv.dual_numeric("gain via dram/color vs 534773760/8294400", lambda: gain,
                                lambda: mp.mpf(534773760) / 8294400, tol="1e-95"))
        log.add(mv.interval_bracket(
            "t_spill em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(2) * ctx.mpf(2040) * (ctx.mpf(32) * ctx.mpf(32) * ctx.mpf(256) - ctx.mpf(131072)))
                        / (ctx.mpf(25) * ctx.mpf(10**9)),
            lambda: t_spill, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "t_fit_total em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(8294400) / (ctx.mpf(25) * ctx.mpf(10**9))
                        + ctx.mpf(4080) * ctx.mpf(20) / ctx.mpf(10**9),
            lambda: t_fit_total, tol="1e-30", iv_dps=60,
        ))
        refs = {"b_max": b_max, "overflow": overflow, "spill": spill, "dram": dram,
                "t_spill": t_spill, "t_dram_fit": t_dram_fit, "t_fit_total": t_fit_total, "gain": gain}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("t_spill > 1/60 e t_fit < 1/60",
                                 mp.mpf(1) if (t_spill > mp.mpf(1) / 60 and t_fit_total < mp.mpf(1) / 60) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
        log.add(mv.dual_numeric("2 passes: T^2*(b/2) = C", lambda: T * T * (b / 2), lambda: C, tol="1e-95"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
