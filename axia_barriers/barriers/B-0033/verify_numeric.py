#!/usr/bin/env python3
"""B-0033 L3 — mpmath >=100 dps + interval + dual path for page-cache bypass."""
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
    "taxa_bypass": 4594572339843380019,
    "taxa_quente": 4604930618986332160,
    "expulsoes_base": 4622945017495814144,
    "paginas_stream": 4634204016564240384,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0033:L3_numeric")
    with mp.workdps(100):
        R, B, H = mp.mpf(4), mp.mpf(16), mp.mpf(4)
        acessos = R * (B + H)
        faltas_base = R * (B + H)
        faltas_prot = R * B + H
        acertos_prot = (R - 1) * H
        taxa_prot = acertos_prot / acessos
        taxa_quente = acertos_prot / (R * H)
        expulsoes_base = (R - 1) * H
        paginas_stream = B * R

        log.add(mv.dual_numeric("acessos R*(B+H) vs 80", lambda: acessos, lambda: mp.mpf(80), tol="1e-95"))
        log.add(mv.dual_numeric("faltas bypass R*B+H vs 68", lambda: faltas_prot, lambda: mp.mpf(68), tol="1e-95"))
        log.add(mv.dual_numeric("acertos bypass (R-1)*H vs 12", lambda: acertos_prot, lambda: mp.mpf(12), tol="1e-95"))
        log.add(mv.dual_numeric("taxa global 12/80 vs 0.15", lambda: taxa_prot, lambda: mp.mpf(3) / 20, tol="1e-95"))
        log.add(mv.dual_numeric("taxa quente 12/16 vs 0.75", lambda: taxa_quente, lambda: mp.mpf(3) / 4, tol="1e-95"))
        log.add(mv.dual_numeric("expulsoes quentes base vs 12", lambda: expulsoes_base, lambda: mp.mpf(12), tol="1e-95"))
        frac = Fraction(12, 80)
        log.add(mv.dual_numeric(
            "taxa global via Fraction vs mpmath",
            lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
            lambda: taxa_prot,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "taxa global em intervalo",
            lambda ctx: (ctx.mpf(3) * ctx.mpf(4)) / (ctx.mpf(4) * (ctx.mpf(16) + ctx.mpf(4))),
            lambda: taxa_prot,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "mecanismo 28/288 em intervalo",
            lambda ctx: (ctx.mpf(7) * ctx.mpf(4)) / (ctx.mpf(8) * (ctx.mpf(32) + ctx.mpf(4))),
            lambda: mp.mpf(28) / 288,
            tol="1e-30", iv_dps=60,
        ))
        refs = {
            "taxa_bypass": taxa_prot,
            "taxa_quente": taxa_quente,
            "expulsoes_base": expulsoes_base,
            "paginas_stream": paginas_stream,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("mecanismo taxa quente 28/32 = 0.875", mp.mpf(28) / 32, mp.mpf("0.875"), tol="1e-90"))
        log.add(mv.numeric_close("faltas base 80 > faltas protegidas 68", mp.mpf(1) if faltas_base > faltas_prot else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
