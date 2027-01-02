#!/usr/bin/env python3
"""B-0067 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "val_base": 4676425263070838784,
    "val_axia": 4653062840003854336,
    "razao_val": 4630411511614875756,
    "copy_base": 4701758010974797824,
    "razao_copy": 4634204016564240384,
    "razao_custo": 4631535216785057868,
    "custo_base": 4680084437768077312,
    "custo_axia": 4655314639817539584,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0067:L3_numeric")
    with mp.workdps(100):

        val_base = mp.mpf(45056); val_axia = mp.mpf(1216)
        copy_base = mp.mpf(2097152); copy_axia = mp.mpf(32768)
        custo_base = mp.mpf(77824); custo_axia = mp.mpf(1728)
        razao_val = mp.mpf(704) / 19
        razao_copy = mp.mpf(64)
        razao_custo = mp.mpf(1216) / 27
        log.add(mv.dual_numeric("val_base 512*88 vs 45056", lambda: mp.mpf(512) * 88, lambda: val_base, tol="1e-95"))
        log.add(mv.dual_numeric("val_axia 8*88+512 vs 1216", lambda: mp.mpf(8) * 88 + 512, lambda: val_axia, tol="1e-95"))
        log.add(mv.dual_numeric("razao_val 45056/1216 vs 704/19", lambda: val_base / val_axia, lambda: razao_val, tol="1e-95"))
        log.add(mv.dual_numeric("custo_base 45056+2MiB/64 vs 77824", lambda: val_base + copy_base / 64, lambda: custo_base, tol="1e-95"))
        log.add(mv.dual_numeric("razao_custo 77824/1728 vs 1216/27", lambda: custo_base / custo_axia, lambda: razao_custo, tol="1e-95"))
        log.add(mv.interval_bracket("razao_val intervalo", lambda ctx: ctx.mpf(45056) / ctx.mpf(1216), lambda: razao_val, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("razao_custo intervalo", lambda ctx: ctx.mpf(77824) / ctx.mpf(1728), lambda: razao_custo, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("hits de cache 512-8 = 504", mp.mpf(512 - 8), mp.mpf(504), tol="1e-90"))
        frac = Fraction(2097152, 32768)
        log.add(mv.dual_numeric("razao_copy Fraction vs mpf", lambda: mp.mpf(frac.numerator) / frac.denominator, lambda: copy_base / copy_axia, tol="1e-95"))
        refs = {"val_base": val_base, "val_axia": val_axia, "razao_val": razao_val, "copy_base": copy_base, "razao_copy": razao_copy, "razao_custo": razao_custo, "custo_base": custo_base, "custo_axia": custo_axia}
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
