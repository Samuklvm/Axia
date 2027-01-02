#!/usr/bin/env python3
"""B-0520 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270520
RANDOM_CASES = 1100
PARAM_SPEC = {'p0': {'dist': 'uniform', 'lo': 10000.0, 'hi': 10000000.0}, 'tarefas': {'dist': 'int', 'lo': 1, 'hi': 100}, 'dP': {'dist': 'uniform', 'lo': 1000.0, 'hi': 1000000.0}, 'orcamento': {'dist': 'uniform', 'lo': 10000.0, 'hi': 100000000.0}, 'consolidacao': {'dist': 'int', 'lo': 2, 'hi': 20}}
DEFAULTS = {'p0': 1000000.0, 'tarefas': 10.0, 'dP': 100000.0, 'orcamento': 2000000.0, 'consolidacao': 4.0}
OUTPUTS = [('p_total', 'p0 + tarefas * dP'), ('overflow', '(p0 + tarefas * dP) / orcamento'), ('p_axia', 'p0 + tarefas * dP / consolidacao'), ('overflow_axia', '(p0 + tarefas * dP / consolidacao) / orcamento'), ('mem_mb', '(p0 + tarefas * dP) * 4 / 1048576'), ('ganho', '(p0 + tarefas * dP) / (p0 + tarefas * dP / consolidacao)')]
INVARIANTS = ['p_total > 0.0', 'overflow > 0.0', 'p_axia > 0.0', 'overflow_axia > 0.0', 'p_axia <= p_total + 1e-9', 'mem_mb > 0.0', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'p0': 1000000, 'tarefas': 10, 'dP': 100000, 'orcamento': 2000000, 'consolidacao': 4}, {'p0': 10000, 'tarefas': 100, 'dP': 1000000, 'orcamento': 10000, 'consolidacao': 20}, {'p0': 10000000, 'tarefas': 1, 'dP': 1000, 'orcamento': 100000000, 'consolidacao': 2}]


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
    log = mv.EvidenceLog("B-0520:L4_adversarial")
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
