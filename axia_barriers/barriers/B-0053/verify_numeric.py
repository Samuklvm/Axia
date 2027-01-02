#!/usr/bin/env python3
"""B-0053 L3 — mpmath >= 100 dps + interval + dual path for the VBS/HVCI tax."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "tax_base": 4639622409865920512,
    "tax_ax": 4629784859429883085,
    "pct_base": 4624859047337446605,
    "pct_ax": 4614523286192631317,
    "frame_base": 4625565549528990351,
    "frame_ax": 4624909149883301101,
    "fps_base": 4633327232581326545,
    "fps_ax": 4634243560082177139,
    "reduction": 4617004686698975759,
}
MEC_BITS = {
    "tax_base": 4639622409865920512,
    "tax_ax": 4629784859429883085,
    "reduction": 4617004686698975759,
    "speedup": 4607711894874744096,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0053:L3_numeric")
    with mp.workdps(100):
        sys_base = mp.mpf(80000) * mp.mpf("1.2") / 1000
        mem_base = mp.mpf(2000000000) * mp.mpf("0.0005") * mp.mpf(40) / 1000000
        code_base = mp.mpf(1500) * mp.mpf(12) / 1000
        tax_base = sys_base + mem_base + code_base
        tax_ax = sys_base / 4 + mem_base / 8 + code_base / 5
        pct_base = tax_base / 10
        pct_ax = tax_ax / 10
        frame_base = mp.mpf(15) * (1 + tax_base / 1000)
        frame_ax = mp.mpf(15) * (1 + tax_ax / 1000)
        fps_base = mp.mpf(1000) / frame_base
        fps_ax = mp.mpf(1000) / frame_ax
        reduction = tax_base / tax_ax
        speedup = frame_base / frame_ax
        refs = {
            "tax_base": tax_base,
            "tax_ax": tax_ax,
            "pct_base": pct_base,
            "pct_ax": pct_ax,
            "frame_base": frame_base,
            "frame_ax": frame_ax,
            "fps_base": fps_base,
            "fps_ax": fps_ax,
            "reduction": reduction,
        }

        log.add(mv.dual_numeric(
            "T_base via 96+40+18 vs 154",
            lambda: sys_base + mem_base + code_base,
            lambda: mp.mpf(154),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "T_axia via 24+5+3.6 vs 163/5",
            lambda: sys_base / 4 + mem_base / 8 + code_base / 5,
            lambda: mp.mpf(163) / 5,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "reducao via 154/32.6 vs 770/163",
            lambda: tax_base / tax_ax,
            lambda: mp.mpf(770) / 163,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "frame_base via 15*(1+0.154) vs 17.31",
            lambda: mp.mpf(15) * (1 + tax_base / 1000),
            lambda: mp.mpf("17.31"),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "frame_ax via 15*(1+0.0326) vs 15.489",
            lambda: mp.mpf(15) * (1 + tax_ax / 1000),
            lambda: mp.mpf("15.489"),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho de quadro 17.31/15.489 vs 5770/5163",
            lambda: frame_base / frame_ax,
            lambda: mp.mpf(5770) / 5163,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "FPS_ax via 1000/15.489 vs 1000000/15489",
            lambda: mp.mpf(1000) / frame_ax,
            lambda: mp.mpf(1000000) / 15489,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "T_axia em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(80000) * ctx.mpf("1.2") / ctx.mpf(1000)) / ctx.mpf(4)
                        + (ctx.mpf(2000000000) * ctx.mpf("0.0005") * ctx.mpf(40) / ctx.mpf(1000000)) / ctx.mpf(8)
                        + (ctx.mpf(1500) * ctx.mpf(12) / ctx.mpf(1000)) / ctx.mpf(5),
            lambda: tax_ax,
            tol="1e-55",
            iv_dps=80,
        ))
        log.add(mv.interval_bracket(
            "reducao em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(96) + ctx.mpf(40) + ctx.mpf(18)) / (ctx.mpf(24) + ctx.mpf(5) + ctx.mpf("3.6")),
            lambda: reduction,
            tol="1e-55",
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
            ref = refs[name] if name != "speedup" else speedup
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia mecanismo f64 {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "mecanismo_bits", "label": "bits f64 de src/mecanismo.ax conferem com as referencias", "passed": True})
        budget_ok = mp.mpf(1) if frame_ax < mp.mpf(1000) / 60 < frame_base else mp.mpf(0)
        log.add(mv.numeric_close("orçamento 60 Hz: frame_ax < 1000/60 < frame_base", budget_ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
