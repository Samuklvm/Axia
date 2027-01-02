#!/usr/bin/env python3
"""B-0010 L3 — mpmath >= 100 dps + interval + dual path for IEEE 754 binary64."""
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
    "naive": 0,
    "exact": 4620693217682128896,
    "tie1": 4845873199050653696,
    "tie3": 4845873199050653698,
    "um": 4607182418800017408,
    "prox": 4607182418800017409,
    "eps": 4372995238176751616,
    "u": 4368491638549381120,
    "gamma": 4382565387384913925,
    "cota": 4625759767262920711,
    "razao_cota": 4612248968380809223,
    "sub": 1,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def main():
    log = mv.EvidenceLog("B-0010:L3_numeric")
    with mp.workdps(120):
        two = mp.mpf(2)
        eps = two ** (-52)
        u = two ** (-53)
        gamma = mp.mpf(9) * u / (1 - mp.mpf(9) * u)
        gamma_alt = mp.mpf(9) / (two ** 53 - 9)
        sum_abs = two ** 54 + 8
        cota = gamma * sum_abs
        ratio = cota / 8
        hi = two ** 53
        tie1 = hi
        tie3 = hi + 4
        um = mp.mpf(1)
        prox = um + eps
        sub = two ** (-1074)

        log.add(mv.dual_numeric("eps = 2^-52 vs 1/2^52", lambda: two ** (-52), lambda: 1 / (two ** 52), tol="1e-90"))
        log.add(mv.dual_numeric("u = 2^-53 vs eps/2", lambda: u, lambda: eps / 2, tol="1e-90"))
        log.add(mv.dual_numeric("gamma_9 = 9u/(1-9u) vs 9/(2^53-9)", lambda: gamma, lambda: gamma_alt, tol="1e-100"))
        log.add(mv.interval_bracket("interval gamma_9", lambda ctx: ctx.mpf(9) / (ctx.mpf(2) ** 53 - 9), lambda: gamma, tol="1e-40", iv_dps=60, ref_dps=110))
        log.add(mv.interval_bracket("interval cota Higham", lambda ctx: (ctx.mpf(9) / (ctx.mpf(2) ** 53 - 9)) * (ctx.mpf(2) ** 54 + 8), lambda: cota, tol="1e-40", iv_dps=60, ref_dps=110))
        log.add(mv.interval_bracket("interval eps", lambda ctx: ctx.mpf(1) / (ctx.mpf(2) ** 52), lambda: eps, tol="1e-70", iv_dps=60, ref_dps=110))

        floats = [float(2 ** 53)] + [1.0] * 8 + [-float(2 ** 53)]
        frac_sum = sum(Fraction.from_float(x) for x in floats)
        log.add(mv.dual_numeric(
            "soma exata das 10 parcelas binary64: Fraction vs mpmath",
            lambda: mp.mpf(frac_sum.numerator) / mp.mpf(frac_sum.denominator),
            lambda: mp.fsum([mp.mpf(x) for x in floats]),
            tol="1e-100", dps=120,
        ))
        log.add(mv.numeric_close("soma exata = 8", mp.mpf(frac_sum.numerator) / mp.mpf(frac_sum.denominator), mp.mpf(8), tol="1e-100"))
        acc = 0.0
        for x in floats:
            acc = acc + x
        log.add(mv.numeric_close("soma sequencial IEEE = 0", mp.mpf(acc), mp.mpf(0), tol="1e-100"))
        log.add(mv.numeric_close("prox(1.0) = 1 + 2^-52", mp.mpf(bits_to_float(AXIA_BITS["prox"])), prox, tol="1e-100"))
        log.add(mv.dual_numeric("subnormal minimo 2^-1074 via ldexp vs potencia", lambda: mp.ldexp(mp.mpf(1), -1074), lambda: two ** (-1074), tol="1e-100"))

        refs = {
            "naive": mp.mpf(0), "exact": mp.mpf(8), "tie1": tie1, "tie3": tie3,
            "um": um, "prox": prox, "eps": eps, "u": u, "gamma": gamma,
            "cota": cota, "razao_cota": ratio, "sub": sub,
        }
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            ref = refs[name]
            if ref == 0:
                err = abs(val)
                if err != 0:
                    raise mv.VerificationError(f"Axia f64 {name} expected zero, got {mp.nstr(val, 8)}")
            else:
                err = abs(val - ref) / abs(ref)
                if err > mp.mpf("1e-15"):
                    raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({"kind": "axia_f64_bits", "label": "bits f64 do teste Axia conferem com referencias de 100+ digitos", "rel_errors": rel, "passed": True})
        log.add({
            "kind": "values", "label": "valores principais (120 dps, 30 digitos)",
            "eps": mp.nstr(eps, 30), "u": mp.nstr(u, 30), "gamma9": mp.nstr(gamma, 30),
            "cota": mp.nstr(cota, 30), "razao": mp.nstr(ratio, 30), "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
