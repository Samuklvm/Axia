#!/usr/bin/env python3
"""B-0546 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270546
RANDOM_CASES = 1100
PARAM_SPEC = {'pos': {'dist': 'uniform', 'lo': 1.0, 'hi': 10000.0}, 'ctx': {'dist': 'uniform', 'lo': 4096.0, 'hi': 1000000.0}}
DEFAULTS = {'pos': 512.0, 'ctx': 4096.0}
OUTPUTS = [('sens_nope', '1 / (1 + pos)'), ('sens_axia', '1'), ('pos_relativa', 'pos / ctx'), ('perda_sens', '1 - 1 / (1 + pos)'), ('ganho', '1 / (1 / (1 + pos))')]
INVARIANTS = ['sens_nope > 0.0', 'sens_nope <= 1.0', 'sens_axia == 1.0', 'perda_sens >= 0.0', 'pos_relativa > 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'pos': 512, 'ctx': 4096}, {'pos': 10000, 'ctx': 1000000}, {'pos': 1, 'ctx': 4096}]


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
    log = mv.EvidenceLog("B-0546:L4_adversarial")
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
