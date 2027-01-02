#!/usr/bin/env python3
"""B-0508 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270508
RANDOM_CASES = 1100
PARAM_SPEC = {'steps': {'dist': 'int', 'lo': 1000, 'hi': 50000}, 't_mem': {'dist': 'uniform', 'lo': 10.0, 'hi': 1000.0}, 't_gen': {'dist': 'uniform', 'lo': 100.0, 'hi': 20000.0}, 'wd_factor': {'dist': 'int', 'lo': 2, 'hi': 10}}
DEFAULTS = {'steps': 10000.0, 't_mem': 200.0, 't_gen': 6000.0, 'wd_factor': 5.0}
OUTPUTS = [('mem_frac', 'min(1, steps / t_mem)'), ('val_base', 'min(1, max(0, steps - t_gen) / t_gen)'), ('t_gen_axia', 't_gen / wd_factor'), ('val_axia', 'min(1, max(0, steps - t_gen / wd_factor) / (t_gen / wd_factor))'), ('gap_passos', 'max(0, t_gen - steps)'), ('ganho', 'min(1, max(0, steps - t_gen / wd_factor) / (t_gen / wd_factor)) / max(0.000001, min(1, max(0, steps - t_gen) / t_gen))')]
INVARIANTS = ['mem_frac > 0.0', 'mem_frac <= 1.0', 'val_base >= 0.0', 'val_base <= 1.0', 't_gen_axia > 0.0', 'val_axia >= 0.0', 'val_axia <= 1.0', 'ganho >= 0.0']
BOUNDARIES = [{'steps': 10000, 't_mem': 200, 't_gen': 6000, 'wd_factor': 5}, {'steps': 1000, 't_mem': 1000, 't_gen': 20000, 'wd_factor': 2}, {'steps': 50000, 't_mem': 10, 't_gen': 100, 'wd_factor': 10}]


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
    log = mv.EvidenceLog("B-0508:L4_adversarial")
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
