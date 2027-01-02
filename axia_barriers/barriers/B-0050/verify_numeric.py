#!/usr/bin/env python3
"""B-0050 L3 — mpmath >= 100 dps + interval + dual path for Android emulator + GL->Vulkan tax."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "oh_base_ms": 4616775086006316565,
    "oh_ax_ms": 4608821729064380269,
    "frame_base_ms": 4625483921785744261,
    "frame_ax_ms": 4623994356208991470,
    "fps_base": 4633465764921445808,
    "fps_ax": 4634776062073746979,
    "speedup": 4608207617907344390,
    "oh_reduction": 4614644394722200195,
    "copy_reduction": 4625759767262920704,
}
MEC_BITS = {
    "oh_base_ms": 4616775086006316565,
    "oh_ax_ms": 4608821729064380269,
    "speedup": 4608207617907344390,
    "oh_reduction": 4614644394722200195,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0050:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(800)
        td0 = mp.mpf("2.5")
        td1 = mp.mpf("1.4")
        e0 = mp.mpf(40)
        e1 = mp.mpf(8)
        te = mp.mpf(18)
        c0 = mp.mpf("1.8")
        c1 = mp.mpf("0.1")
        gpu = mp.mpf("12.5")
        oh_base = (n * td0 + e0 * te) / 1000 + c0
        oh_ax = (n * td1 + e1 * te) / 1000 + c1
        frame_base = gpu + oh_base
        frame_ax = gpu + oh_ax
        fps_base = mp.mpf(1000) / frame_base
        fps_ax = mp.mpf(1000) / frame_ax
        speedup = frame_base / frame_ax
        oh_reduction = oh_base / oh_ax
        copy_reduction = c0 / c1
        refs = {
            "oh_base_ms": oh_base,
            "oh_ax_ms": oh_ax,
            "frame_base_ms": frame_base,
            "frame_ax_ms": frame_ax,
            "fps_base": fps_base,
            "fps_ax": fps_ax,
            "speedup": speedup,
            "oh_reduction": oh_reduction,
            "copy_reduction": copy_reduction,
        }

        log.add(mv.dual_numeric(
            "O_base via (800*2.5+40*18)/1000+1.8 vs 113/25",
            lambda: (n * td0 + e0 * te) / 1000 + c0,
            lambda: mp.mpf(113) / 25,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "O_axia via (800*1.4+8*18)/1000+0.1 vs 341/250",
            lambda: (n * td1 + e1 * te) / 1000 + c1,
            lambda: mp.mpf(341) / 250,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "T_axia via 12.5+1.364 vs 1733/125",
            lambda: gpu + oh_ax,
            lambda: mp.mpf(1733) / 125,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "FPS_base via 1000/17.02 vs 50000/851",
            lambda: mp.mpf(1000) / (gpu + oh_base),
            lambda: mp.mpf(50000) / 851,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho via 17.02/13.864 vs 4255/3466",
            lambda: (gpu + oh_base) / (gpu + oh_ax),
            lambda: mp.mpf(4255) / 3466,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "reducao de overhead via 4.52/1.364 vs 1130/341",
            lambda: ((n * td0 + e0 * te) / 1000 + c0) / oh_ax,
            lambda: mp.mpf(1130) / 341,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "reducao de copia 1.8/0.1 vs 18",
            lambda: c0 / c1,
            lambda: mp.mpf(18),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "O_axia em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(800) * ctx.mpf("1.4") + ctx.mpf(8) * ctx.mpf(18)) / ctx.mpf(1000) + ctx.mpf("0.1"),
            lambda: oh_ax,
            tol="1e-30",
            iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho de quadro em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf("12.5") + (ctx.mpf(800) * ctx.mpf("2.5") + ctx.mpf(40) * ctx.mpf(18)) / ctx.mpf(1000) + ctx.mpf("1.8")) / (ctx.mpf("12.5") + (ctx.mpf(800) * ctx.mpf("1.4") + ctx.mpf(8) * ctx.mpf(18)) / ctx.mpf(1000) + ctx.mpf("0.1")),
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
        log.add({"kind": "mecanismo_bits", "label": "bits f64 de src/mecanismo.ax conferem com as referencias", "passed": True})
        budget_ok = mp.mpf(1) if frame_base > mp.mpf(1000) / 60 and frame_ax < mp.mpf(1000) / 60 else mp.mpf(0)
        log.add(mv.numeric_close("orçamento 60 Hz: T_axia < 1000/60 < T_base", budget_ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
