"""Geracao dos 4 graficos obrigatorios do EXP-002 (run_01).

Uso:
    python -m src.plot_results_exp002 --run-dir resultados/run_01

Graficos gerados em resultados/run_01/:
    1. grafico_01_profundidade_vs_qualidade.png
    2. grafico_02_estabilidade_extrapolacao.png
    3. grafico_03_parada_adaptativa_delta.png
    4. grafico_04_pareto_map_distorcao_bits.png
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

LOOP_MODELS = ["Hyp-T3-Loop-R2", "Hyp-T3-Loop-R4", "Hyp-T3-Loop-R8"]
STATIC_HYP = "Hyp-T3-Shift-Static"
EUC_LOOP = "Euc-FP32-Loop-R4"
EUC_STATIC = "Euc-FP32-Static"
R_BY_MODEL = {
    STATIC_HYP: 1,
    "Hyp-T3-Loop-R2": 2,
    "Hyp-T3-Loop-R4": 4,
    "Hyp-T3-Loop-R8": 8,
}
MODEL_COLORS = {
    EUC_STATIC: "#111111",
    EUC_LOOP: "#7f7f7f",
    STATIC_HYP: "#2ca02c",
    "Hyp-T3-Loop-R2": "#1f77b4",
    "Hyp-T3-Loop-R4": "#ff7f0e",
    "Hyp-T3-Loop-R8": "#d62728",
}
DIM_COLORS = {16: "#1f77b4", 32: "#d62728"}
EPS_COLORS = {0.01: "#1f77b4", 0.03: "#2ca02c", 0.05: "#ff7f0e", 0.10: "#d62728"}


def _num(v: Any) -> float:
    if v is None:
        return float("nan")
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def _find(entries: List[Dict[str, Any]], model: str, dim: int) -> Optional[Dict[str, Any]]:
    for e in entries:
        if e.get("model") == model and int(e.get("dim", -1)) == int(dim):
            return e
    return None


def _ylabel_clean(text: str) -> str:
    return text


def _plot_01(payload: Dict[str, Any], out_path: Path) -> None:
    summary = payload.get("resumo_por_modelo_dim", [])
    panels = [
        ("mAP_hard_mean", "mAP_hard_std", "mAP hierárquico (hard)", True),
        (
            "distortion_val_hard_mean",
            "distortion_val_hard_std",
            "Distorção relativa geodésica (val)",
            False,
        ),
        ("lca_mae_mean", "lca_mae_std", "MAE da profundidade do LCA", False),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6))

    ref = _find(summary, EUC_STATIC, 64)
    ref_vals = {}
    if ref is not None:
        ref_vals = {
            "mAP": _num(ref.get("mAP_hard_mean")),
            "distortion": _num(ref.get("distortion_val_hard_mean")),
            "lca": _num(ref.get("lca_mae_mean")),
        }

    for ax, (mean_key, std_key, ylabel, _higher) in zip(axes, panels):
        for dim in (16, 32):
            color = DIM_COLORS[dim]
            rs = []
            means = []
            stds = []
            for model in [STATIC_HYP] + LOOP_MODELS:
                e = _find(summary, model, dim)
                if e is None:
                    continue
                r = R_BY_MODEL[model]
                rs.append(r)
                means.append(_num(e.get(mean_key)))
                stds.append(_num(e.get(std_key)))
            order = np.argsort(rs)
            rs = [rs[i] for i in order]
            means = [means[i] for i in order]
            stds = [stds[i] for i in order]
            valid = [
                (r, m, s)
                for r, m, s in zip(rs, means, stds)
                if math.isfinite(m)
            ]
            if not valid:
                continue
            vr, vm, vs = zip(*valid)
            errs = [s if math.isfinite(s) else 0.0 for s in vs]
            ax.errorbar(
                vr,
                vm,
                yerr=errs,
                marker="o",
                markersize=6,
                capsize=3,
                linewidth=1.8,
                color=color,
                label=f"Hyp-T3-Loop/Static d={dim} (MUL=0, iso-memória)",
            )

        if mean_key.startswith("mAP"):
            ref_v = ref_vals.get("mAP", float("nan"))
            ref_lbl = "Euc-FP32-Static d=64 (24,5 KB)"
        elif mean_key.startswith("distortion"):
            ref_v = ref_vals.get("distortion", float("nan"))
            ref_lbl = "Euc-FP32-Static d=64 (24,5 KB)"
        else:
            ref_v = ref_vals.get("lca", float("nan"))
            ref_lbl = "Euc-FP32-Static d=64 (24,5 KB)"
        if math.isfinite(ref_v):
            ax.axhline(
                ref_v, color="black", linestyle="--", linewidth=1.3, label=ref_lbl
            )

        ax.set_xticks([1, 2, 4, 8])
        ax.set_xticklabels(["R=1\n(Static)", "R=2", "R=4", "R=8"])
        ax.set_xlabel("Profundidade efetiva do laço R")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3)
        if mean_key.startswith("mAP"):
            ax.set_ylim(bottom=0.0)
        elif mean_key.startswith("lca"):
            ax.set_ylim(bottom=0.0)
        else:
            ax.set_ylim(bottom=0.0)

    handles, labels = axes[0].get_legend_handles_labels()
    # Adiciona legenda de cores de dimensao
    from matplotlib.lines import Line2D

    dim_handles = [
        Line2D([0], [0], color=DIM_COLORS[16], marker="o", label="d=16 (0,3011 KB)"),
        Line2D([0], [0], color=DIM_COLORS[32], marker="o", label="d=32 (0,7066 KB)"),
    ]
    axes[0].legend(
        handles=handles + dim_handles,
        labels=labels + [h.get_label() for h in dim_handles],
        fontsize=7,
        loc="best",
    )
    axes[0].set_title("mAP vs. R")
    axes[1].set_title("Distorção vs. R")
    axes[2].set_title("MAE LCA vs. R")
    fig.suptitle(
        "EXP-002 run_01 — Profundidade em laço sem memória extra (MUL=0) vs. qualidade geométrica",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def _plot_02(payload: Dict[str, Any], out_path: Path) -> None:
    post = payload.get("pos_treino", {})
    curves_by_dim = post.get("extrapolacao_curvas_por_dim", {})
    curves_all = post.get("extrapolacao_curvas", {})
    extrap_res = post.get("extrapolacao_resumo", {})
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.6))

    # (a) ||Delta h_t||_1
    ax = axes[0]
    for dim_str in ("16", "32"):
        entries = curves_by_dim.get(dim_str, {}).get("delta_l1_por_t", [])
        if not entries:
            continue
        ts = [e["t"] for e in entries]
        means = [_num(e["mean"]) for e in entries]
        stds = [_num(e["std"]) for e in entries]
        color = DIM_COLORS.get(int(dim_str), None)
        ax.plot(ts, means, marker=".", linewidth=1.8, color=color, label=f"d={dim_str}")
        ax.fill_between(
            ts,
            [m - (s if math.isfinite(s) else 0.0) for m, s in zip(means, stds)],
            [m + (s if math.isfinite(s) else 0.0) for m, s in zip(means, stds)],
            color=color,
            alpha=0.15,
        )
    ax.set_yscale("log")
    ax.set_xlabel("Iteração t")
    ax.set_ylabel(r"$\|\Delta h_t\|_1$ (média dos nós)")
    ax.set_title(r"Decaimento do incremento $\|\Delta h_t\|_1$")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(fontsize=8)

    # (b) ||h_t||_inf
    ax = axes[1]
    for dim_str in ("16", "32"):
        entries = curves_by_dim.get(dim_str, {}).get("norm_inf_por_t", [])
        if not entries:
            continue
        ts = [e["t"] for e in entries]
        means = [_num(e["mean"]) for e in entries]
        stds = [_num(e["std"]) for e in entries]
        color = DIM_COLORS.get(int(dim_str), None)
        ax.plot(ts, means, marker=".", linewidth=1.8, color=color, label=f"d={dim_str}")
        ax.fill_between(
            ts,
            [m - (s if math.isfinite(s) else 0.0) for m, s in zip(means, stds)],
            [m + (s if math.isfinite(s) else 0.0) for m, s in zip(means, stds)],
            color=color,
            alpha=0.15,
        )
    lam = float(extrap_res.get("Lambda", 4.0))
    ax.axhline(lam, color="black", linestyle="--", linewidth=1.4, label=r"$\Lambda=4$")
    ax.set_xlabel("Iteração t")
    ax.set_ylabel(r"$\max_i |h_{t,i}|$ (máx. por execução, média)")
    ax.set_title(r"Limitação $\|h_t\|_\infty \leq \Lambda$")
    ax.set_ylim(bottom=0.0)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    # (c) mAP por t
    ax = axes[2]
    for dim_str in ("16", "32"):
        entries = curves_by_dim.get(dim_str, {}).get("mAP_por_t", [])
        if not entries:
            continue
        ts = [e["t"] for e in entries]
        means = [_num(e["mean"]) for e in entries]
        stds = [_num(e["std"]) for e in entries]
        color = DIM_COLORS.get(int(dim_str), None)
        ax.plot(ts, means, marker=".", linewidth=1.8, color=color, label=f"d={dim_str}")
        ax.fill_between(
            ts,
            [m - (s if math.isfinite(s) else 0.0) for m, s in zip(means, stds)],
            [m + (s if math.isfinite(s) else 0.0) for m, s in zip(means, stds)],
            color=color,
            alpha=0.15,
        )
    ax.axvline(8, color="gray", linestyle=":", linewidth=1.3, label="R=8 (treino)")
    lam_stats = extrap_res.get("lambda_hat", {})
    lam_mean = _num(lam_stats.get("mean"))
    lam_std = _num(lam_stats.get("std"))
    lam_min = _num(lam_stats.get("min"))
    lam_max = _num(lam_stats.get("max"))
    if math.isfinite(lam_mean):
        txt = (
            rf"$\hat{{\lambda}}$ = {lam_mean:+.4f} $\pm$ {lam_std:.4f}"
            "\n"
            rf"(faixa [{lam_min:+.4f}, {lam_max:+.4f}])"
        )
        ax.text(
            0.03,
            0.04,
            txt,
            transform=ax.transAxes,
            fontsize=8,
            va="bottom",
            bbox=dict(boxstyle="round", facecolor="white", alpha=0.8, edgecolor="0.7"),
        )
    ax.set_xlabel("Iteração t")
    ax.set_ylabel("mAP hierárquico (hard)")
    ax.set_title("mAP ao longo de R_test=32 (extrapolação 4×)")
    ax.set_ylim(bottom=0.0)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8, loc="upper right")

    fig.suptitle(
        "EXP-002 run_01 — Estabilidade do atrator e extrapolação R=8 → 32 (Hyp-T3-Loop-R8)",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def _plot_03(payload: Dict[str, Any], out_path: Path) -> None:
    post = payload.get("pos_treino", {})
    adaptive = post.get("parada_adaptativa_resumo", {})
    by_depth = post.get("parada_adaptativa_por_profundidade", [])
    extrap_res = post.get("extrapolacao_resumo", {})
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 4.8))

    # (a) trade-off mean_steps vs mAP
    ax = axes[0]
    eps_sorted = sorted(adaptive.keys(), key=lambda k: float(adaptive[k]["eps"]))
    xs, ys, xerrs, yerrs, labels, colors = [], [], [], [], [], []
    for key in eps_sorted:
        ad = adaptive[key]
        eps = float(ad["eps"])
        x = _num(ad["mean_steps"]["mean"])
        xs.append(x)
        ys.append(_num(ad["mAP_hard"]["mean"]))
        xerrs.append(_num(ad["mean_steps"]["std"]) if ad["mean_steps"].get("std") is not None else 0.0)
        yerrs.append(_num(ad["mAP_hard"]["std"]) if ad["mAP_hard"].get("std") is not None else 0.0)
        labels.append(f"ε={eps:.2f}")
        colors.append(EPS_COLORS.get(eps, None))
    # baseline R8 sem parada
    r8_steps = 8.0
    r8_map = _num(extrap_res.get("mAP_t8", {}).get("mean"))
    if math.isfinite(r8_map):
        ax.scatter([r8_steps], [r8_map], marker="*", s=140, color="black", zorder=5,
                   label="R=8 sem parada")
    for x, y, xe, ye, lab, col in zip(xs, ys, xerrs, yerrs, labels, colors):
        if not (math.isfinite(x) and math.isfinite(y)):
            continue
        ax.errorbar(
            [x], [y], xerr=[xe if math.isfinite(xe) else 0.0],
            yerr=[ye if math.isfinite(ye) else 0.0],
            fmt="o", capsize=3, markersize=8, color=col, label=lab,
        )
        ax.annotate(lab, (x, y), textcoords="offset points", xytext=(5, 4), fontsize=8)
    if math.isfinite(r8_map):
        ax.axhline(r8_map, color="black", linestyle="--", linewidth=1.1, alpha=0.7)
        ax.text(
            r8_steps + 0.15, r8_map, "mAP(R=8)", va="center", fontsize=8, color="black"
        )
    ax.axvline(0.70 * 8.0, color="gray", linestyle=":", linewidth=1.1)
    ax.text(
        0.70 * 8.0 + 0.08,
        min([y for y in ys if math.isfinite(y)] + [r8_map if math.isfinite(r8_map) else 1.0]),
        "30% economia\n(limiar Critério C)",
        fontsize=7.5,
        color="gray",
        va="bottom",
    )
    ax.set_xlabel("Passos médios executados (R_max=8)")
    ax.set_ylabel("mAP hierárquico (hard)")
    ax.set_title("Trade-off passos médios vs. mAP")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8, loc="best")

    # (b) passos medios por profundidade
    ax = axes[1]
    for eps in sorted({float(r["eps"]) for r in by_depth}):
        rows = [r for r in by_depth if abs(float(r["eps"]) - eps) < 1e-12]
        rows.sort(key=lambda r: int(r["depth"]))
        depths = [int(r["depth"]) for r in rows]
        steps = [_num(r["mean_steps_weighted"]) for r in rows]
        ax.plot(
            depths,
            steps,
            marker="o",
            linewidth=1.6,
            markersize=5,
            color=EPS_COLORS.get(eps, None),
            label=f"ε={eps:.2f}",
        )
    ax.set_xlabel("Profundidade do nó na árvore")
    ax.set_ylabel("Passos médios (ponderado por nº de nós)")
    ax.set_title("Passos adaptativos por profundidade")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    fig.suptitle(
        "EXP-002 run_01 — Parada adaptativa por delta L1 (Hyp-T3-Loop-R8, MUL=0)",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def _pareto_front(points: List[Tuple[float, float]], lower_y_better: bool) -> List[Tuple[float, float]]:
    pts = [(x, y) for x, y in points if math.isfinite(x) and math.isfinite(y)]
    if not pts:
        return []
    pts.sort(key=lambda p: (p[0], p[1] if lower_y_better else -p[1]))
    best = float("inf") if lower_y_better else -float("inf")
    front: List[Tuple[float, float]] = []
    for x, y in pts:
        if lower_y_better:
            if y < best - 1e-12:
                front.append((x, y))
                best = y
        else:
            if y > best + 1e-12:
                front.append((x, y))
                best = y
    return front


def _plot_04(payload: Dict[str, Any], out_path: Path) -> None:
    summary = payload.get("resumo_por_modelo_dim", [])
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.9))
    models_to_plot = [STATIC_HYP, "Hyp-T3-Loop-R2", "Hyp-T3-Loop-R4", "Hyp-T3-Loop-R8", EUC_LOOP, EUC_STATIC]
    entries: List[Dict[str, Any]] = []
    for model in models_to_plot:
        for e in summary:
            if e.get("model") == model:
                entries.append(e)

    for panel_idx, (value_key, ylabel, lower_better) in enumerate(
        [
            ("mAP_hard_mean", "mAP hierárquico (hard)", False),
            ("distortion_val_hard_mean", "Distorção relativa geodésica (val)", True),
        ]
    ):
        ax = axes[panel_idx]
        for e in entries:
            model = e["model"]
            dim = int(e["dim"])
            kb = _num(e.get("effective_kb"))
            y = _num(e.get(value_key))
            if not (math.isfinite(kb) and math.isfinite(y)):
                continue
            marker = "o" if model in LOOP_MODELS or model == STATIC_HYP else "X"
            if model == EUC_LOOP:
                marker = "s"
            if model == EUC_STATIC:
                marker = "P"
            filled = model in LOOP_MODELS or model == STATIC_HYP
            ax.scatter(
                [kb],
                [y],
                s=70 if filled else 90,
                marker=marker,
                color=MODEL_COLORS.get(model, "gray"),
                edgecolors="black" if filled else MODEL_COLORS.get(model, "gray"),
                linewidths=0.5,
                alpha=0.9,
                zorder=4,
            )
            short = {
                STATIC_HYP: "Static",
                "Hyp-T3-Loop-R2": "Loop-R2",
                "Hyp-T3-Loop-R4": "Loop-R4",
                "Hyp-T3-Loop-R8": "Loop-R8",
                EUC_LOOP: "EucLoop-R4",
                EUC_STATIC: "EucFP32",
            }.get(model, model)
            dx = 6
            dy = 4 if dim == 16 else -9
            if model == EUC_STATIC:
                dx, dy = -42, -14
            ax.annotate(
                f"{short} d={dim}",
                (kb, y),
                textcoords="offset points",
                xytext=(dx, dy),
                fontsize=7,
            )
        front = _pareto_front(
            [(_num(e.get("effective_kb")), _num(e.get(value_key))) for e in entries],
            lower_y_better=lower_better,
        )
        if len(front) >= 2:
            fx, fy = zip(*front)
            ax.plot(fx, fy, color="0.55", linestyle="--", linewidth=1.1, label="Fronteira de Pareto")
        ax.set_xscale("log")
        ax.set_xlabel("Memória efetiva (KB, escala log)")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3, which="both")
        ax.set_title("mAP vs. KB" if panel_idx == 0 else "Distorção vs. KB")
        ax.legend(fontsize=8, loc="best")

    from matplotlib.lines import Line2D

    legend_handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS[STATIC_HYP],
               markeredgecolor="black", markersize=8, label="Hyp-T3-Shift-Static (R=1, MUL=0)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["Hyp-T3-Loop-R2"],
               markeredgecolor="black", markersize=8, label="Hyp-T3-Loop-R2 (MUL=0)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["Hyp-T3-Loop-R4"],
               markeredgecolor="black", markersize=8, label="Hyp-T3-Loop-R4 (MUL=0)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["Hyp-T3-Loop-R8"],
               markeredgecolor="black", markersize=8, label="Hyp-T3-Loop-R8 (MUL=0)"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=MODEL_COLORS[EUC_LOOP],
               markeredgecolor=MODEL_COLORS[EUC_LOOP], markersize=8, label="Euc-FP32-Loop-R4 d=16 (FP32)"),
        Line2D([0], [0], marker="P", color="w", markerfacecolor=MODEL_COLORS[EUC_STATIC],
               markeredgecolor=MODEL_COLORS[EUC_STATIC], markersize=9, label="Euc-FP32-Static d=64 (FP32)"),
    ]
    axes[0].legend(handles=legend_handles + [Line2D([0], [0], color="0.55", linestyle="--", label="Fronteira de Pareto")],
                   fontsize=7, loc="lower right")
    axes[1].legend(handles=legend_handles + [Line2D([0], [0], color="0.55", linestyle="--", label="Fronteira de Pareto")],
                   fontsize=7, loc="upper right")
    fig.suptitle(
        "EXP-002 run_01 — Pareto mAP/distorção vs. KB efetivos (Hyp-T3-Loop MUL=0 vs. FP32)",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera os 4 graficos do EXP-002 run_01")
    parser.add_argument(
        "--run-dir",
        type=str,
        default=str(Path(__file__).resolve().parents[1] / "resultados" / "run_01"),
    )
    args = parser.parse_args()
    run_dir = Path(args.run_dir).resolve()
    json_path = run_dir / "resultado_exp002_run_01.json"
    if not json_path.exists():
        raise FileNotFoundError(f"JSON nao encontrado: {json_path}")
    with open(json_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    _plot_01(payload, run_dir / "grafico_01_profundidade_vs_qualidade.png")
    _plot_02(payload, run_dir / "grafico_02_estabilidade_extrapolacao.png")
    _plot_03(payload, run_dir / "grafico_03_parada_adaptativa_delta.png")
    _plot_04(payload, run_dir / "grafico_04_pareto_map_distorcao_bits.png")
    print(f"4 graficos gerados em {run_dir}")


if __name__ == "__main__":
    main()
