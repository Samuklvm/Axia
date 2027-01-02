#!/usr/bin/env python3
"""B-0064 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "aos": 4732865943703650304,
    "axia": 4722791599694675968,
    "razao": 4616828475821778309,
    "ocupacao": 4605698009383043072,
    "economia": 4712199248270065664,
    "max_err": 4535052767168823296,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0064:L3_numeric")
    with mp.workdps(100):

        N = mp.mpf(2000000); H = mp.mpf(4096); BUD = mp.mpf(67108864)
        aos = mp.mpf(128) * N
        axia = mp.mpf(4) * N + mp.mpf(36) * H + mp.mpf(24) * (N - H)
        razao = aos / axia
        ocupacao = axia / BUD
        economia = BUD - axia
        log.add(mv.dual_numeric("AoS 128*N vs N*16*8", lambda: aos, lambda: N * 16 * 8, tol="1e-95"))
        log.add(mv.dual_numeric("SoA 4N+36H+24(N-H) vs 28N+12H", lambda: axia, lambda: mp.mpf(28) * N + mp.mpf(12) * H, tol="1e-95"))
        log.add(mv.dual_numeric("razao AoS/SoA vs 500000/109471", lambda: razao, lambda: mp.mpf(500000) / 109471, tol="1e-95"))
        log.add(mv.dual_numeric("ocupacao vs 109471/131072", lambda: ocupacao, lambda: mp.mpf(109471) / 131072, tol="1e-95"))
        log.add(mv.interval_bracket("ocupacao em intervalo", lambda ctx: ctx.mpf(56049152) / ctx.mpf(67108864), lambda: ocupacao, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("razao em intervalo", lambda ctx: ctx.mpf(256000000) / ctx.mpf(56049152), lambda: razao, tol="1e-30", iv_dps=60))
        scale = mp.mpf(65536)
        max_err = mp.mpf(0)
        for i in range(256):
            xf = float(i) * 0.37 - 47.123
            q = math.trunc(xf * 65536.0)
            err = abs(mp.mpf(xf) - mp.mpf(q) / scale)
            if err > max_err:
                max_err = err
        if not (0 < max_err < 1 / scale):
            raise mv.VerificationError("erro Q16.16 fora de [0, 1/65536)")
        frac = Fraction(56049152, 67108864)
        log.add(mv.dual_numeric("ocupacao Fraction vs mpf", lambda: mp.mpf(frac.numerator) / frac.denominator, lambda: ocupacao, tol="1e-95"))
        log.add(mv.numeric_close("max_err < 1/65536", mp.mpf(1) if max_err < 1 / scale else mp.mpf(0), mp.mpf(1), tol="1e-95"))
        refs = {"aos": aos, "axia": axia, "razao": razao, "ocupacao": ocupacao, "economia": economia, "max_err": max_err}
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
