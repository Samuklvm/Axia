#!/usr/bin/env python3
"""B-0082 L3 - mpmath >= 100 dps + interval + dual path for the double-copy I/O tax."""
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
    "t_disk": 4590709049761238078,
    "t_copy": 4581701850506497086,
    "t_buf": 4593701492114090286,
    "t_dir": 4592220207035756366,
    "gain": 4608083138725491506,
    "imposto": 4599676419421066582,
    "b_ef_buf": 4746734656527095120,
    "b_ef_dir": 4747659116741132284,
    "trafego_buf": 4737786807993761792,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0082:L3_numeric")
    with mp.workdps(100):
        S = mp.mpf(268435456)
        D = mp.mpf("3.2e9")
        M = mp.mpf("12.8e9")
        t_disk = S / D
        t_copy = S / M
        t_buf = t_disk + 2 * t_copy
        t_dir = t_disk + t_copy
        gain = t_buf / t_dir
        imposto = 2 * t_copy / t_buf
        b_buf = S / t_buf
        b_dir = S / t_dir
        trafego = 2 * S

        log.add(mv.dual_numeric("T_buf: S/D+2S/M vs S*(M+2D)/(D*M)", lambda: S / D + 2 * S / M, lambda: S * (M + 2 * D) / (D * M), tol="1e-95"))
        log.add(mv.dual_numeric("T_dir: S/D+S/M vs S*(M+D)/(D*M)", lambda: S / D + S / M, lambda: S * (M + D) / (D * M), tol="1e-95"))
        log.add(mv.dual_numeric("ganho: T_buf/T_dir vs (M+2D)/(M+D)", lambda: t_buf / t_dir, lambda: (M + 2 * D) / (M + D), tol="1e-95"))
        log.add(mv.dual_numeric("imposto: (2S/M)/T_buf vs 2D/(M+2D)", lambda: (2 * S / M) / t_buf, lambda: 2 * D / (M + 2 * D), tol="1e-95"))
        log.add(mv.dual_numeric("B_eff dir: S/T_dir vs D*M/(M+D)", lambda: S / t_dir, lambda: D * M / (M + D), tol="1e-60"))
        f_tax = Fraction(1, 3)
        log.add(mv.dual_numeric("imposto via Fraction 1/3 vs mpmath", lambda: mp.mpf(f_tax.numerator) / mp.mpf(f_tax.denominator), lambda: imposto, tol="1e-95"))
        log.add(mv.interval_bracket("intervalo T_buf [s]", lambda ctx: (ctx.mpf(268435456) / ctx.mpf(3200000000)) + 2 * (ctx.mpf(268435456) / ctx.mpf(12800000000)),
                                    lambda: t_buf, tol="1e-20", iv_dps=60))
        log.add(mv.interval_bracket("intervalo ganho [1,2]", lambda ctx: (ctx.mpf(12800000000) + 2 * ctx.mpf(3200000000)) / (ctx.mpf(12800000000) + ctx.mpf(3200000000)),
                                    lambda: gain, tol="1e-30", iv_dps=60))

        checks = [
            ("T_disk = 0.08388608", abs(t_disk - mp.mpf("0.08388608")) < mp.mpf("1e-100")),
            ("T_copy = 0.02097152", abs(t_copy - mp.mpf("0.02097152")) < mp.mpf("1e-100")),
            ("T_buf = 0.12582912", abs(t_buf - mp.mpf("0.12582912")) < mp.mpf("1e-100")),
            ("T_dir = 0.1048576", abs(t_dir - mp.mpf("0.1048576")) < mp.mpf("1e-100")),
            ("ganho = 1.2", abs(gain - mp.mpf("1.2")) < mp.mpf("1e-95")),
            ("imposto = 1/3", abs(imposto - mp.mpf(1) / 3) < mp.mpf("1e-95")),
            ("B_eff buf = 6.4/3 GB/s", abs(b_buf - mp.mpf(6400000000) / 3) < mp.mpf("1e-50")),
            ("B_eff dir = 2.56 GB/s", abs(b_dir - mp.mpf(2560000000)) < mp.mpf("1e-50")),
            ("trafego buf = 512 MiB", abs(trafego - 536870912) < mp.mpf("1e-80")),
            ("T_dir < T_buf", t_dir < t_buf),
        ]
        for label, ok in checks:
            if not ok:
                raise mv.VerificationError(f"numeric scene check failed: {label}")
        log.add({"kind": "exact_scene_checks", "label": f"{len(checks)} verificacoes numericas a 100 dps", "passed": True})

        refs = {"t_disk": t_disk, "t_copy": t_copy, "t_buf": t_buf, "t_dir": t_dir, "gain": gain,
                "imposto": imposto, "b_ef_buf": b_buf, "b_ef_dir": b_dir, "trafego_buf": trafego}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            rel = abs(val - refs[name]) / abs(refs[name])
            if rel > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(rel, 6)} > 1e-12")
            log.add({"kind": "axia_f64_vs_mpmath", "label": f"Axia f64 {name}", "axia_bits": bits, "relative_error": mp.nstr(rel, 8), "passed": True})
        log.add({"kind": "values", "label": "valores principais (100 dps, 30 digitos)", "T_buf": mp.nstr(t_buf, 30), "T_dir": mp.nstr(t_dir, 30),
                 "ganho": mp.nstr(gain, 30), "imposto": mp.nstr(imposto, 30), "passed": True})
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
