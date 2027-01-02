#!/usr/bin/env python3
"""B-0612 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270612
RANDOM_CASES = 1100
PARAM_SPEC = {'tokens': {'dist': 'choice', 'values': [1024, 4096, 16384]}, 'especialistas': {'dist': 'choice', 'values': [16, 64, 128]}, 'top_k': {'dist': 'choice', 'values': [1, 2, 4]}, 'desequilibrio': {'dist': 'uniform', 'lo': 2.0, 'hi': 8.0}, 'reducao': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'tokens': 4096.0, 'especialistas': 64.0, 'top_k': 2.0, 'desequilibrio': 4.0, 'reducao': 4.0}
OUTPUTS = [('carga_media', 'tokens * top_k / especialistas'), ('max_load_base', '(tokens * top_k / especialistas) * desequilibrio'), ('max_load_axia', '(tokens * top_k / especialistas) * (1 + (desequilibrio - 1) / reducao)'), ('imbalance_base', '(tokens * top_k / especialistas) * desequilibrio / (tokens * top_k / especialistas)'), ('ganho', '((tokens * top_k / especialistas) * desequilibrio) / ((tokens * top_k / especialistas) * (1 + (desequilibrio - 1) / reducao))')]
INVARIANTS = ['carga_media > 0.0', 'max_load_base > 0.0', 'max_load_axia > 0.0', 'max_load_axia < max_load_base', 'imbalance_base > 1.0', 'ganho > 1.0']
BOUNDARIES = [{'tokens': 4096, 'especialistas': 64, 'top_k': 2, 'desequilibrio': 4, 'reducao': 4}, {'tokens': 16384, 'especialistas': 16, 'top_k': 4, 'desequilibrio': 8, 'reducao': 16}, {'tokens': 1024, 'especialistas': 128, 'top_k': 1, 'desequilibrio': 2, 'reducao': 2}]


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
    log = mv.EvidenceLog("B-0612:L4_adversarial")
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
