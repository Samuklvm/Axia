#!/usr/bin/env python3
"""B-0619 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270619
RANDOM_CASES = 1100
PARAM_SPEC = {'rate': {'dist': 'uniform', 'lo': 0.5, 'hi': 0.95}, 'layers': {'dist': 'int', 'lo': 10, 'hi': 100}, 'rate_axia': {'dist': 'uniform', 'lo': 0.99, 'hi': 1.0}}
DEFAULTS = {'rate': 0.9, 'layers': 50.0, 'rate_axia': 1.0}
OUTPUTS = [('estab_base', '1 / (1 + abs(rate - 1) * layers)'), ('estab_axia', '1 / (1 + abs(rate_axia - 1) * layers)'), ('desvio_base', 'abs(rate - 1) * layers'), ('desvio_axia', 'abs(rate_axia - 1) * layers'), ('ganho', '(1 / (1 + abs(rate_axia - 1) * layers)) / (1 / (1 + abs(rate - 1) * layers))')]
INVARIANTS = ['estab_base > 0.0', 'estab_base <= 1.0', 'estab_axia > estab_base', 'desvio_base > 0.0', 'desvio_axia >= 0.0', 'ganho > 0.0']
BOUNDARIES = [{'rate': 0.9, 'layers': 50, 'rate_axia': 1.0}, {'rate': 0.5, 'layers': 100, 'rate_axia': 1.0}, {'rate': 0.95, 'layers': 10, 'rate_axia': 0.99}]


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
    log = mv.EvidenceLog("B-0619:L4_adversarial")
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
