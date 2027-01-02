#!/usr/bin/env python3
"""B-0065 L3 — mpmath >= 100 dps + mpmath.iv + dual path."""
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
    "u": 4614688418178968235,
    "rho": 4621256167635550208,
    "e0": 4671226772094713856,
    "e_lento": 5016164340838731356,
    "razao_max8": 4608359606790234181,
    "razao_min8": 4605629575894475889,
    "e_mid": 4671226772094713854,
}
TOL = "1e-12"


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0065:L3_numeric")
    with mp.workdps(100):

        omega = mp.mpf(200); h = mp.mpf(1) / 60; w2 = omega * omega
        def energy(x, v):
            return mp.mpf("0.5") * v * v + mp.mpf("0.5") * w2 * x * x
        e0 = energy(mp.mpf(1), mp.mpf(0))
        x = mp.mpf(1); v = mp.mpf(0)
        for _ in range(12):
            v = v - h * w2 * x
            x = x + h * v
        e_lento = energy(x, v)
        x = mp.mpf(1); v = mp.mpf(0); hs = h / 8
        emax = mp.mpf(0); emin = mp.mpf("1e100")
        for _ in range(12):
            for _ in range(8):
                v = v - hs * w2 * x
                x = x + hs * v
                ee = energy(x, v)
                if ee > emax:
                    emax = ee
                if ee < emin:
                    emin = ee
        razao_max8 = emax / e0
        razao_min8 = emin / e0
        x = mp.mpf(1); v = mp.mpf(0); hh = h / 2; den = 1 + h * h * w2 / 4
        pior_mp = mp.mpf(0)
        for _ in range(12):
            xc = (x + hh * v) / den
            vc = (v - hh * w2 * x) / den
            x = 2 * xc - x
            v = 2 * vc - v
            ee = energy(x, v)
            rel = abs(ee - e0) / e0
            if rel > pior_mp:
                pior_mp = rel
        e_mid = energy(x, v)
        u = omega * h
        tr = 2 - u * u
        M = mp.matrix([[1 - h * h * w2, h], [-h * w2, 1]])
        state = (M ** 12) * mp.matrix([1, 0])
        e1_mat = energy(state[0], state[1])
        log.add(mv.dual_numeric("u=w*h vs 10/3", lambda: omega * h, lambda: mp.mpf(10) / 3, tol="1e-95"))
        log.add(mv.dual_numeric("traco 2-u^2 vs -82/9", lambda: tr, lambda: mp.mpf(-82) / 9, tol="1e-95"))
        log.add(mv.dual_numeric("E0 vs 20000", lambda: e0, lambda: mp.mpf(20000), tol="1e-90"))
        log.add(mv.dual_numeric("energia 1 sub-step: iteracao vs matriz M^12", lambda: e_lento, lambda: e1_mat, tol="1e-60"))
        log.add(mv.interval_bracket("u intervalo", lambda ctx: ctx.mpf(200) * ctx.mpf(1) / ctx.mpf(60), lambda: u, tol="1e-30", iv_dps=60))
        log.add(mv.interval_bracket("E0 intervalo", lambda ctx: ctx.mpf("0.5") * ctx.mpf(200) * ctx.mpf(200), lambda: e0, tol="1e-30", iv_dps=60))
        log.add(mv.numeric_close("midpoint mp preserva energia < 1e-20", mp.mpf(1) if pior_mp < mp.mpf("1e-20") else mp.mpf(0), mp.mpf(1), tol="1e-90"))
        pior_bits = 4380373935806235437
        pior_f64 = mp.mpf(bits_to_float(pior_bits))
        if not (0 <= pior_f64 <= mp.mpf("1e-12")):
            raise mv.VerificationError(f"pior_rel f64 fora do limite: {pior_f64}")
        log.add({
            "kind": "axia_f64_bound",
            "label": "erro relativo f64 maximo do midpoint <= 1e-12 (bits fixos)",
            "value": mp.nstr(pior_f64, 20),
            "bound": "1e-12",
            "passed": True,
        })
        refs = {"u": u, "rho": mp.mpf(9), "e0": e0, "e_lento": e_lento, "razao_max8": razao_max8, "razao_min8": razao_min8, "e_mid": e_mid}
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
