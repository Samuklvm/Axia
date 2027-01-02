#!/usr/bin/env python3
"""B-0015 L3 — mpmath 130 dps + interval + dual path for the power/thermal wall."""
from __future__ import annotations
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

BITS = [
    4642648265865560064,  # p_chip_max = 240
    4645052238088529510,  # t_j_base = 360.65
    4644216609251419750,  # t_j_mec = 313.15
    4671501650001657856,  # p_it_base = 21000
    4674387868024569856,  # p_total_base = 31500
    4638821965400899584,  # i_base = 131.25
    4662263553305083904,  # p_it_mec = 5040
    4662540630235283456,  # p_total_mec = 5292
    4626899740918598861,  # i_mec = 22.05
    4623507967449235456,  # serv_base = 13
    4635259547726905344,  # serv_mec = 79
    4618528025553585388,  # ganho = 79/13
    4602941829390885349,  # utilizacao = 0.5292
    4672933214141022208,  # poupado = 26208
    4605669209325220921,  # fracao_poupada = 0.832
    4631060879324304725,  # razao_refrig = 125/3
]
NAMES = ["p_chip_max", "t_j_base", "t_j_mec", "p_it_base", "p_total_base", "i_base",
         "p_it_mec", "p_total_mec", "i_mec", "serv_base", "serv_mec", "ganho",
         "utilizacao", "poupado", "fracao_poupada", "razao_refrig"]


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0015:L3_numeric")
    with mp.workdps(130):
        P_feed = mp.mpf(10000)
        V = mp.mpf(240)
        T_amb = mp.mpf("298.15")
        T_jmax = mp.mpf("358.15")
        R_th = mp.mpf("0.25")
        p_base = mp.mpf(250)
        p_mec = mp.mpf(60)
        pue_base = mp.mpf("1.5")
        pue_mec = mp.mpf("1.05")

        p_chip_max = (T_jmax - T_amb) / R_th
        t_j_base = T_amb + R_th * p_base
        t_j_mec = T_amb + R_th * p_mec
        p_it_base = mp.mpf(84) * p_base
        p_total_base = p_it_base * pue_base
        i_base = p_total_base / V
        p_it_mec = mp.mpf(84) * p_mec
        p_total_mec = p_it_mec * pue_mec
        i_mec = p_total_mec / V
        serv_base = mp.floor(P_feed / (mp.mpf(2) * p_base * pue_base))
        serv_mec = mp.floor(P_feed / (mp.mpf(2) * p_mec * pue_mec))
        ganho = serv_mec / serv_base
        utilizacao = p_total_mec / P_feed
        poupado = p_total_base - p_total_mec
        fracao = poupado / p_total_base
        refrig_base = p_total_base - p_it_base
        refrig_mec = p_total_mec - p_it_mec
        razao = refrig_base / refrig_mec

        log.add(mv.numeric_close("p_chip_max = 240 W exato", p_chip_max, mp.mpf(240), tol="1e-100"))
        log.add(mv.numeric_close("t_j_base = 360.65 K", t_j_base, mp.mpf("360.65"), tol="1e-100"))
        log.add(mv.numeric_close("t_j_mec = 313.15 K", t_j_mec, mp.mpf("313.15"), tol="1e-100"))
        log.add(mv.numeric_close("margem termica = 45 K", T_jmax - t_j_mec, mp.mpf(45), tol="1e-100"))

        log.add(mv.dual_numeric("p_chip_max: (Tjmax-Tamb)/Rth vs 60/0.25", lambda: (T_jmax - T_amb) / R_th,
                                lambda: mp.mpf(60) / R_th, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("total base: 84*250*1.5 vs 31500", lambda: mp.mpf(84) * p_base * pue_base,
                                lambda: mp.mpf(31500), tol="1e-110", dps=130))
        log.add(mv.dual_numeric("total mec: 84*60*1.05 vs 5292", lambda: mp.mpf(84) * p_mec * pue_mec,
                                lambda: mp.mpf(5292), tol="1e-110", dps=130))
        log.add(mv.dual_numeric("I base: total/240 vs 131.25", lambda: p_total_base / V,
                                lambda: mp.mpf("131.25"), tol="1e-110", dps=130))
        log.add(mv.dual_numeric("I mec: total/240 vs 22.05", lambda: p_total_mec / V,
                                lambda: mp.mpf("22.05"), tol="1e-110", dps=130))
        log.add(mv.dual_numeric("ganho: 79/13 vs 6.076923...", lambda: mp.mpf(79) / 13,
                                lambda: serv_mec / serv_base, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("ganho: 79/13 vs Fraction(79,13)", lambda: mp.mpf(79) / 13,
                                lambda: mp.mpf(Fraction(79, 13).numerator) / Fraction(79, 13).denominator, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("utilizacao: 5292/10000 vs 1323/2500", lambda: p_total_mec / P_feed,
                                lambda: mp.mpf(1323) / 2500, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("economia: 31500-5292 vs 26208", lambda: p_total_base - p_total_mec,
                                lambda: mp.mpf(26208), tol="1e-110", dps=130))
        log.add(mv.dual_numeric("fracao: 26208/31500 vs 104/125", lambda: (p_total_base - p_total_mec) / p_total_base,
                                lambda: mp.mpf(104) / 125, tol="1e-110", dps=130))
        log.add(mv.dual_numeric("razao refrig: 10500/252 vs 125/3", lambda: (p_total_base - p_it_base) / (p_total_mec - p_it_mec),
                                lambda: mp.mpf(125) / 3, tol="1e-110", dps=130))

        log.add(mv.interval_bracket("interval p_chip_max", lambda ctx: (ctx.mpf(35815) / 100 - ctx.mpf(29815) / 100) / (ctx.mpf(1) / 4), lambda: p_chip_max, tol="1e-70", iv_dps=80, ref_dps=130))
        log.add(mv.interval_bracket("interval t_j_base", lambda ctx: ctx.mpf(29815) / 100 + (ctx.mpf(1) / 4) * ctx.mpf(250), lambda: t_j_base, tol="1e-70", iv_dps=80, ref_dps=130))
        log.add(mv.interval_bracket("interval total_base", lambda ctx: ctx.mpf(84) * ctx.mpf(250) * (ctx.mpf(3) / 2), lambda: p_total_base, tol="1e-60", iv_dps=80, ref_dps=130))
        log.add(mv.interval_bracket("interval total_mec", lambda ctx: ctx.mpf(84) * ctx.mpf(60) * (ctx.mpf(105) / 100), lambda: p_total_mec, tol="1e-60", iv_dps=80, ref_dps=130))
        log.add(mv.interval_bracket("interval ganho", lambda ctx: ctx.mpf(79) / ctx.mpf(13), lambda: ganho, tol="1e-70", iv_dps=80, ref_dps=130))
        log.add(mv.interval_bracket("interval utilizacao", lambda ctx: ctx.mpf(5292) / ctx.mpf(10000), lambda: utilizacao, tol="1e-70", iv_dps=80, ref_dps=130))
        log.add(mv.interval_bracket("interval razao_refrig", lambda ctx: (ctx.mpf(31500) - ctx.mpf(21000)) / (ctx.mpf(5292) - ctx.mpf(5040)), lambda: razao, tol="1e-60", iv_dps=80, ref_dps=130))

        refs = {
            "p_chip_max": p_chip_max, "t_j_base": t_j_base, "t_j_mec": t_j_mec,
            "p_it_base": p_it_base, "p_total_base": p_total_base, "i_base": i_base,
            "p_it_mec": p_it_mec, "p_total_mec": p_total_mec, "i_mec": i_mec,
            "serv_base": serv_base, "serv_mec": serv_mec, "ganho": ganho,
            "utilizacao": utilizacao, "poupado": poupado, "fracao_poupada": fracao,
            "razao_refrig": razao,
        }
        rel = {}
        for name, bits in zip(NAMES, BITS):
            val = mp.mpf(b2f(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-14"):
                raise mv.VerificationError(f"Axia f64 {name} rel err {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "16 bits f64 do teste Axia conferem com referencias de 130 digitos (erro rel <= 1e-14)", "rel_errors": rel, "passed": True})
        log.add({"kind": "values", "label": "valores principais (130 dps)",
                 "p_chip_max": mp.nstr(p_chip_max, 30), "t_j_base": mp.nstr(t_j_base, 30),
                 "p_total_base": mp.nstr(p_total_base, 30), "p_total_mec": mp.nstr(p_total_mec, 30),
                 "ganho": mp.nstr(ganho, 30), "razao_refrig": mp.nstr(razao, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
