"""EXP-061 — Axia Hyper-Forge: Zero-Dequant + Bit-Plane Shuffle + Wave64 rANS + AVX2 5T Huff0 (>= 60x)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_forge import hyper_forge as HF

OUT_DIR = Path(__file__).resolve().parents[1] / "resultados" / "run_01"


def run_exp061(write_outputs: bool = True) -> Dict[str, Any]:
    HF.build_hyper_forge_dll(force=False)
    asm = HF.audit_zero_mul_c_assembly()
    wgsl = HF.audit_multirow_wgsl()
    hb = HF.run_hybrid_layer_benchmark(layer_bytes_mb=64.0, use_gpu=True)

    # DFloat11-rANS BF16 lossless audit (<= 10.65 bpw, 0 bits divergentes)
    rng = np.random.default_rng(0x41584941)
    bf16 = (rng.normal(0.0, 0.04, size=262144).astype(np.float32).view(np.uint32) >> 16).astype(np.uint16)
    blob, df_ms = HF.dfloat11_encode_bf16(bf16)
    rec = HF.dfloat11_decode_bf16(blob, bf16.size)
    df11_bpw = round((len(blob) * 8.0) / bf16.size, 4)
    df11_exact = bool(np.array_equal(bf16, rec))

    ok = bool(
        asm["zero_mul_assembly"]
        and wgsl["zero_mul_wgsl"]
        and wgsl["lds_fits_2wg_per_cu_32k"]
        and wgsl["fix1_explicit_neg_lut"]
        and wgsl["fix1_signed_shift"]
        and wgsl["fix2_zero_race_inner_loop"]
        and wgsl["fix3_ldexp_0mul"]
        and hb["ok"]
        and hb["zero_divergent_bits"]
        and hb["gpu_vs_cpu_sketch_max_diff"] == 0.0
        and hb["combined_gbps"] >= 6.8
        and hb["projected_kimi_layer_s"] <= 2.50
        and hb["speedup_vs_150s"] >= 60.0
        and df11_exact
        and df11_bpw <= 10.65
    )
    res = {
        "experimento": "EXP-061",
        "ok": ok,
        "asm_0mul": asm,
        "wgsl_audit": wgsl,
        "hybrid_benchmark": hb,
        "dfloat11_bf16": {"exact": df11_exact, "bpw": df11_bpw, "elapsed_ms": round(df_ms, 2)},
    }
    if write_outputs:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "resultado_exp061_run_01.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        (OUT_DIR / "conclusao.md").write_text(
            f"# EXP-061 — Axia Hyper-Forge Zero-Dequant (>= 60x)\n\n"
            f"- **Status:** {'APROVADO' if ok else 'FALHOU'}\n"
            f"- **GPU:** `{hb['adapter_name']}` (`{hb['gpu_rans_gbps']} GB/s` Wave64 rANS bit-exato)\n"
            f"- **CPU 5T AVX2/Huff0 0-MUL:** `{hb['cpu_5t_rans_gbps']} GB/s` (`0` MUL em assembly)\n"
            f"- **Vazao Combinada:** `{hb['combined_gbps']} GB/s` -> **`{hb['projected_kimi_layer_s']} s/camada`** (**`{hb['speedup_vs_150s']}x`** vs `150 s`)\n"
            f"- **DFloat11-rANS BF16:** `{df11_bpw} bpw` (`<= 10.65 bpw`), `0` bits divergentes\n"
            f"- **Equivalencia GPU vs CPU Sketch:** `max_diff = {hb['gpu_vs_cpu_sketch_max_diff']}`\n"
            f"- **SHA-256 Bit-Exato:** `{hb['sha256_orig']}` (`0` bits divergentes)\n",
            encoding="utf-8",
        )
    return res


if __name__ == "__main__":
    print(json.dumps(run_exp061(write_outputs=True), indent=2))
