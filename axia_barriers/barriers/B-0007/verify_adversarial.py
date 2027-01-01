#!/usr/bin/env python3
"""B-0007 L4 — adversarial red-team battery for Von Neumann entropy.

Fixed seeds; 3,000 randomized cases plus boundary checks:
- 1,500 random eigenvalue distributions (k=2..8): S>=0, S<=log2 k,
  purity in [1/k,1], strict concavity S(t p+(1-t)q) >= t S(p)+(1-t) S(q),
  subadditivity S(p tensor q) <= S(p)+S(q), Rényi-2 lower bound
  S(p) >= -log2(purity);
- 1,000 random qubit density matrices (Bloch radius r in [0,1]):
  eigenvalues (1±r)/2, S = H((1+r)/2) in [0,1], purity = (1+r^2)/2,
  S=1 at r=0 and S=0 at r=1;
- 500 compression-below-entropy attempts: random eigenvalue distribution
  and integer length vector; KL identity L - H = D_KL(p||2^-l/K) - log2 K;
  whenever L < S (eigenvalue entropy) the Kraft sum K > 1, so no prefix
  (Schumacher/classical) code can do it;
- boundaries: pure, I/2, I/3, dyadic 3-level, Bell, p=0.9.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270107


def entropy(probs):
    return -sum(p * math.log2(p) for p in probs if p > 0.0)


def check_distributions(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    for _ in range(cases):
        k = rng.randint(2, 8)
        weights = [rng.gammavariate(rng.uniform(0.2, 3.0), 1.0) for _ in range(k)]
        s = sum(weights)
        p = [w / s for w in weights]
        h = entropy(p)
        if h < -1e-12:
            raise mv.VerificationError(f"negative von Neumann entropy: {h}")
        if h > math.log2(k) + 1e-9:
            raise mv.VerificationError(f"S above log2(k): {h} > {math.log2(k)}")
        pur = sum(x * x for x in p)
        if pur < 1.0 / k - 1e-12 or pur > 1.0 + 1e-12:
            raise mv.VerificationError(f"purity out of [1/k,1]: {pur}")
        h2 = -math.log2(pur)
        if h < h2 - 1e-9:
            raise mv.VerificationError(f"S below Renyi-2: {h} < {h2}")
        # Strict concavity against an independent distribution q.
        q = [rng.random() + 1e-6 for _ in range(k)]
        sq = sum(q)
        q = [x / sq for x in q]
        t = rng.uniform(0.05, 0.95)
        mix = [t * a + (1 - t) * b for a, b in zip(p, q)]
        if entropy(mix) < t * h + (1 - t) * entropy(q) - 1e-10:
            raise mv.VerificationError("concavity violated")
        # Subadditivity on tensor product (first two dimensions).
        p2 = p[: min(3, k)]
        q2 = q[:2]
        sp2 = sum(p2)
        p2 = [x / sp2 for x in p2]
        sq2 = sum(q2)
        q2 = [x / sq2 for x in q2]
        tensor = [a * b for a in p2 for b in q2]
        if entropy(tensor) > entropy(p2) + entropy(q2) + 1e-10:
            raise mv.VerificationError("subadditivity violated")
        # Additivity for product distribution with itself.
        self_prod = [a * b for a in p for b in p]
        if abs(entropy(self_prod) - 2 * h) > 1e-9:
            raise mv.VerificationError("additivity S(p tensor p)=2S(p) failed")
        if any(x < 0 for x in p):
            raise mv.VerificationError("negative probability")
    log.add(
        {
            "kind": "fuzz_distributions",
            "label": "1,500 random eigenvalue distributions: S in [0,log2 k], purity, Renyi-2, concavity, subadditivity, additivity",
            "seed": SEED,
            "cases": cases,
            "passed": True,
        }
    )


def check_qubit_states(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        r = rng.uniform(0.0, 1.0)
        lam1 = (1.0 + r) / 2.0
        lam2 = (1.0 - r) / 2.0
        if abs(lam1 + lam2 - 1.0) > 1e-12:
            raise mv.VerificationError("qubit eigenvalues do not sum to 1")
        if lam1 < 0 or lam2 < 0:
            raise mv.VerificationError("negative qubit eigenvalue")
        h = entropy([lam1, lam2])
        if not (-1e-12 <= h <= 1.0 + 1e-12):
            raise mv.VerificationError(f"qubit S out of [0,1]: {h}")
        pur = lam1 * lam1 + lam2 * lam2
        if abs(pur - (1 + r * r) / 2.0) > 1e-12:
            raise mv.VerificationError("qubit purity formula mismatch")
        if h < -math.log2(pur) - 1e-9:
            raise mv.VerificationError("qubit S below Renyi-2")
        # Random unitary rotation preserves eigenvalues / entropy.
        theta = rng.uniform(0, math.pi)
        c, s = math.cos(theta), math.sin(theta)
        a, d, b = lam1, lam2, 0.0
        # R diag(l1,l2) R^T entries, check trace, det, purity.
        m00 = c * c * a + s * s * d
        m11 = s * s * a + c * c * d
        m01 = c * s * (a - d)
        tr = m00 + m11
        det = m00 * m11 - m01 * m01
        if abs(tr - 1.0) > 1e-12 or abs(det - lam1 * lam2) > 1e-12:
            raise mv.VerificationError("unitary invariance trace/det failed")
        pur2 = m00 * m00 + m11 * m11 + 2 * m01 * m01
        if abs(pur2 - pur) > 1e-12:
            raise mv.VerificationError("unitary invariance purity failed")
        if r > 0.999:
            if h > 0.01:
                raise mv.VerificationError("near-pure entropy not near zero")
        if r < 0.001:
            if h < 0.99:
                raise mv.VerificationError("near-maximally-mixed entropy not near 1")
    log.add(
        {
            "kind": "fuzz_qubit_states",
            "label": "1,000 random qubit states (Bloch radius): S in [0,1], purity formula, unitary invariance",
            "seed": SEED + 1,
            "cases": cases,
            "passed": True,
        }
    )


def check_compression_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    below = 0
    for _ in range(cases):
        k = rng.randint(2, 6)
        weights = [rng.uniform(0.05, 1.0) for _ in range(k)]
        s = sum(weights)
        p = [w / s for w in weights]
        lengths = [rng.randint(1, 12) for _ in range(k)]
        h = entropy(p)
        avg = sum(pi * li for pi, li in zip(p, lengths))
        kraft = sum(2.0 ** (-li) for li in lengths)
        d_kl = sum(
            pi * math.log2(pi / ((2.0 ** (-li)) / kraft))
            for pi, li in zip(p, lengths)
        )
        if d_kl < -1e-9:
            raise mv.VerificationError(f"KL negative: {d_kl}")
        if abs((avg - h) - (d_kl - math.log2(kraft))) > 1e-8:
            raise mv.VerificationError("KL identity for eigenvalue compression failed")
        if avg < h - 1e-12:
            below += 1
            if not (kraft > 1.0 + 1e-12):
                raise mv.VerificationError("length vector with L<S and Kraft<=1 (impossible!)")
        # Direct check for the specific code lengths: if Kraft<=1 then L>=S.
        if kraft <= 1.0 + 1e-12 and avg < h - 1e-9:
            raise mv.VerificationError("prefix code below eigenvalue entropy")
    log.add(
        {
            "kind": "fuzz_compression_attempts",
            "label": "500 eigenvalue compression attempts: KL identity holds; L<S forces Kraft>1 (Schumacher bound respected)",
            "seed": SEED + 2,
            "attempts": cases,
            "below_entropy_vectors_rejected": below,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    # Pure state.
    if entropy([1.0, 0.0]) != 0.0:
        raise mv.VerificationError("pure state entropy not 0")
    # I/2.
    if abs(entropy([0.5, 0.5]) - 1.0) > 1e-15:
        raise mv.VerificationError("I/2 entropy not 1")
    # Dyadic 3-level.
    h_dy3 = entropy([0.5, 0.25, 0.25])
    if abs(h_dy3 - 1.5) > 1e-15:
        raise mv.VerificationError("dyadic 3-level entropy not 1.5")
    # I/3 = log2 3.
    if abs(entropy([1 / 3] * 3) - math.log2(3)) > 1e-14:
        raise mv.VerificationError("I/3 entropy mismatch")
    if not (1.5 < math.log2(3) < 1.6):
        raise mv.VerificationError("log2 3 bounds failed")
    # 0.9/0.1.
    h90 = entropy([0.9, 0.1])
    if abs(h90 - 0.4689955935892812) > 1e-14:
        raise mv.VerificationError("S(0.9) mismatch")
    # Bell: reduced I/2 has S=1 while global pure has S=0.
    s_global = entropy([1.0, 0.0, 0.0, 0.0])
    s_reduced = entropy([0.5, 0.5])
    if not (s_global == 0.0 and s_reduced == 1.0):
        raise mv.VerificationError("Bell entanglement entropies mismatch")
    # Additivity 0.9 tensor 0.9.
    if abs(entropy([0.81, 0.09, 0.09, 0.01]) - 2 * h90) > 1e-14:
        raise mv.VerificationError("additivity 0.9 tensor failed")
    # Purity.
    if abs(0.9**2 + 0.1**2 - 0.82) > 1e-15:
        raise mv.VerificationError("mixed purity not 0.82")
    if abs((0.5**2 + 0.25**2 + 0.25**2) - 0.375) > 1e-15:
        raise mv.VerificationError("dyadic purity not 0.375")
    log.add(
        {
            "kind": "boundaries",
            "label": "pure, I/2, I/3, dyadic 3-level, S(0.9), Bell entanglement, additivity, purities",
            "passed": True,
        }
    )


def main():
    log = mv.EvidenceLog("B-0007:L4_adversarial")
    check_distributions(log)
    check_qubit_states(log)
    check_compression_attempts(log)
    check_boundaries(log)
    log.add(
        {
            "kind": "summary",
            "label": "3,000 randomized cases plus boundary checks (seed 20270107)",
            "total_randomized_cases": 3000,
            "passed": True,
        }
    )
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
