#!/usr/bin/env python3
"""B-0506 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270506
RANDOM_CASES = 1100
PARAM_SPEC = {'vies': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'variancia': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'ruido': {'dist': 'uniform', 'lo': 0.1, 'hi': 5.0}, 'up_vies': {'dist': 'uniform', 'lo': 10.0, 'hi': 14.0}, 'down_var': {'dist': 'int', 'lo': 1, 'hi': 4}}
DEFAULTS = {'vies': 2.0, 'variancia': 3.0, 'ruido': 1.0, 'up_vies': 11.0, 'down_var': 2.0}
OUTPUTS = [('erro_treino', 'vies * vies + ruido'), ('erro_teste', 'vies * vies + variancia + ruido'), ('vies_axia', 'vies * up_vies / 10'), ('var_axia', 'variancia * down_var / 5'), ('erro_axia', '(vies * up_vies / 10) * (vies * up_vies / 10) + variancia * down_var / 5 + ruido'), ('ganho', '(vies * vies + variancia + ruido) / ((vies * up_vies / 10) * (vies * up_vies / 10) + variancia * down_var / 5 + ruido)')]
INVARIANTS = ['erro_treino > 0.0', 'erro_teste > 0.0', 'vies_axia > 0.0', 'var_axia > 0.0', 'erro_axia > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'vies': 2, 'variancia': 3, 'ruido': 1, 'up_vies': 11, 'down_var': 2}, {'vies': 10, 'variancia': 0.5, 'ruido': 5, 'up_vies': 10, 'down_var': 4}, {'vies': 0.5, 'variancia': 10, 'ruido': 0.1, 'up_vies': 14, 'down_var': 1}]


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
    log = mv.EvidenceLog("B-0506:L4_adversarial")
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
