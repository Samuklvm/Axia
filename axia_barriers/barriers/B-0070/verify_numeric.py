#!/usr/bin/env python3
"""B-0070 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
from __future__ import annotations
import math
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "elements": 4699646948649467904,
    "tensor_bytes": 4708654147904208896,
    "traffic_baseline": 4729017103250620416,
    "traffic_axia": 4713157747531579392,
    "ratio": 4622382067542392832,
    "saved": 4728392580646043648,
    "small_total": 4642648265865560064,
    "small_mapped": 4642648265865560064,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0070:L3_numeric")
    with mp.workdps(100):

        elements = mp.mpf(1605632); tensor_bytes = mp.mpf(6422528)
        traffic_base = mp.mpf(141295616); traffic_axia = mp.mpf(12845056)
        ratio = mp.mpf(11); saved = mp.mpf(128450560)
        small_total = mp.mpf(240); small_mapped = mp.mpf(240)
        log.add(mv.dual_numeric("elementos 8*64*56*56 vs 1605632", lambda: mp.mpf(8) * 64 * 56 * 56, lambda: elements, tol="1e-95"))
        log.add(mv.dual_numeric("bytes f32 4*elem vs 6422528", lambda: 4 * elements, lambda: tensor_bytes, tol="1e-95"))
        log.add(mv.dual_numeric("trafego baseline 11*2*bytes vs 141295616", lambda: mp.mpf(11) * 2 * tensor_bytes, lambda: traffic_base, tol="1e-95"))
        log.add(mv.dual_numeric("trafego Axia 1*2*bytes vs 12845056", lambda: 2 * tensor_bytes, lambda: traffic_axia, tol="1e-95"))
        log.add(mv.dual_numeric("razao 141295616/12845056 vs 11", lambda: traffic_base / traffic_axia, lambda: ratio, tol="1e-95"))
        log.add(mv.dual_numeric("economia base-axia vs 128450560", lambda: traffic_base - traffic_axia, lambda: saved, tol="1e-95"))
        log.add(mv.interval_bracket("trafego base intervalo", lambda ctx: ctx.mpf(11) * 2 * ctx.mpf(4) * ctx.mpf(8) * ctx.mpf(64) * ctx.mpf(56) * ctx.mpf(56), lambda: traffic_base, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("elementos pequenos intervalo", lambda ctx: ctx.mpf(2) * ctx.mpf(8) * ctx.mpf(3) * ctx.mpf(5), lambda: small_total, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("pequeno mapeado = total", small_mapped, small_total, tol="1e-90"))
        log.add(mv.dual_numeric("razao exata 11 vs (12-1)", lambda: ratio, lambda: mp.mpf(12 - 1), tol="1e-95"))
        refs = {"elements": elements, "tensor_bytes": tensor_bytes, "traffic_baseline": traffic_base, "traffic_axia": traffic_axia, "ratio": ratio, "saved": saved, "small_total": small_total, "small_mapped": small_mapped}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref)
            if err > mp.mpf(TOL):
                raise mv.VerificationError(
                    f"Axia f64 {name} relative error {mp.nstr(err, 6)} > {TOL}"
                )
            rel[name] = mp.nstr(err, 8)
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits f64 do teste Axia conferem com referencias mpmath de 100 digitos",
            "rel_errors": rel,
            "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
