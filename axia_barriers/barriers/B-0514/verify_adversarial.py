#!/usr/bin/env python3
"""B-0514 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270514
RANDOM_CASES = 1100
PARAM_SPEC = {'desempenho_old': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'plastic': {'dist': 'uniform', 'lo': 1.0, 'hi': 60.0}, 'reducao': {'dist': 'int', 'lo': 2, 'hi': 30}}
DEFAULTS = {'desempenho_old': 1.0, 'plastic': 15.0, 'reducao': 5.0}
OUTPUTS = [('retencao_base', '(1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100)'), ('retencao_axia', '(1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100)'), ('old_base', 'desempenho_old * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100)'), ('old_axia', 'desempenho_old * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100)'), ('ganho', '(1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) * (1 - plastic / reducao / 100) / ((1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100) * (1 - plastic / 100))')]
INVARIANTS = ['retencao_base > 0.0', 'retencao_axia > 0.0', 'retencao_axia <= 1.0 + 1e-9', 'old_base > 0.0', 'old_axia > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'desempenho_old': 1, 'plastic': 15, 'reducao': 5}, {'desempenho_old': 10, 'plastic': 60, 'reducao': 30}, {'desempenho_old': 0.5, 'plastic': 1, 'reducao': 2}]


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
    log = mv.EvidenceLog("B-0514:L4_adversarial")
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
