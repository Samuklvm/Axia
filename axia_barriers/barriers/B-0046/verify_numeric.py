#!/usr/bin/env python3
"""B-0046 L3 — mpmath >=100 dps + dual paths + pinned Axia f64 bits."""
from __future__ import annotations
import struct
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
from mpmath import mp  # noqa: E402
import math_verifier as mv  # noqa: E402

AXIA_BITS = {
    "taxa": 4607182418800017408,
    "limite_f32": 4688247212092686336,
    "bits_need": 4625759767262920704,
    "max_abs": 4676390078698749952,
    "checksum": 4703111780371529728,
    "mec_checksum": 4694081581566918656,
}


def bits_to_float(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def qw(i, j):
    return -8 if (i * 13 + j * 7 + i * j) % 20 == 0 else 7


def qx(i, j):
    return -5 if (i * 5 + j * 11 + 3) % 16 == 0 else 7


def wrap16(s):
    r = s % 65536
    return r - 65536 if r > 32767 else r


def model(m, k):
    rows = []
    blocks = []
    for r in range(m):
        direct = 0
        for j in range(k):
            direct += qw(r, j) * qx(r, j)
        rows.append(direct)
        block_sum = 0
        for b in range(4):
            part = 0
            for j in range(b * 256, b * 256 + 256):
                part += qw(r, j) * qx(r, j)
            block_sum += part
        blocks.append(block_sum)
    return rows, blocks


def main():
    log = mv.EvidenceLog("B-0046:L3_numeric")
    with mp.workdps(100):
        K = 1024
        M = 64
        rows, blocks = model(M, K)
        if rows != blocks:
            raise mv.VerificationError("caminho direto e em blocos divergem")
        checksum_direct = mp.fsum(mp.mpf(v) for v in rows)
        checksum_blocks = mp.fsum(mp.mpf(v) for v in blocks)
        max_abs = mp.mpf(max(abs(v) for v in rows))
        mism = sum(1 for v in rows if v != wrap16(v))
        mism_seq = 0
        for r in range(M):
            wr = 0
            for j in range(K):
                wr = wrap16(wr + qw(r, j) * qx(r, j))
            if rows[r] != wr:
                mism_seq += 1
        if mism != mism_seq:
            raise mv.VerificationError("wrap final difere do wrap sequencial")
        taxa = mp.mpf(mism) / mp.mpf(M)
        limite_f32 = mp.mpf(2 ** 24) / 64
        needed = 1
        cap = 0
        while cap < 64 * K:
            needed += 1
            cap = cap * 2 + 1
        src_rows, src_blocks = model(16, K)
        if src_rows != src_blocks:
            raise mv.VerificationError("mecanismo 16 linhas: blocos divergem")
        src_sum = mp.fsum(mp.mpf(v) for v in src_rows)
        refs = {
            "taxa": taxa,
            "limite_f32": limite_f32,
            "bits_need": mp.mpf(needed),
            "max_abs": max_abs,
            "checksum": checksum_direct,
            "mec_checksum": src_sum,
        }
        log.add(mv.dual_numeric(
            "checksum direto vs reducao em 4 blocos de 256",
            lambda: checksum_direct,
            lambda: checksum_blocks,
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "checksum exato vs 2727550",
            lambda: checksum_direct,
            lambda: mp.mpf(2727550),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "max abs direto vs 44800",
            lambda: max_abs,
            lambda: mp.mpf(44800),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "limite f32 2^24/64 vs 262144",
            lambda: limite_f32,
            lambda: mp.mpf(262144),
            tol="1e-95",
        ))
        log.add(mv.dual_numeric(
            "mecanismo 16 linhas checksum vs 679210",
            lambda: src_sum,
            lambda: mp.mpf(679210),
            tol="1e-95",
        ))
        log.add(mv.interval_bracket(
            "bits necessarios 18 em intervalo",
            lambda ctx: ctx.mpf(18),
            lambda: mp.mpf(needed),
            tol="1e-30", iv_dps=60,
        ))
        log.add(mv.interval_bracket(
            "checksum 2727550 em intervalo",
            lambda ctx: ctx.mpf(2727550),
            lambda: checksum_direct,
            tol="1e-30", iv_dps=60,
        ))
        rel = {}
        for name, bits in AXIA_BITS.items():
            val = mp.mpf(bits_to_float(bits))
            err = abs(val - refs[name]) / abs(refs[name])
            if err > mp.mpf("1e-15"):
                raise mv.VerificationError(f"Axia f64 {name} relative error {mp.nstr(err, 6)}")
            rel[name] = mp.nstr(err, 8)
        log.add({
            "kind": "axia_f64_bits",
            "label": "bits f64 do teste e do mecanismo Axia conferem com referencias de 100 digitos",
            "rel_errors": rel,
            "passed": True,
        })
    log.emit("L3_PASS")


if __name__ == "__main__":
    main()
