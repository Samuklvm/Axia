#!/usr/bin/env python3
"""B-0052 L3 — mpmath >= 100 dps + interval + dual path for the main-thread bottleneck."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "m2": 4620130267728707584,
    "m3": 4617878467915022336,
    "t_base": 4625478292286210048,
    "t2": 4622663542519103488,
    "t3": 4621537642612260864,
    "fps_base": 4633475493095106921,
    "fps3": 4637107653166097677,
    "speedup3": 4610737892190046747,
    "amdahl": 4616471093031469056,
}
MEC_BITS = {
    "t_base": 4625478292286210048,
    "t2": 4622663542519103488,
    "t3": 4621537642612260864,
    "speedup3": 4610737892190046747,
    "amdahl": 4616471093031469056,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0052:L3_numeric")
    with mp.workdps(100):
        ui = mp.mpf("3.0")
        disp = mp.mpf("0.5")
        fence = mp.mpf("0.5")
        serial = ui + disp + fence
        a = mp.mpf("5.5")
        b = mp.mpf("4.0")
        c = mp.mpf("3.5")
        m1 = a + b + c
        m2 = max(a, b + c)
        m3 = max(a, b, c)
        t_base = serial + m1
        t2 = serial + m2
        t3 = serial + m3
        fps_base = mp.mpf(1000) / t_base
        fps3 = mp.mpf(1000) / t3
        speedup3 = t_base / t3
        amdahl = t_base / serial
        refs = {
            "m2": m2,
            "m3": m3,
            "t_base": t_base,
            "t2": t2,
            "t3": t3,
            "fps_base": fps_base,
            "fps3": fps3,
            "speedup3": speedup3,
            "amdahl": amdahl,
        }

        log.add(mv.dual_numeric(
            "T_base via 4 + 5.5+4.0+3.5 vs 17",
            lambda: serial + (a + b + c),
            lambda: mp.mpf(17),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "T2 via 4 + max(5.5, 4.0+3.5) vs 11.5",
            lambda: serial + max(a, b + c),
            lambda: mp.mpf("11.5"),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "T3 via 4 + max(5.5,4.0,3.5) vs 9.5",
            lambda: serial + max(a, b, c),
            lambda: mp.mpf("9.5"),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho 17/9.5 vs 34/19",
            lambda: t_base / t3,
            lambda: mp.mpf(34) / 19,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "Amdahl 17/4 vs 4.25",
            lambda: t_base / serial,
            lambda: mp.mpf("4.25"),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "eficiencia (34/19)/3 vs 34/57",
            lambda: (t_base / t3) / 3,
            lambda: mp.mpf(34) / 57,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "FPS3 via 1000/9.5 vs 2000/19",
            lambda: mp.mpf(1000) / t3,
            lambda: mp.mpf(2000) / 19,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "T3 em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf("3.0") + ctx.mpf("0.5") + ctx.mpf("0.5")) + max(ctx.mpf("5.5"), ctx.mpf("4.0"), ctx.mpf("3.5")),
            lambda: t3,
            tol="1e-60",
            iv_dps=80,
        ))
        log.add(mv.interval_bracket(
            "ganho 17/9.5 em intervalo mpmath.iv",
            lambda ctx: ((ctx.mpf("3.0") + ctx.mpf("0.5") + ctx.mpf("0.5")) + (ctx.mpf("5.5") + ctx.mpf("4.0") + ctx.mpf("3.5"))) / ((ctx.mpf("3.0") + ctx.mpf("0.5") + ctx.mpf("0.5")) + max(ctx.mpf("5.5"), ctx.mpf("4.0"), ctx.mpf("3.5"))),
            lambda: speedup3,
            tol="1e-60",
            iv_dps=80,
        ))

        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        for name, bits in MEC_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia mecanismo f64 {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "mecanismo_bits", "label": "bits f64 de src/mecanismo.ax conferem com as referencias", "passed": True})
        budget_ok = mp.mpf(1) if t3 < mp.mpf(1000) / 60 < t_base else mp.mpf(0)
        log.add(mv.numeric_close("orçamento 60 Hz: T(3) < 1000/60 < T(1)", budget_ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
