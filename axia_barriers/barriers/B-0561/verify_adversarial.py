#!/usr/bin/env python3
"""B-0561 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270561
RANDOM_CASES = 1100
PARAM_SPEC = {'slots': {'dist': 'int', 'lo': 8, 'hi': 512}, 'itens': {'dist': 'int', 'lo': 16, 'hi': 4096}, 'escala': {'dist': 'int', 'lo': 2, 'hi': 16}}
DEFAULTS = {'slots': 32.0, 'itens': 128.0, 'escala': 4.0}
OUTPUTS = [('uso_base', 'min(1, itens / slots)'), ('acuracia_base', 'min(1, slots / itens)'), ('acuracia_axia', 'min(1, (slots * escala) / itens)'), ('overflow_base', 'max(0, itens - slots)'), ('ganho', 'min(1, (slots * escala) / itens) / min(1, slots / itens)')]
INVARIANTS = ['uso_base > 0.0', 'uso_base <= 1.0', 'acuracia_base > 0.0', 'acuracia_base <= 1.0', 'acuracia_axia > 0.0', 'acuracia_axia <= 1.0', 'overflow_base >= 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'slots': 32, 'itens': 128, 'escala': 4}, {'slots': 8, 'itens': 4096, 'escala': 2}, {'slots': 512, 'itens': 16, 'escala': 16}]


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
    log = mv.EvidenceLog("B-0561:L4_adversarial")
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
