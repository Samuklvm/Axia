#!/usr/bin/env python3
"""B-0558 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270558
RANDOM_CASES = 1100
PARAM_SPEC = {'d': {'dist': 'int', 'lo': 256, 'hi': 2048}, 'rank': {'dist': 'int', 'lo': 1, 'hi': 64}, 'bytes': {'dist': 'choice', 'values': [2, 4]}, 'budget_mb': {'dist': 'uniform', 'lo': 1.0, 'hi': 64.0}}
DEFAULTS = {'d': 1024.0, 'rank': 16.0, 'bytes': 4.0, 'budget_mb': 4.0}
OUTPUTS = [('mem_full_mb', 'd * d * bytes / 1048576'), ('mem_lowrank_mb', 'd * rank * bytes / 1048576'), ('overflow_full', '(d * d * bytes / 1048576) / budget_mb'), ('overflow_axia', '(d * rank * bytes / 1048576) / budget_mb'), ('ganho_memoria', '(d * d * bytes / 1048576) / (d * rank * bytes / 1048576)')]
INVARIANTS = ['mem_full_mb > 0.0', 'mem_lowrank_mb > 0.0', 'overflow_full > 0.0', 'overflow_axia > 0.0', 'ganho_memoria >= 1.0 - 1e-9']
BOUNDARIES = [{'d': 1024, 'rank': 16, 'bytes': 4, 'budget_mb': 4}, {'d': 2048, 'rank': 1, 'bytes': 4, 'budget_mb': 1}, {'d': 256, 'rank': 64, 'bytes': 2, 'budget_mb': 64}]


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
    log = mv.EvidenceLog("B-0558:L4_adversarial")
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
