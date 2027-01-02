#!/usr/bin/env python3
"""B-0076 L3 — mpmath >= 100 dps + interval + dual path."""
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
    "cycles_base": 4691132330603970560,
    "cycles_axia": 4683180662511894528,
    "speedup": 4615063718147915776,
    "ipc_base": 4576643724183943188,
    "ipc_axia": 4584964660638322961,
    "ceiling": 4681773287628341248,
    "eff_ceiling": 4605681218924227243,
    "acc": 4672482964129447936
}
BITS_TOL = '1e-15'


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0076:L3_numeric")
    with mp.workdps(100):
        n = mp.mpf(4096); W = mp.mpf(4); L = mp.mpf(100); c = mp.mpf(5)
        cycles_base = n * (L + c)
        cycles_axia = (n / W) * (L + W * c)
        speedup = cycles_base / cycles_axia
        ipc_base = 1 / (L + c)
        ipc_axia = W / (L + W * c)
        ceiling = n * L / W
        eff_ceiling = ceiling / cycles_axia
        acc = mp.mpf(sum(i % 13 for i in range(4096)))
        refs = {"cycles_base": cycles_base, "cycles_axia": cycles_axia, "speedup": speedup,
                "ipc_base": ipc_base, "ipc_axia": ipc_axia, "ceiling": ceiling,
                "eff_ceiling": eff_ceiling, "acc": acc}
        log.add(mv.dual_numeric("cycles_base = 4096*105 vs 430080", lambda: n * (L + c), lambda: mp.mpf(430080), tol="1e-95"))
        log.add(mv.dual_numeric("cycles_axia = 1024*120 vs 122880", lambda: (n / W) * (L + W * c), lambda: mp.mpf(122880), tol="1e-95"))
        log.add(mv.dual_numeric("speedup = 7/2", lambda: cycles_base / cycles_axia, lambda: mp.mpf(7) / mp.mpf(2), tol="1e-95"))
        log.add(mv.dual_numeric("ipc_base = 1/105", lambda: 1 / (L + c), lambda: mp.mpf(1) / 105, tol="1e-95"))
        log.add(mv.dual_numeric("ipc_axia = 1/30", lambda: W / (L + W * c), lambda: mp.mpf(1) / 30, tol="1e-95"))
        log.add(mv.dual_numeric("ceiling = nL/W vs 102400", lambda: n * L / W, lambda: mp.mpf(102400), tol="1e-95"))
        log.add(mv.dual_numeric("eff_ceiling = 5/6", lambda: ceiling / cycles_axia, lambda: mp.mpf(5) / 6, tol="1e-95"))
        log.add(mv.dual_numeric("acc = soma i mod 13 vs 24570", lambda: acc, lambda: mp.mpf(24570), tol="1e-95"))
        log.add(mv.interval_bracket("speedup em intervalo", lambda ctx: ctx.mpf(430080) / ctx.mpf(122880), lambda: speedup, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("eff_ceiling em intervalo", lambda ctx: ctx.mpf(102400) / ctx.mpf(122880), lambda: eff_ceiling, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("ipc_axia em intervalo", lambda ctx: ctx.mpf(4) / ctx.mpf(120), lambda: ipc_axia, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("teto + n*c = cycles_axia", ceiling + n * c, cycles_axia, tol="1e-90"))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            err = abs(val - ref) / abs(ref) if ref != 0 else abs(val - ref)
            if err > mp.mpf(BITS_TOL):
                raise mv.VerificationError(
                    f"Axia f64 {name} relative error {mp.nstr(err, 6)} > {BITS_TOL}"
                )
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
