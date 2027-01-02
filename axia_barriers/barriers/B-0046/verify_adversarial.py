#!/usr/bin/env python3
"""B-0046 L4 — adversarial red-team for INT4 accumulator wrap (>=1500 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270446


def wrap16(s: int) -> int:
    r = s % 65536
    if r > 32767:
        r -= 65536
    return r


def qw(i, j):
    return -8 if (i * 13 + j * 7 + i * j) % 20 == 0 else 7


def qx(i, j):
    return -5 if (i * 5 + j * 11 + 3) % 16 == 0 else 7


def signed_bits_by_loop(limit: int) -> int:
    needed = 1
    cap = 0
    while cap < limit:
        needed += 1
        cap = cap * 2 + 1
    return needed


def main():
    log = mv.EvidenceLog("B-0046:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1500
    worst_abs = 0
    overflow_cases = 0
    for _ in range(cases):
        n = rng.randint(1, 400)
        seq = []
        for _j in range(n):
            a = rng.randint(-8, 7)
            b = rng.randint(-8, 7)
            p = a * b
            if not (-64 <= p <= 64):
                raise mv.VerificationError("produto INT4 fora de [-64,64]")
            seq.append(p)
        exact = sum(seq)
        wr = 0
        for p in seq:
            wr = wrap16(wr + p)
        if wr != wrap16(exact):
            raise mv.VerificationError(f"wrap sequencial {wr} != wrap(exato) {wrap16(exact)}")
        outside = exact < -32768 or exact > 32767
        if (wr != exact) != outside:
            raise mv.VerificationError("divergencia deveria ocorrer exatamente fora de int16")
        if outside:
            overflow_cases += 1
        if abs(exact) > 64 * n:
            raise mv.VerificationError("soma exata excedeu limite 64*K")
        if not (-32768 <= wr <= 32767):
            raise mv.VerificationError("wrap16 fora do intervalo assinado")
        worst_abs = max(worst_abs, abs(exact))
        if signed_bits_by_loop(abs(exact)) != abs(exact).bit_length() + 1:
            raise mv.VerificationError("formula de bits assinados diverge do loop")
    log.add({
        "kind": "fuzz_accumulator",
        "label": f"{cases} sequencias aleatorias de produtos INT4 em [-8,7]: wrap sequencial == wrap(exato), overflow iff fora de [-32768,32767], limite 64*K e formula de bits",
        "seed": SEED,
        "overflow_cases": overflow_cases,
        "max_abs_sum": worst_abs,
        "passed": True,
    })

    # Boundary batches: 511*64 fits, 512*64 overflows; 512*(-64) fits; 513*(-64) overflows.
    pos511 = [64] * 511
    pos512 = [64] * 512
    neg512 = [-64] * 512
    neg513 = [-64] * 513
    if wrap16(sum(pos511)) != 32704 or sum(pos511) > 32767:
        raise mv.VerificationError("fronteira positiva 511 falhou")
    if sum(pos512) != 32768 or wrap16(sum(pos512)) != -32768:
        raise mv.VerificationError("fronteira positiva 512 falhou")
    if wrap16(sum(neg512)) != -32768 or sum(neg512) != -32768:
        raise mv.VerificationError("fronteira negativa 512 falhou")
    if sum(neg513) != -32832 or wrap16(sum(neg513)) != 32704:
        raise mv.VerificationError("fronteira negativa 513 falhou")
    for seq in (pos511, pos512, neg512, neg513):
        wr = 0
        for p in seq:
            wr = wrap16(wr + p)
        if wr != wrap16(sum(seq)):
            raise mv.VerificationError("wrap sequencial de fronteira divergiu")
    altern = [64 if i % 2 == 0 else -64 for i in range(1024)]
    if sum(altern) != 0 or wrap16(sum(altern)) != 0:
        raise mv.VerificationError("cancelamento alternado falhou")
    log.add({
        "kind": "boundary_batch",
        "label": "fronteiras: 511*64=32704 cabe, 512*64=32768 estoura, 512*(-64)=-32768 cabe, 513*(-64)=-32832 estoura, alternado 1024 soma 0",
        "passed": True,
    })

    # Deterministic 64x1024 model equals the symbolic/numeric reference.
    rows = []
    wrap_rows = []
    for r in range(64):
        ex = 0
        wr = 0
        for j in range(1024):
            p = qw(r, j) * qx(r, j)
            ex += p
            wr = wrap16(wr + p)
        rows.append(ex)
        wrap_rows.append(wr)
    mism = sum(1 for i in range(64) if rows[i] != wrap_rows[i])
    checksum = sum(rows)
    max_abs = max(abs(v) for v in rows)
    blocks = []
    for r in range(64):
        tot = 0
        for b in range(4):
            tot += sum(qw(r, j) * qx(r, j) for j in range(b * 256, b * 256 + 256))
        blocks.append(tot)
    src_rows = [sum(qw(r, j) * qx(r, j) for j in range(1024)) for r in range(16)]
    if (mism, checksum, max_abs, sum(1 for i in range(64) if blocks[i] == rows[i]), sum(src_rows)) != (64, 2727550, 44800, 64, 679210):
        raise mv.VerificationError("lote deterministico divergiu das referencias")
    if rows[0] != 39340 or rows[1] != 44800:
        raise mv.VerificationError("primeiras linhas divergiram")
    if signed_bits_by_loop(64 * 1024) != 18 or signed_bits_by_loop(64 * 512) != 17 or signed_bits_by_loop(64 * 511) != 16:
        raise mv.VerificationError("bits minimos para K=1024/512/511 incorretos")
    log.add({
        "kind": "deterministic_batch",
        "label": "lote deterministico 64x1024: 64/64 falham em int16, maxabs 44800, checksum 2727550, 64/64 blocos exatos, M=16 checksum 679210, 18 bits minimos",
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
