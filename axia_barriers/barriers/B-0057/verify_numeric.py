#!/usr/bin/env python3
"""B-0057 L3 — mpmath >= 100 dps + intervals + dual path for ASPM wake latency."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_un": 4589462345009760611,
    "t_bat": 4562773674082579822,
    "speedup": 4633619564150564355,
    "over_un": 4607040573142462432,
    "over_bat": 4588450926194322725,
    "s_min": 4706705813299789824,
    "s_lote_min": 4706710211346300928,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0057:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(1024)
        S = mp.mpf(8192)
        L = mp.mpf(64) / 10**6
        B = mp.mpf(8) * 10**9
        alvo = mp.mpf(1) / 10
        t_un = N * (L + S / B)
        t_bat = L + N * S / B
        speedup = t_un / t_bat
        over_un = L / (L + S / B)
        over_bat = L / t_bat
        s_min = (1 - alvo) / alvo * L * B
        s_lote_min = mp.mpf(563) * S

        log.add(mv.dual_numeric("t_un via N*(L+S/B) vs 66584576/10^9", lambda: t_un,
                                lambda: mp.mpf(66584576) / 10**9, tol="1e-95"))
        log.add(mv.dual_numeric("t_bat via L+N*S/B vs 1112576/10^9", lambda: t_bat,
                                lambda: mp.mpf(1112576) / 10**9, tol="1e-95"))
        log.add(mv.dual_numeric("speedup via razao vs 66584576/1112576", lambda: speedup,
                                lambda: mp.mpf(66584576) / 1112576, tol="1e-95"))
        log.add(mv.dual_numeric("over_un via L/(L+S/B) vs 64000/65024", lambda: over_un,
                                lambda: mp.mpf(64000) / 65024, tol="1e-95"))
        log.add(mv.dual_numeric("over_bat via L/t_bat vs 64/1112.576", lambda: over_bat,
                                lambda: mp.mpf(64) / mp.mpf("1112.576"), tol="1e-95"))
        log.add(mv.dual_numeric("S_min via 9*L*B vs 4608000", lambda: s_min,
                                lambda: mp.mpf(4608000), tol="1e-95"))
        log.add(mv.dual_numeric("S_min por pedido 563*8192 vs 4612096", lambda: s_lote_min,
                                lambda: mp.mpf(4612096), tol="1e-95"))
        log.add(mv.interval_bracket(
            "speedup em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(1024) * (ctx.mpf(64) / ctx.mpf(10**6) + ctx.mpf(8192) / (ctx.mpf(8) * ctx.mpf(10**9))))
                        / (ctx.mpf(64) / ctx.mpf(10**6) + ctx.mpf(1024) * ctx.mpf(8192) / (ctx.mpf(8) * ctx.mpf(10**9))),
            lambda: speedup, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "overhead(563) em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(64) / ctx.mpf(10**6)) / (ctx.mpf(64) / ctx.mpf(10**6) + ctx.mpf(563) * ctx.mpf(8192) / (ctx.mpf(8) * ctx.mpf(10**9))),
            lambda: L / (L + 563 * S / B), tol="1e-30", iv_dps=60,
        ))
        if not (L / (L + 562 * S / B) > alvo and L / (L + 563 * S / B) <= alvo):
            raise mv.VerificationError("threshold 562/563 failed at 100 dps")
        refs = {"t_un": t_un, "t_bat": t_bat, "speedup": speedup, "over_un": over_un,
                "over_bat": over_bat, "s_min": s_min, "s_lote_min": s_lote_min}
        rel = {}
        tols = {"t_un": "5e-13", "speedup": "5e-13"}  # soma sequencial de 1024 parcelas no teste Axia
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf(tols.get(name, "1e-15")):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("over_bat <= 10% e over_562 > 10%",
                                 mp.mpf(1) if (over_bat <= alvo and L / (L + 562 * S / B) > alvo) else mp.mpf(0),
                                 mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
