#!/usr/bin/env python3
"""B-0055 L3 — mpmath >= 100 dps + interval + dual path for minifilter/AV I/O tax."""
from __future__ import annotations
import struct
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "native_ms": 4650981097988598443,
    "base_oh_ms": 4657184542592510635,
    "axia_oh_ms": 4647005263942560428,
    "base_total_ms": 4659127013134914902,
    "axia_total_ms": 4653674168468897792,
    "gain_total": 4612403381467664017,
    "oh_reduction": 4617076811267570785,
    "cache_hit": 4605380978949069210,
}
MEC_BITS = {
    "base_total_ms": 4659127013134914902,
    "axia_total_ms": 4653674168468897792,
    "gain_total": 4612403381467664017,
    "oh_reduction": 4617076811267570785,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0055:L3_numeric")
    with mp.workdps(100):
        N = mp.mpf(5000)
        U = mp.mpf(1000)
        s = mp.mpf("0.5")
        vs = mp.mpf(1200)
        vd = mp.mpf(3000)
        cb = mp.mpf(35)
        cc = mp.mpf(5)
        copen = mp.mpf(10)
        per = cb + s / vs * 1000000
        native = N * s / vd * 1000 + N * copen / 1000
        base_oh = N * per / 1000
        axia_oh = (U * per + (N - U) * cc) / 1000
        base_total = native + base_oh
        axia_total = native + axia_oh
        gain_total = base_total / axia_total
        oh_reduction = base_oh / axia_oh
        cache_hit = (N - U) / N
        refs = {
            "native_ms": native,
            "base_oh_ms": base_oh,
            "axia_oh_ms": axia_oh,
            "base_total_ms": base_total,
            "axia_total_ms": axia_total,
            "gain_total": gain_total,
            "oh_reduction": oh_reduction,
            "cache_hit": cache_hit,
        }

        log.add(mv.dual_numeric(
            "por arquivo via 35+0.5/1200*1e6 vs 1355/3",
            lambda: mp.mpf(35) + mp.mpf("0.5") / mp.mpf(1200) * 1000000,
            lambda: mp.mpf(1355) / 3,
            tol="1e-90",
        ))
        log.add(mv.dual_numeric(
            "T_nativo via 5000*0.5/3000*1000 + 5000*10/1000 vs 2650/3",
            lambda: mp.mpf(5000) * mp.mpf("0.5") / mp.mpf(3000) * 1000 + mp.mpf(5000) * mp.mpf(10) / 1000,
            lambda: mp.mpf(2650) / 3,
            tol="1e-85",
        ))
        log.add(mv.dual_numeric(
            "O_base via 5000*(1355/3)/1000 vs 6775/3",
            lambda: mp.mpf(5000) * (mp.mpf(35) + mp.mpf("0.5") / 1200 * 1000000) / 1000,
            lambda: mp.mpf(6775) / 3,
            tol="1e-85",
        ))
        log.add(mv.dual_numeric(
            "O_axia via (1000*p+4000*5)/1000 vs 1415/3",
            lambda: (mp.mpf(1000) * (mp.mpf(35) + mp.mpf("0.5") / 1200 * 1000000) + mp.mpf(4000) * 5) / 1000,
            lambda: mp.mpf(1415) / 3,
            tol="1e-85",
        ))
        log.add(mv.dual_numeric(
            "T_axia via 2650/3+1415/3 vs 1355",
            lambda: native + axia_oh,
            lambda: mp.mpf(1355),
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "ganho total via T_base/T_axia vs 1885/813",
            lambda: base_total / axia_total,
            lambda: mp.mpf(1885) / 813,
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "reducao do imposto via O_base/O_axia vs 1355/283",
            lambda: base_oh / axia_oh,
            lambda: mp.mpf(1355) / 283,
            tol="1e-80",
        ))
        log.add(mv.dual_numeric(
            "taxa de acerto via 4000/5000 vs 0.8",
            lambda: (mp.mpf(5000) - mp.mpf(1000)) / mp.mpf(5000),
            lambda: mp.mpf("0.8"),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "T_base em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(5000) * ctx.mpf("0.5") / ctx.mpf(3000) * ctx.mpf(1000) + ctx.mpf(5000) * ctx.mpf(10) / ctx.mpf(1000))
                        + ctx.mpf(5000) * (ctx.mpf(35) + ctx.mpf("0.5") / ctx.mpf(1200) * ctx.mpf(1000000)) / ctx.mpf(1000),
            lambda: base_total,
            tol="1e-45",
            iv_dps=80,
        ))
        log.add(mv.interval_bracket(
            "ganho total em intervalo mpmath.iv",
            lambda ctx: ((ctx.mpf(5000) * ctx.mpf("0.5") / ctx.mpf(3000) * ctx.mpf(1000) + ctx.mpf(5000) * ctx.mpf(10) / ctx.mpf(1000))
                         + ctx.mpf(5000) * (ctx.mpf(35) + ctx.mpf("0.5") / ctx.mpf(1200) * ctx.mpf(1000000)) / ctx.mpf(1000))
                        / ((ctx.mpf(5000) * ctx.mpf("0.5") / ctx.mpf(3000) * ctx.mpf(1000) + ctx.mpf(5000) * ctx.mpf(10) / ctx.mpf(1000))
                           + (ctx.mpf(1000) * (ctx.mpf(35) + ctx.mpf("0.5") / ctx.mpf(1200) * ctx.mpf(1000000)) + ctx.mpf(4000) * ctx.mpf(5)) / ctx.mpf(1000)),
            lambda: gain_total,
            tol="1e-45",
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
        log.add(mv.numeric_close("unico varrido permanece positivo", mp.mpf(1) if axia_oh > 0 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("desaceleracao base 377/106", base_total / native, mp.mpf(377) / 106, tol="1e-80"))
        log.add(mv.numeric_close("desaceleracao Axia 813/530", axia_total / native, mp.mpf(813) / 530, tol="1e-80"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
