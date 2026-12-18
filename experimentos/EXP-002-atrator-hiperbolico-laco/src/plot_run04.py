"""Geracao dos 4 graficos obrigatorios da EXP-002 run_04.

Le resultados/run_04/resultado_exp002_run_04.json e, como referencia,
resultados/run_02 e run_03 (imutaveis).

Graficos:
1. grafico_01_precisao_e_variancia_run04.png
2. grafico_02_extrapolacao_16x_sparse_csd.png
3. grafico_03_parada_delta_e_ops.png
4. grafico_04_ood_ultrahard_e_risco_cobertura.png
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
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / "run_04"
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"
RUN03_JSON = EXP_DIR / "resultados" / "run_03" / "resultado_exp002_run_03.json"

S3 = "Hyp-T3-SparseBanach3-Sat-CSD-R8"
S7 = "Hyp-T3-SparseBanach7-Sat-CSD-R8"
SV4 = "Hyp-T3-Shift-Static-v4"
NLRAD = "Hyp-T3-Banach-NL-Rad-R8"
BAN = "Hyp-T3-Banach-R8"
STATIC = "Hyp-T3-Shift-Static"
EUC = "Euc-FP32-Static"

COLORS = {
    S3: "#1f77b4",
    S7: "#0b3c8c",
    SV4: "#2ca02c",
    NLRAD: "#ff7f0e",
    BAN: "#7f7f7f",
    STATIC: "#9467bd",
    EUC: "#111111",
}
SHORT = {
    S3: "SparseBanach3",
    S7: "SparseBanach7",
    SV4: "Static-v4",
    NLRAD: "NL-Rad (run_03)",
    BAN: "Banach-R8 (run_02)",
    STATIC: "Static (run_02)",
    EUC: "Euc-FP32 d=64",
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
        if ts_ref is None and key in ("mAP_por_t", "distortion_por_t") and "ts" in ex:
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


def _ood_entry(payload: Dict[str, Any], name: str) -> Optional[Dict[str, Any]]:
    agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {}).get(name)
    if agg is not None:
        oa = agg.get("ood_agregado")
        if not oa or "auc_standard_mean" not in oa:
            return None
        return {
            "auc_standard": _num(oa["auc_standard_mean"]["mean"]),
            "auc_hard": _num(oa["auc_hard_mean"]["mean"]),
            "auc_ultrahard": _num(oa.get("auc_ultrahard_mean", {}).get("mean")),
            "auc_by_kind": {k: _num(oa["auc_by_kind_mean"][k]["mean"]) for k in oa.get("auc_by_kind_mean", {})},
            "risk_coverage": {
                c: {
                    "ancestry_error": _num(oa["risk_coverage_mean"][c]["ancestry_error"]["mean"]),
                    "lca_mae": _num(oa["risk_coverage_mean"][c]["lca_mae"]["mean"]),
                }
                for c in ("1.0", "0.9", "0.8", "0.7")
            },
            "reduction_anc": _num(oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"]),
            "reduction_lca": _num(oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"]),
            "base_ancestry_error": _num(oa.get("base_ancestry_error", {}).get("mean")),
        }
    base = payload.get("ood_ultrahard_baselines", {}).get(name)
    if base is None:
        return None
    o = base["ood"]
    return {
        "auc_standard": _num(o.get("auc_standard")),
        "auc_hard": _num(o.get("auc_hard")),
        "auc_ultrahard": _num(o.get("auc_ultrahard")),
        "auc_by_kind": {k: _num(v) for k, v in o.get("auc_by_kind", {}).items()},
        "risk_coverage": {
            c: {
                "ancestry_error": _num(o["risk_coverage"][c]["ancestry_error"]),
                "lca_mae": _num(o["risk_coverage"][c]["lca_mae"]),
            }
            for c in ("1.0", "0.9", "0.8", "0.7")
        },
        "reduction_anc": _num(o["reduction_at_80"]["ancestry_error_reduction"]),
        "reduction_lca": _num(o["reduction_at_80"]["lca_mae_reduction"]),
        "base_ancestry_error": _num(o["risk_coverage"]["1.0"]["ancestry_error"]),
    }


# ---------------------------------------------------------------------------
# Grafico 1
# ---------------------------------------------------------------------------


def plot_01(payload: Dict[str, Any], out_path: Path) -> None:
    summary = payload.get("resumo_por_modelo_dim", [])
    run02 = _load(RUN02_JSON)
    run03 = _load(RUN03_JSON)
    r02_sum = run02.get("resumo_por_modelo_dim", [])
    r03_sum = run03.get("resumo_por_modelo_dim", [])

    series = [
        (S3, 32, summary, "run_04"),
        (S7, 32, summary, "run_04"),
        (SV4, 32, summary, "run_04"),
        (NLRAD, 32, r03_sum, "run_03"),
        (BAN, 32, r02_sum, "run_02"),
        (STATIC, 32, r02_sum, "run_02"),
        (EUC, 64, r02_sum, "run_02"),
    ]
    # Erro base de ancestralidade por modelo (portao relacional para run_04 e baseline reps)
    base_errs: Dict[str, float] = {}
    for name in (S3, S7, SV4):
        oa = payload.get("pos_treino", {}).get("agregado_por_modelo", {}).get(name, {}).get("ood_agregado", {})
        base_errs[name] = _num(oa.get("base_ancestry_error", {}).get("mean"))
    for name in (EUC, STATIC, BAN, NLRAD):
        b = payload.get("ood_ultrahard_baselines", {}).get(name)
        if b is not None:
            base_errs[name] = _num(b["ood"]["risk_coverage"]["1.0"]["ancestry_error"])
    # preserva erro base agregado da run_03 para NL-Rad se disponivel
    try:
        base_errs[NLRAD] = _num(
            run03["pos_treino"]["agregado_por_modelo"][NLRAD]["ood_agregado"]["base_ancestry_error"]["mean"]
        )
    except Exception:
        pass

    panels = [
        ("mAP_hard_mean", "mAP_hard_std", "mAP hierárquico (hard)"),
        ("distortion_val_hard_mean", "distortion_val_hard_std", "Distorção relativa (val)"),
        ("lca_mae_mean", "lca_mae_std", "MAE da profundidade do LCA"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.0))
    axes_flat = list(axes[0]) + list(axes[1])
    for ax, (mk, sk, ylabel) in zip(axes_flat[:3], panels):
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

    ax = axes_flat[3]
    labels, vals, cols = [], [], []
    for model, dim, src_list, tag in series:
        if model not in base_errs or not math.isfinite(base_errs[model]):
            continue
        labels.append(f"{SHORT.get(model, model)}\n[{tag}]")
        vals.append(base_errs[model])
        cols.append(COLORS.get(model, "gray"))
    x = np.arange(len(labels))
    ax.bar(x, vals, color=cols, alpha=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=6.5)
    ax.set_ylabel("Erro base de ancestralidade (100% cobertura)")
    ax.set_title("Erro base de ancestralidade (portão epistêmico)")
    ax.grid(True, axis="y", alpha=0.3)
    for xi, v in zip(x, vals):
        ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6.5)

    fig.suptitle(
        "EXP-002 run_04 — Precisão geométrica e variância entre seeds (d=32; Euc d=64)",
        fontsize=12,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 2
# ---------------------------------------------------------------------------


def plot_02(payload: Dict[str, Any], out_path: Path) -> None:
    post_runs = payload.get("pos_treino", {}).get("execucoes", []) or []
    run03 = _load(RUN03_JSON)
    r03_post = run03.get("pos_treino", {}).get("execucoes", []) or []

    series_models = [
        (S3, "run_04", post_runs),
        (S7, "run_04", post_runs),
        (NLRAD, "run_03", r03_post),
    ]
    data: Dict[str, Dict[str, Any]] = {}
    for model, tag, pool in series_models:
        runs = [r for r in pool if r.get("model") == model and r.get("extrapolacao") is not None]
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
    for ax, key, ylabel, logy in panels:
        for model, _tag, _pool in series_models:
            c = data[model].get(key)
            if c is None:
                continue
            t = np.array(c["t"], dtype=np.float64)
            mean = c["mean"]
            std = c["std"]
            col = COLORS.get(model, "gray")
            ls = "--" if model == NLRAD else "-"
            ax.plot(t, mean, linestyle=ls, linewidth=1.9, color=col, label=SHORT.get(model, model))
            ax.fill_between(t, mean - std, mean + std, color=col, alpha=0.15)
        if key == "norm_inf_por_t":
            ax.axhline(4.0, color="black", linestyle=":", linewidth=1.2, label=r"$\Lambda=4$")
        if key in ("mAP_por_t", "distortion_por_t", "delta_l1_por_t"):
            ax.set_xscale("log")
            if key in ("mAP_por_t", "distortion_por_t"):
                ax.axvline(8, color="gray", linestyle=":", linewidth=1.1)
                ax.axvline(32, color="gray", linestyle="-.", linewidth=1.0)
        if logy:
            ax.set_yscale("log")
        ax.set_xlabel("Iteração t")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3, which="both")
        ax.legend(fontsize=7.5)
    fig.suptitle(
        "EXP-002 run_04 — Extrapolação 16× (R=8→128): Sparse-CSD-Banach K=3/7 vs NL-Rad run_03",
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
    fig, axes = plt.subplots(1, 2, figsize=(15.0, 5.2))

    # (a) economia vs queda de mAP
    ax = axes[0]
    for model in (S3, S7):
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
    ax.set_title("Trade-off economia Δ vs. queda de mAP (τ₀=1.0)")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.5)

    # (b) ADDs/SUBs por consulta: R=8 cheio vs adaptativo (eps=0.10) vs estatico
    ax = axes[1]
    labels: List[str] = []
    values: List[float] = []
    cols: List[str] = []

    def _push(label: str, val: Any, col: str) -> None:
        v = _num(val)
        if math.isfinite(v):
            labels.append(label)
            values.append(v)
            cols.append(col)

    for model in (S3, S7):
        agg = post_agg.get(model, {})
        ops = agg.get("ops_agregado", {})
        col = COLORS.get(model, "gray")
        _push(f"{SHORT[model]}\nR=8", ops.get("adds_subs_R8_mean"), col)
        par = agg.get("parada_adaptativa_resumo", {})
        p10 = par.get("0.10", {})
        mean_add_eps = p10.get("adds_subs_est_mean", {}).get("mean") if p10 else None
        if mean_add_eps is None and post_runs:
            vals = [
                r["parada_adaptativa"]["0.10"].get("adds_subs_estimado_por_consulta")
                for r in post_runs
                if r.get("model") == model and "0.10" in r.get("parada_adaptativa", {})
            ]
            vals = [v for v in vals if v is not None]
            mean_add_eps = float(np.mean(vals)) if vals else None
        _push(f"{SHORT[model]}\nadapt ε=.10", mean_add_eps, col)

    sv4 = post_agg.get(SV4, {})
    sv4_ops = sv4.get("ops_agregado", {})
    _push("Static-v4\nestático", sv4_ops.get("adds_subs_R8_mean"), COLORS[SV4])

    baselines = payload.get("ood_ultrahard_baselines", {})
    for name, tag in ((STATIC, "Static run02"), (BAN, "Banach run02\nR=8"), (NLRAD, "NL-Rad run03\nR=8")):
        b = baselines.get(name)
        if not b:
            continue
        ops = b.get("ops", {})
        _push(tag, ops.get("adds_subs_R8"), COLORS.get(name, "gray"))

    x = np.arange(len(labels))
    ax.bar(x, values, color=cols, alpha=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=6.5)
    ax.set_ylabel("ADDs/SUBs estimados por consulta")
    ax.set_title("Corte de ADDs/SUBs: esparsidade Top-K + parada Δ")
    ax.grid(True, axis="y", alpha=0.3)
    for xi, v in zip(x, values):
        ax.text(xi, v, f"{v:.0f}", ha="center", va="bottom", fontsize=6.5)

    fig.suptitle(
        "EXP-002 run_04 — Parada adaptativa (τ₀=1.0) e economia de operações por consulta",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Grafico 4
# ---------------------------------------------------------------------------


def plot_04(payload: Dict[str, Any], out_path: Path) -> None:
    names = [S3, S7, SV4, NLRAD, BAN, STATIC, EUC]
    entries = {n: _ood_entry(payload, n) for n in names}
    available = [n for n in names if entries.get(n) is not None]
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.2))

    # (a) AUROC Padrao vs Hard vs UltraHard
    ax = axes[0][0]
    x = np.arange(len(available))
    w = 0.26
    std_v = [entries[n]["auc_standard"] for n in available]
    hard_v = [entries[n]["auc_hard"] for n in available]
    ultra_v = [entries[n]["auc_ultrahard"] for n in available]
    ax.bar(x - w, std_v, width=w, color="#1f77b4", label="OOD Padrão")
    ax.bar(x, hard_v, width=w, color="#ff7f0e", label="OOD Hard")
    ax.bar(x + w, ultra_v, width=w, color="#d62728", label="OOD-UltraHard")
    ax.axhline(0.85, color="black", linestyle="--", linewidth=1.1, label="limiar 0.85")
    ax.set_xticks(x)
    ax.set_xticklabels([SHORT.get(n, n) for n in available], fontsize=6.5)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("AUROC (ID vs OOD)")
    ax.set_title("AUROC OOD Padrão vs. Hard vs. UltraHard")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=6.5, ncol=2)

    # (b) UltraHard por tipo (subtle, chimera, cross_tree)
    ax = axes[0][1]
    kinds = [("ood_subtle_noise", "subtle"), ("ood_chimera_interp", "chimera"), ("ood_cross_tree", "cross")]
    w2 = 0.26
    for j, (k, lab) in enumerate(kinds):
        vals = [entries[n]["auc_by_kind"].get(k, float("nan")) for n in available]
        ax.bar(x + (j - 1) * w2, vals, width=w2, label=lab)
    ax.axhline(0.85, color="black", linestyle="--", linewidth=1.1)
    ax.set_xticks(x)
    ax.set_xticklabels([SHORT.get(n, n) for n in available], fontsize=6.5)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("AUROC por tipo OOD-UltraHard")
    ax.set_title("OOD-UltraHard por estresse (subtle / chimera / cross-tree)")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=6.5)

    # (c) risco-cobertura ancestralidade
    ax = axes[1][0]
    covs = ["1.0", "0.9", "0.8", "0.7"]
    xc = [float(c) for c in covs]
    for n in available:
        errs = [entries[n]["risk_coverage"][c]["ancestry_error"] for c in covs]
        ax.plot(
            xc, errs, marker="o", color=COLORS.get(n, "gray"),
            label=f"{SHORT.get(n, n)} (red80={entries[n]['reduction_anc']*100:.0f}%)",
        )
    ax.set_xlabel("Cobertura seletiva")
    ax.set_ylabel("Erro de ancestralidade")
    ax.set_title("Risco-Cobertura relacional — ancestralidade")
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6, ncol=1)

    # (d) risco-cobertura LCA
    ax = axes[1][1]
    for n in available:
        lcas = [entries[n]["risk_coverage"][c]["lca_mae"] for c in covs]
        ax.plot(xc, lcas, marker="s", color=COLORS.get(n, "gray"), label=SHORT.get(n, n))
    ax.set_xlabel("Cobertura seletiva")
    ax.set_ylabel("MAE LCA")
    ax.set_title("Risco-Cobertura relacional — MAE LCA")
    ax.invert_xaxis()
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=6, ncol=1)

    fig.suptitle(
        "EXP-002 run_04 — OOD-UltraHard (subtle/chimera/cross-tree) e Risco-Cobertura Relacional",
        fontsize=11,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera os 4 graficos da EXP-002 run_04")
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    args = parser.parse_args()
    run_dir = Path(args.run_dir).resolve()
    json_path = run_dir / "resultado_exp002_run_04.json"
    if not json_path.exists():
        raise FileNotFoundError(f"JSON nao encontrado: {json_path}")
    payload = _load(json_path)
    plot_01(payload, run_dir / "grafico_01_precisao_e_variancia_run04.png")
    plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_sparse_csd.png")
    plot_03(payload, run_dir / "grafico_03_parada_delta_e_ops.png")
    plot_04(payload, run_dir / "grafico_04_ood_ultrahard_e_risco_cobertura.png")
    print(f"4 graficos gerados em {run_dir}")


if __name__ == "__main__":
    main()
