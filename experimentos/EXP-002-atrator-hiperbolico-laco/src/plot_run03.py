"""Geracao dos 4 graficos obrigatorios da EXP-002 run_03.

Le resultados/run_03/resultado_exp002_run_03.json e, como referencia,
resultados/run_02/resultado_exp002_run_02.json (imutavel).

Graficos:
1. grafico_01_precisao_geometrica_run03.png
2. grafico_02_extrapolacao_16x_nl.png
3. grafico_03_parada_delta_nl.png
4. grafico_04_ood_hard_e_risco_cobertura.png
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / "run_03"
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"

COLORS = {
    "Hyp-T3-Banach-NL-R4": "#1f77b4",
    "Hyp-T3-Banach-NL-R8": "#0b3c8c",
    "Hyp-T3-Banach-NL-Rad-R8": "#ff7f0e",
    "Hyp-T3-Banach-R8": "#7f7f7f",
    "Hyp-T3-Shift-Static": "#2ca02c",
    "Euc-FP32-Static": "#111111",
}
SHORT = {
    "Hyp-T3-Banach-NL-R4": "NL-R4",
    "Hyp-T3-Banach-NL-R8": "NL-R8",
    "Hyp-T3-Banach-NL-Rad-R8": "NL-Rad-R8",
    "Hyp-T3-Banach-R8": "Banach-R8 (run_02)",
    "Hyp-T3-Shift-Static": "Static",
    "Euc-FP32-Static": "Euc-FP32 d=64",
}


def _num(v: Any) -> float:
    if v is None:
        return float("nan")
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def _load(p: Path) -> Dict[str, Any]:
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _find(entries: List[Dict[str, Any]], model: str, dim: Optional[int] = None) -> Optional[Dict[str, Any]]:
    for e in entries:
        if e.get("model") != model:
            continue
        if dim is not None and int(e.get("dim", -1)) != int(dim):
            continue
        return e
    return None


def _mean_curves(runs: List[Dict[str, Any]], key: str) -> Optional[Dict[str, Any]]:
    series = []
    ts_ref = None
    for r in runs:
        ex = r.get("extrapolacao")
        if ex is None or key not in ex:
            continue
        arr = [float(v) for v in ex[key]]
        if not arr:
            continue
        series.append(arr)
        if ts_ref is None and "ts" in ex and key in ("mAP_por_t", "distortion_por_t"):
            ts_ref = list(ex["ts"])
    if not series:
        return None
    n = min(len(s) for s in series)
    mat = np.array([s[:n] for s in series], dtype=np.float64)
    mean = mat.mean(axis=0)
    std = mat.std(axis=0)
    if ts_ref is not None and len(ts_ref) >= n:
        t = list(ts_ref[:n])
    else:
        t = list(range(1, n + 1))
    return {"t": t, "mean": mean, "std": std, "n_runs": len(series)}


# ---------------------------------------------------------------------------
# Grafico 1
# ---------------------------------------------------------------------------


def plot_01(payload: Dict[str, Any], out_path: Path) -> None:
    summary = payload.get("resumo_por_modelo_dim", [])
    run02 = _load(RUN02_JSON)
    r02_sum = run02.get("resumo_por_modelo_dim", [])
    series = [
        ("Hyp-T3-Banach-NL-R8", 32, summary, "run_03"),
        ("Hyp-T3-Banach-NL-Rad-R8", 32, summary, "run_03"),
        ("Hyp-T3-Banach-R8", 32, r02_sum, "run_02"),
        ("Hyp-T3-Shift-Static", 32, r02_sum, "run_02"),
        ("Euc-FP32-Static", 64, r02_sum, "run_02"),
    ]
    panels = [
        ("mAP_hard_mean", "mAP_hard_std", "mAP hierárquico (hard)"),
        ("distortion_val_hard_mean", "distortion_val_hard_std", "Distorção relativa (val)"),
        ("lca_mae_mean", "lca_mae_std", "MAE da profundidade do LCA"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(16.0, 4.8))
    for ax, (mk, sk, ylabel) in zip(axes, panels):
        labels, means, errs, cols = [], [], [], []
        for model, dim, src_list, tag in series:
            e = _find(src_list, model, dim)
            if e is None:
                continue
            v = _num(e.get(mk))
            s = _num(e.get(sk))
            if not math.isfinite(v):
                continue
            labels.append(f"{SHORT.get(model, model)}\n[{tag}]")
            means.append(v)
            errs.append(s if math.isfinite(s) else 0.0)
            cols.append(COLORS.get(model, "gray"))
        x = np.arange(len(labels))
        ax.bar(x, means, yerr=errs, capsize=3, color=cols, alpha=0.9)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=6.5)
        ax.set_ylabel(ylabel)
        ax.set_title(ylabel)
        ax.grid(True, axis="y", alpha=0.3)
        for xi, v in zip(x, means):
            ax.text(xi, v, f"{v:.2f}", ha="center", va="bottom", fontsize=6.5)
        # referencia Euc-FP32 d=64
        euc = _find(r02_sum, "Euc-FP32-Static", 64)
        if euc is not None and math.isfinite(_num(euc.get(mk))):
            ax.axhline(_num(euc.get(mk)), color="black", linestyle="--", linewidth=1.0, alpha=0.6)
    fig.suptitle(
        "EXP-002 run_03 — Precisão geométrica: Banach-NL / NL-Rad vs. Banach (run_02), Static e Euc-FP32 (d=32; Euc d=64)",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 2
# ---------------------------------------------------------------------------


def plot_02(payload: Dict[str, Any], out_path: Path) -> None:
    post_runs = payload.get("pos_treino", {}).get("execucoes", []) or []
    run02 = _load(RUN02_JSON)
    r02_post = run02.get("pos_treino", {}).get("execucoes", []) or []

    series_models = [
        ("Hyp-T3-Banach-NL-R8", "run_03"),
        ("Hyp-T3-Banach-NL-Rad-R8", "run_03"),
        ("Hyp-T3-Banach-R8", "run_02"),
    ]
    data: Dict[str, Dict[str, Any]] = {}
    for model, tag in series_models:
        pool = post_runs if tag == "run_03" else r02_post
        runs = [r for r in pool if r.get("model") == model]
        data[model] = {}
        for key in ("delta_l1_por_t", "norm_inf_por_t", "mAP_por_t", "distortion_por_t"):
            data[model][key] = _mean_curves(runs, key)

    fig, axes = plt.subplots(2, 2, figsize=(14.0, 8.2))
    panels = [
        (axes[0][0], "delta_l1_por_t", r"$\|\Delta h_t\|_1$ (média dos nós)", True),
        (axes[0][1], "norm_inf_por_t", r"$\max_i |h_{t,i}|$", False),
        (axes[1][0], "mAP_por_t", "mAP hierárquico (hard)", False),
        (axes[1][1], "distortion_por_t", "Distorção relativa geodésica (val)", False),
    ]
    for ax, key, ylabel, logx in panels:
        for model, _tag in series_models:
            c = data[model].get(key)
            if c is None:
                continue
            t = np.array(c["t"], dtype=np.float64)
            mean = c["mean"]
            std = c["std"]
            col = COLORS.get(model, "gray")
            ls = "--" if model == "Hyp-T3-Banach-R8" else "-"
            ax.plot(t, mean, linestyle=ls, linewidth=1.9, color=col, label=SHORT.get(model, model))
            ax.fill_between(t, mean - std, mean + std, color=col, alpha=0.15)
        if key == "norm_inf_por_t":
            ax.axhline(4.0, color="black", linestyle=":", linewidth=1.2, label=r"$\Lambda=4$")
        if key == "mAP_por_t" or key == "distortion_por_t":
            ax.set_xscale("log")
            ax.axvline(8, color="gray", linestyle=":", linewidth=1.1)
            ax.axvline(32, color="gray", linestyle="-.", linewidth=1.0)
        if key == "delta_l1_por_t":
            ax.set_xscale("log")
        ax.set_xlabel("Iteração t")
        ax.set_ylabel(ylabel)
        if key == "delta_l1_por_t":
            ax.set_yscale("log")
        ax.grid(True, alpha=0.3, which="both")
        ax.legend(fontsize=7.5)
    fig.suptitle(
        "EXP-002 run_03 — Extrapolação 16× (R=8→128): Banach-NL / NL-Rad vs. Banach run_02",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 3
# ---------------------------------------------------------------------------


def plot_03(payload: Dict[str, Any], out_path: Path) -> None:
    post_runs = payload.get("pos_treino", {}).get("execucoes", []) or []
    post_agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})
    eps_list = [0.01, 0.03, 0.05, 0.10, 0.15]
    fig, axes = plt.subplots(1, 2, figsize=(13.4, 4.9))

    ax = axes[0]
    for model in ("Hyp-T3-Banach-NL-R8", "Hyp-T3-Banach-NL-Rad-R8"):
        agg = post_agg.get(model, {})
        par = agg.get("parada_adaptativa_resumo", {})
        col = COLORS.get(model, "gray")
        xs, ys = [], []
        for eps in eps_list:
            p = par.get(f"{eps:.2f}")
            if p is None:
                continue
            xs.append(_num(p["savings_fraction"]["mean"]) * 100.0)
            ys.append(_num(p["mAP_drop_vs_R8"]["mean"]))
            ax.annotate(f"ε={eps:.2f}", (xs[-1], ys[-1]), textcoords="offset points", xytext=(4, 4), fontsize=7, color=col)
        ax.plot(xs, ys, marker="o", color=col, label=SHORT.get(model, model))
    ax.axvline(30.0, color="gray", linestyle=":", linewidth=1.2)
    ax.axhline(0.015, color="gray", linestyle="--", linewidth=1.2)
    ax.set_xlabel("Economia média de passos (%)")
    ax.set_ylabel("Queda média de mAP vs R=8")
    ax.set_title("Trade-off economia vs. queda de mAP (τ₀=1.0)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5)

    ax = axes[1]
    by_depth: Dict[str, Dict[str, Dict[str, float]]] = {}
    for r in post_runs:
        model = r.get("model")
        for eps_key, ad in r.get("parada_adaptativa", {}).items():
            for depth, v in ad.get("steps_by_depth", {}).items():
                slot = by_depth.setdefault(f"{model}|{eps_key}", {}).setdefault(depth, {"sum": 0.0, "count": 0})
                slot["sum"] += float(v["mean"]) * int(v["count"])
                slot["count"] += int(v["count"])
    for key in sorted(by_depth, key=lambda k: (k.split("|")[0], float(k.split("|")[1]))):
        model, eps_key = key.split("|")
        xs, ys = [], []
        for depth in sorted(by_depth[key], key=int):
            v = by_depth[key][depth]
            if v["count"] > 0:
                xs.append(int(depth))
                ys.append(v["sum"] / v["count"])
        if not xs:
            continue
        col = COLORS.get(model, "gray")
        ls = "-" if model == "Hyp-T3-Banach-NL-R8" else "--"
        ax.plot(xs, ys, marker="o", markersize=4, linestyle=ls, color=col,
                alpha=0.40 + 0.60 * (float(eps_key) / 0.15), label=f"{SHORT.get(model, model)} ε={eps_key}")
    ax.axhline(8.0, color="black", linestyle=":", linewidth=1.1, label="R=8")
    ax.set_xlabel("Profundidade do nó (0 = raiz)")
    ax.set_ylabel("Passos médios executados")
    ax.set_title("Passos adaptativos por profundidade")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6, ncol=2)
    fig.suptitle("EXP-002 run_03 — Parada adaptativa corrigida (τ₀=1.0) para Banach-NL / NL-Rad", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 4
# ---------------------------------------------------------------------------


def _ood_entry_for(payload: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    post_agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})
    if name in post_agg:
        agg = post_agg[name].get("ood_agregado")
        if agg is None:
            # pode estar no payload ood_agregado
            pass
        if agg is None:
            return None
        loops = {
            "auc_standard": _num(agg.get("auc_standard_mean", {}).get("mean")),
            "auc_hard": _num(agg.get("auc_hard_mean", {}).get("mean")),
            "risk_coverage": {
                c: {
                    "ancestry_error": _num(agg["risk_coverage_mean"][c]["ancestry_error"]["mean"]),
                    "lca_mae": _num(agg["risk_coverage_mean"][c]["lca_mae"]["mean"]),
                }
                for c in ("1.0", "0.9", "0.8", "0.7")
            },
            "reduction_anc": _num(agg.get("reduction_at_80_mean", {}).get("ancestry_error_reduction", {}).get("mean")),
        }
        return loops
    base = payload.get("ood_hard_baselines", {}).get(name)
    if base is None:
        return None
    ood = base["ood"]
    return {
        "auc_standard": _num(ood.get("auc_standard")),
        "auc_hard": _num(ood.get("auc_hard")),
        "risk_coverage": {
            c: {
                "ancestry_error": _num(ood["risk_coverage"][c]["ancestry_error"]),
                "lca_mae": _num(ood["risk_coverage"][c]["lca_mae"]),
            }
            for c in ("1.0", "0.9", "0.8", "0.7")
        },
        "reduction_anc": _num(ood.get("reduction_at_80", {}).get("ancestry_error_reduction")),
    }


def plot_04(payload: Dict[str, Any], out_path: Path) -> None:
    names = ["Hyp-T3-Banach-NL-R8", "Hyp-T3-Banach-NL-Rad-R8", "Hyp-T3-Banach-R8",
             "Hyp-T3-Shift-Static", "Euc-FP32-Static"]
    entries = {n: _ood_entry_for(payload, n) for n in names}
    available = [n for n in names if entries.get(n) is not None]
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 4.9))

    # (a) AUROC OOD Padrao vs Hard
    ax = axes[0]
    x = np.arange(len(available))
    w = 0.36
    std_vals = [entries[n]["auc_standard"] for n in available]
    hard_vals = [entries[n]["auc_hard"] for n in available]
    ax.bar(x - w / 2, std_vals, width=w, color="#1f77b4", label="OOD Padrão (3 estresses)")
    ax.bar(x + w / 2, hard_vals, width=w, color="#ff7f0e", label="OOD Hard (near + cross-tree)")
    ax.axhline(0.85, color="black", linestyle="--", linewidth=1.1, label="limiar 0.85")
    ax.set_xticks(x)
    ax.set_xticklabels([SHORT.get(n, n) for n in available], fontsize=6.5)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("AUROC (ID vs OOD)")
    ax.set_title("AUROC OOD Padrão vs. OOD Hard")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=6.5)
    for xi, v in zip(x - w / 2, std_vals):
        ax.text(xi, v, f"{v:.2f}", ha="center", va="bottom", fontsize=6)
    for xi, v in zip(x + w / 2, hard_vals):
        ax.text(xi, v, f"{v:.2f}", ha="center", va="bottom", fontsize=6)

    # (b) Risco-Cobertura ancestralidade
    ax = axes[1]
    covs = ["1.0", "0.9", "0.8", "0.7"]
    xc = [float(c) for c in covs]
    for n in available:
        errs = [entries[n]["risk_coverage"][c]["ancestry_error"] for c in covs]
        ax.plot(xc, errs, marker="o", color=COLORS.get(n, "gray"), label=f"{SHORT.get(n, n)} (red80={entries[n]['reduction_anc']*100:.0f}%)")
    ax.set_xlabel("Cobertura seletiva")
    ax.set_ylabel("Erro de ancestralidade")
    ax.set_title("Curva Risco-Cobertura — ancestralidade")
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6)

    # (c) Risco-Cobertura LCA
    ax = axes[2]
    for n in available:
        lcas = [entries[n]["risk_coverage"][c]["lca_mae"] for c in covs]
        ax.plot(xc, lcas, marker="s", color=COLORS.get(n, "gray"), label=SHORT.get(n, n))
    ax.set_xlabel("Cobertura seletiva")
    ax.set_ylabel("MAE LCA")
    ax.set_title("Curva Risco-Cobertura — MAE LCA")
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6.5)

    fig.suptitle(
        "EXP-002 run_03 — Teste Anti-Alucinação Endurecido: OOD Padrão vs. OOD Hard e Risco-Cobertura",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera os 4 graficos da EXP-002 run_03")
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    args = parser.parse_args()
    run_dir = Path(args.run_dir).resolve()
    json_path = run_dir / "resultado_exp002_run_03.json"
    if not json_path.exists():
        raise FileNotFoundError(f"JSON nao encontrado: {json_path}")
    payload = _load(json_path)
    plot_01(payload, run_dir / "grafico_01_precisao_geometrica_run03.png")
    plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_nl.png")
    plot_03(payload, run_dir / "grafico_03_parada_delta_nl.png")
    plot_04(payload, run_dir / "grafico_04_ood_hard_e_risco_cobertura.png")
    print(f"4 graficos gerados em {run_dir}")


if __name__ == "__main__":
    main()
