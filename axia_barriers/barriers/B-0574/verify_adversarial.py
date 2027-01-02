#!/usr/bin/env python3
"""B-0574 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270574
RANDOM_CASES = 1100
PARAM_SPEC = {'original': {'dist': 'int', 'lo': 10000, 'hi': 131072}, 'budget': {'dist': 'int', 'lo': 1000, 'hi': 32768}, 'expansao': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'original': 100000.0, 'budget': 10000.0, 'expansao': 4.0}
OUTPUTS = [('fidelidade_base', 'min(1, budget / original)'), ('fidelidade_axia', 'min(1, (budget * expansao) / original)'), ('compressao', 'original / budget'), ('ganho', 'min(1, (budget * expansao) / original) / min(1, budget / original)')]
INVARIANTS = ['fidelidade_base > 0.0', 'fidelidade_base <= 1.0', 'fidelidade_axia > 0.0', 'fidelidade_axia <= 1.0', 'fidelidade_axia >= fidelidade_base - 1e-9', 'compressao > 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'original': 100000, 'budget': 10000, 'expansao': 4}, {'original': 131072, 'budget': 1000, 'expansao': 8}, {'original': 10000, 'budget': 32768, 'expansao': 2}]


def sample(rng, spec):
    out = {}
    for name, cfg in spec.items():
        d = cfg["dist"]
        if d == "log":
            out[name] = 10.0 ** rng.uniform(cfg["lo"], cfg["hi"])
        elif d == "uniform":
            out[name] = rng.uniform(cfg["lo"], cfg["hi"])
        elif d == "int":
            out[name] = rng.randint(cfg["lo"], cfg["hi"])
        elif d == "choice":
            out[name] = rng.choice(cfg["values"])
        else:
            raise ValueError(d)
    return out


def evaluate(params):
    env = dict(DEFAULTS)
    env.update(params)
    ns = {"min": min, "max": max, "abs": abs, "__builtins__": {}}
    for name, expr in OUTPUTS:
        val = eval(expr, ns, env)
        if not isinstance(val, (int, float)) or not math.isfinite(val):
            raise mv.VerificationError(f"non-finite output {name} for {params}")
        env[name] = val
    for inv in INVARIANTS:
        if not eval(inv, ns, env):
            raise mv.VerificationError(f"invariant failed: {inv} for {params} env={env}")
    return env


def main():
    log = mv.EvidenceLog("B-0574:L4_adversarial")
    rng = random.Random(SEED)
    total = 0
    for _ in range(RANDOM_CASES):
        evaluate(sample(rng, PARAM_SPEC))
        total += 1
    for params in BOUNDARIES:
        evaluate(params)
        total += 1
    if total < 1000:
        raise mv.VerificationError("adversarial battery below 1000 cases")
    log.add({
        "kind": "adversarial_battery",
        "label": f"{total} casos ({RANDOM_CASES} aleatorios com seed {SEED} + {len(BOUNDARIES)} fronteiras) contra {len(INVARIANTS)} invariantes",
        "seed": SEED,
        "total_cases": total,
        "invariants": INVARIANTS,
        "outputs_tested": [n for n, _ in OUTPUTS],
        "passed": True,
    })
    log.emit("L4_PASS")


if __name__ == "__main__":
    main()
