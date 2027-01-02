#!/usr/bin/env python3
"""B-0117 L3 — mpmath >= 100 dps + interval + dual path for PLT/relocation bloat."""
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
    "per_symbol": 4631952216750555136,
    "header": 4630826316843712512,
    "base_bytes": 4681494561430700032,
    "base_pages": 4627730092099895296,
    "base_resident": 4681773287628341248,
    "mec_bytes": 4672495608513167360,
    "mec_pages": 4619567317775286272,
    "mec_resident": 4673610513303732224,
    "saved": 4679802962791366656,
    "ratio_bytes": 4616178640805097926,
    "ratio_pages": 4615224560991750437,
    "ratio_symbols": 4616189618054758400,
}
MEC_BITS = {"bytes": 4672495608513167360, "ratio": 4615224560991750437}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0117:L3_numeric")
    with mp.workdps(100):
        per_symbol = mp.mpf(16) + 8 + 24
        header = mp.mpf(3) * 8 + 16
        base_bytes = mp.mpf(2048) * per_symbol + header
        mec_bytes = mp.mpf(512) * per_symbol + header
        base_pages = mp.mpf(25)
        mec_pages = mp.mpf(7)
        base_res = base_pages * 4096
        mec_res = mec_pages * 4096
        saved = base_bytes - mec_bytes
        ratio_bytes = base_bytes / mec_bytes
        ratio_pages = base_res / mec_res
        ratio_symbols = mp.mpf(2048) / 512

        log.add(mv.dual_numeric(
            "por simbolo via 16+8+24 vs 48",
            lambda: mp.mpf(16) + 8 + 24,
            lambda: mp.mpf(48),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "baseline 2048*48+40 vs 98344",
            lambda: mp.mpf(2048) * 48 + 40,
            lambda: mp.mpf(98344),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "mecanismo 512*48+40 vs 24616",
            lambda: mp.mpf(512) * 48 + 40,
            lambda: mp.mpf(24616),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "economia 1536*48 vs 98344-24616",
            lambda: mp.mpf(1536) * 48,
            lambda: mp.mpf(98344) - 24616,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao de paginas via Fraction(25,7) vs 102400/28672",
            lambda: mp.mpf(Fraction(25, 7).numerator) / mp.mpf(Fraction(25, 7).denominator),
            lambda: base_res / mec_res,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao de bytes via Fraction(98344,24616) vs mpmath",
            lambda: mp.mpf(Fraction(98344, 24616).numerator) / mp.mpf(Fraction(98344, 24616).denominator),
            lambda: base_bytes / mec_bytes,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "razao de bytes em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(98344) / ctx.mpf(24616),
            lambda: ratio_bytes,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "razao de paginas 25/7 em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(102400) / ctx.mpf(28672),
            lambda: ratio_pages,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("residente baseline = 102400", base_res, mp.mpf(102400), tol="1e-90"))
        log.add(mv.numeric_close("residente mecanismo = 28672", mec_res, mp.mpf(28672), tol="1e-90"))
        log.add(mv.numeric_close("sobra 40 B no baseline", mp.mpf(98344) - 24 * 4096, mp.mpf(40), tol="1e-90"))

        refs = {"per_symbol": per_symbol, "header": header, "base_bytes": base_bytes,
                "base_pages": base_pages, "base_resident": base_res, "mec_bytes": mec_bytes,
                "mec_pages": mec_pages, "mec_resident": mec_res, "saved": saved,
                "ratio_bytes": ratio_bytes, "ratio_pages": ratio_pages, "ratio_symbols": ratio_symbols}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = {"bytes": mec_bytes, "ratio": ratio_pages}[name]
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
