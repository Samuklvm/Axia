#!/usr/bin/env python3
"""B-0054 L3 — mpmath >= 100 dps + interval + dual path for DPC/ISR latency."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "espera_base": 4616358503040784794,
    "conclusao_base": 4616639978017495450,
    "util_base": 4607632778762754458,
    "conclusao_axia": 4598175219545276416,
    "util_axia": 4589168020290535424,
    "gpu_ms": 4613487458278336102,
    "maior_lote": 4604480259023595110,
    "gain": 4625647177272236442,
}
MEC_BITS = {
    "conclusao_base": 4616639978017495450,
    "conclusao_axia": 4598175219545276416,
    "util_base": 4607632778762754458,
    "util_axia": 4589168020290535424,
    "maior_lote": 4604480259023595110,
    "gain": 4625647177272236442,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0054:L3_numeric")
    with mp.workdps(100):
        T = mp.mpf("4.0")
        audio = mp.mpf("0.25")
        gpu = mp.mpf("2.8")
        outros = [mp.mpf("2.8"), mp.mpf("0.6"), mp.mpf("0.45"), mp.mpf("0.3")]
        espera_base = sum(outros)
        conclusao_base = audio + espera_base
        util_base = conclusao_base / T
        conclusao_axia = audio
        util_axia = conclusao_axia / T
        maior_lote = gpu / 4
        gain = conclusao_base / conclusao_axia
        carga_nucleo = espera_base / 3
        folga_base = T - conclusao_base
        folga_axia = T - conclusao_axia
        refs = {
            "espera_base": espera_base,
            "conclusao_base": conclusao_base,
            "util_base": util_base,
            "conclusao_axia": conclusao_axia,
            "util_axia": util_axia,
            "gpu_ms": gpu,
            "maior_lote": maior_lote,
            "gain": gain,
        }

        log.add(mv.dual_numeric(
            "W via soma da lista vs 83/20",
            lambda: sum([mp.mpf("2.8"), mp.mpf("0.6"), mp.mpf("0.45"), mp.mpf("0.3")]),
            lambda: mp.mpf(83) / 20,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "C_base via 0.25+4.15 vs 22/5",
            lambda: audio + espera_base,
            lambda: mp.mpf(22) / 5,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "U_base via 4.4/4 vs 11/10",
            lambda: conclusao_base / T,
            lambda: mp.mpf(11) / 10,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "U_axia via 0.25/4 vs 1/16",
            lambda: conclusao_axia / T,
            lambda: mp.mpf(1) / 16,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "folga Axia via 4-0.25 vs 15/4",
            lambda: T - conclusao_axia,
            lambda: mp.mpf(15) / 4,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "maior lote via 2.8/4 vs 7/10",
            lambda: gpu / 4,
            lambda: mp.mpf(7) / 10,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "ganho via 4.4/0.25 vs 88/5",
            lambda: conclusao_base / conclusao_axia,
            lambda: mp.mpf(88) / 5,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "carga por nucleo via 4.15/3 vs 83/60",
            lambda: espera_base / 3,
            lambda: mp.mpf(83) / 60,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "conclusao_base em intervalo mpmath.iv",
            lambda ctx: ctx.mpf("0.25") + (ctx.mpf("2.8") + ctx.mpf("0.6") + ctx.mpf("0.45") + ctx.mpf("0.3")),
            lambda: conclusao_base,
            tol="1e-55",
            iv_dps=80,
        ))
        log.add(mv.interval_bracket(
            "ganho 4.4/0.25 em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf("0.25") + ctx.mpf("2.8") + ctx.mpf("0.6") + ctx.mpf("0.45") + ctx.mpf("0.3")) / ctx.mpf("0.25"),
            lambda: gain,
            tol="1e-55",
            iv_dps=80,
        ))

        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        for name, bits in MEC_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia mecanismo f64 {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "mecanismo_bits", "label": "bits f64 de src/mecanismo.ax conferem com as referencias", "passed": True})
        deadline_ok = mp.mpf(1) if conclusao_base > T > conclusao_axia else mp.mpf(0)
        log.add(mv.numeric_close("prazo: C_base > T > C_axia", deadline_ok, mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("folga base = -2/5", folga_base, mp.mpf(-2) / 5, tol="1e-90"))
        log.add(mv.numeric_close("folga axia = 15/4", folga_axia, mp.mpf(15) / 4, tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
