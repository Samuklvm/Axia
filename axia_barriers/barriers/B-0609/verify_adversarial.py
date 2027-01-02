#!/usr/bin/env python3
"""B-0609 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270609
RANDOM_CASES = 1100
PARAM_SPEC = {'params': {'dist': 'int', 'lo': 1000000, 'hi': 10000000}, 'podados': {'dist': 'int', 'lo': 100000, 'hi': 500000}, 'recuperados': {'dist': 'int', 'lo': 1000, 'hi': 100000}, 'custo_recuperacao': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'params': 1000000.0, 'podados': 900000.0, 'recuperados': 360000.0, 'custo_recuperacao': 4.0}
OUTPUTS = [('sobreviventes_base', 'params - podados'), ('sobreviventes_axia', 'params - podados + recuperados'), ('frac_base', '(params - podados) / params'), ('frac_axia', '(params - podados + recuperados) / params'), ('ganho', '(params - podados + recuperados) / (params - podados)')]
INVARIANTS = ['sobreviventes_base > 0.0', 'sobreviventes_axia > sobreviventes_base', 'frac_base > 0.0', 'frac_base <= 1.0', 'frac_axia > 0.0', 'frac_axia <= 1.0 + 1e-9', 'ganho > 1.0']
BOUNDARIES = [{'params': 1000000, 'podados': 900000, 'recuperados': 360000, 'custo_recuperacao': 4}, {'params': 10000000, 'podados': 900000, 'recuperados': 500000, 'custo_recuperacao': 16}, {'params': 100000, 'podados': 10000, 'recuperados': 1000, 'custo_recuperacao': 2}]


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
    log = mv.EvidenceLog("B-0609:L4_adversarial")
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
