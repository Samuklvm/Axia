#!/usr/bin/env python3
"""B-0617 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270617
RANDOM_CASES = 1100
PARAM_SPEC = {'total': {'dist': 'choice', 'values': [100000000, 1000000000]}, 'active': {'dist': 'choice', 'values': [10000000, 50000000]}, 'bytes': {'dist': 'choice', 'values': [1, 2]}, 'offload': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'total': 1000000000.0, 'active': 100000000.0, 'bytes': 2.0, 'offload': 4.0}
OUTPUTS = [('residente_base', 'total * bytes'), ('residente_axia', '(active + (total - active) / offload) * bytes'), ('razao_total_ativo', 'total / active'), ('economia', 'total * bytes - (active + (total - active) / offload) * bytes'), ('ganho', '(total * bytes) / ((active + (total - active) / offload) * bytes)')]
INVARIANTS = ['residente_base > 0.0', 'residente_axia > 0.0', 'residente_axia < residente_base', 'razao_total_ativo > 0.0', 'economia > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'total': 1000000000, 'active': 100000000, 'bytes': 2, 'offload': 4}, {'total': 1000000000, 'active': 10000000, 'bytes': 2, 'offload': 8}, {'total': 100000000, 'active': 50000000, 'bytes': 1, 'offload': 2}]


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
    log = mv.EvidenceLog("B-0617:L4_adversarial")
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
