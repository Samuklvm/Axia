#!/usr/bin/env python3
"""B-0533 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270533
RANDOM_CASES = 1100
PARAM_SPEC = {'n': {'dist': 'int', 'lo': 10, 'hi': 1000}, 'pos': {'dist': 'uniform', 'lo': 0.0, 'hi': 10.0}, 'low': {'dist': 'uniform', 'lo': 1.0, 'hi': 10.0}, 'amp': {'dist': 'uniform', 'lo': 1.0, 'hi': 10.0}}
DEFAULTS = {'n': 100.0, 'pos': 50.0, 'low': 5.0, 'amp': 4.0}
OUTPUTS = [('dist_rel', '(pos - n / 2) / (n / 2)'), ('recall_base', '(low + amp * ((pos - n / 2) / (n / 2)) * ((pos - n / 2) / (n / 2))) / 10'), ('recall_meio', 'low / 10'), ('recall_borda', '(low + amp) / 10'), ('recall_axia', '(low + amp * ((pos - n / 2) / (n / 2)) * ((pos - n / 2) / (n / 2)) + amp / 2) / 10'), ('ganho', '((low + amp * ((pos - n / 2) / (n / 2)) * ((pos - n / 2) / (n / 2)) + amp / 2) / 10) / ((low + amp * ((pos - n / 2) / (n / 2)) * ((pos - n / 2) / (n / 2))) / 10)')]
INVARIANTS = ['recall_base > 0.0', 'recall_meio > 0.0', 'recall_borda > 0.0', 'recall_axia > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'n': 100, 'pos': 50, 'low': 5, 'amp': 4}, {'n': 1000, 'pos': 0, 'low': 1, 'amp': 10}, {'n': 10, 'pos': 10, 'low': 10, 'amp': 1}]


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
    log = mv.EvidenceLog("B-0533:L4_adversarial")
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
