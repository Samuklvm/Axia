#!/usr/bin/env python3
"""B-0515 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270515
RANDOM_CASES = 1100
PARAM_SPEC = {'novo': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'antigo': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'interferencia': {'dist': 'uniform', 'lo': 0.5, 'hi': 9.0}, 'deriva': {'dist': 'uniform', 'lo': 0.5, 'hi': 9.0}, 'divisor': {'dist': 'int', 'lo': 2, 'hi': 20}}
DEFAULTS = {'novo': 1.0, 'antigo': 1.0, 'interferencia': 3.0, 'deriva': 2.0, 'divisor': 4.0}
OUTPUTS = [('total_base', 'novo * (1 - interferencia / 10) * antigo * (1 - deriva / 10)'), ('novo_axia', 'novo * (1 - interferencia / 10 / divisor)'), ('antigo_axia', 'antigo * (1 - deriva / 10 / divisor)'), ('total_axia', 'novo * (1 - interferencia / 10 / divisor) * antigo * (1 - deriva / 10 / divisor)'), ('ganho', '(novo * (1 - interferencia / 10 / divisor) * antigo * (1 - deriva / 10 / divisor)) / (novo * (1 - interferencia / 10) * antigo * (1 - deriva / 10))')]
INVARIANTS = ['total_base > 0.0', 'novo_axia > 0.0', 'antigo_axia > 0.0', 'total_axia > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'novo': 1, 'antigo': 1, 'interferencia': 3, 'deriva': 2, 'divisor': 4}, {'novo': 10, 'antigo': 0.5, 'interferencia': 9, 'deriva': 9, 'divisor': 20}, {'novo': 0.5, 'antigo': 10, 'interferencia': 0.5, 'deriva': 0.5, 'divisor': 2}]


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
    log = mv.EvidenceLog("B-0515:L4_adversarial")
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
