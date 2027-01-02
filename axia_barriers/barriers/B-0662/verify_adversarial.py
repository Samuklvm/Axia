#!/usr/bin/env python3
"""B-0662 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270662
RANDOM_CASES = 1100
PARAM_SPEC = {'cores': {'dist': 'choice', 'values': [2, 3, 4]}, 'celulas': {'dist': 'int', 'lo': 5, 'hi': 9}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'cores': 4.0, 'celulas': 9.0, 'fator': 2.0}
OUTPUTS = [('busca_base', 'cores * cores * cores * cores * cores * cores * cores * cores * cores'), ('busca_axia', 'cores * celulas / fator'), ('reducao', '(cores * cores * cores * cores * cores * cores * cores * cores * cores) / (cores * celulas / fator)'), ('ganho', '(cores * cores * cores * cores * cores * cores * cores * cores * cores) / (cores * celulas / fator)')]
INVARIANTS = ['busca_base > busca_axia', 'busca_axia > 0.0', 'reducao > 1.0', 'ganho > 1.0']
BOUNDARIES = [{'cores': 4, 'celulas': 9, 'fator': 2}, {'cores': 2, 'celulas': 5, 'fator': 8}, {'cores': 3, 'celulas': 9, 'fator': 4}]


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
    log = mv.EvidenceLog("B-0662:L4_adversarial")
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
