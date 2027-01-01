#!/usr/bin/env python3
"""B-0001 L4 — adversarial red-team battery for Landauer + reversible erasure.

Attempts to refute the claims with:
- exhaustive enumeration of all 40,320 permutations of 3 bits (x, memory, env);
- exhaustive enumeration of all 16 functions from 4 states to 2 outputs;
- 1,000 seeded random many-to-one maps (pigeonhole preimage bound);
- 1,000 seeded random permutations (entropy preservation);
- boundary temperatures (0 K, tiny, huge) and f64 underflow boundary.
"""

from __future__ import annotations

import itertools
import math
import random
from collections import Counter
from pathlib import Path

import sys

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))

from mpmath import mp  # noqa: E402

import math_verifier as mv  # noqa: E402

SEED = 20270101
KB = "1.380649e-23"


def check_exhaustive_permutations(log: mv.EvidenceLog):
    erased = 0
    full_reset = 0
    memory_restored_env_distinguishes = 0
    for perm in itertools.permutations(range(8)):
        p0 = perm[0]  # x=0, m=0, e=0
        p4 = perm[4]  # x=1, m=0, e=0
        if p0 < 4 and p4 < 4:  # register x' cleared for both inputs
            erased += 1
            if p0 == 0 and p4 == 0:  # register, memory and env all back to 0
                full_reset += 1
            # memory m' = (state // 2) % 2 must be 0 for both if the bit is in env
            if p0 // 2 == 0 and p4 // 2 == 0:
                memory_restored_env_distinguishes += 1
    # Independent combinatorial formulas (double path).
    expected_erased = math.perm(4, 2) * math.factorial(6)
    expected_full_reset = 0
    expected_env_only = 2 * math.factorial(6)
    if (erased, full_reset, memory_restored_env_distinguishes) != (
        expected_erased,
        expected_full_reset,
        expected_env_only,
    ):
        raise mv.VerificationError(
            "permutation enumeration disagrees with closed-form counts: "
            f"{erased},{full_reset},{memory_restored_env_distinguishes} vs "
            f"{expected_erased},{expected_full_reset},{expected_env_only}"
        )
    log.add(
        {
            "kind": "exhaustive_3bit",
            "label": "all 40,320 permutations of (x, m, e) enumerated",
            "permutations": 40320,
            "register_erased_count": erased,
            "full_reset_count": full_reset,
            "bit_survives_in_environment_count": memory_restored_env_distinguishes,
            "passed": True,
        }
    )


def check_all_functions_4_to_2(log: mv.EvidenceLog):
    colliding = 0
    for f in itertools.product(range(2), repeat=4):
        outputs = Counter(f)
        if max(outputs.values()) >= 2:
            colliding += 1
    if colliding != 16:
        raise mv.VerificationError(f"expected all 16 functions 4->2 to collide, got {colliding}")
    log.add(
        {
            "kind": "exhaustive_functions",
            "label": "all 16 functions {0..3} -> {0,1} have a collision",
            "total": 16,
            "colliding": colliding,
            "passed": True,
        }
    )


def check_random_maps(log: mv.EvidenceLog):
    rng = random.Random(SEED)
    cases = 1000
    worst_gap = 0
    for _ in range(cases):
        n = rng.randint(2, 6)
        m = rng.randint(0, n - 1)
        domain = 1 << n
        range_size = 1 << m
        table = [rng.randrange(range_size) for _ in range(domain)]
        counts = Counter(table)
        if len(counts) >= domain:
            raise mv.VerificationError("pigeonhole violated by a random map")
        max_pre = max(counts.values())
        bound = 1 << (n - m)
        if max_pre < bound:
            raise mv.VerificationError(
                f"max preimage {max_pre} below pigeonhole bound {bound} (n={n}, m={m})"
            )
        worst_gap = max(worst_gap, max_pre - bound)
        # information lost is at least n-m bits: log2(max_pre) >= n-m
        if math.log2(max_pre) < n - m:
            raise mv.VerificationError("log2(max_preimage) < n-m")
    log.add(
        {
            "kind": "fuzz_random_maps",
            "label": f"{cases} random many-to-one maps (n in 2..6, m < n)",
            "seed": SEED,
            "max_excess_over_bound": worst_gap,
            "passed": True,
        }
    )


def check_random_permutations(log: mv.EvidenceLog):
    rng = random.Random(SEED + 1)
    cases = 1000
    for _ in range(cases):
        n = rng.randint(2, 4)
        size = 1 << n
        perm = list(range(size))
        rng.shuffle(perm)
        if len(set(perm)) != size:
            raise mv.VerificationError("random permutation is not a bijection")
        outputs = Counter(perm)
        # uniform input over size states -> entropy = log2(size) exactly
        entropy = -sum((c / size) * math.log2(c / size) for c in outputs.values())
        if abs(entropy - math.log2(size)) > 1e-12:
            raise mv.VerificationError("bijection does not preserve uniform entropy")
    log.add(
        {
            "kind": "fuzz_random_permutations",
            "label": f"{cases} random permutations (2..4 bits) preserve entropy",
            "seed": SEED + 1,
            "passed": True,
        }
    )


def check_boundaries(log: mv.EvidenceLog):
    with mp.workdps(100):
        kb = mp.mpf(KB)
        ln2 = mp.log(2)
        e0 = kb * 0 * ln2
        if e0 != 0:
            raise mv.VerificationError("E(0 K) must be 0")
        temps = [mp.mpf(1), mp.mpf(77), mp.mpf(300), mp.mpf(1000), mp.mpf("1e9")]
        energies = [kb * t * ln2 for t in temps]
        for prev, nxt in zip(energies, energies[1:]):
            if not (nxt > prev):
                raise mv.VerificationError("E(T) is not strictly increasing")
        for t, e in zip(temps, energies):
            ratio = e / (kb * t)
            if abs(ratio - ln2) > mp.mpf("1e-95"):
                raise mv.VerificationError("E/(kB T) != ln2 at boundary temperature")
        # f64 underflow boundary of the Axia f64 representation.
        min_subnormal = mp.mpf(5) * mp.power(2, -1074)
        t_underflow = min_subnormal / (kb * ln2)
        import struct

        e_small = float(kb * mp.mpf("1e-305") * ln2)
        e_above = float(kb * mp.mpf("1e-300") * ln2)
        bits_small = struct.unpack("<Q", struct.pack("<d", e_small))[0]
        bits_above = struct.unpack("<Q", struct.pack("<d", e_above))[0]
        if not (bits_small == 0 and bits_above > 0):
            raise mv.VerificationError("unexpected f64 underflow boundary behaviour")
        log.add(
            {
                "kind": "boundary_temperature",
                "label": "T=0, 1, 77, 300, 1000, 1e9 K; f64 underflow boundary",
                "f64_underflow_threshold_K": mp.nstr(t_underflow, 12),
                "e_1e-305K_bits": bits_small,
                "e_1e-300K_bits": bits_above,
                "passed": True,
            }
        )


def main():
    log = mv.EvidenceLog("B-0001:L4_adversarial")
    check_exhaustive_permutations(log)
    check_all_functions_4_to_2(log)
    check_random_maps(log)
    check_random_permutations(log)
    check_boundaries(log)
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
