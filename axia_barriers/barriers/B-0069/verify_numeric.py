#!/usr/bin/env python3
"""B-0069 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "custo_base": 4642155684656316416,
    "custo_axia": 4635189178982727680,
    "razao_custo": 4613706864414028511,
    "bytes_base_mb": 4631952216750555136,
    "bytes_axia_mb": 4620693217682128896,
    "razao_bytes": 4618441417868443648,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0069:L3_numeric")
    with mp.workdps(100):

        custo_base = mp.mpf(226); custo_axia = mp.mpf(78)
        razao_custo = mp.mpf(226) / 78
        bytes_base_mb = mp.mpf(48); bytes_axia_mb = mp.mpf(8)
        razao_bytes = mp.mpf(6)
        log.add(mv.dual_numeric("custo_base 34+6*4+12*14 vs 226", lambda: mp.mpf(34) + 6 * 4 + 12 * 14, lambda: custo_base, tol="1e-95"))
        log.add(mv.dual_numeric("custo_axia 42+2*4+2*14 vs 78", lambda: mp.mpf(42) + 2 * 4 + 2 * 14, lambda: custo_axia, tol="1e-95"))
        log.add(mv.dual_numeric("razao 226/78 vs 113/39", lambda: custo_base / custo_axia, lambda: mp.mpf(113) / 39, tol="1e-95"))
        log.add(mv.dual_numeric("bytes_base 12*4 vs 48", lambda: mp.mpf(12) * 4, lambda: bytes_base_mb, tol="1e-95"))
        log.add(mv.dual_numeric("bytes_axia 2*4 vs 8", lambda: mp.mpf(2) * 4, lambda: bytes_axia_mb, tol="1e-95"))
        log.add(mv.dual_numeric("razao_bytes 48/8 vs 6", lambda: bytes_base_mb / bytes_axia_mb, lambda: razao_bytes, tol="1e-95"))
        log.add(mv.interval_bracket("razao custo intervalo", lambda ctx: ctx.mpf(226) / ctx.mpf(78), lambda: razao_custo, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("bytes base intervalo", lambda ctx: ctx.mpf(6) * 2 * ctx.mpf(4), lambda: bytes_base_mb, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("economia 226-78 = 148", custo_base - custo_axia, mp.mpf(148), tol="1e-90"))
        refs = {"custo_base": custo_base, "custo_axia": custo_axia, "razao_custo": razao_custo, "bytes_base_mb": bytes_base_mb, "bytes_axia_mb": bytes_axia_mb, "razao_bytes": razao_bytes}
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
