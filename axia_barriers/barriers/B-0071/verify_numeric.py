#!/usr/bin/env python3
"""B-0071 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "useful": 4701670050044575744,
    "base": 4703265097819095040,
    "axia": 4702039485951508480,
    "util_base": 4604858096548439568,
    "util_axia": 4606569796791882451,
    "ganho": 4608335935851863582,
    "razao_lixo": 4617051872903178627,
    "lixo_axia": 4684447299907092480,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0071:L3_numeric")
    with mp.workdps(100):

        useful = mp.mpf(2076672); base = mp.mpf(2798944); axia_b = mp.mpf(2228224)
        util_base = mp.mpf(64896) / 87467
        util_axia = mp.mpf(507) / 544
        ganho = mp.mpf(87467) / 69632
        razao_lixo = mp.mpf(22571) / 4736
        lixo_axia = mp.mpf(151552)
        log.add(mv.dual_numeric("util 64896*32 vs 2076672", lambda: mp.mpf(64896) * 32, lambda: useful, tol="1e-95"))
        log.add(mv.dual_numeric("util_base useful/base vs 64896/87467", lambda: useful / base, lambda: util_base, tol="1e-95"))
        log.add(mv.dual_numeric("util_axia useful/axia vs 507/544", lambda: useful / axia_b, lambda: util_axia, tol="1e-95"))
        log.add(mv.dual_numeric("ganho base/axia vs 87467/69632", lambda: base / axia_b, lambda: ganho, tol="1e-95"))
        log.add(mv.dual_numeric("razao lixo 722272/151552 vs 22571/4736", lambda: (base - useful) / (axia_b - useful), lambda: razao_lixo, tol="1e-95"))
        log.add(mv.dual_numeric("lixo Axia 2228224-2076672 vs 151552", lambda: axia_b - useful, lambda: lixo_axia, tol="1e-95"))
        log.add(mv.interval_bracket("util_base intervalo", lambda ctx: ctx.mpf(2076672) / ctx.mpf(2798944), lambda: util_base, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("util_axia intervalo", lambda ctx: ctx.mpf(2076672) / ctx.mpf(2228224), lambda: util_axia, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("ganho intervalo", lambda ctx: ctx.mpf(2798944) / ctx.mpf(2228224), lambda: ganho, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("4 passos Axia = 8912896", 4 * axia_b, mp.mpf(8912896), tol="1e-90"))
        log.add(mv.numeric_close("4 passos baseline = 11195776", 4 * base, mp.mpf(11195776), tol="1e-90"))
        refs = {"useful": useful, "base": base, "axia": axia_b, "util_base": util_base, "util_axia": util_axia, "ganho": ganho, "razao_lixo": razao_lixo, "lixo_axia": lixo_axia}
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
