#!/usr/bin/env python3
"""B-0103 L3 - mpmath >= 100 dps + interval + dual path for on-tile MSAA resolve."""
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
    "pixels": 4701656855905042432,
    "off_frame": 4729007345084923904,
    "tile_frame": 4710664055159783424,
    "off_bw": 4760168861825761280,
    "tile_bw": 4741632624789815296,
    "ratio": 4625478292286210048,
    "max_fps_off": 4635689042360486446,
    "util_off": 4609029110820021425,
    "util_tile": 4590641165743046823,
    "tile_bytes": 4674736413210574848,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0103:L3_numeric")
    with mp.workdps(100):
        W, H = mp.mpf(1920), mp.mpf(1080)
        S = mp.mpf(8)
        texel = mp.mpf(4)
        fps = mp.mpf(120)
        budget = mp.mpf(12) * mp.mpf(10) ** 9
        tw, th = mp.mpf(32), mp.mpf(32)
        sram = mp.mpf(262144)

        pixels = W * H
        off_bpp = 2 * S * texel + texel
        tile_bpp = texel
        ratio = off_bpp / tile_bpp
        off_frame = pixels * off_bpp
        tile_frame = pixels * tile_bpp
        off_bw = off_frame * fps
        tile_bw = tile_frame * fps
        util_off = off_bw / budget
        util_tile = tile_bw / budget
        max_fps_off = budget / off_frame
        max_fps_tile = budget / tile_frame
        tile_bytes = tw * th * S * texel
        tiles_resident = sram / tile_bytes
        bytes_saved = off_frame - tile_frame

        log.add(mv.dual_numeric("pixels vs 1920*1080", lambda: pixels,
                                lambda: mp.mpf(1920) * 1080, tol="1e-95"))
        log.add(mv.dual_numeric("off_frame vs 2073600*68", lambda: off_frame,
                                lambda: mp.mpf(2073600) * 68, tol="1e-95"))
        log.add(mv.dual_numeric("tile_frame vs 2073600*4", lambda: tile_frame,
                                lambda: mp.mpf(2073600) * 4, tol="1e-95"))
        log.add(mv.dual_numeric("off_bw vs 141004800*120", lambda: off_bw,
                                lambda: mp.mpf(141004800) * 120, tol="1e-90"))
        log.add(mv.dual_numeric("tile_bw vs 8294400*120", lambda: tile_bw,
                                lambda: mp.mpf(8294400) * 120, tol="1e-90"))
        log.add(mv.dual_numeric("ratio vs 17", lambda: ratio, lambda: mp.mpf(17), tol="1e-95"))
        log.add(mv.dual_numeric("max_fps_off vs 12e9/141004800", lambda: max_fps_off,
                                lambda: mp.mpf(12) * 10**9 / mp.mpf(141004800), tol="1e-85"))
        log.add(mv.dual_numeric("util_off vs 1410048/1000000", lambda: util_off,
                                lambda: mp.mpf(1410048) / 1000000, tol="1e-90"))
        log.add(mv.dual_numeric("util_tile vs 82944/1000000", lambda: util_tile,
                                lambda: mp.mpf(82944) / 1000000, tol="1e-90"))
        log.add(mv.dual_numeric("tile_bytes vs 32768", lambda: tile_bytes,
                                lambda: mp.mpf(32768), tol="1e-95"))
        log.add(mv.dual_numeric("max_fps_tile vs 1446.759259...", lambda: max_fps_tile,
                                lambda: mp.mpf(12) * 10**9 / mp.mpf(8294400), tol="1e-85"))
        log.add(mv.dual_numeric("bytes_saved vs 132710400", lambda: bytes_saved,
                                lambda: mp.mpf(132710400), tol="1e-95"))
        frac = Fraction(1410048, 1000000)
        log.add(mv.dual_numeric("util_off Fraction vs mpmath",
                                lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
                                lambda: util_off, tol="1e-95"))
        log.add(mv.interval_bracket("off_bw em intervalo",
                                    lambda ctx: ctx.mpf(1920) * ctx.mpf(1080) * (ctx.mpf(2) * ctx.mpf(8) * ctx.mpf(4) + ctx.mpf(4)) * ctx.mpf(120),
                                    lambda: off_bw, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("util_off em intervalo",
                                    lambda ctx: ctx.mpf(16920576000) / (ctx.mpf(12) * ctx.mpf(10) ** 9),
                                    lambda: util_off, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("tile_bytes em intervalo",
                                    lambda ctx: ctx.mpf(32) * ctx.mpf(32) * ctx.mpf(8) * ctx.mpf(4),
                                    lambda: tile_bytes, tol="1e-30", iv_dps=60))

        refs = {
            "pixels": pixels, "off_frame": off_frame, "tile_frame": tile_frame,
            "off_bw": off_bw, "tile_bw": tile_bw, "ratio": ratio,
            "max_fps_off": max_fps_off, "util_off": util_off, "util_tile": util_tile,
            "tile_bytes": tile_bytes,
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
        log.add(mv.numeric_close("on-tile cabe no orcamento e off-chip nao",
                                 mp.mpf(1) if util_tile < 1 < util_off else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
