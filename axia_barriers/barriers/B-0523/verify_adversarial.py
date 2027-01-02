#!/usr/bin/env python3
"""B-0523 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270523
RANDOM_CASES = 1100
PARAM_SPEC = {'orcamento': {'dist': 'int', 'lo': 16, 'hi': 4096}, 'sink': {'dist': 'int', 'lo': 1, 'hi': 64}, 'pesados': {'dist': 'int', 'lo': 32, 'hi': 8192}, 'grande': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'orcamento': 128.0, 'sink': 4.0, 'pesados': 512.0, 'grande': 4.0}
OUTPUTS = [('necessarios', 'sink + pesados'), ('mantidos', 'min(orcamento, sink + pesados)'), ('cobertura', 'min(1, orcamento / (sink + pesados))'), ('cobertura_axia', 'min(1, orcamento * grande / (sink + pesados))'), ('evictos', 'max(0, sink + pesados - orcamento)'), ('ganho', 'min(1, orcamento * grande / (sink + pesados)) / min(1, orcamento / (sink + pesados))')]
INVARIANTS = ['necessarios > 0.0', 'mantidos > 0.0', 'cobertura > 0.0', 'cobertura <= 1.0', 'cobertura_axia > 0.0', 'cobertura_axia <= 1.0', 'evictos >= 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'orcamento': 128, 'sink': 4, 'pesados': 512, 'grande': 4}, {'orcamento': 16, 'sink': 64, 'pesados': 8192, 'grande': 2}, {'orcamento': 4096, 'sink': 1, 'pesados': 32, 'grande': 16}]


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
    log = mv.EvidenceLog("B-0523:L4_adversarial")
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
