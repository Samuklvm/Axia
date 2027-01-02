#!/usr/bin/env python3
"""B-0534 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270534
RANDOM_CASES = 1100
PARAM_SPEC = {'s': {'dist': 'int', 'lo': 2, 'hi': 10000}, 'gap': {'dist': 'uniform', 'lo': 0.1, 'hi': 50.0}, 'gap_axia': {'dist': 'uniform', 'lo': 0.0, 'hi': 5.0}}
DEFAULTS = {'s': 50.0, 'gap': 10.0, 'gap_axia': 2.0}
OUTPUTS = [('eff_base', '1 + (s - 1) / (1 + gap * gap)'), ('eff_axia', '1 + (s - 1) / (1 + gap_axia * gap_axia)'), ('colapso_base', '(s - (1 + (s - 1) / (1 + gap * gap))) / s'), ('colapso_axia', '(s - (1 + (s - 1) / (1 + gap_axia * gap_axia))) / s'), ('ganho', '(1 + (s - 1) / (1 + gap_axia * gap_axia)) / (1 + (s - 1) / (1 + gap * gap))')]
INVARIANTS = ['eff_base >= 1.0 - 1e-9', 'eff_base <= s + 1e-9', 'eff_axia >= 1.0 - 1e-9', 'eff_axia <= s + 1e-9', 'colapso_base >= 0.0', 'colapso_base < 1.0', 'ganho > 0.0']
BOUNDARIES = [{'s': 50, 'gap': 10, 'gap_axia': 2}, {'s': 10000, 'gap': 50, 'gap_axia': 0}, {'s': 2, 'gap': 0.1, 'gap_axia': 5}]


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
    log = mv.EvidenceLog("B-0534:L4_adversarial")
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
