#!/usr/bin/env python3
"""B-0080 L3 - mpmath >= 100 dps + interval + dual path for DMA descriptor overhead."""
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
    "rho": 4590068740216009536,
    "eta": 4589691694665811074,
    "beff": 4753036692271758597,
    "tp": 4550176653114903610,
    "td": 4533371180425036273,
    "tt": 4550630000297259097,
    "tc": 4550178424002334686,
    "gain": 4607518770817486747,
    "desc_bytes": 4661225614328463360,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0080:L3_numeric")
    with mp.workdps(100):
        payload = mp.mpf(1048576)
        seg = mp.mpf(4096)
        bw = mp.mpf("6.4e9")
        cd = mp.mpf("48e-9")
        n = payload / seg
        tp = payload / bw
        td = n * cd
        tt = tp + td
        tc = tp + cd
        rho = td / tp
        eta = rho / (1 + rho)
        beff = payload / tt
        gain = tt / tc
        desc_b = n * 16

        log.add(mv.dual_numeric("rho: cd*B/seg vs td/tp", lambda: cd * bw / seg, lambda: td / tp, tol="1e-95"))
        log.add(mv.dual_numeric("eta: rho/(1+rho) vs td/tt", lambda: rho / (1 + rho), lambda: td / tt, tol="1e-95"))
        log.add(mv.dual_numeric("B_eff: B/(1+rho) vs payload/tt", lambda: bw / (1 + rho), lambda: payload / tt, tol="1e-60"))
        log.add(mv.dual_numeric("ganho: tt/tc vs (1+rho)/(1+cd/tp)", lambda: tt / tc, lambda: (1 + rho) / (1 + cd / tp), tol="1e-95"))
        f_eta = Fraction(3, 43)
        log.add(mv.dual_numeric("eta via Fraction 3/43 vs mpmath", lambda: mp.mpf(f_eta.numerator) / mp.mpf(f_eta.denominator), lambda: eta, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo eta [0,1]", lambda ctx: (ctx.mpf(48) * ctx.mpf(6400000000)) / (ctx.mpf(48) * ctx.mpf(6400000000) + ctx.mpf(4096) * ctx.mpf(1000000000)),
                                    lambda: eta, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("intervalo B_eff [B/s]", lambda ctx: (ctx.mpf(1048576) / ctx.mpf(6400000000)) * ctx.mpf(6400000000) / (ctx.mpf(1048576) / ctx.mpf(6400000000) + ctx.mpf(256) * ctx.mpf("48e-9")),
                                    lambda: beff, tol="1e-20", iv_dps=60))

        checks = [
            ("tp = 163.84 us", abs(tp - mp.mpf("0.00016384")) < mp.mpf("1e-100")),
            ("td = 12.288 us", abs(td - mp.mpf("0.000012288")) < mp.mpf("1e-100")),
            ("tt = 176.128 us", abs(tt - mp.mpf("0.000176128")) < mp.mpf("1e-100")),
            ("tc = 163.888 us", abs(tc - mp.mpf("0.000163888")) < mp.mpf("1e-100")),
            ("rho = 0.075", abs(rho - mp.mpf("0.075")) < mp.mpf("1e-95")),
            ("eta = 3/43", abs(eta - mp.mpf(3) / 43) < mp.mpf("1e-95")),
            ("B_eff < B", beff < bw),
            ("gain > 1", gain > 1),
            ("desc_bytes = 4096", abs(desc_b - 4096) < mp.mpf("1e-90")),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas da cena a 100 dps", "passed": True})

        refs = {"rho": rho, "eta": eta, "beff": beff, "tp": tp, "td": td, "tt": tt, "tc": tc, "gain": gain, "desc_bytes": desc_b}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "rho": mp.nstr(rho, 30), "eta": mp.nstr(eta, 30),
                 "B_eff": mp.nstr(beff, 30), "T_total": mp.nstr(tt, 30), "gain": mp.nstr(gain, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
