#!/usr/bin/env python3
"""B-0063 L3 — mpmath >= 100 dps + intervals + dual path for GC micro-stutter."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_gc": 4570440890318591506,
    "max_gc": 4580873370336658639,
    "max_arena": 4579513455610957688,
    "total_pausa": 4589330058796321898,
    "stutter_frac": 4584304132692975288,
    "fps_coleta": 4632973592812922692,
    "total_reset": 4563176846121054892,
    "mem_ratio": 4627448617123184640,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0063:L3_numeric")
    with mp.workdps(100):
        h0 = mp.mpf(25165824)
        a_frame = mp.mpf(786432)
        frames = mp.mpf(600)
        t_nom = mp.mpf("0.0145")
        t0 = mp.mpf("0.0015")
        live = mp.mpf(8388608)
        r_scan = mp.mpf(4) * 10**9
        t_reset = mp.mpf(2) / 10**6
        P = 32
        K = 600 // P
        t_gc = t0 + live / r_scan
        max_gc = t_nom + t_gc
        max_arena = t_nom + t_reset
        total_pausa = K * t_gc
        stutter_frac = mp.mpf(K) / frames
        fps_coleta = 1 / max_gc
        total_reset = frames * t_reset
        mem_ratio = h0 / mp.mpf(1048576)

        log.add(mv.dual_numeric("t_gc via t0+Lv/Rs vs 0.0015+0.002097152", lambda: t_gc,
                                lambda: mp.mpf("0.0015") + mp.mpf("0.002097152"), tol="1e-95"))
        log.add(mv.dual_numeric("max_gc via t_nom+t_gc vs 0.018097152", lambda: max_gc,
                                lambda: mp.mpf("0.018097152"), tol="1e-95"))
        log.add(mv.dual_numeric("max_arena via t_nom+2us vs 0.014502", lambda: max_arena,
                                lambda: mp.mpf("0.014502"), tol="1e-95"))
        log.add(mv.dual_numeric("total_pausa via 18*t_gc vs 0.064748736", lambda: total_pausa,
                                lambda: mp.mpf("0.064748736"), tol="1e-95"))
        log.add(mv.dual_numeric("stutter_frac via 18/600 vs 3/100", lambda: stutter_frac,
                                lambda: mp.mpf(3) / 100, tol="1e-95"))
        log.add(mv.dual_numeric("fps_coleta via 1/max_gc vs 1000/18.097152", lambda: fps_coleta,
                                lambda: mp.mpf(1000) / mp.mpf("18.097152"), tol="1e-80"))
        log.add(mv.dual_numeric("total_reset via 600*2us vs 0.0012", lambda: total_reset,
                                lambda: mp.mpf("0.0012"), tol="1e-95"))
        log.add(mv.dual_numeric("mem_ratio via H0/M vs 24", lambda: mem_ratio,
                                lambda: mp.mpf(24), tol="1e-95"))
        log.add(mv.interval_bracket(
            "max_gc em intervalo mpmath.iv",
            lambda ctx: ctx.mpf("0.0145") + ctx.mpf("0.0015") + ctx.mpf(8388608) / (ctx.mpf(4) * ctx.mpf(10**9)),
            lambda: max_gc, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "fps_coleta em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(1) / (ctx.mpf("0.0145") + ctx.mpf("0.0015") + ctx.mpf(8388608) / (ctx.mpf(4) * ctx.mpf(10**9))),
            lambda: fps_coleta, tol="1e-25", iv_dps=60,
        ))
        tols = {"total_pausa": "5e-13", "total_reset": "5e-13"}  # somas sequenciais no teste Axia
        refs = {"t_gc": t_gc, "max_gc": max_gc, "max_arena": max_arena, "total_pausa": total_pausa,
                "stutter_frac": stutter_frac, "fps_coleta": fps_coleta, "total_reset": total_reset,
                "mem_ratio": mem_ratio}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf(tols.get(name, "1e-15")):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("max_gc > 1/60 e max_arena < 1/60",
                                 mp.mpf(1) if (max_gc > mp.mpf(1) / 60 and max_arena < mp.mpf(1) / 60) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
        log.add(mv.dual_numeric("18 ciclos * 24 MiB vs 432 MiB", lambda: mp.mpf(18) * h0,
                                lambda: mp.mpf(432) * 1024 * 1024, tol="1e-95"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
