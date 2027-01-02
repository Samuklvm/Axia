#!/usr/bin/env python3
"""B-0522 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270522
RANDOM_CASES = 1100
PARAM_SPEC = {'layers': {'dist': 'int', 'lo': 1, 'hi': 128}, 'heads': {'dist': 'int', 'lo': 16, 'hi': 128}, 'kv_heads': {'dist': 'int', 'lo': 1, 'hi': 8}, 'head_dim': {'dist': 'int', 'lo': 32, 'hi': 256}, 'seq': {'dist': 'int', 'lo': 128, 'hi': 131072}, 'bpp': {'dist': 'choice', 'values': [1, 2]}}
DEFAULTS = {'layers': 32.0, 'heads': 32.0, 'kv_heads': 8.0, 'head_dim': 128.0, 'seq': 8192.0, 'bpp': 2.0}
OUTPUTS = [('kv_bytes', '2 * layers * heads * head_dim * seq * bpp'), ('kv_gib', '2 * layers * heads * head_dim * seq * bpp / 1073741824'), ('kv_axia_gib', '2 * layers * kv_heads * head_dim * seq * bpp / 1073741824'), ('razao_gqa', 'heads / kv_heads'), ('economia_gib', '(2 * layers * (heads - kv_heads) * head_dim * seq * bpp) / 1073741824'), ('ganho', '(2 * layers * heads * head_dim * seq * bpp) / (2 * layers * kv_heads * head_dim * seq * bpp)')]
INVARIANTS = ['kv_bytes > 0.0', 'kv_gib > 0.0', 'kv_axia_gib > 0.0', 'razao_gqa > 0.0', 'economia_gib > -1e-9', 'ganho > 0.0']
BOUNDARIES = [{'layers': 32, 'heads': 32, 'kv_heads': 8, 'head_dim': 128, 'seq': 8192, 'bpp': 2}, {'layers': 128, 'heads': 128, 'kv_heads': 1, 'head_dim': 256, 'seq': 131072, 'bpp': 2}, {'layers': 1, 'heads': 16, 'kv_heads': 8, 'head_dim': 32, 'seq': 128, 'bpp': 1}]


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
    log = mv.EvidenceLog("B-0522:L4_adversarial")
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
