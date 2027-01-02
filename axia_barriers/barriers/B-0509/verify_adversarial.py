#!/usr/bin/env python3
"""B-0509 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270509
RANDOM_CASES = 1100
PARAM_SPEC = {'classes': {'dist': 'int', 'lo': 2, 'hi': 100}, 'var_intra': {'dist': 'uniform', 'lo': 0.01, 'hi': 10.0}, 'var_inter': {'dist': 'uniform', 'lo': 0.1, 'hi': 100.0}, 'reducao': {'dist': 'int', 'lo': 2, 'hi': 20}}
DEFAULTS = {'classes': 10.0, 'var_intra': 1.0, 'var_inter': 9.0, 'reducao': 5.0}
OUTPUTS = [('nc_ratio', 'var_intra / var_inter'), ('var_total', 'var_intra + var_inter'), ('var_intra_axia', 'var_intra / reducao'), ('nc_ratio_axia', '(var_intra / reducao) / var_inter'), ('cos_etf', '-1 / (classes - 1)'), ('ganho', '(var_intra / var_inter) / ((var_intra / reducao) / var_inter)')]
INVARIANTS = ['nc_ratio > 0.0', 'var_total > 0.0', 'var_intra_axia > 0.0', 'nc_ratio_axia > 0.0', 'cos_etf < 0.0', 'cos_etf >= -1.0 - 1e-9', 'ganho > 0.0']
BOUNDARIES = [{'classes': 10, 'var_intra': 1, 'var_inter': 9, 'reducao': 5}, {'classes': 2, 'var_intra': 10, 'var_inter': 0.1, 'reducao': 20}, {'classes': 100, 'var_intra': 0.01, 'var_inter': 100, 'reducao': 2}]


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
    log = mv.EvidenceLog("B-0509:L4_adversarial")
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
