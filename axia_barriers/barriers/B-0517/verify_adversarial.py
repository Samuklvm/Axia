#!/usr/bin/env python3
"""B-0517 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270517
RANDOM_CASES = 1100
PARAM_SPEC = {'base': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'rev': {'dist': 'uniform', 'lo': 0.1, 'hi': 0.5}, 'fwd': {'dist': 'uniform', 'lo': 2.0, 'hi': 10.0}, 'amp_fwd': {'dist': 'int', 'lo': 2, 'hi': 10}, 'red_rev': {'dist': 'int', 'lo': 2, 'hi': 10}}
DEFAULTS = {'base': 1.0, 'fwd': 2.0, 'rev': 0.5, 'amp_fwd': 3.0, 'red_rev': 2.0}
OUTPUTS = [('fwd_abs', 'base * fwd / 10'), ('rev_abs', 'base * rev / 10'), ('liquido_base', 'base * (fwd - rev) / 10'), ('liquido_axia', 'base * (fwd * amp_fwd - rev / red_rev) / 10'), ('razao', 'fwd / rev'), ('ganho', '(base * (fwd * amp_fwd - rev / red_rev) / 10) / (base * (fwd - rev) / 10)')]
INVARIANTS = ['fwd_abs > 0.0', 'rev_abs > 0.0', 'liquido_base > 0.0', 'liquido_axia > liquido_base - 1e-9', 'razao > 0.0', 'ganho > 1.0 - 1e-9']
BOUNDARIES = [{'base': 1, 'fwd': 2, 'rev': 0.5, 'amp_fwd': 3, 'red_rev': 2}, {'base': 10, 'fwd': 10, 'rev': 5, 'amp_fwd': 10, 'red_rev': 10}, {'base': 0.5, 'fwd': 0.2, 'rev': 0.1, 'amp_fwd': 2, 'red_rev': 2}]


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
    log = mv.EvidenceLog("B-0517:L4_adversarial")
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
