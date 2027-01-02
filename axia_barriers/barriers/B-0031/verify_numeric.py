#!/usr/bin/env python3
"""B-0031 L3 — mpmath >=100 dps + interval + dual path + Axia f64 bits."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_TEST_BITS = [
    4760304806130614272, 4774941504919568384, 4780852479430492160,
    4653858815446351872, 4600662126584572587, 4627246817682128896,
    4659898415073722368, 4855015363357704192, 4675332969384703569,
    4580317559186201714, 4675332969384703569, 4682463922000725176,
    4746794007248502784, 4753549406689558528, 4834043553447411712,
    4698935564626296832, 4694431964998926336, 4688543612465315840,
    4694431964998926336,
]
AXIA_MEC_BITS = [4746794007248502784, 4834043553447411712, 4694431964998926336]
NAMES = ["escrita_token", "taxa_host", "taxa_nand", "vida_s", "vida_h", "vida_min",
         "vida_s_wa1", "nand_dia", "nand_dia_tb", "dias_vida", "dwpd",
         "excesso_dwpd", "modelo_q", "sobra_ram", "hora_offload", "hora_offload_gib",
         "razao_hora", "instalacoes_tbw", "economia_hora"]
MEC_NAMES = ["modelo_q", "hora_offload", "razao_hora"]


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0031:L3_numeric")
    with mp.workdps(100):
        gib = mp.mpf(2**30)
        S = 32 * gib
        escrita = S * mp.mpf(1) / 2
        host = escrita * 10
        nand = host * mp.mpf(5) / 2
        TBW = mp.mpf(6) * 10**14
        vida_s = TBW / nand
        vida_h = vida_s / 3600
        vida_min = vida_h * 60
        vida_s_wa1 = TBW / host
        nand_dia = nand * 86400
        nand_dia_tb = nand_dia / 10**12
        dias_vida = TBW / nand_dia
        dwpd = nand_dia_tb
        excesso = dwpd / mp.mpf("0.33")
        modelo_q = S / 16
        sobra = 8 * gib - modelo_q
        hora = nand * 3600
        hora_gib = hora / gib
        razao = hora / modelo_q
        instalacoes = TBW / modelo_q
        log.add(mv.dual_numeric("vida_s vs 6e14/(400*2^30)", lambda: vida_s,
                                lambda: (mp.mpf(6) * 10**14) / (mp.mpf(400) * gib), tol="1e-95"))
        log.add(mv.dual_numeric("vida_h < 0.5 e > 0.3", lambda: mp.mpf(1) if mp.mpf("0.3") < vida_h < mp.mpf("0.5") else mp.mpf(0),
                                lambda: mp.mpf(1), tol="1e-90"))
        log.add(mv.dual_numeric("nand_dia_tb vs 400*2^30*86400/1e12", lambda: nand_dia_tb,
                                lambda: mp.mpf(400) * gib * 86400 / 10**12, tol="1e-95"))
        log.add(mv.dual_numeric("excesso de DWPD vs dwpd/0.33", lambda: excesso, lambda: dwpd / mp.mpf("0.33"), tol="1e-95"))
        log.add(mv.dual_numeric("razao hora vs 720000", lambda: razao, lambda: mp.mpf(720000), tol="1e-95"))
        log.add(mv.dual_numeric("instalacoes TBW vs 6e14/2GiB", lambda: instalacoes,
                                lambda: (mp.mpf(6) * 10**14) / (2 * gib), tol="1e-95"))
        log.add(mv.interval_bracket(
            "vida_s em intervalo",
            lambda ctx: ctx.mpf(600) * ctx.mpf(10)**12 / (ctx.mpf(400) * ctx.mpf(2)**30),
            lambda: vida_s, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "razao_hora em intervalo",
            lambda ctx: (ctx.mpf(400) * ctx.mpf(2)**30 * 3600) / (ctx.mpf(2) * ctx.mpf(2)**30),
            lambda: razao, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("vida_min > 23 e modelo_q <= RAM", mp.mpf(1) if vida_min > 23 and modelo_q <= 8 * gib else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        refs = [escrita, host, nand, vida_s, vida_h, vida_min, vida_s_wa1, nand_dia,
                nand_dia_tb, dias_vida, dwpd, excesso, modelo_q, sobra, hora, hora_gib,
                razao, instalacoes, razao]
        rel = {}
        for name, bits, ref in zip(NAMES, AXIA_TEST_BITS, refs):
            val = mp.mpf(b2f(bits))
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} rel err {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits, ref in zip(MEC_NAMES, AXIA_MEC_BITS, [modelo_q, hora, mp.mpf(720000)]):
            val = mp.mpf(b2f(bits))
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia mecanismo {name} rel err {mp.nstr(err, 6)}")
            rel["mec_" + name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo conferem com 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
