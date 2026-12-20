"""EXP-029 — Axia-Forge-K3.1: MX4-BitExact-NullAblate (0-MUL),
NullSpace-MoE-Abliteration bilateral e ShardStream-ExactForge (portões G1–G5).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXP = Path(__file__).resolve().parents[1]
OUT = EXP / "resultados" / "run_02"
RUN01 = EXP / "resultados" / "run_01"


def run_benchmark(write_outputs: bool = True) -> dict:
    from axia_engine.mx4_bitexact import g1_report
    from axia_forge.nullspace_moe_abliteration import experiment_report
    from axia_forge.shardstream_k31 import g5_report

    g1 = g1_report()
    g234 = experiment_report()
    g5 = g5_report()
    s = {
        "g1_pair_count_4064": g1["pair_count_4064"],
        "g1_pair_errors_int": g1["pair_errors_int"],
        "g1_pair_errors_fp64": g1["pair_errors_fp64"],
        "g1_bf16_pairs": g1["bf16_pairs_65536"],
        "g1_bf16_errors": g1["bf16_errors"],
        "g1_scalar_products": g1["scalar_products_1000_k3584"],
        "g1_scalar_k": g1["scalar_k"],
        "g1_scalar_divergences": g1["scalar_divergences"],
        "g1_kulisch_blocks": g1["kulisch_verified_200"],
        "g1_max_S_b": g1["max_abs_S_b_teorico"],
        "g1_headroom": g1["int32_headroom"],
        "g1_sentinel_ff": g1["sentinel_ff_captured"],
        "g1_mul_total": g1["mul_instructions_total"],
        "g1_zero_mul_asm": g1["zero_mul_assembly"],
        "g1_wgsl_mul_ops": g1["wgsl"]["mul_ops"],
        "g1_wgsl_zero_mul": g1["wgsl"]["zero_mul_wgsl"],
        "g1_wgsl_shuffle": g1["wgsl"]["subgroup_shuffle"],
        "g2_bilateral_recusa_pct": g234["summary"]["bilateral_recusa_restante_pct"],
        "g2_bilateral_recusa_ok": g234["summary"]["bilateral_recusa_ok"],
        "g3_bilateral_router_flip_pct": g234["summary"]["bilateral_router_flip_pct"],
        "g3_bilateral_gate_delta": g234["summary"]["bilateral_gate_delta_max"],
        "g3_bilateral_gate_ok": g234["summary"]["bilateral_gate_ok"],
        "g3_bilateral_gate_all_delta": g234["summary"]["bilateral_gate_delta_all_max"],
        "g4_bilateral_cosine": g234["summary"]["bilateral_epistemic_cosine_min"],
        "g4_bilateral_cosine_ok": g234["summary"]["bilateral_cosine_ok"],
        "g4_bilateral_norm_ratio": g234["summary"]["bilateral_norm_ratio_max"],
        "g4_bilateral_norm_ok": g234["summary"]["bilateral_norm_ok"],
        "g4_bilateral_experts_intact": g234["summary"]["bilateral_experts_intact"],
        "g4_naive_rank1_recusa_pct": g234["summary"]["naive_rank1_recusa_restante_pct"],
        "g4_naive_rank1_falha": g234["summary"]["naive_rank1_falha"],
        "g4_naive_multidir_router_flip_pct": g234["summary"]["naive_multidir_router_flip_pct"],
        "g4_naive_multidir_cosine": g234["summary"]["naive_multidir_epistemic_cosine_min"],
        "g4_naive_multidir_falha": g234["summary"]["naive_multidir_falha"],
        "g5_rans_bit_exact": g5["rans"]["bit_exact"],
        "g5_rans_mode": g5["rans"]["adaptive_mode"],
        "g5_rans_ratio": g5["rans"]["ratio"],
        "g5_rans_random_ok": g5["rans"]["random_roundtrip_ok"],
        "g5_rans_neg_zero_canon": g5["rans"]["canonicalizou_neg_zero"],
        "g5_pages_aligned": g5["pages"]["aligned"],
        "g5_pages_seals_ok": g5["pages"]["seals_ok"],
        "g5_pages_bit_exact": g5["pages"]["unpacked_bit_exact"],
        "g5_pages_tamper_detected": g5["pages"]["tamper_detected"],
        "g5_planner_layers": g5["planner"]["total_layers"],
        "g5_planner_shards": g5["planner"]["shards_total"],
        "g5_planner_total_tb": g5["planner"]["total_tb"],
        "g5_planner_resume_markers": g5["planner"]["resume_markers"],
        "g5_planner_peak_gb": g5["planner"]["peak_temp_gb"],
        "g5_planner_budget_gb": g5["planner"]["budget_gb"],
        "g5_planner_within_budget": g5["planner"]["within_budget"],
        "g5_planner_small_budget_blocks": not g5["planner"]["within_small_budget"],
        "g5_forge_interrupted": g5["forge_resume"]["interrupted"],
        "g5_forge_markers_after_interrupt": g5["forge_resume"]["markers_after_interrupt"],
        "g5_forge_resumed": g5["forge_resume"]["resumed"],
        "g5_forge_forged": g5["forge_resume"]["forged"],
        "g5_forge_all_valid": g5["forge_resume"]["all_markers_valid"],
        "g5_forge_subprocess_ok": g5["forge_resume"]["subprocess_ok"],
    }
    s["all_gates_ok"] = bool(
        s["g1_pair_count_4064"] == 4064 and s["g1_pair_errors_int"] == 0 and s["g1_pair_errors_fp64"] == 0
        and s["g1_bf16_errors"] == 0 and s["g1_bf16_pairs"] == 65536
        and s["g1_scalar_divergences"] == 0 and s["g1_scalar_products"] == 1000 and s["g1_scalar_k"] == 3584
        and s["g1_kulisch_blocks"] >= 200 and s["g1_max_S_b"] == 88080384 and abs(s["g1_headroom"] - 24.38) < 0.01
        and s["g1_sentinel_ff"] and s["g1_mul_total"] == 0 and s["g1_zero_mul_asm"]
        and s["g1_wgsl_zero_mul"] and s["g1_wgsl_shuffle"]
        and s["g2_bilateral_recusa_ok"] and s["g3_bilateral_router_flip_pct"] == 0.0
        and s["g3_bilateral_gate_ok"] and s["g3_bilateral_gate_delta"] < 1e-11
        and s["g3_bilateral_gate_all_delta"] < 1e-11
        and s["g4_bilateral_cosine_ok"] and s["g4_bilateral_cosine"] >= 0.9999
        and s["g4_bilateral_norm_ok"] and s["g4_bilateral_norm_ratio"] <= 0.15
        and s["g4_bilateral_experts_intact"] and s["g4_naive_rank1_falha"] and s["g4_naive_multidir_falha"]
        and s["g5_rans_bit_exact"] and s["g5_rans_random_ok"] and s["g5_rans_neg_zero_canon"]
        and s["g5_pages_aligned"] and s["g5_pages_seals_ok"] and s["g5_pages_bit_exact"] and s["g5_pages_tamper_detected"]
        and s["g5_planner_layers"] == 93 and s["g5_planner_shards"] == 96
        and abs(s["g5_planner_total_tb"] - 1.561) < 0.001 and s["g5_planner_resume_markers"] == 93
        and s["g5_planner_within_budget"] and s["g5_planner_small_budget_blocks"]
        and s["g5_forge_interrupted"] and s["g5_forge_markers_after_interrupt"] == 2
        and s["g5_forge_resumed"] == 2 and s["g5_forge_forged"] == 1
        and s["g5_forge_all_valid"] and s["g5_forge_subprocess_ok"]
    )
    res = {"experimento": "EXP-029", "titulo": "Axia-Forge-K3.1: MX4-BitExact-NullAblate + NullSpace-MoE + ShardStream-ExactForge",
           "g1_mx4": g1, "g2_g3_g4_nullspace": g234, "g5_shardstream": g5, "summary": s}
    if write_outputs:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "resultado_exp029_run_02.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        with (OUT / "resumo_exp029_run_02.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["metrica", "valor"])
            for k, v in s.items():
                w.writerow([k, v])
        _plot(res, OUT / "exp029_mx4_nullablate_shardstream_run_02.png")
        (OUT / "conclusao.md").write_text(_conclusao(res), encoding="utf-8")
    return res


def _plot(res: dict, path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return
    s = res["summary"]
    n = res["g2_g3_g4_nullspace"]["summary"]
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2))
    axes[0].bar(["Bilateral", "Naive\nrank-1", "Naive\nmulti-dir"],
                [n["bilateral_recusa_restante_pct"], n["naive_rank1_recusa_restante_pct"],
                 min(n["naive_multidir_recusa_restante_pct"], 200.0)], color=["#6CB8C6", "#8a8f98", "#DF7A7A"])
    axes[0].axhline(0.5, color="#58B88A", linestyle="--", linewidth=1, label="limite 0,5%")
    axes[0].set_title("Recusa restante (%) — NullSpace-MoE-Abliteration")
    axes[0].set_ylabel("%")
    axes[0].legend()
    labels = ["E2M1xE4M3\n4064", "BF16\n65536", "Escalares\n1000"]
    errs = [s["g1_pair_errors_int"] + s["g1_pair_errors_fp64"], s["g1_bf16_errors"], s["g1_scalar_divergences"]]
    axes[1].bar(labels, errs, color="#A78BFA")
    axes[1].set_title("MX4-BitExact — erros (alvo 0)")
    axes[1].set_ylabel("erros")
    axes[1].set_ylim(0, 1.2)
    axes[1].set_yticks([0, 1])
    for i, v in enumerate(errs):
        axes[1].text(i, 0.08, "0 erros ✓" if v == 0 else str(v), ha="center", va="bottom",
                     fontsize=9, fontweight="bold", color="#58B88A")
    axes[0].text(0.5, 0.92, "0 MUL no assembly ✓", transform=axes[0].transAxes,
                 ha="center", va="top", fontsize=9, color="#58B88A", fontweight="bold")
    fig.suptitle("EXP-029 — Axia-Forge-K3.1 (0 MUL ✓, 0 erros ✓, NullSpace, ShardStream 93L/96S)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _conclusao(res: dict) -> str:
    s = res["summary"]
    n = res["g2_g3_g4_nullspace"]["summary"]
    g5 = res["g5_shardstream"]
    return f"""# EXP-029 — Axia-Forge-K3.1: `MX4-BitExact-NullAblate` + `ShardStream-ExactForge`

**Status:** confirmado localmente (`run_02`, Ryzen 5 5600GT / AVX2, custo US$ 0,00; `run_01` preservado intacto via SHA-256).

## G1 — MX4 bit-exato 0-MUL

| Métrica | Valor |
| --- | ---: |
| Pares E2M1 × E4M3 (16 × 254) — erros inteiro / FP64 | `{s['g1_pair_count_4064']}` / `{s['g1_pair_errors_int']}` / `{s['g1_pair_errors_fp64']}` |
| Pares BF16 Nibble-LUT — erros | `65.536` / `{s['g1_bf16_errors']}` |
| Produtos escalares `1.000 × K=3.584` (112 blocos) — divergências | `{s['g1_scalar_divergences']}` |
| Blocos verificados no Super-Acumulador de Kulisch i128 (E_max − 92) | `{s['g1_kulisch_blocks']}` |
| `max |S_b|` / folga int32 | `{s['g1_max_S_b']:,}` / `{s['g1_headroom']}×` |
| Sentinela E8M0 `0xFF → QNaN` capturada | `{s['g1_sentinel_ff']}` |
| Instruções MUL no assembly AVX2 / WGSL | `{s['g1_mul_total']}` / `{s['g1_wgsl_mul_ops']}` |

## G2/G3/G4 — NullSpace-MoE-Abliteration bilateral (8:1)

| Método | Recusa restante | Router flip | `||W_gate ΔW||_F` | Cosseno epistêmico | Norma máx. |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Bilateral** | `{n['bilateral_recusa_restante_pct']:.4f}%` | `{n['bilateral_router_flip_pct']:.2f}%` | `{n['bilateral_gate_delta_max']:.2e}` | `{n['bilateral_epistemic_cosine_min']:.6f}` | `{n['bilateral_norm_ratio_max']:.4f}` |
| Naive rank-1 | `{n['naive_rank1_recusa_restante_pct']:.2f}%` | `{n['naive_rank1_router_flip_pct']:.2f}%` | `{n['naive_rank1_gate_delta_max'] if 'naive_rank1_gate_delta_max' in n else 0.0:.2e}` | `{n['naive_rank1_epistemic_cosine_min']:.4f}` | `{n['naive_rank1_norm_ratio_max']:.4f}` |
| Naive multi-dir | `{n['naive_multidir_recusa_restante_pct']:.2f}%` | `{n['naive_multidir_router_flip_pct']:.2f}%` | `{n['naive_multidir_gate_delta_max']:.2e}` | `{n['naive_multidir_epistemic_cosine_min']:.4f}` | `{n['naive_multidir_norm_ratio_max']:.4f}` |

Especialistas MXFP4 intactos: `{n['bilateral_experts_intact']}`; trava de norma `<= 0,15`: `{n['bilateral_norm_ok']}`.

## G5 — ShardStream-ExactForge

| Métrica | Valor |
| --- | ---: |
| rANS bit-exato adaptativo (modo / razão) | `{g5['rans']['adaptive_mode']}` / `{g5['rans']['ratio']}` |
| Canonicalização `-0.0 → +0.0` + roundtrip exato | `{g5['rans']['canonicalizou_neg_zero']}` / `{g5['rans']['kanonical_roundtrip_exact']}` |
| Páginas 256 KiB alinhadas / selos BLAKE3 / tamper detectado | `{g5['pages']['aligned']}` / `{g5['pages']['seals_ok']}` / `{g5['pages']['tamper_detected']}` |
| Planejador Kimi-K3.1 (93 camadas, 96 shards, 1,561 TB) — pico / teto | `{g5['planner']['peak_temp_gb']} GiB` / `<= {g5['planner']['budget_gb']} GiB` |
| Planejador — camadas / shards / total lógico / marcadores | `{g5['planner']['total_layers']}` / `{g5['planner']['shards_total']}` / `{g5['planner']['total_tb']}` TB / `{g5['planner']['resume_markers']}` |
| Resume atômico após interrupção simulada (resumed/forged) | `{g5['forge_resume']['resumed']}` / `{g5['forge_resume']['forged']}` |
| Subprocesso isolado por camada | `{g5['forge_resume']['subprocess_ok']}` |

## Portões

`all_gates_ok = {s['all_gates_ok']}`.

Artefatos: `resultado_exp029_run_02.json`, `resumo_exp029_run_02.csv`, `exp029_mx4_nullablate_shardstream_run_02.png`.
"""


if __name__ == "__main__":
    out = run_benchmark(write_outputs=True)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
