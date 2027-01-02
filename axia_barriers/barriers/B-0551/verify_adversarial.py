#!/usr/bin/env python3
"""B-0551 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270551
RANDOM_CASES = 1100
PARAM_SPEC = {'contexto': {'dist': 'int', 'lo': 8192, 'hi': 1000000}, 'janela': {'dist': 'int', 'lo': 128, 'hi': 2048}, 'escala': {'dist': 'int', 'lo': 2, 'hi': 32}}
DEFAULTS = {'contexto': 100000.0, 'janela': 4096.0, 'escala': 8.0}
OUTPUTS = [('alcance_base', 'min(1, janela / contexto)'), ('alcance_axia', 'min(1, (janela * escala) / contexto)'), ('perdido_base', '1 - min(1, janela / contexto)'), ('ganho', 'min(1, (janela * escala) / contexto) / min(1, janela / contexto)')]
INVARIANTS = ['alcance_base > 0.0', 'alcance_base <= 1.0', 'alcance_axia > 0.0', 'alcance_axia <= 1.0', 'perdido_base >= 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'contexto': 100000, 'janela': 4096, 'escala': 8}, {'contexto': 1000000, 'janela': 128, 'escala': 2}, {'contexto': 8192, 'janela': 2048, 'escala': 32}]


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
    log = mv.EvidenceLog("B-0551:L4_adversarial")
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
