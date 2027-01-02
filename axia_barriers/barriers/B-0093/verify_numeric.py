#!/usr/bin/env python3
"""B-0093 L3 — mpmath >= 100 dps + interval + dual path for the solid-archive seek wall."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "pior": 4617321147461135237,
    "media": 4612879472328641085,
    "bloco": 4588087156379966505,
    "ganho_pior": 4636103972657037312,
    "ganho_medio": 4631670741773844479,
    "solido_comp": 4726483295884279808,
    "bloco_comp": 4728161017484279808,
    "penalidade": 4717476096629538816,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0093:L3_numeric")
    with mp.workdps(100):
        f = mp.mpf(4000000)
        D = mp.mpf(80000000)
        s = mp.mpf(5) / 1000
        pior = s + mp.mpf(100) * f / D
        media = s + mp.mpf(101) / 2 * f / D
        bloco = s + f / D
        ganho_pior = pior / bloco
        ganho_medio = media / bloco
        U = mp.mpf(400000000)
        solido_comp = U / 4
        bloco_comp = U / (mp.mpf(32) / 10)
        penalidade = bloco_comp - solido_comp

        log.add(mv.dual_numeric("pior vs 1001/200", lambda: pior, lambda: mp.mpf(1001) / 200, tol="1e-95"))
        log.add(mv.dual_numeric("media vs 253/100", lambda: media, lambda: mp.mpf(253) / 100, tol="1e-95"))
        log.add(mv.dual_numeric("bloco vs 11/200", lambda: bloco, lambda: mp.mpf(11) / 200, tol="1e-95"))
        log.add(mv.dual_numeric("ganho pior vs 91", lambda: ganho_pior, lambda: mp.mpf(91), tol="1e-95"))
        log.add(mv.dual_numeric("ganho medio vs 46", lambda: ganho_medio, lambda: mp.mpf(46), tol="1e-95"))
        log.add(mv.dual_numeric("solido comprimido vs 1e8", lambda: solido_comp, lambda: mp.mpf(100000000), tol="1e-95"))
        log.add(mv.dual_numeric("blocos comprimidos vs 1.25e8", lambda: bloco_comp, lambda: mp.mpf(125000000), tol="1e-95"))
        log.add(mv.dual_numeric("penalidade vs 25e6", lambda: penalidade, lambda: mp.mpf(25000000), tol="1e-95"))
        log.add(mv.interval_bracket(
            "pior em intervalo iv",
            lambda ctx: ctx.mpf(5) / ctx.mpf(1000) + ctx.mpf(100) * ctx.mpf(4000000) / ctx.mpf(80000000),
            lambda: pior, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "media em intervalo iv",
            lambda ctx: ctx.mpf(5) / ctx.mpf(1000) + ctx.mpf(101) / ctx.mpf(2) * ctx.mpf(4000000) / ctx.mpf(80000000),
            lambda: media, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket(
            "penalidade em intervalo iv",
            lambda ctx: ctx.mpf(400000000) / (ctx.mpf(32) / ctx.mpf(10)) - ctx.mpf(400000000) / ctx.mpf(4),
            lambda: penalidade, tol="1e-30", iv_dps=60))

        refs = {
            "pior": pior,
            "media": media,
            "bloco": bloco,
            "ganho_pior": ganho_pior,
            "ganho_medio": ganho_medio,
            "solido_comp": solido_comp,
            "bloco_comp": bloco_comp,
            "penalidade": penalidade,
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

        twenty_solid = media * 20
        twenty_block = bloco * 20
        ok = mp.mpf(1) if (pior > media > bloco > 0 and twenty_solid > 50 and twenty_block < 2
                           and abs(penalidade / solido_comp * 100 - 25) < mp.mpf("1e-80")) else mp.mpf(0)
        log.add(mv.numeric_close("ordem pior>media>bloco, 20 buscas e penalidade 25%", ok, mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
