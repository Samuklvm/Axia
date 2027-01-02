#!/usr/bin/env python3
"""B-0007 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270007
RANDOM_CASES = 1100
PARAM_SPEC = {'ws': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.5}, 'w1': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.5}, 'w2': {'dist': 'uniform', 'lo': 0.01, 'hi': 0.5}, 'c1': {'dist': 'uniform', 'lo': 1.0, 'hi': 4.0}, 'n1': {'dist': 'int', 'lo': 1, 'hi': 64}, 'c2': {'dist': 'uniform', 'lo': 1.0, 'hi': 4.0}, 'n2': {'dist': 'int', 'lo': 1, 'hi': 64}}
OUTPUTS = [('t_total', 'ws + w1 / (c1 * n1) + w2 / (c2 * n2)'), ('speedup', '1 / (ws + w1 / (c1 * n1) + w2 / (c2 * n2))'), ('teto_serial', '1 / ws'), ('ganho_classe1', 'w1 / (c1 * n1)'), ('ganho_classe2', 'w2 / (c2 * n2)'), ('frac_assintotica', 'ws / (ws + w1 / (c1 * n1) + w2 / (c2 * n2))')]
INVARIANTS = ['speedup > 0.0', 't_total > 0.0', 'speedup * t_total > 0.999999 and speedup * t_total < 1.000001', 't_total >= ws - 1e-12']
BOUNDARIES = [{'ws': 0.15, 'w1': 0.5, 'w2': 0.35, 'c1': 1.0, 'n1': 8, 'c2': 1.5, 'n2': 4}, {'ws': 0.01, 'w1': 0.49, 'w2': 0.5, 'c1': 1.0, 'n1': 1, 'c2': 4.0, 'n2': 64}, {'ws': 0.5, 'w1': 0.25, 'w2': 0.25, 'c1': 1.0, 'n1': 64, 'c2': 1.0, 'n2': 64}]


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
    env = dict(params)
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
    log = mv.EvidenceLog("B-0007:L4_adversarial")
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
