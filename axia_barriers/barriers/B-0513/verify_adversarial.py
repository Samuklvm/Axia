#!/usr/bin/env python3
"""B-0513 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270513
RANDOM_CASES = 1100
PARAM_SPEC = {'e_irr': {'dist': 'uniform', 'lo': 0.1, 'hi': 10.0}, 'a_coef': {'dist': 'uniform', 'lo': 1.0, 'hi': 1000.0}, 'n_params': {'dist': 'uniform', 'lo': 10.0, 'hi': 100000.0}, 'b_coef': {'dist': 'uniform', 'lo': 1.0, 'hi': 1000.0}, 'd_tokens': {'dist': 'uniform', 'lo': 100.0, 'hi': 1000000.0}, 'fator_n': {'dist': 'int', 'lo': 2, 'hi': 10}, 'fator_d': {'dist': 'int', 'lo': 2, 'hi': 32}}
DEFAULTS = {'e_irr': 2.0, 'a_coef': 100.0, 'n_params': 1000.0, 'b_coef': 200.0, 'd_tokens': 100000.0, 'fator_n': 2.0, 'fator_d': 8.0}
OUTPUTS = [('perda_params', 'a_coef / n_params'), ('perda_dados', 'b_coef / d_tokens'), ('perda_total', 'e_irr + a_coef / n_params + b_coef / d_tokens'), ('perda_axia', 'e_irr + a_coef / (n_params * fator_n) + b_coef / (d_tokens * fator_d)'), ('ganho', '(e_irr + a_coef / n_params + b_coef / d_tokens) / (e_irr + a_coef / (n_params * fator_n) + b_coef / (d_tokens * fator_d))')]
INVARIANTS = ['perda_params > 0.0', 'perda_dados > 0.0', 'perda_total > 0.0', 'perda_axia > 0.0', 'perda_axia <= perda_total + 1e-9', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'e_irr': 2, 'a_coef': 100, 'n_params': 1000, 'b_coef': 200, 'd_tokens': 100000, 'fator_n': 2, 'fator_d': 8}, {'e_irr': 0.1, 'a_coef': 1000, 'n_params': 10, 'b_coef': 1000, 'd_tokens': 100, 'fator_n': 10, 'fator_d': 32}, {'e_irr': 10, 'a_coef': 1, 'n_params': 100000, 'b_coef': 1, 'd_tokens': 1000000, 'fator_n': 2, 'fator_d': 2}]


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
    log = mv.EvidenceLog("B-0513:L4_adversarial")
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
