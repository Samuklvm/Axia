#!/usr/bin/env python3
"""B-0103 L2 - symbolic proof (SymPy + Z3) for MSAA off-tile bandwidth wall."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0103:L2_symbolic")
    P, S, t, fps, B, tw, th, sram = sp.symbols(
        "P S t fps B tw th sram", positive=True)
    off_bpp = 2 * S * t + t
    tile_bpp = t
    ratio = off_bpp / tile_bpp
    off_frame = P * off_bpp
    tile_frame = P * tile_bpp
    off_bw = off_frame * fps
    tile_bw = tile_frame * fps
    util_off = off_bw / B
    util_tile = tile_bw / B
    max_fps_off = B / off_frame
    max_fps_tile = B / tile_frame
    tile_bytes = tw * th * S * t
    tiles_resident = sram / tile_bytes
    bytes_saved = off_frame - tile_frame

    log.add(mv.sympy_equal(off_bpp, (2 * S + 1) * t, "off-chip = (2S+1)*t"))
    log.add(mv.sympy_equal(ratio, 2 * S + 1, "razao de banda = 2S+1"))
    log.add(mv.sympy_equal(off_frame / tile_frame, ratio, "razao por frame = 2S+1"))
    log.add(mv.sympy_equal(off_bw / tile_bw, ratio, "razao de banda = 2S+1"))
    log.add(mv.sympy_equal(util_off / util_tile, ratio, "razao de utilizacao = 2S+1"))
    log.add(mv.sympy_equal(max_fps_tile / max_fps_off, ratio, "teto on-tile = (2S+1)x off-chip"))
    log.add(mv.sympy_equal(bytes_saved, 2 * S * tile_frame, "bytes economizados = 2S*tile_frame"))
    log.add(mv.sympy_equal(sp.diff(off_bw, fps), off_frame, "banda linear em fps"))
    log.add(mv.sympy_equal(tiles_resident, sram / (tw * th * S * t), "tiles residentes = SRAM/tile"))

    # Scenario exact values.
    vals = {P: sp.Integer(1920) * 1080, S: sp.Integer(8), t: sp.Integer(4),
            fps: sp.Integer(120), B: sp.Integer(12) * 10**9,
            tw: sp.Integer(32), th: sp.Integer(32), sram: sp.Integer(262144)}
    off_bpp_sc = sp.simplify(off_bpp.subs(vals))
    tile_bpp_sc = sp.simplify(tile_bpp.subs(vals))
    ratio_sc = sp.simplify(ratio.subs(vals))
    off_frame_sc = sp.simplify(off_frame.subs(vals))
    tile_frame_sc = sp.simplify(tile_frame.subs(vals))
    off_bw_sc = sp.simplify(off_bw.subs(vals))
    tile_bw_sc = sp.simplify(tile_bw.subs(vals))
    util_off_sc = sp.simplify(util_off.subs(vals))
    util_tile_sc = sp.simplify(util_tile.subs(vals))
    max_fps_off_sc = sp.simplify(max_fps_off.subs(vals))
    max_fps_tile_sc = sp.simplify(max_fps_tile.subs(vals))
    tile_bytes_sc = sp.simplify(tile_bytes.subs(vals))
    resident_sc = sp.simplify(tiles_resident.subs(vals))
    saved_sc = sp.simplify(bytes_saved.subs(vals))

    log.add(mv.sympy_equal(off_bpp_sc, 68, "68 B/px off-chip"))
    log.add(mv.sympy_equal(tile_bpp_sc, 4, "4 B/px on-tile"))
    log.add(mv.sympy_equal(ratio_sc, 17, "razao exata 17 = 2*8+1"))
    log.add(mv.sympy_equal(off_frame_sc, 141004800, "141.004.800 B/frame off-chip"))
    log.add(mv.sympy_equal(tile_frame_sc, 8294400, "8.294.400 B/frame on-tile"))
    log.add(mv.sympy_equal(off_bw_sc, 16920576000, "16,9206 GB/s a 120 Hz"))
    log.add(mv.sympy_equal(tile_bw_sc, 995328000, "0,9953 GB/s a 120 Hz"))
    log.add(mv.sympy_equal(util_off_sc, sp.Rational(1410048, 1000000), "utilizacao off 1,410048"))
    log.add(mv.sympy_equal(util_tile_sc, sp.Rational(82944, 1000000), "utilizacao tile 0,082944"))
    log.add(mv.sympy_ge_zero(max_fps_off_sc - sp.Rational(8510, 100), "teto off >= 85,10 fps"))
    log.add(mv.sympy_positive(sp.Rational(8511, 100) - max_fps_off_sc, "teto off < 85,11 fps"))
    log.add(mv.sympy_ge_zero(max_fps_tile_sc - 1446, "teto on-tile >= 1446 fps"))
    log.add(mv.sympy_positive(1447 - max_fps_tile_sc, "teto on-tile < 1447 fps"))
    log.add(mv.sympy_equal(tile_bytes_sc, 32768, "tile = 32 KiB"))
    log.add(mv.sympy_equal(resident_sc, 8, "8 tiles em 256 KiB"))
    log.add(mv.sympy_equal(saved_sc, 132710400, "132.710.400 B/frame economizados"))
    log.add(mv.sympy_equal(util_off_sc - util_tile_sc, sp.Rational(1327104, 1000000),
                           "diferenca de utilizacao = 1,327104"))

    # Z3 scenario inequalities.
    log.add(mv.z3_prove(z3.RealVal(16920576000) > z3.RealVal(12000000000),
                        "Z3: off-chip 16,92 GB/s excede 12 GB/s"))
    log.add(mv.z3_prove(z3.RealVal(995328000) < z3.RealVal(12000000000),
                        "Z3: on-tile 0,995 GB/s cabe em 12 GB/s"))
    log.add(mv.z3_prove(z3.RealVal(16920576000) / z3.RealVal(995328000) == z3.RealVal(17),
                        "Z3: razao das bandas = 17"))
    log.add(mv.z3_prove(z3.RealVal(141004800) / z3.RealVal(8294400) == z3.RealVal(17),
                        "Z3: razao dos frames = 17"))
    log.add(mv.z3_prove(z3.RealVal(16920576000) / z3.RealVal(12000000000) > z3.RealVal("1.409"),
                        "Z3: utilizacao off > 140,9%"))
    log.add(mv.z3_prove(z3.RealVal(995328000) / z3.RealVal(12000000000) < z3.RealVal("0.083"),
                        "Z3: utilizacao tile < 8,3%"))
    log.add(mv.z3_prove(z3.RealVal(12000000000) / z3.RealVal(141004800) > z3.RealVal("85.10"),
                        "Z3: teto off > 85,10 fps"))
    log.add(mv.z3_prove(z3.RealVal(12000000000) / z3.RealVal(8294400) > z3.RealVal(1446),
                        "Z3: teto tile > 1446 fps"))
    log.add(mv.z3_prove(z3.RealVal(32) * z3.RealVal(32) * z3.RealVal(8) * z3.RealVal(4) == z3.RealVal(32768),
                        "Z3: tile 32x32x8x4 = 32768 B"))
    log.add(mv.z3_prove(z3.RealVal(262144) / z3.RealVal(32768) == z3.RealVal(8),
                        "Z3: 256 KiB / 32 KiB = 8 tiles"))
    sz = z3.Real("sz")
    log.add(mv.z3_prove(z3.Implies(sz > 0, (2 * sz + 1) > 1),
                        "Z3: razao 2S+1 > 1 para todo S>0"))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
