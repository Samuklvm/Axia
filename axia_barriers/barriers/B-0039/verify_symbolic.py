#!/usr/bin/env python3
"""B-0039 L2 — symbolic proof of the low-IPC decode wall and adaptive codec selection."""
from __future__ import annotations
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def main():
    log = mv.EvidenceLog("B-0039:L2_symbolic")
    c, f, ipc, R, k, r = sp.symbols("c f ipc R k r", positive=True)
    I = c * f * ipc
    Tdec = I / k
    U = R * k / I
    creq = R * k / (f * ipc)
    Rc = R / r

    log.add(mv.sympy_equal(sp.simplify(U - R / Tdec), 0, "U = R/T_dec = Rk/I"))
    log.add(mv.sympy_equal(sp.simplify(creq - c * U), 0, "c_req = Rk/(f*IPC) = c*U"))
    log.add(mv.sympy_equal(sp.simplify(Tdec / R - 1 / U), 0, "T_dec/R = 1/U"))
    log.add(mv.sympy_equal(sp.simplify(Tdec - R - I * (1 - U) / k), 0, "T_dec - R = I(1-U)/k"))
    log.add(mv.sympy_positive(-sp.diff(Tdec, k), "dT_dec/dk = I/k^2 > 0 (custo maior reduz teto)"))
    log.add(mv.sympy_positive(sp.diff(U, k), "dU/dk = R/I > 0"))
    log.add(mv.sympy_positive(sp.diff(U, R), "dU/dR = k/I > 0"))
    log.add(mv.sympy_equal(sp.diff(Tdec, c), f * ipc / k, "dT_dec/dc = f*IPC/k (escala linear em nucleos)"))
    log.add(mv.sympy_equal(sp.simplify(creq / c - U), 0, "c_req/c = U"))
    log.add(mv.sympy_positive(-sp.diff(Rc, r), "dR_c/dr = R/r^2 > 0 (razao maior reduz fluxo comprimido)"))
    log.add(mv.sympy_equal(sp.simplify(Rc * r - R), 0, "R_c*r = R"))

    # Cena exata.
    I0 = sp.Integer(2) * sp.Integer(1500000000) * sp.Rational(1, 2)
    log.add(mv.sympy_equal(I0, 1500000000, "I = 1.5e9 instr/s"))
    codes = {"LZ4": (sp.Rational(8, 10), sp.Rational(21, 10)),
             "Zstd": (sp.Integer(2), sp.Rational(35, 10)),
             "Oodle": (sp.Rational(5, 2), sp.Integer(3))}
    R0 = sp.Integer(900000000)
    teto = {n: sp.simplify(I0 / kk) for n, (kk, rr) in codes.items()}
    U0 = {n: sp.simplify(R0 * kk / I0) for n, (kk, rr) in codes.items()}
    creq0 = {n: sp.simplify(R0 * kk / (sp.Integer(1500000000) * sp.Rational(1, 2))) for n, (kk, rr) in codes.items()}
    Rc0 = {n: sp.simplify(R0 / rr) for n, (kk, rr) in codes.items()}
    log.add(mv.sympy_equal(teto["LZ4"], 1875000000, "teto LZ4 = 1875 MB/s"))
    log.add(mv.sympy_equal(teto["Zstd"], 750000000, "teto Zstd = 750 MB/s"))
    log.add(mv.sympy_equal(teto["Oodle"], 600000000, "teto Oodle = 600 MB/s"))
    log.add(mv.sympy_equal(U0["LZ4"], sp.Rational(12, 25), "U LZ4 = 0.48"))
    log.add(mv.sympy_equal(U0["Zstd"], sp.Rational(6, 5), "U Zstd = 1.2"))
    log.add(mv.sympy_equal(U0["Oodle"], sp.Rational(3, 2), "U Oodle = 1.5"))
    log.add(mv.sympy_equal(creq0["LZ4"], sp.Rational(24, 25), "c_req LZ4 = 0.96 nucleos"))
    log.add(mv.sympy_equal(creq0["Zstd"], sp.Rational(12, 5), "c_req Zstd = 2.4 nucleos"))
    log.add(mv.sympy_equal(creq0["Oodle"], 3, "c_req Oodle = 3.0 nucleos"))
    log.add(mv.sympy_equal(Rc0["LZ4"], sp.Rational(3000000000, 7), "R_c LZ4 = 900e6/2.1 = 428.571 MB/s"))
    log.add(mv.sympy_equal(Rc0["Zstd"], sp.Rational(1800000000, 7), "R_c Zstd = 900e6/3.5 = 257.143 MB/s"))
    log.add(mv.sympy_equal(Rc0["Oodle"], 300000000, "R_c Oodle = 300 MB/s"))
    log.add(mv.sympy_ge_zero(sp.Integer(1) - U0["LZ4"], "LZ4 passa: U=0.48 <= 1"))
    log.add(mv.sympy_positive(U0["Zstd"] - 1, "Zstd falha em 900: U=1.2 > 1"))
    log.add(mv.sympy_positive(U0["Oodle"] - 1, "Oodle falha em 900: U=1.5 > 1"))
    log.add(mv.sympy_positive(creq0["Zstd"] - 2, "Zstd exige 2.4 > 2 nucleos"))
    log.add(mv.sympy_positive(creq0["Oodle"] - 2, "Oodle exige 3.0 > 2 nucleos"))
    log.add(mv.sympy_ge_zero(2 - creq0["LZ4"], "LZ4 cabe em 2 nucleos (0.96)"))
    # Alvo 500 MB/s: todos cabem; maior razao = Zstd 3.5.
    R5 = sp.Integer(500000000)
    pass500 = {n: sp.simplify(R5 * kk / I0) <= 1 for n, (kk, rr) in codes.items()}
    log.add(mv.sympy_equal(sp.Integer(sum(1 for ok in pass500.values() if ok)), 3, "500 MB/s: 3 codecs passam"))
    log.add(mv.sympy_positive(codes["Zstd"][1] - codes["Oodle"][1], "Zstd 3.5 > Oodle 3.0 (maior razao a 500 MB/s)"))
    log.add(mv.sympy_positive(codes["Oodle"][1] - codes["LZ4"][1], "Oodle 3.0 > LZ4 2.1"))
    # Alvo 1900 MB/s: nenhum teto alcanca.
    log.add(mv.sympy_positive(sp.Integer(1900000000) - teto["LZ4"], "1900 MB/s > teto maximo 1875 MB/s"))

    cz, fz, ipcz, Rz, kz, Iz, Uz, Tdec = z3.Reals("cz fz ipcz Rz kz Iz Uz Tdec")
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Rz > 0, Tdec > 0, Uz * Tdec == Rz),
            (Uz <= 1) == (Rz <= Tdec),
        ),
        "Z3: U*T_dec = R => U <= 1 sse T_dec >= R",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Iz > 0, kz > 0, Rz > 0, Tdec == Iz / kz),
            (Tdec >= Rz) == (Rz * kz <= Iz),
        ),
        "Z3: T_dec = I/k >= R sse R*k <= I",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(cz > 0, fz > 0, ipcz > 0, kz > 0, Rz > 0, Iz == cz * fz * ipcz, Uz == Rz * kz / Iz),
            (Rz * kz / (fz * ipcz)) == cz * Uz,
        ),
        "Z3: c_req = Rk/(f*IPC) = c*U",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(Iz > 0, kz > 0, Rz > 0, Uz == Rz * kz / Iz),
            z3.Implies(Rz * kz > Iz, Uz > 1),
        ),
        "Z3: R*k > I => U > 1 (saturacao)",
    ))
    log.add(mv.z3_prove(
        z3.Implies(
            z3.And(cz > 0, Uz > 1),
            cz * Uz > cz,
        ),
        "Z3: U > 1 => c_req = c*U > c (mais nucleos que o disponivel)",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
