#!/usr/bin/env python3
"""B-0568 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270568
RANDOM_CASES = 1100
PARAM_SPEC = {'lex': {'dist': 'uniform', 'lo': 0.1, 'hi': 0.9}, 'dense': {'dist': 'uniform', 'lo': 0.1, 'hi': 0.9}}
DEFAULTS = {'lex': 0.6, 'dense': 0.7}
OUTPUTS = [('hibrida', '1 - (1 - lex) * (1 - dense)'), ('lacuna_lex', '1 - lex'), ('lacuna_dense', '1 - dense'), ('hibrida_simples', 'lex + dense - lex * dense'), ('ganho_sobre_lex', '(1 - (1 - lex) * (1 - dense)) / lex')]
INVARIANTS = ['hibrida > lex - 1e-9', 'hibrida > dense - 1e-9', 'hibrida <= 1.0 + 1e-9', 'lacuna_lex > 0.0', 'lacuna_dense > 0.0', 'ganho_sobre_lex >= 1.0 - 1e-9']
BOUNDARIES = [{'lex': 0.6, 'dense': 0.7}, {'lex': 0.1, 'dense': 0.1}, {'lex': 0.9, 'dense': 0.9}]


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
    log = mv.EvidenceLog("B-0568:L4_adversarial")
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
