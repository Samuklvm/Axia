#!/usr/bin/env python3
"""B-0081 L3 - mpmath >= 100 dps + interval + dual path for mmap page waste."""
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
    "uteis": 4681333482977230848,
    "mapeados": 4688247212092686336,
    "desperdicio": 4684948677209358336,
    "frac": 4603883883916689408,
    "arena_mapeado": 4681491812651630592,
    "arena_desperdicio": 4657284964654514176,
    "arena_frac": 4582412620849479680,
    "red_mapa": 4613187218303178069,
    "red_desp": 4634774785267014770,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0081:L3_numeric")
    with mp.workdps(100):
        P = mp.mpf(4096)
        f = mp.mpf(1500)
        N = mp.mpf(64)
        U = N * f
        M = N * P
        W = M - U
        frac = W / M
        MA = mp.mpf(24) * P
        WA = MA - U
        fracA = WA / MA
        red_mapa = M / MA
        red_desp = W / WA

        log.add(mv.dual_numeric("frac: (P-f)/P vs W/M", lambda: (P - f) / P, lambda: W / M, tol="1e-95"))
        log.add(mv.dual_numeric("frac arena: (MA-U)/MA vs 3/128", lambda: WA / MA, lambda: mp.mpf(3) / 128, tol="1e-95"))
        log.add(mv.dual_numeric("red_mapa: M/MA vs (N*P)/(24*P)", lambda: M / MA, lambda: N / 24, tol="1e-95"))
        f_red = Fraction(649, 9)
        log.add(mv.dual_numeric("red_desp via Fraction 649/9 vs W/WA", lambda: mp.mpf(f_red.numerator) / mp.mpf(f_red.denominator), lambda: red_desp, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo frac = 649/1024", lambda ctx: (ctx.mpf(262144) - ctx.mpf(96000)) / ctx.mpf(262144),
                                    lambda: frac, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("intervalo frac_arena = 3/128", lambda ctx: (ctx.mpf(98304) - ctx.mpf(96000)) / ctx.mpf(98304),
                                    lambda: fracA, tol="1e-30", iv_dps=60))

        checks = [
            ("U = 96000", abs(U - 96000) < mp.mpf("1e-90")),
            ("M = 262144", abs(M - 262144) < mp.mpf("1e-90")),
            ("W = 166144", abs(W - 166144) < mp.mpf("1e-90")),
            ("frac = 649/1024", abs(frac - mp.mpf(649) / 1024) < mp.mpf("1e-95")),
            ("MA = 98304", abs(MA - 98304) < mp.mpf("1e-90")),
            ("WA = 2304", abs(WA - 2304) < mp.mpf("1e-90")),
            ("fracA = 3/128", abs(fracA - mp.mpf(3) / 128) < mp.mpf("1e-95")),
            ("red_mapa = 8/3", abs(red_mapa - mp.mpf(8) / 3) < mp.mpf("1e-95")),
            ("red_desp = 649/9", abs(red_desp - mp.mpf(649) / 9) < mp.mpf("1e-95")),
            ("waste 10000 B = 2288", 3 * 4096 - 10000 == 2288),
            ("arena < separado", WA < W and MA < M),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas exatas a 100 dps", "passed": True})

        refs = {"uteis": U, "mapeados": M, "desperdicio": W, "frac": frac, "arena_mapeado": MA,
                "arena_desperdicio": WA, "arena_frac": fracA, "red_mapa": red_mapa, "red_desp": red_desp}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "frac": mp.nstr(frac, 30), "frac_arena": mp.nstr(fracA, 30),
                 "red_mapa": mp.nstr(red_mapa, 30), "red_desp": mp.nstr(red_desp, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
