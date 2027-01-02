#!/usr/bin/env python3
"""B-0535 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270535
RANDOM_CASES = 1100
PARAM_SPEC = {'sink_score': {'dist': 'uniform', 'lo': 1.0, 'hi': 100.0}, 'n': {'dist': 'int', 'lo': 10, 'hi': 1000}, 'content_score': {'dist': 'uniform', 'lo': 0.5, 'hi': 10.0}, 'sink_retido': {'dist': 'uniform', 'lo': 1.0, 'hi': 10.0}}
DEFAULTS = {'sink_score': 8.0, 'n': 100.0, 'content_score': 1.0, 'sink_retido': 8.0}
OUTPUTS = [('massa_sink', 'sink_score / (sink_score + n * content_score)'), ('massa_conteudo', '(n * content_score) / (sink_score + n * content_score)'), ('massa_axia', 'sink_retido / (sink_retido + (n - sink_retido) * content_score)'), ('ganho_sinal', '((n * content_score) / (sink_score + n * content_score)) / ((n - sink_retido) * content_score / (sink_retido + (n - sink_retido) * content_score))')]
INVARIANTS = ['massa_sink > 0.0', 'massa_sink < 1.0', 'massa_conteudo > 0.0', 'massa_axia >= 0.0', 'massa_axia <= 1.0', 'ganho_sinal > 0.0']
BOUNDARIES = [{'sink_score': 8, 'n': 100, 'content_score': 1, 'sink_retido': 8}, {'sink_score': 100, 'n': 10, 'content_score': 0.5, 'sink_retido': 1}, {'sink_score': 1, 'n': 1000, 'content_score': 10, 'sink_retido': 10}]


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
    log = mv.EvidenceLog("B-0535:L4_adversarial")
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
