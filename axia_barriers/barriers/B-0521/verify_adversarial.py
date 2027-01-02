#!/usr/bin/env python3
"""B-0521 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270521
RANDOM_CASES = 1100
PARAM_SPEC = {'n': {'dist': 'int', 'lo': 64, 'hi': 32768}, 'd': {'dist': 'int', 'lo': 16, 'hi': 256}, 'd_axia': {'dist': 'int', 'lo': 4, 'hi': 128}, 'bytes': {'dist': 'choice', 'values': [1, 2, 4]}}
DEFAULTS = {'n': 4096.0, 'd': 64.0, 'd_axia': 16.0, 'bytes': 2.0}
OUTPUTS = [('ops_base', 'n * n * d'), ('ops_linear', 'n * d * d'), ('ops_axia', 'n * d * d_axia'), ('mem_matriz', 'n * n * bytes / 1048576'), ('ganho_quadratico', '(n * n * d) / (n * d * d)'), ('ganho_axia', '(n * n * d) / (n * d * d_axia)')]
INVARIANTS = ['ops_base > 0.0', 'ops_linear > 0.0', 'ops_axia > 0.0', 'mem_matriz > 0.0', 'ganho_quadratico > 0.0', 'ganho_axia > 0.0']
BOUNDARIES = [{'n': 4096, 'd': 64, 'd_axia': 16, 'bytes': 2}, {'n': 32768, 'd': 256, 'd_axia': 4, 'bytes': 4}, {'n': 64, 'd': 16, 'd_axia': 128, 'bytes': 1}]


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
    log = mv.EvidenceLog("B-0521:L4_adversarial")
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
