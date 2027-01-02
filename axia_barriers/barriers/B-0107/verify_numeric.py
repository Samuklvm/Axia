#!/usr/bin/env python3
"""B-0107 L3 — mpmath >= 100 dps + interval + dual path for instancing divergence."""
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
    "cpu_ms_orig": 4633639659235935519,
    "cpu_ms_ord": 4597454643604897137,
    "razao_tempo": 4643296117238587036,
    "razao_draws": 4643000109586448384,
    "fps_orig": 4625385249299242682,
    "fps_ord": 4661502500039249386,
    "lote_medio_orig": 4607182418800017408,
    "lote_medio_ord": 4643000109586448384,
    "folga_ms": 4625319728049329712,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0107:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(2000)
        m = mp.mpf(8)
        cd = mp.mpf(20)
        cs = mp.mpf(10)
        c_orig = n * cd + (n - 1) * cs
        c_ord = m * cd + (m - 1) * cs
        cpu_ms_orig = c_orig / 1000
        cpu_ms_ord = c_ord / 1000
        razao_tempo = c_orig / c_ord
        razao_draws = n / m
        fps_orig = mp.mpf(1000000) / c_orig
        fps_ord = mp.mpf(1000000) / c_ord
        lote_orig = n / n
        lote_ord = n / m
        budget_ms = mp.mpf(1000) / 60
        folga_ms = budget_ms - cpu_ms_ord

        log.add(mv.dual_numeric("C(2000) = 59990 us", lambda: n * cd + (n - 1) * cs, lambda: mp.mpf(59990), tol="1e-90"))
        log.add(mv.dual_numeric("C(8) = 230 us", lambda: m * cd + (m - 1) * cs, lambda: mp.mpf(230), tol="1e-90"))
        log.add(mv.dual_numeric("cpu_ms_orig 59.99", lambda: c_orig / 1000, lambda: mp.mpf("59.99"), tol="1e-95"))
        log.add(mv.dual_numeric("cpu_ms_ord 0.23", lambda: c_ord / 1000, lambda: mp.mpf("0.23"), tol="1e-95"))
        log.add(mv.dual_numeric("razao 5999/23", lambda: c_orig / c_ord, lambda: mp.mpf(5999) / 23, tol="1e-90"))
        log.add(mv.dual_numeric("razao draws 250", lambda: n / m, lambda: mp.mpf(250), tol="1e-95"))
        log.add(mv.dual_numeric("fps_orig 100000/5999", lambda: mp.mpf(1000000) / c_orig, lambda: mp.mpf(100000) / 5999, tol="1e-90"))
        log.add(mv.dual_numeric("fps_ord 100000/23", lambda: mp.mpf(1000000) / c_ord, lambda: mp.mpf(100000) / 23, tol="1e-90"))
        log.add(mv.dual_numeric("folga 4931/300 ms", lambda: mp.mpf(1000) / 60 - cpu_ms_ord, lambda: mp.mpf(4931) / 300, tol="1e-90"))

        log.add(mv.interval_bracket(
            "intervalo razao 5999/23",
            lambda ctx: (ctx.mpf(2000) * ctx.mpf(20) + ctx.mpf(1999) * ctx.mpf(10)) / (ctx.mpf(8) * ctx.mpf(20) + ctx.mpf(7) * ctx.mpf(10)),
            lambda: razao_tempo, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo fps_orig 100000/5999",
            lambda ctx: ctx.mpf(1000000) / (ctx.mpf(2000) * ctx.mpf(20) + ctx.mpf(1999) * ctx.mpf(10)),
            lambda: fps_orig, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo fps_ord 100000/23",
            lambda ctx: ctx.mpf(1000000) / (ctx.mpf(8) * ctx.mpf(20) + ctx.mpf(7) * ctx.mpf(10)),
            lambda: fps_ord, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo folga 4931/300",
            lambda ctx: ctx.mpf(1000) / 60 - ctx.mpf(230) / 1000,
            lambda: folga_ms, tol="1e-50", iv_dps=60,
        ))
        fr = Fraction(5999, 23)
        log.add(mv.dual_numeric(
            "razao 5999/23 via Fraction vs mpmath",
            lambda: mp.mpf(fr.numerator) / mp.mpf(fr.denominator),
            lambda: razao_tempo, tol="1e-95",
        ))
        if not (c_orig * 60 > 1000000 > c_ord * 60):
            raise mv.VerificationError("budget inequality failed")
        log.add({"kind": "inequalities", "label": "59990*60 > 1e6 >= 230*60 (baseline estoura 60 fps, ordenado cabe)", "passed": True})

        refs = {
            "cpu_ms_orig": cpu_ms_orig, "cpu_ms_ord": cpu_ms_ord, "razao_tempo": razao_tempo,
            "razao_draws": razao_draws, "fps_orig": fps_orig, "fps_ord": fps_ord,
            "lote_medio_orig": lote_orig, "lote_medio_ord": lote_ord, "folga_ms": folga_ms,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia B-0107 conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
