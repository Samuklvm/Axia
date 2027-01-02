#!/usr/bin/env python3
"""B-0540 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270540
RANDOM_CASES = 1100
PARAM_SPEC = {'qk_base': {'dist': 'uniform', 'lo': 1.0, 'hi': 100.0}, 'growth_pct': {'dist': 'uniform', 'lo': 110.0, 'hi': 300.0}, 'growth_axia_pct': {'dist': 'uniform', 'lo': 50.0, 'hi': 110.0}}
DEFAULTS = {'qk_base': 16.0, 'growth_pct': 150.0, 'growth_axia_pct': 100.0}
OUTPUTS = [('score_base', 'qk_base'), ('score_explodido', 'qk_base * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100)'), ('score_axia', 'qk_base * (growth_axia_pct / 100) * (growth_axia_pct / 100) * (growth_axia_pct / 100) * (growth_axia_pct / 100)'), ('excesso', '(qk_base * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100)) / qk_base'), ('ganho', '(qk_base * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100) * (growth_pct / 100)) / (qk_base * (growth_axia_pct / 100) * (growth_axia_pct / 100) * (growth_axia_pct / 100) * (growth_axia_pct / 100))')]
INVARIANTS = ['score_base > 0.0', 'score_explodido > 0.0', 'score_axia > 0.0', 'excesso > 0.0', 'ganho > 0.0']
BOUNDARIES = [{'qk_base': 16, 'growth_pct': 150, 'growth_axia_pct': 100}, {'qk_base': 100, 'growth_pct': 300, 'growth_axia_pct': 50}, {'qk_base': 1, 'growth_pct': 110, 'growth_axia_pct': 110}]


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
    log = mv.EvidenceLog("B-0540:L4_adversarial")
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
