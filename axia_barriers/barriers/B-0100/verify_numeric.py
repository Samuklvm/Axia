#!/usr/bin/env python3
"""B-0100 L3 - mpmath >= 100 dps + interval + dual path for CJK atlas wall."""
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
    "raw_msdf": 4732522346319970304,
    "raw_sdf": 4725269967623159808,
    "msdf_atlas": 4732720258412969984,
    "sdf_atlas": 4725401909018492928,
    "cache_bytes": 4715268809856909312,
    "gen_msdf_s": 4613937818241073151,
    "gen_cache_s": 4599075939470750515,
    "mem_reduction": 4624633867356078080,
    "time_speedup": 4621819117588971519,
    "fill": 4604772289311932416,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0100:L3_numeric")
    with mp.workdps(100):
        G = mp.mpf(20000)
        cell = mp.mpf(64)
        page = mp.mpf(4096)
        ws = mp.mpf(3000)
        slots = (page / cell) ** 2
        raw_msdf = G * cell * cell * 3
        raw_sdf = G * cell * cell
        pages = mp.mpf(5)
        msdf_atlas = pages * page * page * 3
        sdf_atlas = pages * page * page
        cache = page * page
        gen_msdf = G * mp.mpf("0.00015")
        gen_cache = ws * mp.mpf("0.0001")
        mem_red = msdf_atlas / cache
        time_sp = gen_msdf / gen_cache
        fill = ws / slots

        log.add(mv.dual_numeric("raw_msdf 20000*4096*3 vs 245760000", lambda: raw_msdf,
                                lambda: mp.mpf(245760000), tol="1e-90"))
        log.add(mv.dual_numeric("raw_sdf vs 81920000", lambda: raw_sdf,
                                lambda: mp.mpf(81920000), tol="1e-90"))
        log.add(mv.dual_numeric("msdf_atlas 5*4096^2*3 vs 251658240", lambda: msdf_atlas,
                                lambda: mp.mpf(251658240), tol="1e-90"))
        log.add(mv.dual_numeric("sdf_atlas vs 83886080", lambda: sdf_atlas,
                                lambda: mp.mpf(83886080), tol="1e-90"))
        log.add(mv.dual_numeric("cache 4096^2 vs 16777216", lambda: cache,
                                lambda: mp.mpf(16777216), tol="1e-90"))
        log.add(mv.dual_numeric("gen_msdf 20000*150us vs 3 s", lambda: gen_msdf,
                                lambda: mp.mpf(3), tol="1e-90"))
        log.add(mv.dual_numeric("gen_cache 3000*100us vs 0.3 s", lambda: gen_cache,
                                lambda: mp.mpf("0.3"), tol="1e-90"))
        log.add(mv.dual_numeric("mem_reduction vs 15", lambda: mem_red,
                                lambda: mp.mpf(15), tol="1e-95"))
        log.add(mv.dual_numeric("time_speedup vs 10", lambda: time_sp,
                                lambda: mp.mpf(10), tol="1e-90"))
        log.add(mv.dual_numeric("fill 3000/4096 vs 375/512", lambda: fill,
                                lambda: mp.mpf(375) / mp.mpf(512), tol="1e-95"))
        frac = Fraction(375, 512)
        log.add(mv.dual_numeric("fill Fraction vs mpmath",
                                lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
                                lambda: fill, tol="1e-95"))
        log.add(mv.interval_bracket("msdf_atlas em intervalo",
                                    lambda ctx: ctx.mpf(5) * ctx.mpf(4096) * ctx.mpf(4096) * 3,
                                    lambda: msdf_atlas, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("fill em intervalo",
                                    lambda ctx: ctx.mpf(3000) / ((ctx.mpf(4096) / ctx.mpf(64)) ** 2),
                                    lambda: fill, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("mem_reduction em intervalo",
                                    lambda ctx: ctx.mpf(251658240) / ctx.mpf(16777216),
                                    lambda: mem_red, tol="1e-30", iv_dps=60))

        refs = {
            "raw_msdf": raw_msdf, "raw_sdf": raw_sdf, "msdf_atlas": msdf_atlas,
            "sdf_atlas": sdf_atlas, "cache_bytes": cache, "gen_msdf_s": gen_msdf,
            "gen_cache_s": gen_cache, "mem_reduction": mem_red, "time_speedup": time_sp,
            "fill": fill,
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
        log.add(mv.numeric_close("MSDF excede orcamento e SDF cabe",
                                 mp.mpf(1) if msdf_atlas > mp.mpf(134217728) >= sdf_atlas else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
