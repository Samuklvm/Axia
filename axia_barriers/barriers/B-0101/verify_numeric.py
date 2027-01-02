#!/usr/bin/env python3
"""B-0101 L3 - mpmath >= 100 dps + interval + dual path for 2D UI tessellation."""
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
    "total_seg": 4697043305114894336,
    "total_cycles": 4723515147065229312,
    "frame_ms": 4626457825205163131,
    "budget_ms": 4625384467293973163,
    "over_ms": 4615769282089537152,
    "max_fps": 4632068764983099392,
    "dirty_seg": 4677269688000970752,
    "dirty_ms": 4607290505191074300,
    "total_dirty_ms": 4607474972631811396,
    "seg_speedup": 4626322717216342016,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0101:L3_numeric")
    with mp.workdps(100):
        F = mp.mpf(8000)
        K = mp.mpf(8)
        Q = mp.mpf(16)
        cs = mp.mpf(60)
        freq = mp.mpf(3) * mp.mpf(10) ** 9
        fps = mp.mpf(60)
        d = mp.mpf(5) / 100
        bs = mp.mpf(8)
        bw = mp.mpf(10) ** 10

        seg_shape = K * Q
        total_seg = F * seg_shape
        total_cycles = total_seg * cs
        frame_ms = total_cycles / freq * 1000
        budget_ms = mp.mpf(1000) / fps
        over_ms = frame_ms - budget_ms
        max_fps = mp.mpf(1000) / frame_ms
        dirty_shapes = F * d
        dirty_seg = dirty_shapes * seg_shape
        dirty_cycles = dirty_seg * cs
        dirty_ms = dirty_cycles / freq * 1000
        upload_bytes = dirty_seg * bs
        upload_ms = upload_bytes / bw * 1000
        total_dirty_ms = dirty_ms + upload_ms
        headroom_ms = budget_ms - total_dirty_ms
        seg_speedup = total_seg / dirty_seg

        log.add(mv.dual_numeric("seg_shape vs 128", lambda: seg_shape, lambda: mp.mpf(128), tol="1e-95"))
        log.add(mv.dual_numeric("total_seg vs 8000*128", lambda: total_seg,
                                lambda: mp.mpf(1024000), tol="1e-90"))
        log.add(mv.dual_numeric("total_cycles vs 1024000*60", lambda: total_cycles,
                                lambda: mp.mpf(61440000), tol="1e-85"))
        log.add(mv.dual_numeric("frame_ms vs 512/25", lambda: frame_ms,
                                lambda: mp.mpf(512) / 25, tol="1e-90"))
        log.add(mv.dual_numeric("budget_ms vs 50/3", lambda: budget_ms,
                                lambda: mp.mpf(50) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("over_ms vs 286/75", lambda: over_ms,
                                lambda: mp.mpf(286) / 75, tol="1e-90"))
        log.add(mv.dual_numeric("max_fps vs 3125/64", lambda: max_fps,
                                lambda: mp.mpf(3125) / 64, tol="1e-90"))
        log.add(mv.dual_numeric("dirty_ms vs 128/125", lambda: dirty_ms,
                                lambda: mp.mpf(128) / 125, tol="1e-90"))
        log.add(mv.dual_numeric("upload_ms vs 128/3125", lambda: upload_ms,
                                lambda: mp.mpf(128) / 3125, tol="1e-90"))
        log.add(mv.dual_numeric("total_dirty_ms vs 3328/3125", lambda: total_dirty_ms,
                                lambda: mp.mpf(3328) / 3125, tol="1e-90"))
        log.add(mv.dual_numeric("headroom_ms vs 146266/9375", lambda: headroom_ms,
                                lambda: mp.mpf(146266) / 9375, tol="1e-90"))
        log.add(mv.dual_numeric("seg_speedup vs 20", lambda: seg_speedup,
                                lambda: mp.mpf(20), tol="1e-95"))
        frac = Fraction(65536, 3328)
        log.add(mv.dual_numeric("mecanismo 65536/3328 vs Fraction 256/13",
                                lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
                                lambda: mp.mpf(256) / 13, tol="1e-90"))
        log.add(mv.interval_bracket("frame_ms em intervalo",
                                    lambda ctx: ctx.mpf(1024000) * ctx.mpf(60) / (ctx.mpf(3) * ctx.mpf(10) ** 9) * ctx.mpf(1000),
                                    lambda: frame_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("total_dirty_ms em intervalo",
                                    lambda ctx: ctx.mpf(51200) * ctx.mpf(60) / (ctx.mpf(3) * ctx.mpf(10) ** 9) * ctx.mpf(1000) + ctx.mpf(409600) / (ctx.mpf(10) ** 10) * ctx.mpf(1000),
                                    lambda: total_dirty_ms, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("headroom_ms em intervalo",
                                    lambda ctx: ctx.mpf(1000) / ctx.mpf(60) - (ctx.mpf(3328) / ctx.mpf(3125)),
                                    lambda: headroom_ms, tol="1e-30", iv_dps=60))

        refs = {
            "total_seg": total_seg, "total_cycles": total_cycles, "frame_ms": frame_ms,
            "budget_ms": budget_ms, "over_ms": over_ms, "max_fps": max_fps,
            "dirty_seg": dirty_seg, "dirty_ms": dirty_ms, "total_dirty_ms": total_dirty_ms,
            "seg_speedup": seg_speedup,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            v = mp.mpf(bits_to_float(bits))
            err = abs(v - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("mecanismo cabe no orcamento",
                                 mp.mpf(1) if total_dirty_ms < budget_ms else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
