"""Geracao dos 4 graficos da rodada run_02 do EXP-001.

Uso:
    python -m src.plot_results_run02 --run-dir resultados/run_02

Graficos gerados no diretorio da rodada:
    1. grafico_01_varredura_curvatura.png
    2. grafico_02_dimensao_e_baseline.png
    3. grafico_03_memoria_mul_eficiencia.png
    4. grafico_04_r_tilde_invariante.png
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

MODELS = [
    "Euc-FP32",
    "Euc-T3",
    "Hyp-FP32",
    "Hyp-T3-Shift",
    "Hyp-T3-Shift-RMS",
    "Hyp-T3-MaxBlock",
]
NEW_MODELS = ["Hyp-T3-Shift", "Hyp-T3-Shift-RMS", "Hyp-T3-MaxBlock"]
HYPER_MODELS = ["Hyp-FP32"] + NEW_MODELS
MODEL_COLORS = {
    "Euc-FP32": "#1f77b4",
    "Euc-T3": "#17becf",
    "Hyp-FP32": "#d62728",
    "Hyp-T3-Shift": "#2ca02c",
    "Hyp-T3-Shift-RMS": "#ff7f0e",
    "Hyp-T3-MaxBlock": "#9467bd",
}
DIM_MARKERS = {4: "o", 8: "s", 16: "^", 32: "D", 64: "P"}
TREE_COLORS = {
    "bal_b2_L8": "#1f77b4",
    "bal_b3_L6": "#ff7f0e",
    "bal_b4_L5": "#2ca02c",
    "irregular_n600": "#d62728",
}


def _find_result_json(run_dir: Path) -> Path:
    preferred = run_dir / "resultado_exp001_run_02.json"
    if preferred.exists():
        return preferred
    candidates = sorted(run_dir.glob("resultado_exp001_*.json"))
    if not candidates:
        raise FileNotFoundError(f"Nenhum JSON de resultado encontrado em {run_dir}")
    return candidates[-1]


def _num(v: Any) -> float:
    if v is None:
        return float("nan")
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def _plot_curvature(payload: Dict[str, Any], out_path: Path) -> None:
    data = payload.get("resumo_curvatura_d16", {})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))
    panels = [
        ("mAP_hard_mean", "mAP_hard_std", "mAP Hierarquico (hard)", axes[0]),
        (
            "ancestry_auc_val_hard_mean",
            "ancestry_auc_val_hard_std",
            "ROC-AUC de Ancestralidade (val held-out)",
            axes[1],
        ),
    ]
    for key_mean, key_std, ylabel, ax in panels:
        for model in NEW_MODELS:
            entries = data.get(model, [])
            if not entries:
                continue
            cs = [_num(e.get("c")) for e in entries]
            means = [_num(e.get(key_mean)) for e in entries]
            stds = [_num(e.get(key_std)) for e in entries]
            ax.plot(
                cs,
                means,
                marker="o",
                color=MODEL_COLORS[model],
                label=model,
                linewidth=1.8,
            )
            valid = [
                (c, m, s)
                for c, m, s in zip(cs, means, stds)
                if math.isfinite(c) and math.isfinite(m)
            ]
            if valid:
                vc, vm, vs = zip(*valid)
                ax.errorbar(
                    vc,
                    vm,
                    yerr=[s if math.isfinite(s) else 0.0 for s in vs],
                    fmt="none",
                    color=MODEL_COLORS[model],
                    alpha=0.35,
                    capsize=2,
                )
        ax.set_xscale("log")
        ax.set_xlabel("Curvatura negativa c (escala log)")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    axes[0].set_title("mAP vs. curvatura (d=16, médias entre árvores/seeds)")
    axes[1].set_title("AUC vs. curvatura (d=16, médias entre árvores/seeds)")
    fig.suptitle("EXP-001 run_02 — Varredura de curvatura (Hyp-T3-Shift/RMS/MaxBlock)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_dimensions(payload: Dict[str, Any], out_path: Path) -> None:
    summary = payload.get("resumo_por_modelo_dim", [])
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))
    all_dims = sorted({int(r["dim"]) for r in summary})
    x_positions = {d: i for i, d in enumerate(all_dims)}

    reference = payload.get("criterio1_original", {}).get(
        "referencia_euc_fp32_d64", {}
    )
    ref_map = _num(reference.get("mAP_hard_mean"))
    ref_dist = _num(reference.get("distortion_val_hard_mean"))

    for model in MODELS:
        rows = sorted(
            [r for r in summary if r["model"] == model],
            key=lambda r: int(r["dim"]),
        )
        if not rows:
            continue
        xs = [x_positions[int(r["dim"])] for r in rows]
        map_means = [_num(r.get("mAP_hard_mean")) for r in rows]
        map_stds = [_num(r.get("mAP_hard_std")) for r in rows]
        dist_means = [_num(r.get("distortion_val_hard_mean")) for r in rows]
        dist_stds = [_num(r.get("distortion_val_hard_std")) for r in rows]

        axes[0].errorbar(
            xs,
            map_means,
            yerr=[s if math.isfinite(s) else 0.0 for s in map_stds],
            marker="o",
            capsize=3,
            color=MODEL_COLORS[model],
            label=model,
            linewidth=1.8,
        )
        axes[1].errorbar(
            xs,
            dist_means,
            yerr=[s if math.isfinite(s) else 0.0 for s in dist_stds],
            marker="o",
            capsize=3,
            color=MODEL_COLORS[model],
            label=model,
            linewidth=1.8,
        )

    if math.isfinite(ref_map):
        axes[0].axhline(
            ref_map,
            color="black",
            linestyle="--",
            linewidth=1.2,
            label="Euc-FP32 d=64 (referência)",
        )
    if math.isfinite(ref_dist):
        axes[1].axhline(
            ref_dist,
            color="black",
            linestyle="--",
            linewidth=1.2,
            label="Euc-FP32 d=64 (referência)",
        )

    axes[0].set_ylabel("mAP Hierárquico (hard)")
    axes[0].set_title("mAP por dimensão (Hyp-* em c* por árvore/dim)")
    axes[1].set_ylabel("Distorção média relativa (val, hard)")
    axes[1].set_title("Distorção por dimensão (menor é melhor)")
    for ax in axes:
        ax.set_xticks(range(len(all_dims)))
        ax.set_xticklabels([str(d) for d in all_dims])
        ax.set_xlabel("Dimensão oculta d")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=7.5)
    fig.suptitle("EXP-001 run_02 — Novos modelos vs. baselines (Euc-FP32, Euc-T3, Hyp-FP32)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_memory_ops(payload: Dict[str, Any], out_path: Path) -> None:
    summary = payload.get("resumo_por_modelo_dim", [])
    reference = payload.get("criterio1_original", {}).get(
        "referencia_euc_fp32_d64", {}
    )
    ref_kb = _num(reference.get("effective_kb"))
    ref_map = _num(reference.get("mAP_hard_mean"))

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))

    ax = axes[0]
    for model in MODELS:
        rows = [r for r in summary if r["model"] == model]
        if not rows:
            continue
        first = True
        for row in rows:
            kb = _num(row.get("effective_kb"))
            mAP = _num(row.get("mAP_hard_mean"))
            if not (math.isfinite(kb) and kb > 0 and math.isfinite(mAP)):
                continue
            dim = int(row["dim"])
            ax.scatter(
                kb,
                mAP,
                color=MODEL_COLORS[model],
                marker=DIM_MARKERS.get(dim, "o"),
                s=55,
                alpha=0.9,
                label=model if first else None,
            )
            first = False
    if math.isfinite(ref_kb) and ref_kb > 0:
        ax.axvline(
            0.05 * ref_kb,
            color="black",
            linestyle="--",
            linewidth=1.3,
            label="5% dos bits de Euc-FP32 d=64",
        )
    if math.isfinite(ref_map):
        ax.axhline(ref_map, color="gray", linestyle=":", linewidth=1.2)
    ax.set_xscale("log")
    ax.set_xlabel("Bits efetivos empacotados (KB, escala log)")
    ax.set_ylabel("mAP Hierárquico (hard)")
    ax.set_title("mAP vs. memória efetiva (marcador = dimensão)")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=7.0)

    ax = axes[1]
    labels: List[str] = []
    values: List[float] = []
    annotations: List[str] = []
    colors: List[str] = []
    for model in MODELS:
        rows = [r for r in summary if r["model"] == model and int(r["dim"]) == 16]
        if not rows:
            continue
        row = rows[0]
        kb = _num(row.get("effective_kb"))
        if not math.isfinite(kb) or kb <= 0:
            continue
        labels.append(f"{model}\nd=16")
        values.append(kb)
        ratio = (kb / ref_kb * 100.0) if (math.isfinite(ref_kb) and ref_kb > 0) else float("nan")
        ratio_txt = f"{ratio:.2f}% ref" if math.isfinite(ratio) else ""
        shifts = int(row.get("total_shifts", 0) or 0)
        annotations.append(
            f"MUL={int(row.get('total_layer_muls', 0) or 0)}\nSHIFT={shifts}\n{ratio_txt}"
        )
        colors.append(MODEL_COLORS[model])
    if math.isfinite(ref_kb) and ref_kb > 0:
        labels.append("Euc-FP32\nd=64")
        values.append(ref_kb)
        annotations.append(f"MUL={int(reference.get('matrix_muls', 0) or 0)}\nSHIFT=0\n100% ref")
        colors.append("black")
    if values:
        bars = ax.bar(range(len(values)), values, color=colors, alpha=0.85)
        ax.set_yscale("log")
        ax.set_xticks(range(len(values)))
        ax.set_xticklabels(labels, fontsize=6.8)
        for bar, text in zip(bars, annotations):
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                bar.get_height() * 1.25,
                text,
                ha="center",
                va="bottom",
                fontsize=6.8,
            )
    ax.set_ylabel("Bits efetivos empacotados (KB, escala log)")
    ax.set_title("Memória real, MULs e SHIFTs (d=16 vs. referência)")
    ax.grid(True, axis="y", which="both", alpha=0.3)

    fig.suptitle("EXP-001 run_02 — Auditoria de memória, operações (MUL=0, SHIFTs) e eficiência")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_invariant(payload: Dict[str, Any], out_path: Path) -> None:
    analysis = payload.get("analise_invariantes", {})
    criterion2b = payload.get("criterio2b_invariante_revisado", {})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))

    ax = axes[0]
    rng = np.random.default_rng(0)
    for idx, model in enumerate(HYPER_MODELS):
        info = analysis.get(model, {})
        records = info.get("registros_por_arvore_dim", [])
        low_records = [r for r in records if int(r["dim"]) in (4, 8, 16)]
        for rec in low_records:
            r_tilde = _num(rec.get("r_tilde_mean"))
            if not math.isfinite(r_tilde):
                continue
            jitter = float(rng.uniform(-0.16, 0.16))
            ax.scatter(
                idx + jitter,
                r_tilde,
                color=TREE_COLORS.get(rec["tree"], "gray"),
                marker=DIM_MARKERS.get(int(rec["dim"]), "o"),
                s=55,
                alpha=0.85,
            )
        vals = [
            _num(r.get("r_tilde_mean"))
            for r in low_records
            if math.isfinite(_num(r.get("r_tilde_mean")))
        ]
        if vals:
            ax.hlines(
                float(np.mean(vals)),
                idx - 0.28,
                idx + 0.28,
                color="black",
                linewidth=1.5,
            )
    for tree, color in TREE_COLORS.items():
        ax.scatter([], [], color=color, label=tree, s=40)
    for dim, marker in DIM_MARKERS.items():
        if dim in (4, 8, 16):
            ax.scatter([], [], color="gray", marker=marker, label=f"d={dim}", s=40)
    ax.set_xticks(range(len(HYPER_MODELS)))
    ax.set_xticklabels(HYPER_MODELS, fontsize=7.5)
    ax.set_ylabel("r̃* = sqrt(c*) · r_med")
    ax.set_title("r̃* por modelo em c* (d ∈ {4, 8, 16})")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=6.3, ncol=2)

    ax = axes[1]
    variants = [
        ("dims_4_8_16_arvores_balanceadas", "d≤16, balanceadas"),
        ("dims_4_8_16_todas_arvores", "d≤16, todas"),
        ("todas_dims_todas_arvores", "todas d/árvores"),
    ]
    width = 0.24
    x = np.arange(len(HYPER_MODELS))
    for j, (key, label) in enumerate(variants):
        vals = []
        for model in HYPER_MODELS:
            block = (
                criterion2b.get(model, {})
                .get(key, {})
                .get("r_tilde_cv")
            )
            cv = _num(block)
            vals.append(cv if math.isfinite(cv) else 0.0)
        ax.bar(x + (j - 1) * width, vals, width=width, label=label, alpha=0.85)
    ax.axhline(
        0.15,
        color="red",
        linestyle="--",
        linewidth=1.5,
        label="Critério 2b: CV(r̃*) < 15%",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(HYPER_MODELS, fontsize=7.5)
    ax.set_ylabel("CV(r̃*) = std / mean")
    ax.set_title("Critério falsificável 2b: variação de r̃*")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=7)

    fig.suptitle("EXP-001 run_02 — Invariante revisado r̃* = sqrt(c*)·r_med")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def generate_plots(run_dir: Path) -> List[Path]:
    run_dir = Path(run_dir)
    json_path = _find_result_json(run_dir)
    with open(json_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    outputs = [
        run_dir / "grafico_01_varredura_curvatura.png",
        run_dir / "grafico_02_dimensao_e_baseline.png",
        run_dir / "grafico_03_memoria_mul_eficiencia.png",
        run_dir / "grafico_04_r_tilde_invariante.png",
    ]
    _plot_curvature(payload, outputs[0])
    _plot_dimensions(payload, outputs[1])
    _plot_memory_ops(payload, outputs[2])
    _plot_invariant(payload, outputs[3])
    return outputs


def main() -> None:
    exp_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Gera os 4 graficos da run_02 do EXP-001")
    parser.add_argument(
        "--run-dir",
        type=str,
        default=str(exp_dir / "resultados" / "run_02"),
    )
    args = parser.parse_args()
    run_dir = Path(args.run_dir)
    if not run_dir.is_absolute():
        run_dir = exp_dir / run_dir
    for path in generate_plots(run_dir):
        print(path)


if __name__ == "__main__":
    main()
