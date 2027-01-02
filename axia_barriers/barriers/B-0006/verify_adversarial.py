#!/usr/bin/env python3
"""B-0006 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270006
RANDOM_CASES = 1100
PARAM_SPEC = {'s': {'dist': 'uniform', 'lo': 0.001, 'hi': 0.9}, 'n': {'dist': 'int', 'lo': 1, 'hi': 1024}, 's2': {'dist': 'uniform', 'lo': 0.0001, 'hi': 0.5}}
OUTPUTS = [('escalado', 's + n * (1 - s)'), ('serial_norm', 's / (s + n * (1 - s))'), ('paralelo_norm', 'n * (1 - s) / (s + n * (1 - s))'), ('soma_norm', 'serial_norm + paralelo_norm'), ('escalado_axia', 's2 + n * (1 - s2)'), ('ganho_relativo', 'escalado_axia / (s + n * (1 - s))')]
INVARIANTS = ['escalado >= 1.0 - 1e-9', 'escalado <= n + 1e-9', 'soma_norm > 0.999999 and soma_norm < 1.000001', 'escalado_axia >= 1.0 - 1e-9', 'escalado_axia <= n + 1e-9']
BOUNDARIES = [{'s': 0.1, 'n': 1, 's2': 0.001}, {'s': 0.9, 'n': 1024, 's2': 0.5}, {'s': 0.1, 'n': 64, 's2': 0.01}]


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
    log = mv.EvidenceLog("B-0006:L4_adversarial")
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
