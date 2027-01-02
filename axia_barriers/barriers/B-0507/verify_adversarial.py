#!/usr/bin/env python3
"""B-0507 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270507
RANDOM_CASES = 1100
PARAM_SPEC = {'p': {'dist': 'int', 'lo': 100, 'hi': 5000}, 'n': {'dist': 'int', 'lo': 100, 'hi': 5000}, 'base': {'dist': 'uniform', 'lo': 0.5, 'hi': 5.0}, 'amp': {'dist': 'uniform', 'lo': 1.0, 'hi': 20.0}, 'shrink': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'p': 2000.0, 'n': 1000.0, 'base': 1.0, 'amp': 8.0, 'shrink': 4.0}
OUTPUTS = [('overparam', 'p / n'), ('erro_treino', 'base * n / (p + n)'), ('erro_teste', 'base + amp * n / (abs(p - n) + n)'), ('erro_axia', 'base + amp * n / (abs(p - n) + n) / shrink'), ('ganho', '(base + amp * n / (abs(p - n) + n)) / (base + amp * n / (abs(p - n) + n) / shrink)')]
INVARIANTS = ['overparam > 0.0', 'erro_treino > 0.0', 'erro_teste > base - 1e-9', 'erro_axia > base - 1e-9', 'erro_axia <= erro_teste + 1e-9', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'p': 2000, 'n': 1000, 'base': 1, 'amp': 8, 'shrink': 4}, {'p': 1000, 'n': 1000, 'base': 1, 'amp': 8, 'shrink': 2}, {'p': 100, 'n': 5000, 'base': 5, 'amp': 1, 'shrink': 8}]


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
    log = mv.EvidenceLog("B-0507:L4_adversarial")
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
