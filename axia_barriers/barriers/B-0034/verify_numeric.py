#!/usr/bin/env python3
"""B-0034 L3 — mpmath >=100 dps + interval + dual path for sector amplification."""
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
    "amp_esp": 4656722014701092864,
    "amp_emp": 4607182418800017408,
    "lidos_esp": 4715268809856909312,
    "payload": 4665729213955833856,
    "setor_por_peso": 4656722014701092864,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0034:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf(4096)
        b = mp.mpf(2)
        N = mp.mpf(4096)
        Nm = mp.mpf(2048)
        payload = N * b
        lidos_esp = N * S
        amp_esp = lidos_esp / payload
        setores_emp = mp.ceil(payload / S)
        lidos_emp = setores_emp * S
        amp_emp = lidos_emp / payload
        S_por_b = S / b

        log.add(mv.dual_numeric("payload N*b vs 8192", lambda: payload, lambda: mp.mpf(8192), tol="1e-95"))
        log.add(mv.dual_numeric("lidos esparsos N*S vs 16777216", lambda: lidos_esp, lambda: mp.mpf(16777216), tol="1e-95"))
        log.add(mv.dual_numeric("amplificacao S/b vs 2048", lambda: amp_esp, lambda: mp.mpf(2048), tol="1e-95"))
        log.add(mv.dual_numeric("setores empacotados ceil vs 2", lambda: setores_emp, lambda: mp.mpf(2), tol="1e-95"))
        log.add(mv.dual_numeric("lidos empacotados vs 8192", lambda: lidos_emp, lambda: mp.mpf(8192), tol="1e-95"))
        log.add(mv.dual_numeric("amplificacao empacotada vs 1", lambda: amp_emp, lambda: mp.mpf(1), tol="1e-95"))
        log.add(mv.dual_numeric("S/b = setor/peso vs 2048", lambda: S_por_b, lambda: mp.mpf(2048), tol="1e-95"))
        frac = Fraction(4096 * 4096, 4096 * 2)
        log.add(mv.dual_numeric(
            "A_esparso via Fraction vs mpmath",
            lambda: mp.mpf(frac.numerator) / mp.mpf(frac.denominator),
            lambda: amp_esp,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "A_esparso 4096/2 em intervalo",
            lambda ctx: ctx.mpf(4096) / ctx.mpf(2),
            lambda: amp_esp,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.dual_numeric("mecanismo N=2048 lidos 8388608", lambda: Nm * S, lambda: mp.mpf(8388608), tol="1e-95"))
        log.add(mv.dual_numeric("mecanismo reducao 8MiB/4KiB vs 2048", lambda: (Nm * S) / (mp.ceil(Nm * b / S) * S), lambda: mp.mpf(2048), tol="1e-95"))
        refs = {
            "amp_esp": amp_esp,
            "amp_emp": amp_emp,
            "lidos_esp": lidos_esp,
            "payload": payload,
            "setor_por_peso": S_por_b,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("ceil(Nb/S)=2 para U=2S", mp.mpf(1) if math.ceil(8192 / 4096) == 2 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
