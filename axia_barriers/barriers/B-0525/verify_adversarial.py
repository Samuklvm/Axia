#!/usr/bin/env python3
"""B-0525 L4 — adversarial red-team battery (fixed seed, >=1000 cases)."""
from __future__ import annotations
import math
import random
import sys
from pathlib import Path
TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
import math_verifier as mv  # noqa: E402

SEED = 20270525
RANDOM_CASES = 1100
PARAM_SPEC = {'prefill_tokens': {'dist': 'int', 'lo': 128, 'hi': 65536}, 'decode_tokens': {'dist': 'int', 'lo': 1000, 'hi': 1000000}, 'd': {'dist': 'int', 'lo': 256, 'hi': 8192}, 'flops_tflops': {'dist': 'uniform', 'lo': 10.0, 'hi': 1000.0}, 'layers': {'dist': 'int', 'lo': 8, 'hi': 128}, 'heads': {'dist': 'int', 'lo': 8, 'hi': 128}, 'head_dim': {'dist': 'int', 'lo': 32, 'hi': 256}, 'bpp': {'dist': 'choice', 'values': [1, 2]}, 'bw_gbps': {'dist': 'uniform', 'lo': 100.0, 'hi': 10000.0}, 'offload_gain': {'dist': 'int', 'lo': 2, 'hi': 10}}
DEFAULTS = {'prefill_tokens': 8192.0, 'decode_tokens': 100000.0, 'd': 4096.0, 'flops_tflops': 250.0, 'layers': 32.0, 'heads': 32.0, 'head_dim': 128.0, 'bpp': 2.0, 'bw_gbps': 3000.0, 'offload_gain': 4.0}
OUTPUTS = [('kv_token_bytes', '2 * layers * heads * head_dim * bpp'), ('t_prefill_s', '(2 * prefill_tokens * d * d) / (flops_tflops * 1000000000000)'), ('t_decode_s', '(decode_tokens * (2 * layers * heads * head_dim * bpp)) / (bw_gbps * 1000000000)'), ('razao_decode_prefill', '((decode_tokens * (2 * layers * heads * head_dim * bpp)) / (bw_gbps * 1000000000)) / ((2 * prefill_tokens * d * d) / (flops_tflops * 1000000000000))'), ('t_decode_axia_s', '((decode_tokens * (2 * layers * heads * head_dim * bpp)) / (bw_gbps * 1000000000)) / offload_gain'), ('ganho', '((decode_tokens * (2 * layers * heads * head_dim * bpp)) / (bw_gbps * 1000000000)) / (((decode_tokens * (2 * layers * heads * head_dim * bpp)) / (bw_gbps * 1000000000)) / offload_gain)')]
INVARIANTS = ['kv_token_bytes > 0.0', 't_prefill_s > 0.0', 't_decode_s > 0.0', 'razao_decode_prefill > 0.0', 't_decode_axia_s > 0.0', 't_decode_axia_s <= t_decode_s + 1e-9', 'ganho >= 1.0 - 1e-9']
BOUNDARIES = [{'prefill_tokens': 8192, 'decode_tokens': 100000, 'd': 4096, 'flops_tflops': 250, 'layers': 32, 'heads': 32, 'head_dim': 128, 'bpp': 2, 'bw_gbps': 3000, 'offload_gain': 4}, {'prefill_tokens': 65536, 'decode_tokens': 1000000, 'd': 8192, 'flops_tflops': 1000, 'layers': 128, 'heads': 128, 'head_dim': 256, 'bpp': 2, 'bw_gbps': 10000, 'offload_gain': 10}, {'prefill_tokens': 128, 'decode_tokens': 1000, 'd': 256, 'flops_tflops': 10, 'layers': 8, 'heads': 8, 'head_dim': 32, 'bpp': 1, 'bw_gbps': 100, 'offload_gain': 2}]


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
    log = mv.EvidenceLog("B-0525:L4_adversarial")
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
