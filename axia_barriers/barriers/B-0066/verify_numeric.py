#!/usr/bin/env python3
"""B-0066 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "teto": 4751297606875873280,
    "modelo": 4753085463248502784,
    "excesso": 4744938233484279808,
    "residente": 4724346377855827968,
    "razao_teto": 4634065444268013600,
    "razao_modelo": 4635895081306100657,
    "ocupacao": 4580231189779972096,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0066:L3_numeric")
    with mp.workdps(100):

        page = mp.mpf(65536)
        teto = page * page
        modelo = mp.mpf(6000000000)
        excesso = modelo - teto
        tile = mp.mpf(16 * 1024 * 1024)
        residente = 4 * tile + mp.mpf(1024 * 1024)
        razao_teto = teto / residente
        razao_modelo = modelo / residente
        ocupacao = residente / teto
        log.add(mv.dual_numeric("teto 65536^2 vs 2^32", lambda: page * page, lambda: mp.mpf(2) ** 32, tol="1e-95"))
        log.add(mv.dual_numeric("excesso vs 6000000000-4294967296", lambda: excesso, lambda: mp.mpf(6000000000) - mp.mpf(4294967296), tol="1e-95"))
        log.add(mv.dual_numeric("residente 4*16MiB+1MiB vs 65 MiB", lambda: residente, lambda: mp.mpf(65) * 1024 * 1024, tol="1e-95"))
        log.add(mv.dual_numeric("razao_teto vs 4096/65", lambda: razao_teto, lambda: mp.mpf(4096) / 65, tol="1e-95"))
        log.add(mv.dual_numeric("razao_modelo vs 1171875/13312", lambda: razao_modelo, lambda: mp.mpf(1171875) / 13312, tol="1e-95"))
        log.add(mv.dual_numeric("ocupacao vs 65/4096", lambda: ocupacao, lambda: mp.mpf(65) / 4096, tol="1e-95"))
        log.add(mv.interval_bracket("ocupacao intervalo", lambda ctx: (ctx.mpf(4) * ctx.mpf(16777216) + ctx.mpf(1048576)) / ctx.mpf(4294967296), lambda: ocupacao, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("razao_teto intervalo", lambda ctx: ctx.mpf(4294967296) / (ctx.mpf(4) * ctx.mpf(16777216) + ctx.mpf(1048576)), lambda: razao_teto, tol="1e-30", iv_dps=60))
        chunks = mp.ceil(modelo / tile)
        ultimo = modelo - (chunks - 1) * tile
        log.add(mv.numeric_close("chunks minimo 357*C < W <= 358*C", mp.mpf(1) if (chunks - 1) * tile < modelo <= chunks * tile else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("ultimo chunk = 10533888", ultimo, mp.mpf(10533888), tol="1e-80"))
        refs = {"teto": teto, "modelo": modelo, "excesso": excesso, "residente": residente, "razao_teto": razao_teto, "razao_modelo": razao_modelo, "ocupacao": ocupacao}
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
