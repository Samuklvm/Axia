"""Geracao dos 4 graficos obrigatorios da EXP-002 run_02.

Le o JSON oficial resultados/run_02/resultado_exp002_run_02.json e, para
curvas de referencia, o JSON imutavel da run_01.

Graficos gerados em resultados/run_02/:
1. grafico_01_precisao_banach_vs_eq.png
2. grafico_02_extrapolacao_16x.png
3. grafico_03_parada_delta_corrigida.png
4. grafico_04_anti_alucinacao_e_latencia.png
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
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / "run_02"
RUN01_JSON = EXP_DIR / "resultados" / "run_01" / "resultado_exp002_run_01.json"

NEW_MODELS = ["Hyp-T3-Banach-R4", "Hyp-T3-Banach-R8", "Hyp-T3-Eq-R4", "Hyp-T3-Eq-R8"]
COLORS = {
    "Hyp-T3-Banach-R4": "#1f77b4",
    "Hyp-T3-Banach-R8": "#0b3c8c",
    "Hyp-T3-Eq-R4": "#ff7f0e",
    "Hyp-T3-Eq-R8": "#b34700",
    "Hyp-T3-Shift-Static": "#2ca02c",
    "Hyp-T3-Loop-R8": "#d62728",
    "Euc-FP32-Static": "#111111",
}
SHORT = {
    "Hyp-T3-Banach-R4": "Banach-R4",
    "Hyp-T3-Banach-R8": "Banach-R8",
    "Hyp-T3-Eq-R4": "Eq-R4",
    "Hyp-T3-Eq-R8": "Eq-R8",
    "Hyp-T3-Shift-Static": "Static",
    "Hyp-T3-Loop-R8": "Loop-R8 (run_01)",
    "Euc-FP32-Static": "Euc-FP32 d=64",
}


def _num(v: Any) -> float:
    if v is None:
        return float("nan")
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def _load(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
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
    """Media ponto a ponto das curvas de extrapolacao de varias execucoes."""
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
    run01 = _load(RUN01_JSON)
    r01_sum = run01.get("resumo_por_modelo_dim", [])

    models = NEW_MODELS + ["Hyp-T3-Shift-Static", "Hyp-T3-Loop-R8", "Euc-FP32-Static"]
    panels = [
        ("mAP_hard_mean", "mAP_hard_std", "mAP hierárquico (hard)"),
        ("distortion_val_hard_mean", "distortion_val_hard_std", "Distorção relativa (val)"),
        ("lca_mae_mean", "lca_mae_std", "MAE da profundidade do LCA"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(16.0, 4.8))
    for ax, (mk, sk, ylabel) in zip(axes, panels):
        labels, means, errs, cols = [], [], [], []
        matches: Dict[str, str] = {}
        for model in models:
            dim = 64 if model == "Euc-FP32-Static" else 32
            e = _find(summary, model, dim)
            src = "run_02"
            if e is None and model == "Hyp-T3-Loop-R8":
                e = _find(r01_sum, model, dim)
                src = "run_01"
            if e is None:
                e = _find(r01_sum, model, dim)
                src = "run_01"
            if e is None:
                continue
            v = _num(e.get(mk))
            s = _num(e.get(sk))
            if not math.isfinite(v):
                continue
            labels.append(f"{SHORT.get(model, model)}\n[{src}]")
            means.append(v)
            errs.append(s if math.isfinite(s) else 0.0)
            cols.append(COLORS.get(model, "gray"))
            if model == "Hyp-T3-Loop-R8":
                matches["loop"] = f"Loop-R8 run_01: {v:.3f}"
            if model == "Euc-FP32-Static":
                matches["euc"] = f"Euc-FP32: {v:.3f}"
        x = np.arange(len(labels))
        ax.bar(x, means, yerr=errs, capsize=3, color=cols, alpha=0.9)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=6.5)
        ax.set_ylabel(ylabel)
        ax.set_title(ylabel)
        ax.grid(True, axis="y", alpha=0.3)
        if "euc" in matches:
            ax.axhline(_num(_find(summary, "Euc-FP32-Static", 64).get(mk)), color="black", linestyle="--", linewidth=1.0, alpha=0.6)
        if "loop" in matches:
            ax.axhline(_num(_find(r01_sum, "Hyp-T3-Loop-R8", 32).get(mk)), color="#d62728", linestyle=":", linewidth=1.2, alpha=0.8)
        for xi, v in zip(x, means):
            ax.text(xi, v, f"{v:.2f}", ha="center", va="bottom", fontsize=6.5)
    fig.suptitle(
        "EXP-002 run_02 — Precisão iso-memória: Banach vs Eq vs baselines (d=32; Euc-FP32 d=64)",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 2
# ---------------------------------------------------------------------------


def plot_02(payload: Dict[str, Any], out_path: Path) -> None:
    post_runs = payload.get("post_runs") or payload.get("pos_treino", {}).get("execucoes", [])
    run01 = _load(RUN01_JSON)
    r01_post = run01.get("pos_treino", {}).get("execucoes", []) or []
    r01_loop = [r for r in r01_post if r.get("model") == "Hyp-T3-Loop-R8"]

    series_by_model: Dict[str, Dict[str, Any]] = {}
    for model in ("Hyp-T3-Banach-R8", "Hyp-T3-Eq-R8"):
        runs = [r for r in post_runs if r.get("model") == model]
        series_by_model[model] = {}
        for key in ("delta_l1_por_t", "norm_inf_por_t", "mAP_por_t", "distortion_por_t"):
            series_by_model[model][key] = _mean_curves(runs, key)
    if r01_loop:
        series_by_model["Hyp-T3-Loop-R8"] = {}
        for key in ("delta_l1_por_t", "norm_inf_por_t", "mAP_por_t", "distortion_por_t"):
            series_by_model["Hyp-T3-Loop-R8"][key] = _mean_curves(r01_loop, key)

    fig, axes = plt.subplots(2, 2, figsize=(14.0, 8.2))
    panels = [
        (axes[0][0], "delta_l1_por_t", r"$\|\Delta h_t\|_1$ (média dos nós)", True),
        (axes[0][1], "norm_inf_por_t", r"$\max_i |h_{t,i}|$", False),
        (axes[1][0], "mAP_por_t", "mAP hierárquico (hard)", False),
        (axes[1][1], "distortion_por_t", "Distorção relativa geodésica (val)", False),
    ]
    for ax, key, ylabel, logy in panels:
        for model, plots in series_by_model.items():
            c = plots.get(key)
            if c is None:
                continue
            t = np.array(c["t"], dtype=np.float64)
            mean = c["mean"]
            std = c["std"]
            col = COLORS.get(model, "gray")
            ls = "--" if model == "Hyp-T3-Loop-R8" else "-"
            ax.plot(t, mean, linestyle=ls, linewidth=1.9, color=col, label=SHORT.get(model, model))
            ax.fill_between(t, mean - std, mean + std, color=col, alpha=0.15)
        if key == "norm_inf_por_t":
            ax.axhline(4.0, color="black", linestyle=":", linewidth=1.2, label=r"$\Lambda=4$")
        if key == "mAP_por_t":
            ax.axvline(8, color="gray", linestyle=":", linewidth=1.1)
            ax.axvline(32, color="gray", linestyle="-.", linewidth=1.0)
        if key == "delta_l1_por_t":
            ax.set_xscale("log")
        ax.set_xlabel("Iteração t")
        ax.set_ylabel(ylabel)
        if logy:
            ax.set_yscale("log")
        ax.grid(True, alpha=0.3, which="both")
        ax.legend(fontsize=7.5)
    fig.suptitle(
        "EXP-002 run_02 — Extrapolação 16× (R=8→128): trajetórias de ||Δh_t||₁, ||h_t||∞, mAP e distorção",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 3
# ---------------------------------------------------------------------------


def plot_03(payload: Dict[str, Any], out_path: Path) -> None:
    post_runs = payload.get("post_runs") or payload.get("pos_treino", {}).get("execucoes", [])
    eps_list = [0.01, 0.03, 0.05, 0.10, 0.15]
    post_agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})

    fig, axes = plt.subplots(1, 2, figsize=(13.4, 4.9))
    # (a) trade-off: passos medios vs queda de mAP (ambos eixos relevantes)
    ax = axes[0]
    for model in ("Hyp-T3-Banach-R8", "Hyp-T3-Eq-R8"):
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
    ax.set_title("Trade-off economia vs. queda de mAP (parada corrigida τ₀=1.0)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5)

    # (b) passos por profundidade (raiz = profundidade 0)
    ax = axes[1]
    by_depth: Dict[str, Dict[str, Dict[str, float]]] = {}
    for r in post_runs:
        model = r.get("model")
        for eps_key, ad in r.get("parada_adaptativa", {}).items():
            for depth, v in ad.get("steps_by_depth", {}).items():
                slot = by_depth.setdefault(f"{model}|{eps_key}", {}).setdefault(
                    depth, {"sum": 0.0, "count": 0}
                )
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
        ls = "-" if model == "Hyp-T3-Banach-R8" else "--"
        ax.plot(xs, ys, marker="o", markersize=4, linestyle=ls, color=col, alpha=0.45 + 0.55 * (float(eps_key) / 0.15), label=f"{SHORT.get(model, model)} ε={eps_key}")
    ax.axhline(8.0, color="black", linestyle=":", linewidth=1.1, label="R=8 (sem parada)")
    ax.set_xlabel("Profundidade do nó na árvore (0 = raiz)")
    ax.set_ylabel("Passos médios executados")
    ax.set_title("Passos adaptativos por profundidade (raiz corrigida)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6, ncol=2)
    fig.suptitle("EXP-002 run_02 — Parada adaptativa corrigida (τ₀=1.0, sem singularidade na origem)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 4
# ---------------------------------------------------------------------------


def plot_04(payload: Dict[str, Any], out_path: Path) -> None:
    ood_lat = payload.get("ood_latencia", {})
    names = [n for n in ("Hyp-T3-Banach-R8", "Hyp-T3-Eq-R8", "Hyp-T3-Shift-Static", "Euc-FP32-Static") if n in ood_lat]
    fig, axes = plt.subplots(1, 3, figsize=(16.2, 4.9))

    # (a) AUROC OOD
    ax = axes[0]
    x = np.arange(len(names))
    w = 0.26
    cats = [("pooled", "pooled"), ("ood_noise", "noise"), ("ood_perm", "perm"), ("ood_contradict", "contradict")]
    # pooled separado + 3 tipos
    pooled = [_num(ood_lat[n]["ood"]["auc"]["pooled"]) for n in names]
    ax.bar(x - w, pooled, width=w, color="#1f77b4", label="pooled")
    for j, (k, lbl) in enumerate(cats[1:]):
        vals = [_num(ood_lat[n]["ood"]["auc"]["by_kind"].get(k)) for n in names]
        ax.bar(x + j * w, vals, width=w, color=["#2ca02c", "#ff7f0e", "#9467bd"][j], label=lbl)
    ax.axhline(0.85, color="black", linestyle="--", linewidth=1.1, label="limiar 0.85")
    ax.set_xticks(x + w)
    ax.set_xticklabels([SHORT.get(n, n) for n in names], fontsize=7)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("AUROC (ID vs OOD)")
    ax.set_title("AUROC de detecção OOD/alucinação")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=6.5, ncol=2)

    # (b) Risco-Cobertura (erro de ancestralidade)
    ax = axes[1]
    covs = ["1.0", "0.9", "0.8", "0.7"]
    xc = [float(c) for c in covs]
    for n in names:
        rc = ood_lat[n]["ood"]["risk_coverage"]
        errs = [_num(rc[c]["ancestry_error"]) for c in covs]
        ax.plot(xc, errs, marker="o", color=COLORS.get(n, "gray"), label=SHORT.get(n, n))
    ax.set_xlabel("Cobertura seletiva (fração retida)")
    ax.set_ylabel("Erro de ancestralidade")
    ax.set_title("Curva Risco-Cobertura (ancestralidade)")
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6.5)

    # (c) Latencia CPU (us/query)
    ax = axes[2]
    modes = ["static", "loop", "adaptive", "zero_delta"]
    mode_labels = {"static": "estático", "loop": "laço R=8", "adaptive": "adaptativa", "zero_delta": "zero-delta"}
    xm = np.arange(len(names))
    w2 = 0.2
    palette = {"static": "#7f7f7f", "loop": "#1f77b4", "adaptive": "#ff7f0e", "zero_delta": "#2ca02c"}
    for j, mode in enumerate(modes):
        vals = []
        for n in names:
            lat = ood_lat[n]["latency"]
            v = _num(lat[mode]["us_per_query"]) if mode in lat else float("nan")
            vals.append(v if math.isfinite(v) and v > 0 else 0.0)
        ax.bar(xm + (j - 1.5) * w2, vals, width=w2, color=palette[mode], label=mode_labels[mode])
    ax.set_yscale("log")
    ax.set_xticks(xm)
    ax.set_xticklabels([SHORT.get(n, n) for n in names], fontsize=7)
    ax.set_ylabel("Latência (µs/consulta, CPU 1 thread, log)")
    ax.set_title("Latência CPU por modo")
    ax.grid(True, axis="y", alpha=0.3, which="both")
    ax.legend(fontsize=6.5)
    fig.suptitle(
        "EXP-002 run_02 — Portão Anti-Alucinação (AUROC OOD, Risco-Cobertura) e Latência CPU",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera os 4 graficos da EXP-002 run_02")
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    args = parser.parse_args()
    run_dir = Path(args.run_dir).resolve()
    json_path = run_dir / "resultado_exp002_run_02.json"
    if not json_path.exists():
        raise FileNotFoundError(f"JSON nao encontrado: {json_path}")
    payload = _load(json_path)

    plot_01(payload, run_dir / "grafico_01_precisao_banach_vs_eq.png")
    plot_02(payload, run_dir / "grafico_02_extrapolacao_16x.png")
    plot_03(payload, run_dir / "grafico_03_parada_delta_corrigida.png")
    plot_04(payload, run_dir / "grafico_04_anti_alucinacao_e_latencia.png")
    print(f"4 graficos gerados em {run_dir}")


if __name__ == "__main__":
    main()
