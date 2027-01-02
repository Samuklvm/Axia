#!/usr/bin/env python3
"""B-0038 L3 — mpmath >=100 dps + interval + dual path for double buffering."""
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
    "camada": 4726527808925335552,
    "ram_dupla": 4731031408552706048,
    "folga": 4724276009111650304,
    "t_base": 4620936320981208041,
    "t_duplo": 4617295069601680129,
    "ganho": 4610301231187275936,
    "ocupacao": 4604886105945276416,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0038:L3_numeric")
    with mp.workdps(100):
        L = mp.mpf(100663296)
        B = mp.mpf(268435456)
        N = mp.mpf(24)
        R = mp.mpf(500000000)
        tio = L / R
        tcpu = mp.mpf("0.15")
        ram_dupla = 2 * L
        ram_tripla = 3 * L
        folga = B - ram_dupla
        T1 = N * (tio + tcpu)
        passo = max(tio, tcpu)
        T2 = tio + (N - 1) * passo + tcpu
        G = T1 / T2
        rho = tcpu / tio
        fc = Fraction(15, 100)
        fL = Fraction(100663296, 1)
        fR = Fraction(500000000, 1)
        ftio = fL / fR
        fT1 = Fraction(24) * (ftio + fc)
        fT2 = ftio + Fraction(23) * max(ftio, fc) + fc

        log.add(mv.dual_numeric("t_io = 0.201326592", lambda: tio, lambda: mp.mpf(ftio.numerator) / ftio.denominator, tol="1e-95"))
        log.add(mv.dual_numeric("T1 = 24*(t_io+t_cpu)", lambda: T1, lambda: mp.mpf(fT1.numerator) / fT1.denominator, tol="1e-95"))
        log.add(mv.dual_numeric("T2 = t_io+23*t_io+t_cpu", lambda: T2, lambda: mp.mpf(fT2.numerator) / fT2.denominator, tol="1e-95"))
        log.add(mv.dual_numeric("G = T1/T2", lambda: G, lambda: (mp.mpf(fT1.numerator) / fT1.denominator) / (mp.mpf(fT2.numerator) / fT2.denominator), tol="1e-95"))
        log.add(mv.dual_numeric("rho = t_cpu/t_io", lambda: rho, lambda: mp.mpf(fc.numerator) / fc.denominator / (mp.mpf(ftio.numerator) / ftio.denominator), tol="1e-95"))
        log.add(mv.dual_numeric("RAM dupla = 201326592", lambda: ram_dupla, lambda: mp.mpf(201326592), tol="1e-95"))
        log.add(mv.dual_numeric("folga = 67108864", lambda: folga, lambda: mp.mpf(67108864), tol="1e-95"))
        log.add(mv.dual_numeric("RAM tripla = 301989888", lambda: ram_tripla, lambda: mp.mpf(301989888), tol="1e-95"))
        log.add(mv.interval_bracket(
            "T1 em intervalo",
            lambda ctx: ctx.mpf(24) * (ctx.mpf(100663296) / ctx.mpf(500000000) + ctx.mpf("0.15")),
            lambda: T1,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "T2 em intervalo",
            lambda ctx: ctx.mpf(100663296) / ctx.mpf(500000000)
            + ctx.mpf(23) * ctx.mpf(100663296) / ctx.mpf(500000000) + ctx.mpf("0.15"),
            lambda: T2,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "ganho em intervalo",
            lambda ctx: (ctx.mpf(24) * (ctx.mpf(100663296) / ctx.mpf(500000000) + ctx.mpf("0.15")))
            / (ctx.mpf(100663296) / ctx.mpf(500000000) + ctx.mpf(23) * ctx.mpf(100663296) / ctx.mpf(500000000) + ctx.mpf("0.15")),
            lambda: G,
            tol="1e-30", iv_dps=60,
        ))
        refs = {
            "camada": L,
            "ram_dupla": ram_dupla,
            "folga": folga,
            "t_base": T1,
            "t_duplo": T2,
            "ganho": G,
            "ocupacao": rho,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("RAM dupla <= orcamento", mp.mpf(1) if ram_dupla <= B else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("RAM tripla > orcamento", mp.mpf(1) if ram_tripla > B else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("G > 1 (pipeline ganha)", mp.mpf(1) if G > 1 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("rho = 0.7450580596923828125 exato", rho, mp.mpf(25000000) / 33554432, tol="1e-95"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
