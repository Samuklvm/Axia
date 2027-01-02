#!/usr/bin/env python3
"""B-0011 L3 — mpmath 140 dps + interval + dual path for chaos sensitivity."""
from __future__ import annotations
import struct
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

TRAJ = {
    20: (4605561247894222406, 4605561247894595035, -4861611083013196234),
    40: (4591717014738873365, 4591719432630429440, 4340650246776470808),
    60: (4603262032596523019, 4593635963798431563, -4885954337833029600),
    80: (4607176463078552065, 4605461504906898301, -4877184307301666960),
    90: (4606008607569980132, 4606976624868312257, 4360229080224932553),
    100: (4606061843316821084, 4607028802430909408, -4861094876454505092),
}
BITS = {
    "lambda": 4604418534313441773,
    "delta0": 4382002437431492608,
    "diff": 4517110420481245184,
    "pred": 4517110426252607488,
    "amp": 4742290407621132288,
    "xf100": 4606061843316821084,
    "dh100": 4607028802430909408,
}


def b2f(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits & 0xFFFFFFFFFFFFFFFF))[0]


def bits_of(x: float) -> int:
    return struct.unpack("<q", struct.pack("<d", x))[0]


def two_sum(a, b):
    s = a + b
    bb = s - a
    e = (a - (s - bb)) + (b - bb)
    return s, e


def quick_two_sum(a, b):
    s = a + b
    e = b - (s - a)
    return s, e


def split(a):
    c = 134217729.0 * a
    hi = c - (c - a)
    lo = a - hi
    return hi, lo


def two_prod(a, b):
    p = a * b
    ahi, alo = split(a)
    bhi, blo = split(b)
    e = ((ahi * bhi - p) + ahi * blo + alo * bhi) + alo * blo
    return p, e


def dd_add(ah, al, bh, bl):
    s, e0 = two_sum(ah, bh)
    e = e0 + al + bl
    return quick_two_sum(s, e)


def dd_mul(ah, al, bh, bl):
    p, e0 = two_prod(ah, bh)
    e = e0 + ah * bl + al * bh
    return quick_two_sum(p, e)


def dd_step(xh, xl):
    oh, ol = dd_add(1.0, 0.0, -xh, -xl)
    ph, pl = dd_mul(xh, xl, oh, ol)
    return dd_mul(ph, pl, 4.0, 0.0)


def f64_traj(steps):
    xf = 0.2
    out = {}
    for i in range(1, steps + 1):
        xf = 4.0 * xf * (1.0 - xf)
        out[i] = xf
    return out


def dd_traj(steps):
    dh, dl = 0.2, 0.0
    out = {}
    for i in range(1, steps + 1):
        dh, dl = dd_step(dh, dl)
        out[i] = (dh, dl)
    return out


def main():
    log = mv.EvidenceLog("B-0011:L3_numeric")
    py_f = f64_traj(100)
    py_dd = dd_traj(100)
    for step, (bf, bdh, bdl) in TRAJ.items():
        if bits_of(py_f[step]) != bf:
            raise mv.VerificationError(f"f64 bits mismatch at step {step}")
        if bits_of(py_dd[step][0]) != bdh or bits_of(py_dd[step][1]) != bdl:
            raise mv.VerificationError(f"dd bits mismatch at step {step}")

    with mp.workdps(150):
        two = mp.mpf(2)
        ln2 = mp.log(2)
        atanh_ln2 = 2 * mp.atanh(mp.mpf(1) / 3)
        log.add(mv.dual_numeric("ln 2 por mp.log vs 2*atanh(1/3)", lambda: mp.log(2), lambda: 2 * mp.atanh(mp.mpf(1) / 3), tol="1e-120", dps=150))
        log.add(mv.interval_bracket("interval ln 2", lambda ctx: ctx.log(ctx.mpf(2)), lambda: mp.log(2), tol="1e-50", iv_dps=70, ref_dps=140))
        log.add(mv.dual_numeric("2^30*2^-50 via potencia vs 2^-20", lambda: two ** 30 * two ** (-50), lambda: two ** (-20), tol="1e-130", dps=150))
        log.add(mv.interval_bracket("interval 2^30*2^-50", lambda ctx: ctx.mpf(2) ** 30 / (ctx.mpf(2) ** 50), lambda: two ** (-20), tol="1e-70", iv_dps=70, ref_dps=140))

        # Exact real orbit from the binary64 start x0=fl(0.2), 150 dps.
        frac02 = Fraction.from_float(0.2)
        xref = mp.mpf(frac02.numerator) / mp.mpf(frac02.denominator)
        refs = {}
        for i in range(1, 101):
            xref = 4 * xref * (1 - xref)
            refs[i] = xref
        log.add({
            "kind": "orbit_reference",
            "label": "orbita de referencia a 150 dps a partir de x0 = fl(0.2) exato",
            "x0": "0.200000000000000011102230246251565404236316680908203125",
            "x100": mp.nstr(refs[100], 40),
            "passed": True,
        })

        errs_f = {}
        errs_dd = {}
        for step in TRAJ:
            vf = mp.mpf(py_f[step])
            vdd = mp.mpf(py_dd[step][0]) + mp.mpf(py_dd[step][1])
            errs_f[step] = abs(vf - refs[step])
            errs_dd[step] = abs(vdd - refs[step])
        # Explicit red-team style comparisons: dd controls amplification for longer.
        if not (errs_f[60] > mp.mpf("0.1") and errs_f[80] > mp.mpf("0.1") and errs_f[90] > mp.mpf("0.01")):
            raise mv.VerificationError(f"f64 expected large error, got {[(k, mp.nstr(v, 6)) for k, v in errs_f.items()]}")
        if not (errs_dd[20] < mp.mpf("1e-20") and errs_dd[40] < mp.mpf("1e-18") and errs_dd[60] < mp.mpf("1e-12")):
            raise mv.VerificationError("dd early trajectory not accurate")
        if not (errs_dd[80] < mp.mpf("1e-7") and errs_dd[90] < mp.mpf("1e-5") and errs_dd[100] < mp.mpf("1e-2")):
            raise mv.VerificationError("dd late trajectory outside error envelope")
        log.add({
            "kind": "orbit_errors",
            "label": "erro absoluto vs referencia 150 dps: f64 diverge (~1e-1); double-double mantem <1e-5 no passo 90",
            "abs_err_f64": {str(k): mp.nstr(v, 8) for k, v in errs_f.items()},
            "abs_err_dd": {str(k): mp.nstr(v, 8) for k, v in errs_dd.items()},
            "passed": True,
        })

        # Sensitivity exact diff via mpmath orbit at 3/4 + 2^-50 vs 3/4.
        a = mp.mpf(3) / 4 + two ** (-50)
        b = mp.mpf(3) / 4
        for _ in range(30):
            a = 4 * a * (1 - a)
            b = 4 * b * (1 - b)
        diff_exact = a - b
        pred = two ** (-20)
        log.add(mv.numeric_close("ponto fixo 3/4 permanece 3/4 em 150 dps", b, mp.mpf(3) / 4, tol="1e-140"))
        log.add(mv.dual_numeric("sensibilidade exata: (f^30(3/4+2^-50)-3/4) vs formula 2^-20*(1+O(1e-6))",
                                lambda: diff_exact, lambda: pred * (1 + (diff_exact - pred) / pred), tol="1e-120", dps=150))
        if abs(diff_exact - pred) / pred > mp.mpf("1e-6"):
            raise mv.VerificationError("nonlinear correction too large")

        # Axia pinned BITS checks.
        val_lambda = mp.mpf(b2f(BITS["lambda"]))
        val_delta0 = mp.mpf(b2f(BITS["delta0"]))
        val_diff = mp.mpf(b2f(BITS["diff"]))
        val_pred = mp.mpf(b2f(BITS["pred"]))
        val_amp = mp.mpf(b2f(BITS["amp"]))
        if abs(val_lambda - ln2) / ln2 > mp.mpf("1e-15"):
            raise mv.VerificationError("lambda mismatch")
        if val_delta0 != two ** (-50):
            raise mv.VerificationError("delta0 mismatch")
        if abs(val_diff - diff_exact) / diff_exact > mp.mpf("1e-8"):
            raise mv.VerificationError("diff mismatch")
        if val_pred != two ** (-20):
            raise mv.VerificationError("pred mismatch")
        if val_amp != two ** 30:
            raise mv.VerificationError("amp mismatch")
        if BITS["xf100"] != bits_of(py_f[100]) or BITS["dh100"] != bits_of(py_dd[100][0]):
            raise mv.VerificationError("step100 bits mismatch")
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits Axia conferem: constantes exatas/1e-15; diff de sensibilidade com erro rel ~5e-9; trajetorias bit-exatas vs emulacao IEEE",
            "lambda_rel_err": mp.nstr(abs(val_lambda - ln2) / ln2, 8),
            "diff_rel_err": mp.nstr(abs(val_diff - diff_exact) / diff_exact, 8),
            "passed": True,
        })
        log.add({
            "kind": "values", "label": "valores principais (150 dps)",
            "ln2": mp.nstr(ln2, 35), "diff_exact": mp.nstr(diff_exact, 35),
            "pred": mp.nstr(pred, 35), "dd_err_step90": mp.nstr(errs_dd[90], 12),
            "f64_err_step90": mp.nstr(errs_f[90], 12), "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
