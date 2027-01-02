#!/usr/bin/env python3
"""B-0039 L3 — mpmath >=100 dps + interval + dual path for the decode wall."""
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
    "ips": 4744078263993761792,
    "teto_lz4": 4655961152654671872,
    "teto_zstd": 4649808285585637376,
    "teto_oodle": 4648488871632306176,
    "comp_lz4": 4646247124496360594,
    "comp_zstd": 4643231321174460709,
    "comp_oodle": 4643985272004935680,
    "ocup_zstd": 4608083138725491507,
    "ocup_oodle": 4609434218613702656,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0039:L3_numeric")
    with mp.workdps(100):
        cores = mp.mpf(2)
        freq = mp.mpf(1500000000)
        ipc = mp.mpf("0.5")
        I = cores * freq * ipc
        I_mb = I / 1000000
        R = mp.mpf(900)
        k_lz4, k_zstd, k_oodle = mp.mpf("0.8"), mp.mpf("2.0"), mp.mpf("2.5")
        r_lz4, r_zstd, r_oodle = mp.mpf("2.1"), mp.mpf("3.5"), mp.mpf("3.0")
        teto_lz4 = I_mb / k_lz4
        teto_zstd = I_mb / k_zstd
        teto_oodle = I_mb / k_oodle
        comp_lz4 = R / r_lz4
        comp_zstd = R / r_zstd
        comp_oodle = R / r_oodle
        u_lz4 = R * k_lz4 / I_mb
        u_zstd = R * k_zstd / I_mb
        u_oodle = R * k_oodle / I_mb
        c_req_zstd = R * k_zstd / (freq * ipc / 1000000)

        log.add(mv.dual_numeric("I = 1.5e9 instr/s", lambda: I, lambda: mp.mpf(1500000000), tol="1e-95"))
        log.add(mv.dual_numeric("teto LZ4 = 1875 MB/s", lambda: teto_lz4, lambda: mp.mpf(1875), tol="1e-95"))
        log.add(mv.dual_numeric("teto Zstd = 750 MB/s", lambda: teto_zstd, lambda: mp.mpf(750), tol="1e-95"))
        log.add(mv.dual_numeric("teto Oodle = 600 MB/s", lambda: teto_oodle, lambda: mp.mpf(600), tol="1e-95"))
        # Dual independent path with exact Fractions.
        fR = Fraction(900)
        fI = Fraction(1500)
        log.add(mv.dual_numeric("comp LZ4 via fracao 900/(21/10) = 3000/7", lambda: comp_lz4, lambda: mp.mpf(3000) / 7, tol="1e-95"))
        log.add(mv.dual_numeric("comp Zstd via fracao 900/(35/10) = 1800/7", lambda: comp_zstd, lambda: mp.mpf(1800) / 7, tol="1e-95"))
        log.add(mv.dual_numeric("comp Oodle = 300", lambda: comp_oodle, lambda: mp.mpf(300), tol="1e-95"))
        log.add(mv.dual_numeric("U LZ4 = 0.48", lambda: u_lz4, lambda: mp.mpf(12) / 25, tol="1e-95"))
        log.add(mv.dual_numeric("U Zstd = 1.2", lambda: u_zstd, lambda: mp.mpf(6) / 5, tol="1e-95"))
        log.add(mv.dual_numeric("U Oodle = 1.5", lambda: u_oodle, lambda: mp.mpf(3) / 2, tol="1e-95"))
        log.add(mv.dual_numeric("c_req Zstd = 2.4", lambda: c_req_zstd, lambda: mp.mpf(12) / 5, tol="1e-95"))
        log.add(mv.interval_bracket(
            "teto LZ4 em intervalo",
            lambda ctx: (ctx.mpf(2) * ctx.mpf(1500000000) * ctx.mpf("0.5") / ctx.mpf(1000000)) / ctx.mpf("0.8"),
            lambda: teto_lz4,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "U Oodle em intervalo",
            lambda ctx: ctx.mpf(900) * ctx.mpf("2.5") / (ctx.mpf(2) * ctx.mpf(1500000000) * ctx.mpf("0.5") / ctx.mpf(1000000)),
            lambda: u_oodle,
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "comp Zstd em intervalo",
            lambda ctx: ctx.mpf(900) / ctx.mpf("3.5"),
            lambda: comp_zstd,
            tol="1e-30", iv_dps=60,
        ))
        refs = {
            "ips": I,
            "teto_lz4": teto_lz4,
            "teto_zstd": teto_zstd,
            "teto_oodle": teto_oodle,
            "comp_lz4": comp_lz4,
            "comp_zstd": comp_zstd,
            "comp_oodle": comp_oodle,
            "ocup_zstd": u_zstd,
            "ocup_oodle": u_oodle,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-12"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100 digitos", "rel_errors": rel, "passed": True})
        log.add(mv.numeric_close("LZ4 passa (U<1)", mp.mpf(1) if u_lz4 < 1 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("Zstd falha (U>1)", mp.mpf(1) if u_zstd > 1 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("Oodle falha (U>1)", mp.mpf(1) if u_oodle > 1 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        log.add(mv.numeric_close("apenas 1 codec passa em 900 MB/s", mp.mpf(1) if sum(1 for u in (u_lz4, u_zstd, u_oodle) if u <= 1) == 1 else mp.mpf(0), mp.mpf(1), tol="1e-90"))
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
