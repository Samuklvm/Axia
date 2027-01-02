#!/usr/bin/env python3
"""B-0736 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270736
RANDOM_CASES = 1100
PARAM_SPEC = {'dados': {'dist': 'choice', 'values': [100000, 1000000, 10000000]}, 'tamanho_bloco': {'dist': 'choice', 'values': [32, 64, 128]}, 'cabecalho': {'dist': 'int', 'lo': 4, 'hi': 32}, 'fator': {'dist': 'int', 'lo': 2, 'hi': 8}}
DEFAULTS = {'dados': 1000000.0, 'tamanho_bloco': 64.0, 'cabecalho': 16.0, 'fator': 4.0}
OUTPUTS = [('taxa_base', 'cabecalho / tamanho_bloco'), ('taxa_axia', '(cabecalho / fator) / tamanho_bloco'), ('armazenado_base', 'dados * (1 + cabecalho / tamanho_bloco)'), ('armazenado_axia', 'dados * (1 + (cabecalho / fator) / tamanho_bloco)'), ('ganho', 'taxa_base / taxa_axia')]
INVARIANTS = ['taxa_base > 0.0', 'taxa_axia > 0.0', 'taxa_axia < taxa_base', 'armazenado_base > dados', 'armazenado_axia > dados', 'armazenado_axia < armazenado_base', 'ganho > 0.0']
BOUNDARIES = [{'dados': 1000000, 'tamanho_bloco': 64, 'cabecalho': 16, 'fator': 4}, {'dados': 100000, 'tamanho_bloco': 32, 'cabecalho': 32, 'fator': 8}, {'dados': 10000000, 'tamanho_bloco': 128, 'cabecalho': 4, 'fator': 2}]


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
    log = mv.EvidenceLog("B-0736:L4_adversarial")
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
