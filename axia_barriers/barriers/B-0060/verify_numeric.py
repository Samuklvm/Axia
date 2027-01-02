#!/usr/bin/env python3
"""B-0060 L3 — mpmath >= 100 dps + intervals + dual path for mipmap thrashing."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "t_reload": 4594003723496936347,
    "ratio": 4620723089810759265,
    "fallback": 4604180019048437077,
    "detalhe": 4602678819172646912,
    "swap": 4575989325059511957,
    "tail_share": 4598175219142623226,
    "chain": 4725777208897961984,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0060:L3_numeric")
    with mp.workdps(100):
        chain = mp.mpf(89478484)
        tail = mp.mpf(22369620)
        base = mp.mpf(67108864)
        N = mp.mpf(12)
        B = mp.mpf(8) * 10**9
        t_reload = N * chain / B
        ratio = t_reload * 60
        fallback = mp.mpf(8) / 12
        detalhe = mp.mpf("0.5")
        swap = base / B
        tail_share = tail / chain
        sum_loop = mp.fsum(mp.mpf(4) * mp.power(2, 2 * (12 - i)) for i in range(13))

        log.add(mv.dual_numeric("cadeia via formula (4/3)(2^26-1) vs soma dos 13 niveis", lambda: chain,
                                lambda: sum_loop, tol="1e-95"))
        log.add(mv.dual_numeric("t_reload via 12*chain/8e9 vs 0.134217726", lambda: t_reload,
                                lambda: mp.mpf("0.134217726"), tol="1e-95"))
        log.add(mv.dual_numeric("ratio via t_reload*60 vs 8.05306356", lambda: ratio,
                                lambda: mp.mpf("8.05306356"), tol="1e-95"))
        log.add(mv.dual_numeric("fallback via 8/12 vs 2/3", lambda: fallback,
                                lambda: mp.mpf(2) / 3, tol="1e-95"))
        log.add(mv.dual_numeric("swap via base/B vs 0.008388608", lambda: swap,
                                lambda: mp.mpf("0.008388608"), tol="1e-95"))
        log.add(mv.dual_numeric("tail_share via tail/chain vs 1 - base/chain", lambda: tail_share,
                                lambda: 1 - base / chain, tol="1e-95"))
        log.add(mv.interval_bracket(
            "t_reload em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(12) * ctx.mpf(89478484) / (ctx.mpf(8) * ctx.mpf(10**9)),
            lambda: t_reload, tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "tail_share em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(22369620) / ctx.mpf(89478484),
            lambda: tail_share, tol="1e-30", iv_dps=60,
        ))
        refs = {"t_reload": t_reload, "ratio": ratio, "fallback": fallback, "detalhe": detalhe,
                "swap": swap, "tail_share": tail_share, "chain": chain}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
        log.add(mv.dual_numeric("6 cadeias cabem: 6*89478484 vs 536870904", lambda: 6 * chain,
                                lambda: mp.mpf(536870904), tol="1e-95"))
        log.add(mv.numeric_close("12 caudas + 4 bases + 16 = V",
                                 mp.mpf(12) * tail + 4 * base + 16, mp.mpf(536870912), tol="1e-95"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
