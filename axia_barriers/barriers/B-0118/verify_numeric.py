#!/usr/bin/env python3
"""B-0118 L3 — mpmath >= 100 dps + interval + dual path for compatibility tax."""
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
    "wsl_mem": 4657847914607935488,
    "proton_mem": 4647873145120751616,
    "native_mem": 4638707616191610880,
    "wsl_ratio": 4626322717216342016,
    "proton_ratio": 4616347947729158144,
    "t60_wsl": 4609164002636060426,
    "t60_proton": 4607542706770207048,
    "t60_native": 4599075939470750515,
    "pct_wsl": 4612586738352862003,
    "pct_proton": 4610785298501913805,
    "pct_native": 4602678819172646912,
    "wsl_saved": 4657566439631224832,
}
MEC_BITS = {"ratio": 4626322717216342016, "economia_pct": 4635271275850934955}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0118:L3_numeric")
    with mp.workdps(100):
        wsl_mem = mp.mpf(512) + 2048
        proton_mem = mp.mpf(350) + 180
        native_mem = mp.mpf(64) + 64
        wsl_ratio = wsl_mem / native_mem
        proton_ratio = proton_mem / native_mem
        t60_wsl = mp.mpf(200000) * 120 * 60 / 10**9
        t60_proton = mp.mpf(200000) * 90 * 60 / 10**9
        t60_native = mp.mpf(200000) * 25 * 60 / 10**9
        pct_wsl = mp.mpf(200000) * 120 / 10**7
        pct_proton = mp.mpf(200000) * 90 / 10**7
        pct_native = mp.mpf(200000) * 25 / 10**7
        wsl_saved = wsl_mem - native_mem
        economia_pct = mp.mpf(19000000) * 100 / 24000000

        log.add(mv.dual_numeric(
            "WSL2 via 512+2048 vs 2560 MB",
            lambda: mp.mpf(512) + 2048,
            lambda: mp.mpf(2560),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "razao Proton/nativo via Fraction(265,64) vs 530/128",
            lambda: mp.mpf(Fraction(265, 64).numerator) / mp.mpf(Fraction(265, 64).denominator),
            lambda: mp.mpf(530) / 128,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "tempo WSL2 60 s via 200000*120*60/1e9 vs 1.44",
            lambda: mp.mpf(200000) * 120 * 60 / 10**9,
            lambda: mp.mpf(144) / 100,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "economia de syscall via Fraction(475,6) vs 19/24*100",
            lambda: mp.mpf(Fraction(475, 6).numerator) / mp.mpf(Fraction(475, 6).denominator),
            lambda: mp.mpf(19000000) * 100 / 24000000,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "tempo nativo 60 s via 200000*25*60/1e9 vs 0.30",
            lambda: mp.mpf(200000) * 25 * 60 / 10**9,
            lambda: mp.mpf(3) / 10,
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "razao Proton/nativo em intervalo mpmath.iv",
            lambda ctx: ctx.mpf(530) / ctx.mpf(128),
            lambda: proton_ratio,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "economia de syscall % em intervalo mpmath.iv",
            lambda ctx: (ctx.mpf(24000000) - ctx.mpf(5000000)) * 100 / ctx.mpf(24000000),
            lambda: economia_pct,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.numeric_close("economia WSL2 = 2432 MB", wsl_saved, mp.mpf(2432), tol="1e-90"))
        log.add(mv.numeric_close("economia Proton = 402 MB", proton_mem - native_mem, mp.mpf(402), tol="1e-90"))
        log.add(mv.numeric_close("economia CPU/min vs WSL2 = 1.14 s", t60_wsl - t60_native, mp.mpf(114) / 100, tol="1e-90"))
        log.add(mv.numeric_close("economia CPU/min vs Proton = 0.78 s", t60_proton - t60_native, mp.mpf(78) / 100, tol="1e-90"))

        refs = {"wsl_mem": wsl_mem, "proton_mem": proton_mem, "native_mem": native_mem,
                "wsl_ratio": wsl_ratio, "proton_ratio": proton_ratio, "t60_wsl": t60_wsl,
                "t60_proton": t60_proton, "t60_native": t60_native, "pct_wsl": pct_wsl,
                "pct_proton": pct_proton, "pct_native": pct_native, "wsl_saved": wsl_saved}
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        for name, bits in MEC_BITS.items():
            ref = {"ratio": wsl_ratio, "economia_pct": economia_pct}[name]
            err = abs(mp.mpf(bits_to_float(bits)) - ref) / abs(ref)
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"mecanismo {name} relative error {mp.nstr(err, 6)}")
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
