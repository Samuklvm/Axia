#!/usr/bin/env python3
"""B-0005 L4 — adversarial red-team battery for Shannon entropy.

Fixed seeds; 3,000 randomized cases plus boundary checks:
- 1,500 random sources (k=2..8 skewed distributions): H>=0, H<=log2(k),
  Huffman code satisfies Kraft=1 and H <= L < H+1;
- 1,000 random binary sources p in (0,1): symmetry, 0<H<1, Huffman
  single/block-2 satisfy H <= L and block-2 rate >= H;
- 500 violation attempts with arbitrary integer lengths: identity
  L - H = D_KL(p || 2^-l/K) - log2(K) holds, and whenever L < H the Kraft
  sum K > 1 (lengths cannot be a prefix code). Lossless compression below
  entropy is therefore impossible.
- boundaries: deterministic source, uniform k symbols H=log2(k), dyadic
  equality, p=1/2 max, tiny/large probabilities.
"""

from __future__ import annotations

import heapq
import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270105


def entropy(probs):
    h = 0.0
    for p in probs:
        if p > 0.0:
            h -= p * math.log2(p)
    return h


def huffman_lengths(probs):
    """Return code lengths per symbol for binary Huffman (k>=2)."""
    n = len(probs)
    if n == 1:
        return [0]
    heap = []
    counter = 0
    for i, p in enumerate(probs):
        heapq.heappush(heap, (p, counter, [i]))
        counter += 1
    lengths = [0] * n
    while len(heap) > 1:
        w1, _, s1 = heapq.heappop(heap)
        w2, _, s2 = heapq.heappop(heap)
        for idx in s1:
            lengths[idx] += 1
        for idx in s2:
            lengths[idx] += 1
        heapq.heappush(heap, (w1 + w2, counter, s1 + s2))
        counter += 1
    return lengths


def check_sources(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        k = rng.randint(2, 8)
        weights = [rng.gammavariate(rng.uniform(0.2, 3.0), 1.0) for _ in range(k)]
        s = sum(weights)
        probs = [w / s for w in weights]
        h = entropy(probs)
        if h < -1e-12:
            raise mv.VerificationError(f"negative entropy {h}")
        if h > math.log2(k) + 1e-9:
            raise mv.VerificationError(f"entropy above log2(k): {h} > {math.log2(k)}")
        lengths = huffman_lengths(probs)
        avg = sum(p * l for p, l in zip(probs, lengths))
        kraft = sum(2.0 ** (-l) for l in lengths)
        if abs(kraft - 1.0) > 1e-9:
            raise mv.VerificationError(f"Huffman Kraft != 1: {kraft}")
        if avg < h - 1e-9:
            raise mv.VerificationError(f"Huffman avg below entropy: {avg} < {h}")
        if avg >= h + 1.0 + 1e-9:
            raise mv.VerificationError(f"Huffman avg >= H+1: {avg} >= {h}+1")
        if min(lengths) < 1:
            raise mv.VerificationError("Huffman code length < 1 for k>=2")
    log.add(
        {
            "kind": "fuzz_sources",
            "label": "random skewed sources: 0<=H<=log2(k), Kraft=1, H<=L<H+1",
            "seed": SEED,
            "cases": cases,
            "passed": True,
        }
    )


def check_binary_sources(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        expo = rng.uniform(-6.0, 0.0)
        p = 10.0 ** expo
        if rng.random() < 0.5:
            p = 1.0 - p
        p = min(max(p, 1e-12), 1.0 - 1e-12)
        q = 1.0 - p
        h = entropy([p, q])
        h_sym = entropy([q, p])
        if abs(h - h_sym) > 1e-12:
            raise mv.VerificationError("binary entropy symmetry failed")
        if not (0.0 < h <= 1.0 + 1e-12):
            raise mv.VerificationError(f"binary entropy out of range: {h}")
        if h > 1.0 + 1e-12:
            raise mv.VerificationError("binary entropy exceeds 1 bit")
        # Single-symbol code uses 1 bit: never below H.
        if not (1.0 >= h - 1e-12):
            raise mv.VerificationError("single-symbol code below entropy")
        # Block of 2 independent symbols.
        probs2 = [p * p, p * q, q * p, q * q]
        lengths = huffman_lengths(probs2)
        avg2 = sum(pp * l for pp, l in zip(probs2, lengths))
        h2 = 2.0 * h
        if avg2 < h2 - 1e-9:
            raise mv.VerificationError(f"block-2 Huffman below 2H: {avg2} < {h2}")
        if avg2 >= h2 + 1.0 + 1e-9:
            raise mv.VerificationError("block-2 Huffman exceeds 2H+1")
        if avg2 / 2.0 < h - 1e-9:
            raise mv.VerificationError("block-2 per-symbol rate below H")
    log.add(
        {
            "kind": "fuzz_binary_sources",
            "label": "random binary sources: symmetry, 0<H<=1, single/block-2 Huffman bounds",
            "seed": SEED + 1,
            "cases": cases,
            "passed": True,
        }
    )


def check_violation_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    below_entropy_seen = 0
    for _ in range(cases):
        k = rng.randint(2, 6)
        weights = [rng.uniform(0.05, 1.0) for _ in range(k)]
        s = sum(weights)
        probs = [w / s for w in weights]
        lengths = [rng.randint(1, 12) for _ in range(k)]
        h = entropy(probs)
        avg = sum(p * l for p, l in zip(probs, lengths))
        kraft = sum(2.0 ** (-l) for l in lengths)
        # q_i = 2^{-l_i}/K is a probability distribution; D_KL >= 0.
        d_kl = 0.0
        for p, l in zip(probs, lengths):
            q = (2.0 ** (-l)) / kraft
            d_kl += p * math.log2(p / q)
        if d_kl < -1e-9:
            raise mv.VerificationError(f"KL negative: {d_kl}")
        identity = avg - h
        rhs = d_kl - math.log2(kraft)
        if abs(identity - rhs) > 1e-8:
            raise mv.VerificationError(f"identity L-H = D - log2 K failed: {identity} vs {rhs}")
        if avg < h - 1e-12:
            below_entropy_seen += 1
            if not (kraft > 1.0 + 1e-12):
                raise mv.VerificationError(
                    "found length vector with L<H and Kraft<=1 (contradiction!)"
                )
    log.add(
        {
            "kind": "fuzz_violation_attempts",
            "label": "500 arbitrary length vectors: KL identity holds; every L<H forces Kraft>1 (impossible prefix code)",
            "seed": SEED + 2,
            "attempts": cases,
            "below_entropy_vectors_rejected": below_entropy_seen,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    # Uniform k symbols: H = log2(k).
    for k in (2, 4, 8, 16):
        probs = [1.0 / k] * k
        if abs(entropy(probs) - math.log2(k)) > 1e-12:
            raise mv.VerificationError("uniform entropy mismatch")
    # Deterministic source: H = 0 and needs zero bits in the limit.
    if entropy([1.0]) != 0.0:
        raise mv.VerificationError("deterministic entropy not zero")
    # Dyadic equality.
    probs = [0.5, 0.25, 0.125, 0.125]
    h = entropy(probs)
    lengths = [1, 2, 3, 3]
    avg = sum(p * l for p, l in zip(probs, lengths))
    if abs(h - 1.75) > 1e-12 or abs(avg - 1.75) > 1e-12:
        raise mv.VerificationError("dyadic equality failed")
    # p=1/2 maximum = 1 bit.
    if abs(entropy([0.5, 0.5]) - 1.0) > 1e-15:
        raise mv.VerificationError("H(1/2) != 1")
    # Very tiny probability: H small positive; deterministic limit.
    tiny = entropy([1.0 - 1e-12, 1e-12])
    if not (0.0 < tiny < 1e-9):
        raise mv.VerificationError("tiny-probability entropy out of band")
    # Kraft violation for the classic non-prefix lengths (1,1,1).
    kraft = 3 * 2.0 ** (-1)
    if not (kraft > 1.0):
        raise mv.VerificationError("Kraft violation check failed")
    log.add(
        {
            "kind": "boundaries",
            "label": "uniform k, deterministic source, dyadic equality, H(1/2)=1, tiny p, Kraft>1",
            "passed": True,
        }
    )


def main():
    log = mv.EvidenceLog("B-0005:L4_adversarial")
    check_sources(log)
    check_binary_sources(log)
    check_violation_attempts(log)
    check_boundaries(log)
    log.add(
        {
            "kind": "summary",
            "label": "3,000 randomized cases plus boundary checks (seed 20270105)",
            "total_randomized_cases": 3000,
            "passed": True,
        }
    )
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
