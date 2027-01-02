#!/usr/bin/env python3
"""B-0090 L3 — mpmath >= 100 dps + interval + dual path for JS parse/hydration wall."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_parse_ms": 4635329916471083008,
    "t_hyd_ms": 4638144666238189568,
    "total_ms": 4641240890982006784,
    "budget_ms": 4625384467293973163,
    "chunk_ms": 4621819117588971520,
    "blocked_frames": 4622945017495814144,
    "lazy_ms": 4637018766331346944,
    "tti_gain": 4611339587686820943,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0090:L3_numeric")
    with mp.workdps(100):
        t_parse = mp.mpf(2) / 25 * 1000
        t_hyd = mp.mpf(2500) * mp.mpf("0.048")
        total = t_parse + t_hyd
        budget = mp.mpf(1000) / 60
        chunk = total / 20
        blocked = total / budget
        lazy = t_parse + mp.mpf(2500) * mp.mpf("0.2") * mp.mpf("0.048")
        tti_gain = total / lazy

        log.add(mv.dual_numeric("t_parse_ms vs 80", lambda: t_parse, lambda: mp.mpf(80), tol="1e-95"))
        log.add(mv.dual_numeric("t_hyd_ms vs 120", lambda: t_hyd, lambda: mp.mpf(120), tol="1e-95"))
        log.add(mv.dual_numeric("total_ms vs 200", lambda: total, lambda: mp.mpf(200), tol="1e-95"))
        log.add(mv.dual_numeric("chunk_ms vs 10", lambda: chunk, lambda: mp.mpf(10), tol="1e-95"))
        log.add(mv.dual_numeric("blocked_frames vs 12", lambda: blocked, lambda: mp.mpf(12), tol="1e-95"))
        log.add(mv.dual_numeric("lazy_ms vs 104", lambda: lazy, lambda: mp.mpf(104), tol="1e-95"))
        log.add(mv.dual_numeric("tti_gain vs 25/13", lambda: tti_gain, lambda: mp.mpf(25) / 13, tol="1e-95"))
        log.add(mv.interval_bracket(
            "chunk_ms em intervalo iv",
            lambda ctx: (ctx.mpf(2) / ctx.mpf(25) * ctx.mpf(1000) + ctx.mpf(2500) * ctx.mpf("0.048")) / ctx.mpf(20),
            lambda: chunk, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "lazy_ms em intervalo iv",
            lambda ctx: ctx.mpf(2) / ctx.mpf(25) * ctx.mpf(1000) + ctx.mpf(2500) * ctx.mpf("0.2") * ctx.mpf("0.048"),
            lambda: lazy, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "tti_gain em intervalo iv",
            lambda ctx: ctx.mpf(200) / ctx.mpf(104),
            lambda: tti_gain, tol="1e-30", iv_dps=60))

        refs = {
            "t_parse_ms": t_parse,
            "t_hyd_ms": t_hyd,
            "total_ms": total,
            "budget_ms": budget,
            "chunk_ms": chunk,
            "blocked_frames": blocked,
            "lazy_ms": lazy,
            "tti_gain": tti_gain,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})

        ok = mp.mpf(1) if (chunk <= budget and mp.mpf(200) / 11 > budget and lazy <= total) else mp.mpf(0)
        log.add(mv.numeric_close("chunk <= orcamento e 11 chunks nao bastam", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
