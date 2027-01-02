#!/usr/bin/env python3
"""B-0059 L3 — mpmath >= 100 dps + intervals + dual path for overdraw cliff."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_frag8": 4579122615220895966,
    "t_mem8": 4577130366860935335,
    "t_8": 4580794639632952046,
    "t_7": 4580296577542961888,
    "fps8": 4633092771548465281,
    "shaded": 4611650834055299072,
    "trans": 4571153621781053440,
    "t_eff": 4575230640451719402,
    "reduction": 4616207279229767696,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0059:L3_numeric")
    with mp.workdps(100):
        P = mp.mpf(2073600)
        R = mp.mpf("1.2e9")
        Bm = mp.mpf("12.8e9")
        t_op = mp.mpf("0.004")
        shaded = mp.mpf(255) / 128
        trans = mp.mpf(1) / 256
        t_frag8 = P * 8 / R
        t_mem8 = P * 8 * 8 / Bm
        t_8 = t_op + t_frag8
        t_7 = t_op + P * 7 / R
        fps8 = 1 / t_8
        t_eff = t_op + P * shaded / R
        reduction = mp.mpf(8) / shaded
        # Serie por soma direta dos 8 termos (via independente).
        s_loop = mp.fsum((mp.mpf(1) / 2) ** i for i in range(8))
        log.add(mv.dual_numeric("t_frag8 via P*8/R vs 16588800/1.2e9", lambda: t_frag8,
                                lambda: mp.mpf(16588800) / mp.mpf("1.2e9"), tol="1e-95"))
        log.add(mv.dual_numeric("t_mem8 via P*64/Bm vs 132710400/12.8e9", lambda: t_mem8,
                                lambda: mp.mpf(132710400) / mp.mpf("12.8e9"), tol="1e-95"))
        log.add(mv.dual_numeric("t_8 via t_op+t_frag vs 0.017824", lambda: t_8,
                                lambda: mp.mpf("0.017824"), tol="1e-95"))
        log.add(mv.dual_numeric("t_7 via t_op+7P/R vs 0.016096", lambda: t_7,
                                lambda: mp.mpf("0.016096"), tol="1e-95"))
        log.add(mv.dual_numeric("fps8 via 1/t_8 vs 1000/17.824", lambda: fps8,
                                lambda: mp.mpf(1000) / mp.mpf("17.824"), tol="1e-95"))
        log.add(mv.dual_numeric("shaded via 255/128 vs soma direta", lambda: shaded,
                                lambda: s_loop, tol="1e-95"))
        log.add(mv.dual_numeric("trans via (1/2)^8 vs 1/256", lambda: trans,
                                lambda: mp.power(mp.mpf(1) / 2, 8), tol="1e-95"))
        log.add(mv.dual_numeric("t_eff via t_op+P*shaded/R vs 0.0074425", lambda: t_eff,
                                lambda: mp.mpf("0.0074425"), tol="1e-95"))
        log.add(mv.dual_numeric("reduction via 8/shaded vs 1024/255", lambda: reduction,
                                lambda: mp.mpf(1024) / 255, tol="1e-95"))
        log.add(mv.interval_bracket(
            "t_eff em intervalo mpmath.iv",
            lambda ctx: ctx.mpf("0.004") + ctx.mpf(2073600) * ((ctx.mpf(1) - (ctx.mpf(1) / 2) ** 8) / (ctx.mpf(1) / 2)) / ctx.mpf("1.2e9"),
            lambda: t_eff, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "fps8 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(1) / (ctx.mpf("0.004") + ctx.mpf(2073600) * 8 / ctx.mpf("1.2e9")),
            lambda: fps8, tol="1e-30", iv_dps=60,
        ))
        refs = {"t_frag8": t_frag8, "t_mem8": t_mem8, "t_8": t_8, "t_7": t_7, "fps8": fps8,
                "shaded": shaded, "trans": trans, "t_eff": t_eff, "reduction": reduction}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("t_7 <= 1/60 < t_8 e t_eff <= 1/60",
                                 mp.mpf(1) if (t_7 <= mp.mpf(1) / 60 < t_8 and t_eff <= mp.mpf(1) / 60) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
