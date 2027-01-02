#!/usr/bin/env python3
"""B-0008 L4 — adversarial red-team battery for the Holevo bound.

Fixed seeds; 3,000 randomized cases plus boundary checks:
- 1,500 random qubit ensembles (k=2..4, pure/mixed states, random priors):
  compute chi = S(rho_bar) - sum p_i S(rho_i) via numpy eigenvalues;
  check 0 <= chi <= 1 bit; for pure binary pairs also compute the Helstrom
  accessible info I_acc = 1 - H2((1 - sqrt(1-c^2))/2) and verify
  I_acc <= chi; identical-state ensembles must have chi ~ 0;
- 1,000 random n-qubit product ensembles (n=1..4): S(rho_bar) <= n,
  chi <= n bits (= 1 bit/qubit);
- 500 over-capacity attempts: uniform equatorial ensembles of m=4,8,16
  messages on 1 qubit; chi stays <= 1 bit while log2(m) >= 2 bits, so every
  attempt to extract more than 1 classical bit per qubit is rejected;
- boundaries: orthogonal, 4 equatorial, |0>/|+>, mixed 0.9/I2, biased
  0.9/0.1, n qubits.
"""

from __future__ import annotations

import cmath
import math
import random
import sys
from pathlib import Path

import numpy as np  # noqa: E402

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

import math_verifier as mv  # noqa: E402

SEED = 20270108


def h2(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return -(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p))


def entropy_hermitian(mat: np.ndarray) -> float:
    evals = np.linalg.eigvalsh(mat)
    evals = np.clip(evals.real, 0.0, None)
    total = evals.sum()
    if total <= 0:
        raise mv.VerificationError("nonpositive trace in density matrix")
    evals = evals / total
    s = 0.0
    for e in evals:
        if e > 1e-15:
            s -= e * math.log2(e)
    return s


def random_density(rng: random.Random, pure_prob: float = 0.5) -> np.ndarray:
    if rng.random() < pure_prob:
        theta = rng.uniform(0, math.pi)
        phi = rng.uniform(0, 2 * math.pi)
        alpha = math.cos(theta / 2)
        beta = cmath.exp(1j * phi) * math.sin(theta / 2)
        v = np.array([alpha, beta], dtype=complex)
        return np.outer(v, v.conj())
    # Mixed qubit from Bloch vector of length r < 1, random orientation.
    r = rng.uniform(0.0, 1.0)
    theta = rng.uniform(0, math.pi)
    phi = rng.uniform(0, 2 * math.pi)
    bx = r * math.sin(theta) * math.cos(phi)
    by = r * math.sin(theta) * math.sin(phi)
    bz = r * math.cos(theta)
    return 0.5 * np.array([[1 + bz, bx - 1j * by], [bx + 1j * by, 1 - bz]], dtype=complex)


def check_qubit_ensembles(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1500
    helstrom_checks = 0
    for _ in range(cases):
        k = rng.randint(2, 4)
        weights = [rng.random() + 1e-6 for _ in range(k)]
        sw = sum(weights)
        priors = [w / sw for w in weights]
        states = [random_density(rng, rng.uniform(0.0, 1.0)) for _ in range(k)]
        rho_bar = sum(priors[i] * states[i] for i in range(k))
        chi = entropy_hermitian(rho_bar) - sum(
            priors[i] * entropy_hermitian(states[i]) for i in range(k)
        )
        if chi < -1e-9:
            raise mv.VerificationError(f"negative Holevo chi: {chi}")
        if chi > 1.0 + 1e-9:
            raise mv.VerificationError(f"Holevo chi > 1 bit per qubit: {chi}")
        if chi > 1.0 + 1e-12:
            raise mv.VerificationError("chi exceeds qubit bound")
        # Pure binary pair: Helstrom accessible information <= chi (uniform prior).
        if k == 2:
            pur0 = float(np.real(np.trace(states[0] @ states[0])))
            pur1 = float(np.real(np.trace(states[1] @ states[1])))
            if pur0 > 1.0 - 1e-9 and pur1 > 1.0 - 1e-9:
                # Overlap c = |<psi0|psi1>| = sqrt(Tr(rho0 rho1)).
                overlap_sq = float(np.real(np.trace(states[0] @ states[1])))
                c = math.sqrt(max(0.0, min(1.0, overlap_sq)))
                pe = (1.0 - math.sqrt(max(0.0, 1.0 - c * c))) / 2.0
                i_acc_uniform = 1.0 - h2(pe)
                # Compute chi for the uniform-prior version of this pair.
                chi_uniform = entropy_hermitian(0.5 * states[0] + 0.5 * states[1])
                if i_acc_uniform > chi_uniform + 1e-9:
                    raise mv.VerificationError(
                        f"Helstrom I_acc {i_acc_uniform} > chi {chi_uniform} (overlap {c})"
                    )
                helstrom_checks += 1
        # Identical states: chi = 0 (within tolerance).
        if np.allclose(states[0], states[1], atol=1e-12) and np.allclose(states[0], states[-1], atol=1e-12):
            if chi > 1e-9:
                raise mv.VerificationError(f"identical states have chi={chi}")
    log.add(
        {
            "kind": "fuzz_qubit_ensembles",
            "label": "1,500 random qubit ensembles: 0 <= chi <= 1 bit; pure-pair Helstrom I_acc <= chi",
            "seed": SEED,
            "cases": cases,
            "helstrom_checks": helstrom_checks,
            "passed": True,
        }
    )


def check_n_qubit_ensembles(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        n = rng.randint(1, 4)
        k = rng.randint(2, 3)
        weights = [rng.random() + 1e-6 for _ in range(k)]
        sw = sum(weights)
        priors = [w / sw for w in weights]
        states = []
        for _ in range(k):
            mat = np.array([[1.0]], dtype=complex)
            for _q in range(n):
                mat = np.kron(mat, random_density(rng, rng.uniform(0.0, 0.8)))
            states.append(mat)
        rho_bar = sum(priors[i] * states[i] for i in range(k))
        s_bar = entropy_hermitian(rho_bar)
        if s_bar > n + 1e-9:
            raise mv.VerificationError(f"S(rho_bar) > n bits: {s_bar} > {n}")
        chi = s_bar - sum(priors[i] * entropy_hermitian(states[i]) for i in range(k))
        if chi < -1e-9:
            raise mv.VerificationError(f"negative chi for n-qubit ensemble: {chi}")
        if chi > n + 1e-9:
            raise mv.VerificationError(f"chi > n bits: {chi} > {n}")
        # Per-qubit bound: chi <= n = n*1 bit.
        if chi / n > 1.0 + 1e-9:
            raise mv.VerificationError("chi per qubit exceeds 1 bit")
    log.add(
        {
            "kind": "fuzz_n_qubit_ensembles",
            "label": "1,000 random n-qubit product ensembles (n=1..4): S(rho_bar)<=n and chi<=n bits (<=1 bit/qubit)",
            "seed": SEED + 1,
            "cases": cases,
            "passed": True,
        }
    )


def check_over_capacity_attempts(log: mv.EvidenceLog):
    rng = random.Random(SEED + 2)
    cases = 500
    rejected = 0
    for _ in range(cases):
        m = rng.choice([4, 8, 16])
        # Equatorial states |phi_k> = (|0> + e^{i phi_k}|1>)/sqrt2.
        phis = [2 * math.pi * k / m for k in range(m)]
        # Uniform prior -> rho_bar exactly I/2.
        rho_bar = np.zeros((2, 2), dtype=complex)
        for phi in phis:
            v = np.array([1.0, cmath.exp(1j * phi)], dtype=complex) / math.sqrt(2)
            rho_bar += np.outer(v, v.conj()) / m
        if not np.allclose(rho_bar, np.eye(2) / 2, atol=1e-12):
            raise mv.VerificationError("equatorial average is not I/2")
        chi = entropy_hermitian(rho_bar)  # states pure -> second term 0
        wanted = math.log2(m)
        if not (chi <= 1.0 + 1e-12 and wanted >= 2.0 and wanted > chi):
            raise mv.VerificationError("over-capacity attempt not rejected")
        # Try biasing priors toward maximizing chi: still <= S(rho_bar) <= 1.
        alpha = rng.uniform(0.1, 0.9)
        biased = alpha * np.outer(
            np.array([1.0, 1.0]) / math.sqrt(2), np.array([1.0, 1.0]) / math.sqrt(2)
        ) + (1 - alpha) * np.outer(
            np.array([1.0, -1.0]) / math.sqrt(2), np.array([1.0, -1.0]) / math.sqrt(2)
        )
        chi_b = entropy_hermitian(biased)
        if chi_b > 1.0 + 1e-12:
            raise mv.VerificationError("biased equatorial chi > 1")
        rejected += 1
    log.add(
        {
            "kind": "fuzz_over_capacity_attempts",
            "label": "500 attempts to extract >=2 bits from 1 qubit (m=4,8,16 equatorial states): chi<=1 bit, all rejected",
            "seed": SEED + 2,
            "attempts": cases,
            "rejected": rejected,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    # Orthogonal uniform.
    rho = np.diag([0.5, 0.5])
    chi = entropy_hermitian(rho)
    if abs(chi - 1.0) > 1e-12:
        raise mv.VerificationError("orthogonal chi != 1")
    # |0>,|+> uniform.
    v0 = np.array([1.0, 0.0])
    vp = np.array([1.0, 1.0]) / math.sqrt(2)
    rho_np = 0.5 * np.outer(v0, v0) + 0.5 * np.outer(vp, vp)
    chi_np = entropy_hermitian(rho_np)
    if abs(chi_np - 0.6008760366928562) > 1e-12:
        raise mv.VerificationError(f"chi(|0>,|+>) unexpected: {chi_np}")
    pe = (1 - 1 / math.sqrt(2)) / 2
    ia = 1 - h2(pe)
    if abs(ia - 0.39912396330714384) > 1e-12 or not (ia < chi_np):
        raise mv.VerificationError("Helstrom accessible info mismatch")
    # Mixed ensemble {1/2,|0>;1/2,I/2}.
    rho_mix = 0.5 * np.diag([1.0, 0.0]) + 0.5 * np.eye(2) / 2
    chi_mix = entropy_hermitian(rho_mix) - (0.5 * 0.0 + 0.5 * 1.0)
    if abs(chi_mix - 0.31127812445913283) > 1e-12:
        raise mv.VerificationError(f"chi_mix unexpected: {chi_mix}")
    # Biased orthogonal 0.9/0.1.
    chi_bias = entropy_hermitian(np.diag([0.9, 0.1]))
    if abs(chi_bias - 0.4689955935892812) > 1e-12:
        raise mv.VerificationError("biased chi mismatch")
    # 4 equatorial.
    rho4 = np.zeros((2, 2), dtype=complex)
    for k in range(4):
        phi = 2 * math.pi * k / 4
        v = np.array([1.0, cmath.exp(1j * phi)]) / math.sqrt(2)
        rho4 += np.outer(v, v.conj()) / 4
    if abs(entropy_hermitian(rho4) - 1.0) > 1e-12:
        raise mv.VerificationError("4 equatorial chi != 1")
    # n qubits.
    for n, expected in ((2, 2.0), (3, 3.0)):
        rho_n = np.eye(2**n) / (2**n)
        if abs(entropy_hermitian(rho_n) - expected) > 1e-12:
            raise mv.VerificationError(f"n={n} maximally mixed chi mismatch")
    log.add(
        {
            "kind": "boundaries",
            "label": "orthogonal, 4 equatorial, |0>/|+> Helstrom, mixed 0.9/I2, biased 0.9, n=2,3 qubits",
            "passed": True,
        }
    )


def main():
    log = mv.EvidenceLog("B-0008:L4_adversarial")
    check_qubit_ensembles(log)
    check_n_qubit_ensembles(log)
    check_over_capacity_attempts(log)
    check_boundaries(log)
    log.add(
        {
            "kind": "summary",
            "label": "3,000 randomized cases plus boundary checks (seed 20270108)",
            "total_randomized_cases": 3000,
            "passed": True,
        }
    )
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
