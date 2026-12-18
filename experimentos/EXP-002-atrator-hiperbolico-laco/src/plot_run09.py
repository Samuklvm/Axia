"""Graficos comparativos da EXP-002 run_09 (AnisoCSD2-16 / AnisoShift-8)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .layers_run09 import (
    RUN09_MODELS,
    S5D10_A2,
    S5D12_AS,
    S7D12_A2,
    STATIC_V9,
)

EXP_DIR = Path(__file__).resolve().parents[1]
RUN08_JSON = EXP_DIR / "resultados" / "run_08" / "resultado_exp002_run_08.json"
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"

R08 = "Hyp-T3-SB5-Dual10-Iso16-R8"
R08S7 = "Hyp-T3-SB7-Dual12-Iso16-R8"
EUC = "Euc-FP32-Static"

COLORS = {
    S5D10_A2: "#1f77b4",
    S5D12_AS: "#17becf",
    S7D12_A2: "#0b3c8c",
    STATIC_V9: "#2ca02c",
    R08: "#9467bd",
    R08S7: "#8c564b",
    EUC: "#111111",
}
SHORT = {
    S5D10_A2: "SB5-Dual10-AnisoCSD2",
    S5D12_AS: "SB5-Dual12-AnisoShift",
    S7D12_A2: "SB7-Dual12-AnisoCSD2",
    STATIC_V9: "Static-v9",
    R08: "SB5-Dual10 v8 (run_08)",
    R08S7: "SB7-Dual12 v8 (run_08)",
    EUC: "Euc-FP32 d=64 (run_02)",
}


def _load(path: Path) -> Dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _find(summary: List[Dict[str, Any]], model: str, dim: int = 32) -> Dict[str, Any] | None:
    for e in summary or []:
        if e.get("model") == model and int(e.get("dim", 0)) == dim:
            return e
    return None


def _num(v: Any, default: float = float("nan")) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _agg_ood(oa: Dict[str, Any]) -> Dict[str, Any] | None:
    if not oa or "auc_ultrahard_mean" not in oa:
        return None
    rc = oa.get("risk_coverage_mean") or {}
    risk = {}
    for c in ("1.0", "0.9", "0.8", "0.7"):
        if c in rc:
            risk[c] = {
                "ancestry_error": _num((rc[c].get("ancestry_error") or {}).get("mean")),
                "lca_mae": _num((rc[c].get("lca_mae") or {}).get("mean")),
            }
    return {
        "auc_standard": _num(oa["auc_standard_mean"]["mean"]),
        "auc_hard": _num(oa["auc_hard_mean"]["mean"]),
        "auc_ultrahard": _num(oa["auc_ultrahard_mean"]["mean"]),
        "red_anc": _num(((oa.get("reduction_at_80_mean") or {}).get("ancestry_error_reduction") or {}).get("mean")),
        "base_err": _num((oa.get("base_ancestry_error") or {}).get("mean")),
        "risk": risk,
    }


def _run08_metrics(r08: Dict[str, Any] | None) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    if not r08:
        return out
    for name in (R08, R08S7):
        e = _find(r08.get("resumo_por_modelo_dim", []), name, 32)
        if e:
            out[name] = {
                "mAP": _num(e.get("mAP_hard_mean")), "mAP_std": _num(e.get("mAP_hard_std")),
                "dist": _num(e.get("distortion_val_hard_mean")), "dist_std": _num(e.get("distortion_val_hard_std")),
                "lca": _num(e.get("lca_mae_mean")), "lca_std": _num(e.get("lca_mae_std")),
            }
    return out


def plot_01(payload: Dict[str, Any], out_path: Path) -> None:
    r08 = _load(RUN08_JSON)
    m08 = _run08_metrics(r08)
    agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})
    panels = [
        ("mAP_hard_mean", "mAP_hard_std", "mAP hierárquico (hard)"),
        ("distortion_val_hard_mean", "distortion_val_hard_std", "Distorção relativa (val)"),
        ("lca_mae_mean", "lca_mae_std", "MAE da profundidade do LCA"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(17.5, 9.6))
    flat = list(axes[0]) + list(axes[1])
    summary = payload.get("resumo_por_modelo_dim", [])
    for ax, (mk, sk, yl) in zip(flat[:3], panels):
        labels, vals, errs, cols = [], [], [], []
        for model in RUN09_MODELS + [STATIC_V9]:
            e = _find(summary, model, 32)
            if not e:
                continue
            labels.append(SHORT[model]); vals.append(_num(e.get(mk))); errs.append(_num(e.get(sk)) if math.isfinite(_num(e.get(sk))) else 0.0)
            cols.append(COLORS[model])
        for name, blk in m08.items():
            key = {"mAP_hard_mean": "mAP", "distortion_val_hard_mean": "dist", "lca_mae_mean": "lca"}[mk]
            skey = {"mAP_hard_mean": "mAP_std", "distortion_val_hard_mean": "dist_std", "lca_mae_mean": "lca_std"}[mk]
            labels.append(SHORT[name]); vals.append(blk[key]); errs.append(blk[skey]); cols.append(COLORS[name])
        # Euc baseline from run_02 selected rows
        r02 = _load(RUN02_JSON)
        if r02:
            eus = [r for r in r02.get("resultados_selecionados", []) if r.get("model") == EUC and int(r.get("dim", 0)) == 64]
            keymap = {"mAP_hard_mean": "mAP_hard", "distortion_val_hard_mean": "distortion_val_hard", "lca_mae_mean": "lca_mae"}
            if eus:
                arr = np.asarray([float(r[keymap[mk]]) for r in eus], dtype=np.float64)
                labels.append(SHORT[EUC]); vals.append(float(arr.mean())); errs.append(float(arr.std(ddof=0))); cols.append(COLORS[EUC])
        x = np.arange(len(labels))
        ax.bar(x, vals, yerr=errs, capsize=3, color=cols, alpha=0.92)
        ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=6.0, rotation=18, ha="right")
        ax.set_ylabel(yl); ax.set_title(yl); ax.grid(True, axis="y", alpha=0.3)
        for xi, v in zip(x, vals):
            if math.isfinite(v):
                ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6.2)
    ax = flat[3]
    labels, vals, cols = [], [], []
    for model in RUN09_MODELS + [STATIC_V9]:
        o = _agg_ood(agg.get(model, {}).get("ood_agregado", {}))
        if o:
            labels.append(SHORT[model]); vals.append(o["base_err"]); cols.append(COLORS[model])
    if r08:
        for name in (R08, R08S7):
            o = _agg_ood(r08.get("pos_treino", {}).get("agregado_por_modelo", {}).get(name, {}).get("ood_agregado", {}))
            if o:
                labels.append(SHORT[name]); vals.append(o["base_err"]); cols.append(COLORS[name])
    if not labels:
        labels, vals, cols = ["n/d"], [0.0], ["gray"]
    x = np.arange(len(labels))
    ax.bar(x, vals, color=cols, alpha=0.92)
    ax.axhline(0.05, color="black", ls="--", lw=1.0)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=6.0, rotation=18, ha="right")
    ax.set_ylabel("Erro base de ancestralidade"); ax.set_title("Erro base de ancestralidade (alvo ≤0.05)")
    ax.grid(True, axis="y", alpha=0.3)
    for xi, v in zip(x, vals):
        if math.isfinite(v):
            ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6.2)
    fig.suptitle("EXP-002 run_09 — Precisão geométrica e variância (d=32; AnisoCSD2-16 / AnisoShift-8)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_02(payload: Dict[str, Any], out_path: Path) -> None:
    pools = [
        (model, payload.get("pos_treino", {}).get("execucoes", []))
        for model in RUN09_MODELS
    ]
    panels = [
        ("delta_l1_por_t", r"$\|\Delta h_t\|_1$", True),
        ("norm_inf_por_t", r"$\max_i |h_{t,i}|$", False),
        ("mAP_por_t", "mAP hierárquico (hard)", False),
        ("distortion_por_t", "Distorção relativa (val)", False),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 8.4))
    flat = list(axes[0]) + list(axes[1])
    for ax, (key, yl, logy) in zip(flat, panels):
        for model, pool in pools:
            runs = [r for r in pool if r.get("model") == model and r.get("extrapolacao")]
            if not runs:
                continue
            ts = runs[0]["extrapolacao"].get("ts")
            n_pts = len(ts) if ts else len(runs[0]["extrapolacao"]["delta_l1_por_t"])
            mat = []
            for r in runs:
                ex = r["extrapolacao"]
                if key == "delta_l1_por_t":
                    arr = ex["delta_l1_por_t"][:n_pts]
                    mat.append(arr)
                elif key == "norm_inf_por_t":
                    mat.append(ex["norm_inf_por_t"][:n_pts])
                else:
                    src = ex.get("mAP_por_t" if key == "mAP_por_t" else "distortion_por_t") or []
                    if not src:
                        continue
                    mat.append(src[:len(ts)] if ts else src)
            if not mat:
                continue
            arr = np.asarray(mat, dtype=np.float64)
            mean = arr.mean(axis=0); std = arr.std(axis=0)
            if key in ("mAP_por_t", "distortion_por_t") and ts:
                t = np.asarray(ts[:arr.shape[1]], dtype=np.float64)
                ax.plot(t, mean, "o-", lw=1.8, color=COLORS[model], label=SHORT[model])
            else:
                t = np.arange(1, arr.shape[1] + 1)
                ax.plot(t, mean, lw=1.8, color=COLORS[model], label=SHORT[model])
                ax.fill_between(t, mean - std, mean + std, color=COLORS[model], alpha=0.12)
        if key == "norm_inf_por_t":
            ax.axhline(4.0, color="black", ls=":", lw=1.1)
        if key == "delta_l1_por_t":
            ax.set_yscale("log")
        if key in ("delta_l1_por_t", "mAP_por_t", "distortion_por_t"):
            ax.set_xscale("log")
        ax.set_xlabel("Iteração t"); ax.set_ylabel(yl); ax.grid(True, alpha=0.3, which="both"); ax.legend(fontsize=6.5)
    fig.suptitle("EXP-002 run_09 — Extrapolação 16× (R=8→128): AnisoCSD2-16 / AnisoShift-8", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_03(payload: Dict[str, Any], out_path: Path) -> None:
    agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})
    fig, axes = plt.subplots(1, 3, figsize=(19.0, 5.4))
    # (a) savings vs mAP drop
    ax = axes[0]
    for model in RUN09_MODELS:
        col = COLORS[model]; par = agg.get(model, {}).get("parada_adaptativa_resumo", {})
        xs, ys = [], []
        for eps in (0.01, 0.03, 0.05, 0.10, 0.15):
            p = par.get(f"{eps:.2f}")
            if p:
                xs.append(_num(p["savings_fraction"]["mean"]) * 100); ys.append(_num(p["mAP_drop_vs_R8"]["mean"]))
        ax.plot(xs, ys, "o-", color=col, label=SHORT[model])
        cf = agg.get(model, {}).get("coord_freeze_resumo", {})
        xs2, ys2 = [], []
        for k, v in cf.items():
            if abs(v["eta"] - 0.03) < 1e-9:
                xs2.append(_num(v["savings_steps_fraction"]["mean"]) * 100); ys2.append(_num(v["mAP_drop_vs_R8"]["mean"]))
        if xs2:
            ax.plot(xs2, ys2, "s", color=col, alpha=0.55, label=f"{SHORT[model]} + CF η=.03")
    ax.axvline(30, color="gray", ls=":", lw=1.1); ax.axhline(0.015, color="gray", ls="--", lw=1.1)
    ax.set_xlabel("Economia de passos (%)"); ax.set_ylabel("Queda de mAP vs R=8")
    ax.set_title("Economia Δ + CoordFreeze"); ax.grid(True, alpha=0.3); ax.legend(fontsize=6)
    # (b) coordfreeze frozen/saved at eps=.10
    ax = axes[1]
    for model in RUN09_MODELS:
        col = COLORS[model]; cf = agg.get(model, {}).get("coord_freeze_resumo", {})
        etas, frz, saved = [], [], []
        for k, v in cf.items():
            if abs(v["eps"] - 0.10) < 1e-9:
                etas.append(v["eta"]); frz.append(_num(v["mean_frozen_fraction_final"]["mean"]) * 100)
                saved.append(_num(v["core_rows_saved_fraction"]["mean"]) * 100)
        idx = np.argsort(etas)
        ax.plot(np.asarray(etas)[idx], np.asarray(frz)[idx], "o-", color=col, label=f"{SHORT[model]} congelado")
        ax.plot(np.asarray(etas)[idx], np.asarray(saved)[idx], "s--", color=col, alpha=0.7, label=f"{SHORT[model]} linhas salvas")
    ax.set_xlabel("η"); ax.set_ylabel("% congelado / poupado (ε=0.10)")
    ax.set_title("Clockless CoordFreeze"); ax.grid(True, alpha=0.3); ax.legend(fontsize=5.5)
    # (c) adds/subs bars
    ax = axes[2]
    labels, values, cols = [], [], []
    for model in RUN09_MODELS:
        ops = agg.get(model, {}).get("ops_agregado", {}); col = COLORS[model]
        labels.append(f"{SHORT[model]}\nR=8"); values.append(_num(ops.get("adds_subs_R8_mean"))); cols.append(col)
        par = agg.get(model, {}).get("parada_adaptativa_resumo", {}); p15 = par.get("0.15", {})
        labels.append(f"{SHORT[model]}\nadapt ε=.15"); values.append(_num((p15.get("adds_subs_est_mean") or {}).get("mean"))); cols.append(col)
        cf = agg.get(model, {}).get("coord_freeze_resumo", {})
        v = cf.get("0.15|0.05") or {}
        labels.append(f"{SHORT[model]}\nfreeze .15/.05"); values.append(_num((v.get("adds_subs_effective_est") or {}).get("mean"))); cols.append(col)
    sv = agg.get(STATIC_V9, {}).get("ops_agregado", {})
    labels.append("Static-v9\nestático"); values.append(_num(sv.get("adds_subs_R8_mean"))); cols.append(COLORS[STATIC_V9])
    x = np.arange(len(labels))
    ax.bar(x, [v if math.isfinite(v) else 0 for v in values], color=cols, alpha=0.9)
    ax.axhline(_num(sv.get("adds_subs_R8_mean")), color="black", ls="--", lw=1.0)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=5.2, rotation=15, ha="right")
    ax.set_ylabel("ADDs/SUBs estimados por consulta"); ax.set_title("Corte de ADDs/SUBs (d=32)")
    ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle("EXP-002 run_09 — Parada Δ, CoordFreeze e operações por consulta", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_04(payload: Dict[str, Any], out_path: Path) -> None:
    agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})
    entries: Dict[str, Any] = {}
    for model in RUN09_MODELS + [STATIC_V9]:
        o = _agg_ood(agg.get(model, {}).get("ood_agregado", {}))
        if o:
            entries[model] = o
    r08 = _load(RUN08_JSON)
    if r08:
        for name in (R08, R08S7):
            o = _agg_ood(r08.get("pos_treino", {}).get("agregado_por_modelo", {}).get(name, {}).get("ood_agregado", {}))
            if o:
                entries[name] = o
    avail = [m for m in list(entries.keys())]
    fig, axes = plt.subplots(2, 2, figsize=(16.0, 9.2))
    ax = axes[0][0]
    x = np.arange(len(avail)); w = 0.38
    if avail:
        ax.bar(x - w / 2, [entries[m]["auc_standard"] for m in avail], width=w, label="OOD Padrão")
        ax.bar(x + w / 2, [entries[m]["auc_ultrahard"] for m in avail], width=w, label="OOD UltraHard")
        ax.set_xticks(x); ax.set_xticklabels([SHORT.get(m, m) for m in avail], fontsize=5.8, rotation=18, ha="right")
    ax.set_ylim(0, 1.05); ax.axhline(0.85, color="black", ls="--", lw=1.1)
    ax.set_ylabel("AUROC"); ax.set_title("AUROC OOD"); ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=6.5)
    ax = axes[0][1]
    if avail:
        ax.bar(x, [entries[m]["red_anc"] * 100 for m in avail], color=[COLORS.get(m, "gray") for m in avail], alpha=0.9)
        ax.axhline(45.0, color="black", ls="--", lw=1.1)
        ax.set_xticks(x); ax.set_xticklabels([SHORT.get(m, m) for m in avail], fontsize=5.8, rotation=18, ha="right")
        for xi, m in zip(x, avail):
            ax.text(xi, entries[m]["red_anc"] * 100, f"{entries[m]['red_anc']*100:.1f}%", ha="center", va="bottom", fontsize=6)
    ax.set_ylabel("Redução de erro ancestral a 80% (%)"); ax.set_title("Portão relacional (alvo ≥45%)")
    ax.grid(True, axis="y", alpha=0.3)
    # risk coverage anc error and lca
    for ax, key, yl in ((axes[1][0], "ancestry_error", "Erro de ancestralidade (80% risco-cobertura)"),
                        (axes[1][1], "lca_mae", "MAE LCA (80% risco-cobertura)")):
        covs = ["1.0", "0.9", "0.8", "0.7"]
        for m in avail:
            risk = entries[m]["risk"]
            vals = [risk.get(c, {}).get(key, float("nan")) for c in covs]
            ax.plot(range(len(covs)), vals, "o-", color=COLORS.get(m, "gray"), label=SHORT.get(m, m))
        ax.set_xticks(range(len(covs))); ax.set_xticklabels([f"cov {c}" for c in covs])
        ax.set_ylabel(yl); ax.set_title(yl); ax.grid(True, alpha=0.3); ax.legend(fontsize=5.5)
    fig.suptitle("EXP-002 run_09 — OOD-UltraHard, risco-cobertura e seletividade", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_05(payload: Dict[str, Any], out_path: Path) -> None:
    audit = payload.get("auditoria_estatistica") or {}
    boot = audit.get("bootstrap") or {}
    wil = audit.get("wilcoxon") or {}
    formal = audit.get("formal_analysis") or {}
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 8.8))
    # (a) bootstrap CI mAP
    models = [m for m in boot.keys() if boot[m].get("mAP_hard", {}).get("mean") is not None]
    ax = axes[0][0]
    if models:
        means = [boot[m]["mAP_hard"]["mean"] for m in models]
        los = [boot[m]["mAP_hard"]["mean"] - boot[m]["mAP_hard"]["ci_low"] for m in models]
        his = [boot[m]["mAP_hard"]["ci_high"] - boot[m]["mAP_hard"]["mean"] for m in models]
        x = np.arange(len(models))
        ax.bar(x, means, yerr=[los, his], capsize=4, color=[COLORS.get(m, "gray") for m in models], alpha=0.9)
        ax.axhline(0.91, color="black", ls="--", lw=1.1)
        ax.set_xticks(x); ax.set_xticklabels([SHORT.get(m, m) for m in models], fontsize=5.8, rotation=18, ha="right")
        for xi, v in zip(x, means):
            ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6)
    ax.set_ylabel("mAP (IC95% bootstrap 10k)"); ax.set_title("mAP — IC95% bootstrap"); ax.grid(True, axis="y", alpha=0.3)
    # (b) bootstrap CI dist
    ax = axes[0][1]
    models2 = [m for m in boot.keys() if boot[m].get("distortion_val_hard", {}).get("mean") is not None]
    if models2:
        means = [boot[m]["distortion_val_hard"]["mean"] for m in models2]
        los = [boot[m]["distortion_val_hard"]["mean"] - boot[m]["distortion_val_hard"]["ci_low"] for m in models2]
        his = [boot[m]["distortion_val_hard"]["ci_high"] - boot[m]["distortion_val_hard"]["mean"] for m in models2]
        x = np.arange(len(models2))
        ax.bar(x, means, yerr=[los, his], capsize=4, color=[COLORS.get(m, "gray") for m in models2], alpha=0.9)
        ax.axhline(0.23, color="black", ls="--", lw=1.1)
        ax.set_xticks(x); ax.set_xticklabels([SHORT.get(m, m) for m in models2], fontsize=5.8, rotation=18, ha="right")
        for xi, v in zip(x, means):
            ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6)
    ax.set_ylabel("Distorção (IC95% bootstrap 10k)"); ax.set_title("Distorção — IC95% bootstrap"); ax.grid(True, axis="y", alpha=0.3)
    # (c) paired Wilcoxon mAP diffs vs static/euc
    ax = axes[1][0]
    labels, vals, cols = [], [], []
    for model in RUN09_MODELS:
        for base, tag in ((f"vs_{STATIC_V9}", "vs Static"), ("vs_Euc-FP32-d64", "vs Euc")):
            blk = (wil.get(model) or {}).get(base, {}).get("mAP_hard", {})
            if blk.get("mean_diff") is not None:
                labels.append(f"{SHORT[model].split('-')[0]}\n{tag}\np={blk.get('p_value', float('nan')):.3g}" if blk.get('p_value') is not None else tag)
                vals.append(blk["mean_diff"]); cols.append(COLORS[model])
    if labels:
        x = np.arange(len(labels))
        ax.bar(x, vals, color=cols, alpha=0.9)
        ax.axhline(0, color="black", lw=1.0)
        ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=5.6)
    ax.set_ylabel("Δ mAP (modelo − baseline)"); ax.set_title("Wilcoxon pareado (n=12) — Δ mAP")
    ax.grid(True, axis="y", alpha=0.3)
    # (d) r_tilde e lambda_hat
    ax = axes[1][1]
    models3 = [m for m in formal.keys() if formal[m].get("r_tilde")]
    if models3:
        means = [formal[m]["r_tilde"]["mean"] for m in models3]
        stds = [formal[m]["r_tilde"]["std"] for m in models3]
        x = np.arange(len(models3))
        ax.bar(x, means, yerr=stds, capsize=4, color=[COLORS.get(m, "gray") for m in models3], alpha=0.85, label="r_tilde (média ± dp)")
        ax.axhspan(0.72, 0.96, color="#2ca02c", alpha=0.12, label="casca [0.72, 0.96]")
        ax.set_xticks(x); ax.set_xticklabels([SHORT.get(m, m) for m in models3], fontsize=5.8, rotation=18, ha="right")
        for xi, m in enumerate(models3):
            lam = (formal[m].get("lambda_hat_resumo") or {}).get("mean")
            if lam is not None:
                ax.text(xi, max(means[xi] + stds[xi] + 0.03, 0.15), f"λ̄={lam:.3f}", ha="center", fontsize=6)
    ax.set_ylabel("r_tilde"); ax.set_title("Análise formal: r_tilde e λ̂"); ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=6)
    fig.suptitle("EXP-002 run_09 — Auditoria estatística (bootstrap 10k, Wilcoxon pareado, r_tilde/λ̂)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)
