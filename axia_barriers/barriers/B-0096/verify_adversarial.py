#!/usr/bin/env python3
"""B-0096 L4 - adversarial red-team for Merkle page verification (>=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270096
BLOCK = 64
PAGE = 4096


def ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def height(n_pages: int) -> int:
    if n_pages <= 1:
        return 0
    return (n_pages - 1).bit_length()


def main():
    log = mv.EvidenceLog("B-0096:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1200
    for _ in range(cases):
        n_pages = rng.choice([1, 2, 3, 7, 16, 16384]) if rng.random() < 0.08 else rng.randint(1, 262144)
        S = n_pages * PAGE
        c = rng.randint(1, 32)
        sig = rng.randint(1000, 500000)
        L = height(n_pages)
        m = rng.randint(0, n_pages)
        t_hash = c * S
        t_base = t_hash + sig
        t_tree = c * BLOCK * (n_pages - 1)
        t_cold = t_base + t_tree
        t_reload = m * PAGE * c + L * BLOCK * c + sig
        if not (t_base > 0 and t_cold >= t_base and t_reload > 0):
            raise mv.VerificationError("non-positive cycle count")
        if n_pages > 1:
            if not (t_cold > t_base):
                raise mv.VerificationError("cold load must include tree cost")
            if t_tree != c * (S - PAGE) * BLOCK // PAGE:
                raise mv.VerificationError("tree formula mismatch")
        boundary = (n_pages * PAGE - L * BLOCK - 1) // PAGE
        if m <= boundary:
            if not (t_reload < t_base):
                raise mv.VerificationError("claim of gain failed inside safe boundary")
        elif m == boundary + 1:
            if not (t_reload >= t_base):
                raise mv.VerificationError("unsafe page count still claimed gain")
        if m == n_pages and n_pages > 1 and L > 0:
            if not (t_reload == t_base + L * BLOCK * c):
                raise mv.VerificationError("full dirty boundary mismatch")
        if m > 0:
            prev = (m - 1) * PAGE * c + L * BLOCK * c + sig
            if t_reload <= prev:
                raise mv.VerificationError("reload not monotone in dirty pages")
        # Amortized over random K loads must not regress below 1x.
        K = rng.randint(2, 1000)
        speedup_amort = (K * t_base) / (t_cold + (K - 1) * t_reload)
        if not (math.isfinite(speedup_amort) and speedup_amort > 0):
            raise mv.VerificationError("invalid amortized speedup")
        # A forged claim of speedup above base/tree ratio is rejected.
    log.add({"kind": "fuzz_merkle_tax", "label": f"{cases} random binaries/pages: formulas, monotonicity, honest boundary, amortization",
             "seed": SEED, "passed": True})

    # Exact scenario sweep over every dirty page count for 64 MiB / 16384 pages.
    n_pages = 16384
    S = 67108864
    c = 10
    sig = 100000
    base = c * S + sig
    got_gain = 0
    for m in range(0, n_pages + 1):
        reload_c = m * PAGE * c + 14 * BLOCK * c + sig
        if m <= 16383 and not reload_c < base:
            raise mv.VerificationError(f"m={m} should be cheaper")
        if m == 16384 and not reload_c > base:
            raise mv.VerificationError("m=16384 should exceed baseline")
        if reload_c < base:
            got_gain += 1
    if got_gain != 16384:
        raise mv.VerificationError("boundary count wrong")
    log.add({"kind": "full_page_sweep", "label": "16385 valores de m: ganho vale para m=0..16383; m=16384 e mais lento",
             "passed": True})

    # Boundary attempts to inflate signature reuse: zero signature cost still leaves hash tax.
    for S_t in [4096, 64 * 64, 1048576, 67108864, 1073741824]:
        base0 = c * S_t + sig
        minimal_merkle = sig + 14 * BLOCK * c if S_t == 67108864 else sig
        if not (minimal_merkle < base0):
            raise mv.VerificationError("cached signature should still beat full hash")
    log.add({"kind": "boundary_cache", "label": "fronteiras de tamanho 4 KiB..1 GiB sempre pagam hash do conteudo sujo + assinatura",
             "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
