#!/usr/bin/env python3
"""B-0109 L3 — mpmath >= 100 dps + interval + dual path for flip queue latency."""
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
    "lat_base": 4634391666548714155,
    "lat_mec": 4629888066921343659,
    "lat_zero": 4625384467293973163,
    "fps_base": 4624633867356078079,
    "fps_mec": 4629137466983448575,
    "fps_zero": 4633641066610819071,
    "speedup_mec": 4611686018427387904,
    "speedup_zero": 4616189618054758400,
    "mib_base": 4630763094925115392,
    "mib_mec": 4627372750820868096,
    "mib_saved": 4625095662239744000,
    "spike_base": 4632233691727265792,
    "spike_mec": 4625384467293973163,
    "v": 4625384467293973163,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0109:L3_numeric")
    with mp.workdps(100):
        V = mp.mpf(1000) / 60
        frame = mp.mpf(1920) * 1080 * 4
        lat_base = 4 * V
        lat_mec = 2 * V
        lat_zero = V
        fps_base = mp.mpf(1000) / lat_base
        fps_mec = mp.mpf(1000) / lat_mec
        fps_zero = mp.mpf(1000) / lat_zero
        speedup_mec = lat_base / lat_mec
        speedup_zero = lat_base / lat_zero
        mib_base = 5 * frame / 1048576
        mib_mec = 3 * frame / 1048576
        mib_saved = 2 * frame / 1048576
        spike_base = 3 * V
        spike_mec = V

        log.add(mv.dual_numeric("L(3) = 200/3 ms", lambda: 4 * (mp.mpf(1000) / 60), lambda: mp.mpf(200) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("L(1) = 100/3 ms", lambda: 2 * (mp.mpf(1000) / 60), lambda: mp.mpf(100) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("L(0) = 50/3 ms", lambda: mp.mpf(1000) / 60, lambda: mp.mpf(50) / 3, tol="1e-90"))
        log.add(mv.dual_numeric("fps base = 15", lambda: mp.mpf(1000) / (4 * mp.mpf(1000) / 60), lambda: mp.mpf(15), tol="1e-95"))
        log.add(mv.dual_numeric("fps mec = 30", lambda: mp.mpf(1000) / (2 * mp.mpf(1000) / 60), lambda: mp.mpf(30), tol="1e-95"))
        log.add(mv.dual_numeric("fps zero = 60", lambda: mp.mpf(1000) / (mp.mpf(1000) / 60), lambda: mp.mpf(60), tol="1e-95"))
        log.add(mv.dual_numeric("speedup d=1 = 2", lambda: (4 * V) / (2 * V), lambda: mp.mpf(2), tol="1e-95"))
        log.add(mv.dual_numeric("speedup d=0 = 4", lambda: (4 * V) / V, lambda: mp.mpf(4), tol="1e-95"))
        log.add(mv.dual_numeric("5 buffers MiB = 10125/256", lambda: 5 * frame / 1048576, lambda: mp.mpf(10125) / 256, tol="1e-90"))
        log.add(mv.dual_numeric("3 buffers MiB = 6075/256", lambda: 3 * frame / 1048576, lambda: mp.mpf(6075) / 256, tol="1e-90"))
        log.add(mv.dual_numeric("2 buffers MiB = 2025/128", lambda: 2 * frame / 1048576, lambda: mp.mpf(2025) / 128, tol="1e-90"))
        log.add(mv.dual_numeric("spike d=3 = 50 ms", lambda: 3 * V, lambda: mp.mpf(50), tol="1e-95"))
        log.add(mv.dual_numeric("spike d=1 = 50/3 ms", lambda: V, lambda: mp.mpf(50) / 3, tol="1e-90"))

        log.add(mv.interval_bracket(
            "intervalo L(3) = 200/3",
            lambda ctx: 4 * ctx.mpf(1000) / 60,
            lambda: lat_base, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo bytes 5 buffers = 41472000",
            lambda ctx: 5 * ctx.mpf(1920) * 1080 * 4,
            lambda: 5 * frame, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo MiB base = 10125/256",
            lambda ctx: 5 * ctx.mpf(1920) * 1080 * 4 / 1048576,
            lambda: mib_base, tol="1e-50", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "intervalo MiB mecanismo = 6075/256",
            lambda ctx: 3 * ctx.mpf(1920) * 1080 * 4 / 1048576,
            lambda: mib_mec, tol="1e-50", iv_dps=60,
        ))
        fr = Fraction(10125, 256)
        log.add(mv.dual_numeric(
            "MiB base 10125/256 via Fraction vs mpmath",
            lambda: mp.mpf(fr.numerator) / mp.mpf(fr.denominator),
            lambda: mib_base, tol="1e-95",
        ))
        if not (lat_base > lat_mec > lat_zero > 0):
            raise mv.VerificationError("latency ordering failed")
        if not (abs(fps_base - 15) < mp.mpf("1e-95") and abs(fps_mec - 30) < mp.mpf("1e-95") and abs(fps_zero - 60) < mp.mpf("1e-95")):
            raise mv.VerificationError("fps caps failed")
        log.add({"kind": "inequalities", "label": "L(3)=200/3 > L(1)=100/3 > L(0)=50/3; fps 15,30,60 exatos", "passed": True})

        refs = {
            "lat_base": lat_base, "lat_mec": lat_mec, "lat_zero": lat_zero,
            "fps_base": fps_base, "fps_mec": fps_mec, "fps_zero": fps_zero,
            "speedup_mec": speedup_mec, "speedup_zero": speedup_zero,
            "mib_base": mib_base, "mib_mec": mib_mec, "mib_saved": mib_saved,
            "spike_base": spike_base, "spike_mec": spike_mec, "v": V,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia B-0109 conferem com referencias de 100 digitos",
                 "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
