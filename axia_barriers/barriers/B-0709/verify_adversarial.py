#!/usr/bin/env python3
"""B-0709 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270709
RANDOM_CASES = 1100
PARAM_SPEC = {'orcamento': {'dist': 'choice', 'values': [64, 128, 256]}, 'bytes_gauss': {'dist': 'choice', 'values': [32, 64, 128]}, 'gaussianas': {'dist': 'choice', 'values': [1000000, 4000000, 8000000]}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'orcamento': 128.0, 'bytes_gauss': 64.0, 'gaussianas': 4000000.0, 'fator': 4.0}
OUTPUTS = [('capacidade_base', 'orcamento * 1000000 / bytes_gauss'), ('capacidade_axia', 'orcamento * 1000000 * fator / bytes_gauss'), ('cobertura_base', 'min(1, (orcamento * 1000000 / bytes_gauss) / gaussianas)'), ('cobertura_axia', 'min(1, (orcamento * 1000000 * fator / bytes_gauss) / gaussianas)'), ('ganho', 'min(1, (orcamento * 1000000 * fator / bytes_gauss) / gaussianas) / min(1, (orcamento * 1000000 / bytes_gauss) / gaussianas)')]
INVARIANTS = ['capacidade_base > 0.0', 'capacidade_axia > capacidade_base', 'cobertura_base > 0.0', 'cobertura_base <= 1.0', 'cobertura_axia >= cobertura_base', 'cobertura_axia <= 1.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'orcamento': 128, 'bytes_gauss': 64, 'gaussianas': 4000000, 'fator': 4}, {'orcamento': 64, 'bytes_gauss': 64, 'gaussianas': 8000000, 'fator': 8}, {'orcamento': 256, 'bytes_gauss': 128, 'gaussianas': 8000000, 'fator': 2}]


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
    log = mv.EvidenceLog("B-0709:L4_adversarial")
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
