#!/usr/bin/env python3
"""B-0083 L3 - mpmath >= 100 dps + interval + dual path for APST exit latency."""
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
    "lat1": 4578128796883924864,
    "lat120": 4551510721646314285,
    "gain": 4633711435354996735,
    "imposto1": 4607107979136755086,
    "imposto120": 4602678819172646912,
    "iops1": 4635516015629238814,
    "iops120": 4662219572839972864,
    "k_estrela": 4638144666238189568,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0083:L3_numeric")
    with mp.workdps(100):
        t_io = mp.mpf("0.0001")
        L = mp.mpf("0.012")
        Kstar = L / t_io
        lat1 = t_io + L
        lat120 = t_io + L / 120
        lat119 = t_io + L / 119
        gain = lat1 / lat120
        imp1 = L / lat1
        imp120 = (L / 120) / lat120
        iops1 = 1 / lat1
        iops120 = 1 / lat120

        log.add(mv.dual_numeric("lat(1): t_io+L vs 121/10000", lambda: t_io + L, lambda: mp.mpf(121) / 10000, tol="1e-95"))
        log.add(mv.dual_numeric("lat(120): t_io+L/120 vs 1/5000", lambda: t_io + L / 120, lambda: mp.mpf(1) / 5000, tol="1e-95"))
        log.add(mv.dual_numeric("ganho: lat1/lat120 vs (K*+1)/2", lambda: lat1 / lat120, lambda: (Kstar + 1) / 2, tol="1e-90"))
        log.add(mv.dual_numeric("imposto N=1: L/lat1 vs 120/121", lambda: L / lat1, lambda: mp.mpf(120) / 121, tol="1e-95"))
        log.add(mv.dual_numeric("imposto K=120: (L/120)/lat120 vs 1/2", lambda: (L / 120) / lat120, lambda: mp.mpf(1) / 2, tol="1e-95"))
        log.add(mv.dual_numeric("IOPS N=1: 1/lat1 vs 10000/121", lambda: 1 / lat1, lambda: mp.mpf(10000) / 121, tol="1e-80"))
        f_gain = Fraction(121, 2)
        log.add(mv.dual_numeric("ganho via Fraction 121/2 vs mpmath", lambda: mp.mpf(f_gain.numerator) / mp.mpf(f_gain.denominator), lambda: gain, tol="1e-90"))
        log.add(mv.interval_bracket("intervalo lat(120) [s]", lambda ctx: ctx.mpf("0.0001") + ctx.mpf("0.012") / ctx.mpf(120),
                                    lambda: lat120, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("intervalo ganho [1,100]", lambda ctx: (ctx.mpf("0.0001") + ctx.mpf("0.012")) / (ctx.mpf("0.0001") + ctx.mpf("0.012") / ctx.mpf(120)),
                                    lambda: gain, tol="1e-25", iv_dps=60))

        checks = [
            ("K* = 120", abs(Kstar - 120) < mp.mpf("1e-90")),
            ("lat1 = 0.0121", abs(lat1 - mp.mpf("0.0121")) < mp.mpf("1e-100")),
            ("lat120 = 0.0002", abs(lat120 - mp.mpf("0.0002")) < mp.mpf("1e-100")),
            ("lat119 > lat120", lat119 > lat120),
            ("ganho = 60.5", abs(gain - mp.mpf("60.5")) < mp.mpf("1e-90")),
            ("imposto1 = 120/121", abs(imp1 - mp.mpf(120) / 121) < mp.mpf("1e-95")),
            ("imposto120 = 0.5", abs(imp120 - mp.mpf("0.5")) < mp.mpf("1e-95")),
            ("iops120 = 5000", abs(iops120 - 5000) < mp.mpf("1e-80")),
            ("imposto K=119 > 0.5", (L / 119) / lat119 > mp.mpf("0.5")),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas a 100 dps", "passed": True})

        refs = {"lat1": lat1, "lat120": lat120, "gain": gain, "imposto1": imp1, "imposto120": imp120,
                "iops1": iops1, "iops120": iops120, "k_estrela": Kstar}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "K*": mp.nstr(Kstar, 30), "lat1": mp.nstr(lat1, 30),
                 "lat120": mp.nstr(lat120, 30), "ganho": mp.nstr(gain, 30), "imposto1": mp.nstr(imp1, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
