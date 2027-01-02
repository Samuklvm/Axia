#!/usr/bin/env python3
"""B-0037 L3 — mpmath >=100 dps + interval + dual path for the cold-load wall."""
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
    "total": 4624868271574174588,
    "camada": 4732157308459548672,
    "primeiro": 4606853873064692604,
    "ganho": 4625196817309499392,
    "disco_b_s": 4737168216739020800,
    "modelo_bytes": 4754675306596401152,
    "so_io": 4624652098792060804,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0037:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf(7516192768)
        L = mp.mpf(32)
        R = mp.mpf(500000000)
        o = mp.mpf("0.012")
        k = mp.mpf(2)
        Sl = S / L
        u = Sl / R + o
        total = L * u
        Tfirst = k * u
        G = total / Tfirst
        Tio = S / R
        overhead = L * o
        tf = Fraction(7516192768, 32 * 500000000) + Fraction(12, 1000)

        log.add(mv.dual_numeric("S_l = 234881024", lambda: Sl, lambda: mp.mpf(234881024), tol="1e-95"))
        log.add(mv.dual_numeric("u = 0.481762048", lambda: u, lambda: mp.mpf(tf.numerator) / mp.mpf(tf.denominator), tol="1e-95"))
        log.add(mv.dual_numeric("T_cold = 15.416385536", lambda: total, lambda: L * (mp.mpf(tf.numerator) / mp.mpf(tf.denominator)), tol="1e-95"))
        log.add(mv.dual_numeric("T_first = 0.963524096", lambda: Tfirst, lambda: k * (mp.mpf(tf.numerator) / mp.mpf(tf.denominator)), tol="1e-95"))
        log.add(mv.dual_numeric("G = 16", lambda: G, lambda: mp.mpf(16), tol="1e-95"))
        log.add(mv.dual_numeric("T_io = 15.032385536", lambda: Tio, lambda: mp.mpf(15032385536) / mp.mpf(1000000000), tol="1e-95"))
        log.add(mv.dual_numeric("overhead 32*0.012 = 0.384", lambda: overhead, lambda: mp.mpf("0.384"), tol="1e-95"))
        log.add(mv.dual_numeric("T_cold = T_io + overhead", lambda: total - Tio, lambda: overhead, tol="1e-95"))
        log.add(mv.interval_bracket(
            "T_cold em intervalo",
            lambda ctx: ctx.mpf(32) * (ctx.mpf(7516192768) / (ctx.mpf(32) * ctx.mpf(500000000)) + ctx.mpf("0.012")),
            lambda: total,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "T_first em intervalo",
            lambda ctx: ctx.mpf(2) * (ctx.mpf(7516192768) / (ctx.mpf(32) * ctx.mpf(500000000)) + ctx.mpf("0.012")),
            lambda: Tfirst,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "G = 16 em intervalo",
            lambda ctx: (ctx.mpf(32) * (ctx.mpf(7516192768) / (ctx.mpf(32) * ctx.mpf(500000000)) + ctx.mpf("0.012")))
            / (ctx.mpf(2) * (ctx.mpf(7516192768) / (ctx.mpf(32) * ctx.mpf(500000000)) + ctx.mpf("0.012"))),
            lambda: G,
            tol="1e-30", iv_dps=60,
        ))

        refs = {
            "total": total,
            "camada": Sl,
            "primeiro": Tfirst,
            "ganho": G,
            "disco_b_s": R,
            "modelo_bytes": S,
            "so_io": Tio,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("T_first < T_cold", mp.mpf(1) if Tfirst < total else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("T_io < T_cold", mp.mpf(1) if Tio < total else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("G exato = 16", G, mp.mpf(16), tol="1e-95"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
