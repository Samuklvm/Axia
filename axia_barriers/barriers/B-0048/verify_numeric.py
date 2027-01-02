#!/usr/bin/env python3
"""B-0048 L3 — mpmath >= 100 dps + interval + dual path for the graphics API translation tax."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "oh_base_us": 4662219572839972864,
    "oh_ax_us": 4656620859631337472,
    "frame_base_ms": 4625478292286210048,
    "frame_ax_ms": 4624084991151492301,
    "fps_base": 4633475493095106921,
    "fps_ax": 4634717796200874451,
    "speedup": 4608137727811883877,
    "tax_reduction": 4612742418339980983,
    "pipe_gain": 4620693217682128896,
}
MEC_BITS = {
    "oh_base_us": 4662219572839972864,
    "oh_ax_us": 4656620859631337472,
    "speedup": 4608137727811883877,
    "tax_reduction": 4612742418339980983,
    "pipe_gain": 4620693217682128896,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0048:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(2000)
        cc = mp.mpf("0.8")
        cs = mp.mpf("1.2")
        cb = mp.mpf("0.5")
        b = mp.mpf(8)
        gpu = mp.mpf(12)
        oh_base = n * (cc + cs + cb)
        oh_ax = n * cc + (n / b) * (cs + cb)
        frame_base = gpu + oh_base / 1000
        frame_ax = gpu + oh_ax / 1000
        fps_base = mp.mpf(1000) / frame_base
        fps_ax = mp.mpf(1000) / frame_ax
        speedup = frame_base / frame_ax
        tax_reduction = oh_base / oh_ax
        pipe_gain = mp.mpf(64) / mp.mpf(8)
        refs = {
            "oh_base_us": oh_base,
            "oh_ax_us": oh_ax,
            "frame_base_ms": frame_base,
            "frame_ax_ms": frame_ax,
            "fps_base": fps_base,
            "fps_ax": fps_ax,
            "speedup": speedup,
            "tax_reduction": tax_reduction,
            "pipe_gain": pipe_gain,
        }

        log.add(mv.dual_numeric(
            "O_base via N*(cc+cs+cb) vs soma distribuida",
            lambda: n * (cc + cs + cb),
            lambda: n * cc + n * cs + n * cb,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "O_ax via N*cc+(N/8)*(cs+cb) vs (8*N*cc+N*(cs+cb))/8",
            lambda: n * cc + (n / b) * (cs + cb),
            lambda: (b * n * cc + n * (cs + cb)) / b,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "T_ax via 12+2025/1000 vs 14025/1000",
            lambda: gpu + oh_ax / 1000,
            lambda: mp.mpf(14025) / mp.mpf(1000),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "FPS_ax via 1000/T_ax vs 1000/(561/40)",
            lambda: mp.mpf(1000) / frame_ax,
            lambda: mp.mpf(1000) * 40 / 561,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho de quadro 17 / 14.025 vs 40/33",
            lambda: (gpu + oh_base / 1000) / (gpu + oh_ax / 1000),
            lambda: mp.mpf(40) / 33,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "reducao do imposto 5000/2025 vs 200/81",
            lambda: (n * (cc + cs + cb)) / oh_ax,
            lambda: mp.mpf(200) / 81,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "O_ax em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(2000) * ctx.mpf("0.8") + (ctx.mpf(2000) / ctx.mpf(8)) * (ctx.mpf("1.2") + ctx.mpf("0.5"))),
            lambda: oh_ax,
            tol="1e-30",
            iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho de quadro em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(12) + (ctx.mpf(2000) * (ctx.mpf("0.8") + ctx.mpf("1.2") + ctx.mpf("0.5"))) / ctx.mpf(1000)) / (ctx.mpf(12) + (ctx.mpf(2000) * ctx.mpf("0.8") + (ctx.mpf(2000) / ctx.mpf(8)) * (ctx.mpf("1.2") + ctx.mpf("0.5"))) / ctx.mpf(1000)),
            lambda: speedup,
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
        log.add({"kind": "mecanismo_bits", "label": "bits f64 de src/mecanismo.ax conferem com as mesmas referencias", "passed": True})
        budget_ok = mp.mpf(1) if frame_base > mp.mpf(1000) / 60 and frame_ax < mp.mpf(1000) / 60 else mp.mpf(0)
        log.add(mv.numeric_close("orçamento 60 Hz: T_ax < 1000/60 < T_base", budget_ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
