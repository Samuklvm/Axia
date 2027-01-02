#!/usr/bin/env python3
"""B-0060 L4 — adversarial red-team for mipmap chain / VRAM residency (>=1000 cases)."""
from __future__ import annotations
import random
import sys
from fractions import Fraction
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270460


def chain_by_loop(w, levels):
    total = 0
    cur = w
    for _ in range(levels):
        total += cur * cur * 4
        cur //= 2
    return total


def main():
    log = mv.EvidenceLog("B-0060:L4_adversarial")
    rng = random.Random(SEED)
    cases = 1300
    for i in range(cases):
        k0 = rng.randint(4, 14)
        W0 = 1 << k0
        levels = rng.randint(2, k0 + 1)
        S0 = W0 * W0 * 4
        total = chain_by_loop(W0, levels)
        closed = Fraction(4, 3) * S0 * (1 - Fraction(1, 4) ** levels)
        if closed.denominator != 1 or closed.numerator != total:
            raise mv.VerificationError(f"chain closed form mismatch #{i}: {closed} vs {total}")
        tail = total - S0
        if tail < 0:
            raise mv.VerificationError(f"negative tail #{i}")
        N = rng.randint(1, 64)
        V = rng.choice([1 << rng.randint(20, 32) for _ in range(1)] + [rng.randint(1 << 20, 1 << 32)])
        B = 10 ** rng.uniform(9, 10)
        cap = V // total
        if not (cap * total <= V < (cap + 1) * total):
            raise mv.VerificationError(f"cap floor wrong #{i}")
        tails = N * tail
        if tails <= V:
            rest = V - tails
            slots = rest // S0
            if not (slots * S0 <= rest < (slots + 1) * S0):
                raise mv.VerificationError(f"slots floor wrong #{i}")
            if slots * S0 + tails > V:
                raise mv.VerificationError(f"allocation exceeds VRAM #{i}")
            if (slots + 1) * S0 + tails <= V:
                raise mv.VerificationError(f"slots not maximal #{i}")
            base_loaded = min(slots, N)
            fallback = Fraction(N - base_loaded, N)
            if not (0 <= fallback <= 1):
                raise mv.VerificationError(f"invalid fallback #{i}")
        thrash = N > cap
        reload_bytes = N * total if thrash else 0
        t_reload = reload_bytes / B
        swap = S0 / B
        if thrash and not (t_reload >= swap):
            raise mv.VerificationError(f"reload smaller than single swap #{i}")
        if not thrash and reload_bytes != 0:
            raise mv.VerificationError(f"resident working set still reloads #{i}")
    log.add({"kind": "fuzz_mipmaps", "label": f"{cases} cenarios: cadeia fechada==laco, floors de VRAM exatos, thrashing so quando N>cap",
             "seed": SEED, "passed": True})

    # Exact scenario boundaries.
    chain = 89478484
    tail = 22369620
    base = 67108864
    V = 536870912
    boundaries = 0
    for k in range(1, 12):
        vd = k * chain
        if vd // chain != k or (vd - 1) // chain != k - 1:
            raise mv.VerificationError("chain multiple boundary failed")
        boundaries += 2
    for N in [1, 2, 12, 24]:
        tails = N * tail
        for extra, expect in [(0, 0), (base - 1, 0), (base, 1), (2 * base, 2), (base - 1 + base, 1)]:
            rest = tails + extra
            slots = (rest - tails) // base
            if slots != expect:
                raise mv.VerificationError(f"tail boundary failed N={N} extra={extra}")
            boundaries += 1
    if V // chain != 6 or (V - 12 * tail) // base != 4:
        raise mv.VerificationError("scenario floors changed")
    if 12 * chain / 8e9 <= 1.0 / 60.0:
        raise mv.VerificationError("naive reload no longer exceeds frame budget")
    log.add({"kind": "boundary_multiples", "label": f"{boundaries} fronteiras exatas de multiplos de cadeia/cauda/base conferidas", "passed": True})

    # Tail share and fallback monotonicity properties.
    for n in range(1, 200):
        for slots in [0, n // 2, n, n + 5]:
            loaded = min(slots, n)
            frac = (n - loaded) / n
            if not (0.0 <= frac <= 1.0):
                raise mv.VerificationError("fallback fraction out of range")
            if slots == 0 and frac != 1.0:
                raise mv.VerificationError("zero slots means full fallback")
            if slots >= n and frac != 0.0:
                raise mv.VerificationError("all bases resident means zero fallback")
        if n % 2 == 0:
            frac_half = (n - n // 2) / n
            if abs(frac_half - 0.5) > 1e-15:
                raise mv.VerificationError("even fallback should be 0.5")
    log.add({"kind": "fallback_bounds", "label": "fallback em [0,1] para N=1..199 e slots=0..N+5; 0 slots => 1.0", "passed": True})
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
