#!/usr/bin/env python3
"""B-0569 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270569
RANDOM_CASES = 1100
PARAM_SPEC = {'docs': {'dist': 'int', 'lo': 2, 'hi': 32}, 'size': {'dist': 'int', 'lo': 500, 'hi': 4000}, 'budget': {'dist': 'int', 'lo': 1024, 'hi': 16384}, 'escala': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'docs': 8.0, 'size': 2000.0, 'budget': 8192.0, 'escala': 4.0}
OUTPUTS = [('necessario', 'docs * size'), ('cobertura_base', 'min(1, budget / (docs * size))'), ('cobertura_axia', 'min(1, (budget * escala) / (docs * size))'), ('lacuna_base', '1 - min(1, budget / (docs * size))'), ('ganho', 'min(1, (budget * escala) / (docs * size)) / min(1, budget / (docs * size))')]
INVARIANTS = ['necessario > 0.0', 'cobertura_base > 0.0', 'cobertura_base <= 1.0', 'cobertura_axia > 0.0', 'cobertura_axia <= 1.0', 'lacuna_base >= 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'docs': 8, 'size': 2000, 'budget': 8192, 'escala': 4}, {'docs': 32, 'size': 4000, 'budget': 1024, 'escala': 8}, {'docs': 2, 'size': 500, 'budget': 16384, 'escala': 2}]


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
    log = mv.EvidenceLog("B-0569:L4_adversarial")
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
