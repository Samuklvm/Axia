"""4 graficos comparativos da EXP-002 run_08 (DualSparse + IsoCSD-16 v8 + p_i + CoordFreeze)."""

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
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / "run_08"
RUN02_JSON = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"
RUN03_JSON = EXP_DIR / "resultados" / "run_03" / "resultado_exp002_run_03.json"
RUN04_JSON = EXP_DIR / "resultados" / "run_04" / "resultado_exp002_run_04.json"
RUN05_JSON = EXP_DIR / "resultados" / "run_05" / "resultado_exp002_run_05.json"

S5 = "Hyp-T3-SB5-Dual10-Iso16-R8"
S5M = "Hyp-T3-SB5-Dual12-Iso16-R8"
S7 = "Hyp-T3-SB7-Dual12-Iso16-R8"
SV6 = "Hyp-T3-Shift-Static-v8"
R05S7 = "Hyp-T3-SparseBanach7-IsoCSD-R8"
R04S7 = "Hyp-T3-SparseBanach7-Sat-CSD-R8"
NLRAD = "Hyp-T3-Banach-NL-Rad-R8"
BAN = "Hyp-T3-Banach-R8"
STATIC = "Hyp-T3-Shift-Static"
EUC = "Euc-FP32-Static"

COLORS = {S5: "#1f77b4", S5M: "#17becf", S7: "#0b3c8c", SV6: "#2ca02c", R05S7: "#9467bd", R04S7: "#8c564b",
          NLRAD: "#ff7f0e", BAN: "#7f7f7f", STATIC: "#bcbd22", EUC: "#111111"}
SHORT = {S5: "SB5-Dual10", S5M: "SB5-Dual12", S7: "SB7-Dual12", SV6: "Static-v8", R05S7: "Sparse7-IsoCSD (run_05)",
         R04S7: "Sparse7 (run_04)", NLRAD: "NL-Rad (run_03)", BAN: "Banach-R8 (run_02)",
         STATIC: "Static (run_02)", EUC: "Euc-FP32 d=64"}


def _load(p: Path) -> Dict[str, Any]:
    return json.load(open(p, encoding="utf-8"))


def _num(v):
    try:
        return float(v) if v is not None else float("nan")
    except Exception:
        return float("nan")


def _find(entries, model, dim=None):
    for e in entries:
        if e.get("model") == model and (dim is None or int(e.get("dim", -1)) == int(dim)):
            return e
    return None


def _agg_ood(oa):
    if not oa or "auc_standard_mean" not in oa:
        return None
    return {
        "auc_standard": _num(oa["auc_standard_mean"]["mean"]),
        "auc_hard": _num(oa["auc_hard_mean"]["mean"]),
        "auc_ultrahard": _num(oa["auc_ultrahard_mean"]["mean"]),
        "auc_by_kind_mean": {k: _num(v["mean"]) for k, v in oa.get("auc_by_kind_mean", {}).items()},
        "risk": {c: {"ancestry_error": _num(oa["risk_coverage_mean"][c]["ancestry_error"]["mean"]),
                     "lca_mae": _num(oa["risk_coverage_mean"][c]["lca_mae"]["mean"])} for c in ("1.0", "0.9", "0.8", "0.7")},
        "red_anc": _num(oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"]),
    }


def _mean_curves(runs, key):
    ser, ts = [], None
    for r in runs:
        ex = r.get("extrapolacao")
        if not ex or key not in ex:
            continue
        ser.append([float(v) for v in ex[key]])
        if ts is None and "ts" in ex and key in ("mAP_por_t", "distortion_por_t"):
            ts = list(ex["ts"])
    if not ser:
        return None
    n = min(len(s) for s in ser)
    mat = np.array([s[:n] for s in ser], dtype=np.float64)
    t = ts[:n] if ts and len(ts) >= n else list(range(1, n + 1))
    return t, mat.mean(axis=0), mat.std(axis=0)


def plot_01(payload, out_path):
    r02, r03, r04, r05 = _load(RUN02_JSON), _load(RUN03_JSON), _load(RUN04_JSON), _load(RUN05_JSON)
    series = [
        (S5, 32, payload.get("resumo_por_modelo_dim", []), "run_08"),
        (S5M, 32, payload.get("resumo_por_modelo_dim", []), "run_08"),
        (S7, 32, payload.get("resumo_por_modelo_dim", []), "run_08"),
        (SV6, 32, payload.get("resumo_por_modelo_dim", []), "run_08"),
        (R05S7, 32, r05.get("resumo_por_modelo_dim", []), "run_05"),
        (R04S7, 32, r04.get("resumo_por_modelo_dim", []), "run_04"),
        (NLRAD, 32, r03.get("resumo_por_modelo_dim", []), "run_03"),
        (BAN, 32, r02.get("resumo_por_modelo_dim", []), "run_02"),
        (STATIC, 32, r02.get("resumo_por_modelo_dim", []), "run_02"),
        (EUC, 64, r02.get("resumo_por_modelo_dim", []), "run_02"),
    ]
    base_err = {}
    for name in (S5, S5M, S7, SV6):
        oa = payload.get("pos_treino", {}).get("agregado_por_modelo", {}).get(name, {}).get("ood_agregado", {})
        base_err[name] = _num((oa.get("base_ancestry_error") or {}).get("mean"))
    for name, ref in ((R05S7, r05), (R04S7, r04)):
        oa = ref.get("pos_treino", {}).get("agregado_por_modelo", {}).get(name, {}).get("ood_agregado", {})
        base_err[name] = _num((oa.get("base_ancestry_error") or {}).get("mean"))
    for name in (EUC, STATIC, BAN, NLRAD):
        b = r04.get("ood_ultrahard_baselines", {}).get(name)
        if b:
            base_err[name] = _num(b["ood"]["risk_coverage"]["1.0"]["ancestry_error"])
    panels = [("mAP_hard_mean", "mAP_hard_std", "mAP hierárquico (hard)"),
              ("distortion_val_hard_mean", "distortion_val_hard_std", "Distorção relativa (val)"),
              ("lca_mae_mean", "lca_mae_std", "MAE da profundidade do LCA")]
    fig, axes = plt.subplots(2, 2, figsize=(17.0, 9.4))
    flat = list(axes[0]) + list(axes[1])
    for ax, (mk, sk, yl) in zip(flat[:3], panels):
        labels, means, errs, cols = [], [], [], []
        for model, dim, src, tag in series:
            e = _find(src, model, dim)
            if not e or not math.isfinite(_num(e.get(mk))):
                continue
            labels.append(f"{SHORT.get(model, model)}\n[{tag}]")
            means.append(_num(e.get(mk))); errs.append(_num(e.get(sk)) if math.isfinite(_num(e.get(sk))) else 0.0)
            cols.append(COLORS.get(model, "gray"))
        x = np.arange(len(labels))
        ax.bar(x, means, yerr=errs, capsize=3, color=cols, alpha=0.9)
        ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=5.6)
        ax.set_ylabel(yl); ax.set_title(yl); ax.grid(True, axis="y", alpha=0.3)
        for xi, v in zip(x, means):
            ax.text(xi, v, f"{v:.2f}", ha="center", va="bottom", fontsize=6)
    ax = flat[3]
    labels, vals, cols = [], [], []
    for model, dim, src, tag in series:
        if model in base_err and math.isfinite(base_err[model]):
            labels.append(f"{SHORT.get(model, model)}\n[{tag}]"); vals.append(base_err[model]); cols.append(COLORS.get(model, "gray"))
    x = np.arange(len(labels)); ax.bar(x, vals, color=cols, alpha=0.9)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=5.6)
    ax.set_ylabel("Erro base de ancestralidade"); ax.set_title("Erro base de ancestralidade"); ax.grid(True, axis="y", alpha=0.3)
    for xi, v in zip(x, vals):
        ax.text(xi, v, f"{v:.3f}", ha="center", va="bottom", fontsize=6)
    fig.suptitle("EXP-002 run_08 — Precisão geométrica e variância (d=32; IsoCSD-16 v8 + DualSparse)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_02(payload, out_path):
    r03, r04, r05 = _load(RUN03_JSON), _load(RUN04_JSON), _load(RUN05_JSON)
    pools = [
        (S5, payload.get("pos_treino", {}).get("execucoes", [])),
        (S5M, payload.get("pos_treino", {}).get("execucoes", [])),
        (S7, payload.get("pos_treino", {}).get("execucoes", [])),
        (R05S7, r05.get("pos_treino", {}).get("execucoes", [])),
        (R04S7, r04.get("pos_treino", {}).get("execucoes", [])),
        (NLRAD, r03.get("pos_treino", {}).get("execucoes", [])),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(14.0, 8.2))
    panels = [(axes[0][0], "delta_l1_por_t", r"$\|\Delta h_t\|_1$", True),
              (axes[0][1], "norm_inf_por_t", r"$\max_i |h_{t,i}|$", False),
              (axes[1][0], "mAP_por_t", "mAP hierárquico (hard)", False),
              (axes[1][1], "distortion_por_t", "Distorção relativa (val)", False)]
    for ax, key, yl, logy in panels:
        for model, pool in pools:
            runs = [r for r in pool if r.get("model") == model and r.get("extrapolacao")]
            c = _mean_curves(runs, key)
            if c is None:
                continue
            t, mean, std = c
            col = COLORS.get(model, "gray")
            ls = "--" if model in (R05S7, R04S7, NLRAD) else "-"
            ax.plot(t, mean, linestyle=ls, lw=1.8, color=col, label=SHORT.get(model, model))
            ax.fill_between(t, mean - std, mean + std, color=col, alpha=0.12)
        if key == "norm_inf_por_t":
            ax.axhline(4.0, color="black", ls=":", lw=1.1)
        if key in ("delta_l1_por_t", "mAP_por_t", "distortion_por_t"):
            ax.set_xscale("log")
        if logy:
            ax.set_yscale("log")
        ax.set_xlabel("Iteração t"); ax.set_ylabel(yl); ax.grid(True, alpha=0.3, which="both"); ax.legend(fontsize=6)
    fig.suptitle("EXP-002 run_08 — Extrapolação 16× (R=8→128): DualSparse-Iso16 v8", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_03(payload, out_path):
    agg = payload.get("pos_treino", {}).get("agregado_por_modelo", {})
    fig, axes = plt.subplots(1, 3, figsize=(18.5, 5.2))
    # (a) savings vs mAP drop adaptive + coordfreeze
    ax = axes[0]
    for model in (S5, S5M, S7):
        col = COLORS[model]; par = agg.get(model, {}).get("parada_adaptativa_resumo", {})
        xs, ys = [], []
        for eps in (0.01, 0.03, 0.05, 0.10, 0.15):
            p = par.get(f"{eps:.2f}")
            if p:
                xs.append(_num(p["savings_fraction"]["mean"]) * 100); ys.append(_num(p["mAP_drop_vs_R8"]["mean"]))
                ax.annotate(f"ε={eps:.2f}", (xs[-1], ys[-1]), textcoords="offset points", xytext=(3, 3), fontsize=6, color=col)
        ax.plot(xs, ys, "o-", color=col, label=SHORT[model])
        cf = agg.get(model, {}).get("coord_freeze_resumo", {})
        # pontos eta=0.03
        xs2, ys2 = [], []
        for k, v in cf.items():
            if abs(v["eta"] - 0.03) < 1e-9:
                xs2.append(_num(v["savings_steps_fraction"]["mean"]) * 100); ys2.append(_num(v["mAP_drop_vs_R8"]["mean"]))
        if xs2:
            ax.plot(xs2, ys2, "s", color=col, alpha=0.55, label=f"{SHORT[model]} + CoordFreeze η=.03")
    ax.axvline(30, color="gray", ls=":", lw=1.1); ax.axhline(0.015, color="gray", ls="--", lw=1.1)
    ax.set_xlabel("Economia de passos (%)"); ax.set_ylabel("Queda de mAP vs R=8"); ax.set_title("Economia Δ + CoordFreeze"); ax.grid(True, alpha=0.3); ax.legend(fontsize=6)
    # (b) coordfreeze frozen fraction / rows saved for eta 0.01,0.03,0.05 at eps=0.10
    ax = axes[1]
    for model in (S5, S5M, S7):
        col = COLORS[model]; cf = agg.get(model, {}).get("coord_freeze_resumo", {})
        etas, frz, saved = [], [], []
        for k, v in cf.items():
            if abs(v["eps"] - 0.10) < 1e-9:
                etas.append(v["eta"]); frz.append(_num(v["mean_frozen_fraction_final"]["mean"]) * 100); saved.append(_num(v["core_rows_saved_fraction"]["mean"]) * 100)
        ax.plot(etas, frz, "o-", color=col, label=f"{SHORT[model]} coords congeladas")
        ax.plot(etas, saved, "s--", color=col, alpha=0.7, label=f"{SHORT[model]} linhas poupadas")
    ax.set_xlabel("η (limiar por coordenada)"); ax.set_ylabel("% congelado / poupado (ε=0.10)"); ax.set_title("Clockless CoordFreeze"); ax.grid(True, alpha=0.3); ax.legend(fontsize=6)
    # (c) ADDs/SUBs bars
    ax = axes[2]
    labels, values, cols = [], [], []
    r04 = _load(RUN04_JSON)
    r05 = _load(RUN05_JSON)
    for model in (S5, S5M, S7):
        ops = agg.get(model, {}).get("ops_agregado", {}); col = COLORS[model]
        labels.append(f"{SHORT[model]}\nR=8"); values.append(_num(ops.get("adds_subs_R8_mean"))); cols.append(col)
        par = agg.get(model, {}).get("parada_adaptativa_resumo", {}); p10 = par.get("0.10", {})
        labels.append(f"{SHORT[model]}\nadapt ε=.10"); values.append(_num((p10.get("adds_subs_est_mean") or {}).get("mean"))); cols.append(col)
        cf = agg.get(model, {}).get("coord_freeze_resumo", {})
        v = cf.get("0.10|0.03")
        labels.append(f"{SHORT[model]}\nfreeze .10/.03"); values.append(_num((v.get("adds_subs_effective_est") or {}).get("mean"))); cols.append(col)
    sv = agg.get(SV6, {}).get("ops_agregado", {})
    labels.append("Static-v8\nestático"); values.append(_num(sv.get("adds_subs_R8_mean"))); cols.append(COLORS[SV6])
    for name, tag in ((BAN, "Banach run02\nR=8"), (NLRAD, "NL-Rad run03\nR=8")):
        b = r04.get("ood_ultrahard_baselines", {}).get(name)
        if b:
            labels.append(tag); values.append(_num(b["ops"].get("adds_subs_R8"))); cols.append(COLORS.get(name, "gray"))
    x = np.arange(len(labels))
    ax.bar(x, [v if math.isfinite(v) else 0 for v in values], color=cols, alpha=0.9)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=5.6)
    ax.set_ylabel("ADDs/SUBs estimados por consulta"); ax.set_title("Corte de ADDs/SUBs (d=32)"); ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle("EXP-002 run_08 — Parada Δ, CoordFreeze e operações por consulta", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def plot_04(payload, out_path):
    r04, r05 = _load(RUN04_JSON), _load(RUN05_JSON)
    names = [S5, S5M, S7, SV6, R05S7, R04S7, NLRAD, BAN, STATIC, EUC]
    entries = {}
    for n in (S5, S5M, S7, SV6):
        entries[n] = _agg_ood(payload.get("pos_treino", {}).get("agregado_por_modelo", {}).get(n, {}).get("ood_agregado", {}))
    for n in (R05S7,):
        entries[n] = _agg_ood(r05.get("pos_treino", {}).get("agregado_por_modelo", {}).get(n, {}).get("ood_agregado", {}))
    entries[R04S7] = _agg_ood(r04.get("pos_treino", {}).get("agregado_por_modelo", {}).get(R04S7, {}).get("ood_agregado", {}))
    for n in (NLRAD, BAN, STATIC, EUC):
        b = r04.get("ood_ultrahard_baselines", {}).get(n)
        if b:
            o = b["ood"]
            entries[n] = {"auc_standard": _num(o.get("auc_standard")), "auc_hard": _num(o.get("auc_hard")), "auc_ultrahard": _num(o.get("auc_ultrahard")),
                          "auc_by_kind_mean": {}, "risk": {c: {"ancestry_error": _num(o["risk_coverage"][c]["ancestry_error"]), "lca_mae": _num(o["risk_coverage"][c]["lca_mae"])} for c in ("1.0", "0.9", "0.8", "0.7")},
                          "red_anc": _num(o["reduction_at_80"]["ancestry_error_reduction"])}
    avail = [n for n in names if entries.get(n) is not None]
    fig, axes = plt.subplots(2, 2, figsize=(16.0, 9.2))
    ax = axes[0][0]; x = np.arange(len(avail)); w = 0.26
    ax.bar(x - w, [entries[n]["auc_standard"] for n in avail], width=w, label="OOD Padrão")
    ax.bar(x, [entries[n]["auc_hard"] for n in avail], width=w, label="OOD Hard")
    ax.bar(x + w, [entries[n]["auc_ultrahard"] for n in avail], width=w, label="OOD-UltraHard")
    ax.axhline(0.85, color="black", ls="--", lw=1.1); ax.set_xticks(x); ax.set_xticklabels([SHORT.get(n, n) for n in avail], fontsize=5.6); ax.set_ylim(0, 1.05)
    ax.set_title("AUROC OOD Padrão / Hard / UltraHard"); ax.grid(True, axis="y", alpha=0.3); ax.legend(fontsize=6)
    ax = axes[0][1]; cov = ["1.0", "0.9", "0.8", "0.7"]; xc = [float(c) for c in cov]
    for n in avail:
        ax.plot(xc, [entries[n]["risk"][c]["ancestry_error"] for c in cov], "o-", color=COLORS.get(n, "gray"), label=f"{SHORT.get(n, n)} (red80={entries[n]['red_anc']*100:.0f}%)")
    ax.invert_xaxis(); ax.set_xlabel("Cobertura"); ax.set_ylabel("Erro de ancestralidade"); ax.set_title("Risco-Cobertura relacional — ancestralidade"); ax.grid(True, alpha=0.3); ax.legend(fontsize=5.5)
    ax = axes[1][0]
    for n in avail:
        ax.plot(xc, [entries[n]["risk"][c]["lca_mae"] for c in cov], "s-", color=COLORS.get(n, "gray"), label=SHORT.get(n, n))
    ax.invert_xaxis(); ax.set_xlabel("Cobertura"); ax.set_ylabel("MAE LCA"); ax.set_title("Risco-Cobertura relacional — MAE LCA"); ax.grid(True, alpha=0.3); ax.legend(fontsize=5.6)
    ax = axes[1][1]
    oa = payload.get("pos_treino", {}).get("agregado_por_modelo", {}).get(S7, {}).get("ood_agregado", {})
    kinds = ["ood_subtle_noise", "ood_chimera_interp", "ood_cross_tree", "ood_near_manifold"]
    if oa and "auc_by_kind_mean" in oa:
        labels = ["subtle", "chimera", "cross", "near"]
        vals = [oa["auc_by_kind_mean"].get(k, {}).get("mean", float("nan")) for k in kinds]
        xx = np.arange(len(labels)); ax.bar(xx, vals, color=COLORS[S7], alpha=0.9); ax.set_xticks(xx); ax.set_xticklabels(labels); ax.set_ylim(0, 1.05); ax.axhline(0.85, color="black", ls="--", lw=1.1)
    ax.set_title("OOD-UltraHard por tipo — SB7-Iso16"); ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle("EXP-002 run_08 — OOD-UltraHard e Risco-Cobertura Relacional", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(out_path, dpi=160); plt.close(fig)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run-dir", default=str(DEFAULT_RUN_DIR)); args = ap.parse_args()
    rd = Path(args.run_dir).resolve(); payload = _load(rd / "resultado_exp002_run_08.json")
    plot_01(payload, rd / "grafico_01_precisao_e_variancia_run08.png")
    plot_02(payload, rd / "grafico_02_extrapolacao_16x_dualsparse.png")
    plot_03(payload, rd / "grafico_03_parada_coordfreeze_ops_run08.png")
    plot_04(payload, rd / "grafico_04_ood_ultrahard_risco_run08.png")
    print("4 graficos gerados em", rd)


if __name__ == "__main__":
    main()
