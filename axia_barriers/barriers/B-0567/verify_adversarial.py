#!/usr/bin/env python3
"""B-0567 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270567
RANDOM_CASES = 1100
PARAM_SPEC = {'chunk': {'dist': 'int', 'lo': 256, 'hi': 4096}, 'boundary': {'dist': 'uniform', 'lo': 4.0, 'hi': 64.0}, 'reducao': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'chunk': 512.0, 'boundary': 32.0, 'reducao': 4.0}
OUTPUTS = [('perda_base', 'boundary / chunk'), ('perda_axia', '(boundary / reducao) / chunk'), ('tokens_perdidos_base', 'boundary'), ('tokens_perdidos_axia', 'boundary / reducao'), ('ganho', '(boundary / chunk) / ((boundary / reducao) / chunk)')]
INVARIANTS = ['perda_base > 0.0', 'perda_base < 1.0', 'perda_axia > 0.0', 'perda_axia < perda_base', 'ganho > 1.0']
BOUNDARIES = [{'chunk': 512, 'boundary': 32, 'reducao': 4}, {'chunk': 256, 'boundary': 64, 'reducao': 16}, {'chunk': 4096, 'boundary': 4, 'reducao': 2}]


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
    log = mv.EvidenceLog("B-0567:L4_adversarial")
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
