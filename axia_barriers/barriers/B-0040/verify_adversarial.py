#!/usr/bin/env python3
"""B-0040 L4 — adversarial red-team for interleaved rANS (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270440
M = 4096
L = 65536
FREQ = [2048, 1024, 512, 512]
CUM = [0, 2048, 3072, 3584]


def encode_lane(syms):
    state = L
    out = []
    for s in reversed(syms):
        f = FREQ[s]
        c = CUM[s]
        x_max = ((L // M) * 256) * f
        while state >= x_max:
            out.append(state % 256)
            state //= 256
        state = (state // f) * M + (state % f) + c
    return state, out


def decode_lane(state, out, count):
    pos = len(out) - 1
    res = []
    for _ in range(count):
        slot = state % M
        s = 0
        while slot >= CUM[s] + FREQ[s]:
            s += 1
        state = FREQ[s] * (state // M) + slot - CUM[s]
        while state < L:
            state = state * 256 + out[pos]
            pos -= 1
        res.append(s)
    return res


def main():
    log = mv.EvidenceLog("B-0040:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        n = rng.randint(4, 64)
        lanes = rng.choice([1, 2, 4, 8])
        lanes = min(lanes, n)
        syms = [rng.randrange(4) for _ in range(n)]
        # Serial roundtrip.
        st, by = encode_lane(syms)
        if not (st >= L and st < L * 256):
            raise mv.VerificationError("estado final fora de [L, 256L)")
        if decode_lane(st, by, n) != syms:
            raise mv.VerificationError("rANS serial nao reconstruiu")
        # Interleaved roundtrip and dependency depth.
        depth = 0
        total_steps = 0
        for lane in range(lanes):
            part = syms[lane::lanes]
            if not part:
                continue
            if len(part) > depth:
                depth = len(part)
            stl, byl = encode_lane(part)
            if decode_lane(stl, byl, len(part)) != part:
                raise mv.VerificationError("lane rANS nao reconstruiu")
            total_steps += len(part)
        if total_steps != n:
            raise mv.VerificationError("passos totais != n")
        expected_depth = max(len(syms[l::lanes]) for l in range(lanes))
        if depth != expected_depth:
            raise mv.VerificationError("profundidade critica errada")
        if n % lanes == 0:
            speedup = n / (n // lanes)
            if abs(speedup - lanes) > 1e-12:
                raise mv.VerificationError("ganho de profundidade != lanes")
    log.add({"kind": "fuzz_rans_interleaved", "label": f"{cases} sequencias aleatorias: roundtrip serial e lanes 1/2/4/8, profundidade e passos", "seed": SEED, "passed": True})

    # Boundary patterns: all symbols, alternating, maximum N=128 in 4 lanes.
    patterns = [
        [0] * 128,
        [3] * 128,
        [0, 3] * 64,
        [0, 1, 2, 3] * 32,
        [(i * 13 + i // 3) % 4 for i in range(128)],
    ]
    for p in patterns:
        st, by = encode_lane(p)
        if decode_lane(st, by, len(p)) != p:
            raise mv.VerificationError("padrao de fronteira falhou")
        for lane in range(4):
            part = p[lane::4]
            stl, byl = encode_lane(part)
            if decode_lane(stl, byl, len(part)) != part:
                raise mv.VerificationError("lane de fronteira falhou")
    # Empty lane and single symbol edge.
    if decode_lane(L, [], 0) != []:
        raise mv.VerificationError("lane vazio")
    for s in range(4):
        st, by = encode_lane([s])
        if decode_lane(st, by, 1) != [s]:
            raise mv.VerificationError("simbolo unico")
    # Renormalization x_max positive for every symbol.
    for s in range(4):
        x_max = ((L // M) * 256) * FREQ[s]
        if x_max <= 0 or x_max > L * 256:
            raise mv.VerificationError("x_max invalido")
    log.add({"kind": "boundary_patterns", "label": "padroes constantes, alternados, N=128, lane vazio, simbolo unico", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
