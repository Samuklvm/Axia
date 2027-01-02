#!/usr/bin/env python3
"""B-0528 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270528
RANDOM_CASES = 1100
PARAM_SPEC = {'n': {'dist': 'int', 'lo': 128, 'hi': 32768}, 'densidade': {'dist': 'uniform', 'lo': 1.0, 'hi': 50.0}, 'overhead': {'dist': 'uniform', 'lo': 1.0, 'hi': 8.0}, 'densidade_axia': {'dist': 'uniform', 'lo': 20.0, 'hi': 100.0}}
DEFAULTS = {'n': 4096.0, 'densidade': 10.0, 'overhead': 3.0, 'densidade_axia': 40.0}
OUTPUTS = [('ops_denso', 'n * n'), ('ops_esparso', 'n * n * densidade / 100 * overhead'), ('ganho_potencial', '(n * n) / (n * n * densidade / 100 * overhead)'), ('ops_axia', 'n * n * densidade_axia / 100'), ('ganho_axia', '(n * n) / (n * n * densidade_axia / 100)'), ('frac_tiles_vazios', '1 - densidade / 100')]
INVARIANTS = ['ops_denso > 0.0', 'ops_esparso > 0.0', 'ganho_potencial > 0.0', 'ops_axia > 0.0', 'ganho_axia > 0.0', 'frac_tiles_vazios >= 0.0', 'frac_tiles_vazios < 1.0']
BOUNDARIES = [{'n': 4096, 'densidade': 10, 'overhead': 3, 'densidade_axia': 40}, {'n': 32768, 'densidade': 50, 'overhead': 8, 'densidade_axia': 100}, {'n': 128, 'densidade': 1, 'overhead': 1, 'densidade_axia': 20}]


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
    log = mv.EvidenceLog("B-0528:L4_adversarial")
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
