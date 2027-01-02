#!/usr/bin/env python3
"""B-0068 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "limite": 4656722014701092864,
    "t2066": 4656721662857371976,
    "t2067": 4656722102662023086,
    "pico": 4649104598143860736,
    "folga": 4653775323538653184,
    "ocupacao": 4599565002242785280,
    "estresse": 4650511973027414016,
}
TOL = "1e-15"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0068:L3_numeric")
    with mp.workdps(100):

        limite = mp.mpf(2048)
        t2066 = mp.mpf(51198) / 25
        t2067 = mp.mpf(51201) / 25
        pico = mp.mpf(670); folga = mp.mpf(1378)
        ocupacao = mp.mpf(335) / 1024
        estresse = mp.mpf(830)
        log.add(mv.dual_numeric("t2066 1800+0,12*2066 vs 51198/25", lambda: mp.mpf(1800) + mp.mpf("0.12") * 2066, lambda: t2066, tol="1e-90"))
        log.add(mv.dual_numeric("t2067 1800+0,12*2067 vs 51201/25", lambda: mp.mpf(1800) + mp.mpf("0.12") * 2067, lambda: t2067, tol="1e-90"))
        log.add(mv.dual_numeric("pico 350+160+64+96 vs 670", lambda: mp.mpf(350) + 160 + 64 + 96, lambda: pico, tol="1e-95"))
        log.add(mv.dual_numeric("folga 2048-670 vs 1378", lambda: limite - pico, lambda: folga, tol="1e-95"))
        log.add(mv.dual_numeric("ocupacao 670/2048 vs 335/1024", lambda: pico / limite, lambda: mp.mpf(335) / 1024, tol="1e-95"))
        log.add(mv.interval_bracket("pico intervalo", lambda ctx: ctx.mpf(350) + ctx.mpf(160) + ctx.mpf(64) + ctx.mpf(96), lambda: pico, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("ocupacao intervalo", lambda ctx: ctx.mpf(670) / ctx.mpf(2048), lambda: ocupacao, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("t2066 <= 2048 < t2067", mp.mpf(1) if t2066 <= limite < t2067 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("estresse 670+160 = 830", pico + 160, estresse, tol="1e-90"))
        refs = {"limite": limite, "t2066": t2066, "t2067": t2067, "pico": pico, "folga": folga, "ocupacao": ocupacao, "estresse": estresse}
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
