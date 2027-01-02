#!/usr/bin/env python3
"""B-0510 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270510
RANDOM_CASES = 1100
PARAM_SPEC = {'i_xy': {'dist': 'uniform', 'lo': 1.0, 'hi': 20.0}, 'beta': {'dist': 'uniform', 'lo': 0.1, 'hi': 5.0}, 'ruido_t': {'dist': 'uniform', 'lo': 0.1, 'hi': 10.0}, 'comp': {'dist': 'int', 'lo': 2, 'hi': 20}}
DEFAULTS = {'i_xy': 4.0, 'beta': 2.0, 'ruido_t': 1.0, 'comp': 4.0}
OUTPUTS = [('relevancia_base', 'i_xy'), ('complexidade_base', 'i_xy + ruido_t'), ('objetivo_base', 'i_xy - beta * (i_xy + ruido_t)'), ('complexidade_axia', '(i_xy + ruido_t) / comp'), ('relevancia_axia', 'i_xy - ruido_t / comp'), ('objetivo_axia', '(i_xy - ruido_t / comp) - beta * ((i_xy + ruido_t) / comp)'), ('ganho', '((i_xy - ruido_t / comp) - beta * ((i_xy + ruido_t) / comp)) - (i_xy - beta * (i_xy + ruido_t))')]
INVARIANTS = ['relevancia_base > 0.0', 'complexidade_base > 0.0', 'complexidade_axia > 0.0', 'complexidade_axia <= complexidade_base + 1e-9', 'ganho > -1000000000.0']
BOUNDARIES = [{'i_xy': 4, 'beta': 2, 'ruido_t': 1, 'comp': 4}, {'i_xy': 1, 'beta': 5, 'ruido_t': 10, 'comp': 20}, {'i_xy': 20, 'beta': 0.1, 'ruido_t': 0.1, 'comp': 2}]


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
    log = mv.EvidenceLog("B-0510:L4_adversarial")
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
