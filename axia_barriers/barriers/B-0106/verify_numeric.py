#!/usr/bin/env python3
"""B-0106 L3 — mpmath >= 100 dps + interval + dual path for skinning cost."""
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
    "fps_base": 4638077648386591793,
    "fps_s8": 4633574048759221297,
    "fps_u8": 4634211233871335529,
    "ratio_split": 4611686018427387904,
    "ratio_single": 4611042647052049262,
    "ganho_single": 4607528849540584369,
    "flop_base": 4711673269395128320,
    "flop_s8": 4716176869022498816,
    "flop_u8": 4715790321965858816,
    "bytes_s8": 4705500748555747328,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0106:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf("1.2e9")
        V = mp.mpf(60000)
        c0 = mp.mpf(24)
        c1 = mp.mpf(36)
        flop_base = V * (c0 + 4 * c1)
        flop_s8 = V * 2 * (c0 + 4 * c1)
        flop_u8 = V * (c0 + 8 * c1)
        fps_base = S / flop_base
        fps_s8 = S / flop_s8
        fps_u8 = S / flop_u8
        ratio_split = flop_s8 / flop_base
        ratio_single = flop_u8 / flop_base
        ganho_single = flop_s8 / flop_u8
        bytes_s8 = V * 2 * 32
        budget = S / 60

        log.add(mv.dual_numeric("FLOP baseline", lambda: V * (c0 + 4 * c1), lambda: mp.mpf(10080000), tol="1e-90"))
        log.add(mv.dual_numeric("FLOP split K=8", lambda: V * 2 * (c0 + 4 * c1), lambda: mp.mpf(20160000), tol="1e-90"))
        log.add(mv.dual_numeric("FLOP single K=8", lambda: V * (c0 + 8 * c1), lambda: mp.mpf(18720000), tol="1e-90"))
        log.add(mv.dual_numeric("orcamento S/60", lambda: S / 60, lambda: mp.mpf(20000000), tol="1e-90"))
        log.add(mv.dual_numeric("fps baseline vs 2500/21", lambda: S / flop_base, lambda: mp.mpf(2500) / 21, tol="1e-90"))
        log.add(mv.dual_numeric("fps split K=8 vs 1250/21", lambda: S / flop_s8, lambda: mp.mpf(1250) / 21, tol="1e-90"))
        log.add(mv.dual_numeric("fps single K=8 vs 2500/39", lambda: S / flop_u8, lambda: mp.mpf(2500) / 39, tol="1e-90"))
        log.add(mv.dual_numeric("razao split vs 2", lambda: flop_s8 / flop_base, lambda: mp.mpf(2), tol="1e-95"))
        log.add(mv.dual_numeric("razao single vs 13/7", lambda: flop_u8 / flop_base, lambda: mp.mpf(13) / 7, tol="1e-90"))
        log.add(mv.dual_numeric("ganho single vs 14/13", lambda: flop_s8 / flop_u8, lambda: mp.mpf(14) / 13, tol="1e-90"))
        log.add(mv.dual_numeric("bytes split vs 3840000", lambda: V * 2 * 32, lambda: mp.mpf(3840000), tol="1e-90"))

        log.add(mv.interval_bracket(
            "intervalo fps split 1250/21",
            lambda ctx: ctx.mpf(1200000000) / (ctx.mpf(60000) * ctx.mpf(2) * ctx.mpf(168)),
            lambda: fps_s8, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo fps single 2500/39",
            lambda ctx: ctx.mpf(1200000000) / (ctx.mpf(60000) * ctx.mpf(312)),
            lambda: fps_u8, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo razao single 13/7",
            lambda ctx: ctx.mpf(312) / ctx.mpf(168),
            lambda: ratio_single, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo ganho 14/13",
            lambda ctx: ctx.mpf(14) / ctx.mpf(13),
            lambda: ganho_single, tol="1e-50", iv_dps=60,
        ))
        # Fraction third path.
        fr = Fraction(14, 13)
        log.add(mv.dual_numeric(
            "ganho 14/13 via Fraction vs mpmath",
            lambda: mp.mpf(fr.numerator) / mp.mpf(fr.denominator),
            lambda: ganho_single, tol="1e-95",
        ))
        if not (fps_s8 < 60 and fps_u8 > 60 and flop_s8 > budget > flop_u8):
            raise mv.VerificationError("budget classification failed")
        log.add({"kind": "inequalities", "label": "20M: flop_base < flop_u8 < budget < flop_s8; fps_split<60<fps_single", "passed": True})

        refs = {
            "fps_base": fps_base, "fps_s8": fps_s8, "fps_u8": fps_u8,
            "ratio_split": ratio_split, "ratio_single": ratio_single,
            "ganho_single": ganho_single, "flop_base": flop_base,
            "flop_s8": flop_s8, "flop_u8": flop_u8, "bytes_s8": bytes_s8,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia B-0106 conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
