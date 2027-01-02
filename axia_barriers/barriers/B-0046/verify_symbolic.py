#!/usr/bin/env python3
"""B-0046 L2 — symbolic proof (SymPy + Z3) for the low-precision accumulator wall."""
from __future__ import annotations
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import sympy as sp  # noqa: E402
import z3  # noqa: E402
import math_verifier as mv  # noqa: E402


def qw(i, j):
    return -8 if (i * 13 + j * 7 + i * j) % 20 == 0 else 7


def qx(i, j):
    return -5 if (i * 5 + j * 11 + 3) % 16 == 0 else 7


def wrap16(s):
    r = s % 65536
    if r > 32767:
        r -= 65536
    return r


def main():
    log = mv.EvidenceLog("B-0046:L2_symbolic")
    M, K = 64, 1024
    rows_exact = []
    rows_wrap = []
    mism = 0
    max_abs = 0
    for r in range(M):
        ex = 0
        wr = 0
        for j in range(K):
            p = qw(r, j) * qx(r, j)
            ex += p
            wr = wrap16(wr + p)
        rows_exact.append(ex)
        rows_wrap.append(wr)
        if ex != wr:
            mism += 1
        if abs(ex) > max_abs:
            max_abs = abs(ex)
    checksum = sum(rows_exact)
    block_totals = []
    for r in range(M):
        total = 0
        for b in range(4):
            part = 0
            for j in range(b * 256, b * 256 + 256):
                part += qw(r, j) * qx(r, j)
            total += part
        block_totals.append(total)
    blocks_equal = sum(1 for r in range(M) if block_totals[r] == rows_exact[r])

    log.add(mv.sympy_equal(mism, 64, "64/64 linhas falham em int16"))
    log.add(mv.sympy_equal(max_abs, 44800, "maior |soma| exata = 44800"))
    log.add(mv.sympy_equal(checksum, 2727550, "checksum exato das 64 linhas = 2727550"))
    log.add(mv.sympy_equal(blocks_equal, 64, "reducao em 4 blocos de 256 identica em 64/64 linhas"))
    log.add(mv.sympy_equal(rows_exact[0], 39340, "linha 0 exata = 39340"))
    log.add(mv.sympy_equal(rows_exact[1], 44800, "linha 1 exata = 44800"))
    src_sum = sum(sum(qw(r, j) * qx(r, j) for j in range(K)) for r in range(16))
    log.add(mv.sympy_equal(src_sum, 679210, "mecanismo M=16 checksum = 679210"))
    log.add(mv.sympy_equal(64 * 511, 32704, "pior caso K=511 = 32704"))
    log.add(mv.sympy_ge_zero(32767 - 64 * 511, "K=511 cabe em int16"))
    log.add(mv.sympy_ge_zero(64 * 512 - 32768, "K=512 excede int16"))
    log.add(mv.sympy_equal(sp.Integer(2) ** 16 - 1, 65535, "capacidade assinada de 17 bits = 65535"))
    log.add(mv.sympy_equal(sp.Integer(2) ** 17 - 1, 131071, "capacidade assinada de 18 bits = 131071"))
    log.add(mv.sympy_ge_zero(65536 - 65535, "17 bits nao cobrem 65536"))
    log.add(mv.sympy_ge_zero(131071 - 65536, "18 bits cobrem 65536"))
    needed = 1
    cap = 0
    while cap < 64 * K:
        needed += 1
        cap = cap * 2 + 1
    log.add(mv.sympy_equal(needed, 18, "menor acumulador assinado para K=1024 = 18 bits"))
    log.add(mv.sympy_equal(sp.Integer(2) ** 24, 16777216, "2^24 = 16777216"))
    log.add(mv.sympy_equal(sp.Integer(2) ** 24 / 64, 262144, "limite K exato f32 = 262144"))

    q1, q2 = z3.Reals("q1 q2")
    log.add(mv.z3_prove(
        z3.Implies(z3.And(q1 >= -8, q1 <= 7, q2 >= -8, q2 <= 7),
                   z3.And(q1 * q2 >= -64, q1 * q2 <= 64)),
        "Z3: |q1*q2| <= 64 para INT4 [-8,7]",
    ))
    rz = z3.Int("r")
    wz = z3.If(rz > 32767, rz - 65536, rz)
    log.add(mv.z3_prove(
        z3.Implies(z3.And(rz >= 0, rz < 65536), z3.And(wz >= -32768, wz <= 32767)),
        "Z3: wrap16 mapeia residuo [0,65535] em [-32768,32767]",
    ))
    log.add(mv.z3_prove(
        z3.And(64 * 511 <= 32767, 64 * 512 > 32767),
        "Z3: fronteira int16 511 vs 512",
    ))
    log.add(mv.z3_prove(
        z3.And(64 * 262144 == 16777216, 64 * 262145 > 16777216),
        "Z3: 262144 termos maximos exatos em f32",
    ))
    log.emit("L2_PASS")


if __name__ == "__main__":
    main()
