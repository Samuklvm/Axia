#!/usr/bin/env python3
"""B-0049 L3 — mpmath >= 100 dps + interval + dual path for ISA translation overhead."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "c0_iter": 4654019854924670566,
    "c1_iter": 4652719440532267336,
    "compile": 4677269688000970752,
    "break_even": 4640296548527674500,
    "tax0": 4608983858650965606,
    "tax1": 4607683444258562376,
    "gain": 4608352645474845961,
    "total_ax_1m": 4742559805149806592,
    "ax_ratio_100": 4607861979815218849,
}
MEC_BITS = {
    "c0_iter": 4654019854924670566,
    "c1_iter": 4652719440532267336,
    "break_even": 4640296548527674500,
    "gain": 4608352645474845961,
    "total_ax_1m": 4742559805149806592,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0049:L3_numeric")
    with mp.workdps(100):
        K = mp.mpf(64)
        b = mp.mpf(16)
        I = K * b
        c0 = I * mp.mpf("1.15") + K * mp.mpf(4)
        c1 = I * mp.mpf("1.08") + (K / mp.mpf(8)) * mp.mpf(4)
        compile_cycles = K * mp.mpf(800)
        break_even = compile_cycles / (c0 - c1)
        tax0 = c0 / I
        tax1 = c1 / I
        gain = c0 / c1
        total_ax_1m = mp.mpf(1000000) * c1 + compile_cycles
        ax_ratio_100 = (mp.mpf(100) * c1 + compile_cycles) / (mp.mpf(100) * c0)
        refs = {
            "c0_iter": c0,
            "c1_iter": c1,
            "compile": compile_cycles,
            "break_even": break_even,
            "tax0": tax0,
            "tax1": tax1,
            "gain": gain,
            "total_ax_1m": total_ax_1m,
            "ax_ratio_100": ax_ratio_100,
        }

        log.add(mv.dual_numeric(
            "C0 via I*e0+K*d0 vs K*(b*e0+d0)",
            lambda: I * mp.mpf("1.15") + K * 4,
            lambda: K * (b * mp.mpf("1.15") + 4),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "C1 via I*e1+(K/8)*d1 vs K*(b*e1+d1/8)",
            lambda: I * mp.mpf("1.08") + (K / 8) * 4,
            lambda: K * (b * mp.mpf("1.08") + mp.mpf(4) / 8),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "break-even via compile/(C0-C1) vs (51200*25)/7392",
            lambda: (K * mp.mpf(800)) / (c0 - c1),
            lambda: mp.mpf(51200) * 25 / 7392,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho via C0/C1 vs fracao exata 35840/28448",
            lambda: c0 / c1,
            lambda: mp.mpf(35840) / 28448,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "total Axia 1e6 via 1e6*C1+compile vs 1e6*(28448/25)+51200",
            lambda: mp.mpf(1000000) * c1 + compile_cycles,
            lambda: mp.mpf(1000000) * mp.mpf(28448) / 25 + 51200,
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "razao a frio 100 iteracoes via (100*C1+compile)/(100*C0) vs 164992/143360",
            lambda: (mp.mpf(100) * c1 + compile_cycles) / (mp.mpf(100) * c0),
            lambda: mp.mpf(164992) / 143360,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "C1 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(1024) * ctx.mpf("1.08") + (ctx.mpf(64) / ctx.mpf(8)) * ctx.mpf(4),
            lambda: c1,
            tol="1e-30",
            iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "break-even em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(64) * ctx.mpf(800)) / ((ctx.mpf(1024) * ctx.mpf("1.15") + ctx.mpf(64) * ctx.mpf(4)) - (ctx.mpf(1024) * ctx.mpf("1.08") + ctx.mpf(8) * ctx.mpf(4))),
            lambda: break_even,
            tol="1e-30",
            iv_dps=60,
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
        boundary_ok = mp.mpf(1) if 173 * (c0 - c1) < compile_cycles < 174 * (c0 - c1) else mp.mpf(0)
        log.add(mv.numeric_close("fronteira 173*economia < compile < 174*economia", boundary_ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
