"""Orquestrador da run_09 do EXP-002 (DualSparse + AnisoCSD2-16/AnisoShift-8 + p_i + CoordFreeze)."""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import hashlib
import json
import math
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
from scipy.stats import wilcoxon

from .exp001_bridge import build_pair_splits, generate_all_trees
from .layers_run09 import (
    S5D10_A2 as S5,
    S5D12_AS,
    S7D12_A2 as S7,
    STATIC_V9,
    HypT3DualSparseAnisoModel,
    audit_dualsparse_aniso_ops_and_memory,
)
from .ood_ultrahard_run04 import ALL_OOD_KINDS, evaluate_anti_alucination_ultrahard
from .post_run09 import COORD_FREEZE_ETAS, post_training_evaluate_run09
from .run_experiment_exp002 import (
    _find_summary, _sanitize_json, _run_pool, _utc_now, _write_csv,
)
from .run_experiment_exp002_run02 import benchmark_latency
from .run_experiment_exp002_run04 import _aggregate_ood, _aggregate_ops, _stat_block
from .train_exp002 import configure_deterministic_torch
from .train_run02 import RUN02_EPS_STOP
from .train_run09 import (
    LAMBDA_ANC_09, LAMBDA_DIST_09, LAMBDA_EQ_09, LAMBDA_GROMOV_09,
    LAMBDA_RAD_09, LAMBDA_RAD_ANC_09, LAMBDA_ROOT_09, RAD_ANC_MARGIN_09,
    RADIAL_FLOOR_09, RADIAL_CEIL_09, RUN09_LR, RUN09_MODELS as NEW_MODELS,
    train_and_evaluate_single_run09,
)
import src.run_experiment_exp002 as base

RUN = "run_09"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
ALL_TREES = list(TREES)
DIMS_HYP = [32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
ALL_MODELS = list(NEW_MODELS) + [STATIC_V9]
POST_MODELS = list(NEW_MODELS) + [STATIC_V9]
EPS_VALUES = list(RUN02_EPS_STOP)
EXTRAP_ITERS = 128
DEFAULT_STEPS = 600
STATIC_DIM = 32

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP001_DIR = REPO_ROOT / "experimentos" / "EXP-001-tropical-ternario-hiperbolico"
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN
RUN04_JSON_PATH = EXP_DIR / "resultados" / "run_04" / "resultado_exp002_run_04.json"
RUN05_JSON_PATH = EXP_DIR / "resultados" / "run_05" / "resultado_exp002_run_05.json"
RUN09_JSON_PATH = EXP_DIR / "resultados" / "run_09" / "resultado_exp002_run_09.json"
EXP002B_DIR = REPO_ROOT / "experimentos" / "EXP-002b-mundo-real-ast-dag"
EXP002C_DIR = REPO_ROOT / "experimentos" / "EXP-002c-microkernel-nativo"


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _prev_results_snapshot() -> Dict[str, str]:
    out: Dict[str, str] = {}
    for root in (EXP001_DIR / "resultados", EXP_DIR / "resultados", EXP002B_DIR / "resultados", EXP002C_DIR / "resultados"):
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            if "/resultados/run_09/" in rel or rel.endswith("/resultados/run_09"):
                continue
            out[rel] = _sha256_file(p)
    return out


def build_train_tasks() -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in NEW_MODELS + [STATIC_V9]:
        for tree in TREES:
            for c in CURVATURES:
                for seed in SEEDS:
                    tasks.append({"model": model, "tree": tree, "dim": STATIC_DIM, "c": float(c), "seed": int(seed)})
    return tasks


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    tree = _gen()[cfg["tree"]]
    row = train_and_evaluate_single_run09(
        model_name=cfg["model"], tree=tree, hidden_dim=int(cfg["dim"]), c=float(cfg["c"]),
        seed=int(cfg["seed"]), steps=DEFAULT_STEPS, lr=RUN09_LR,
        lambda_dist=LAMBDA_DIST_09, lambda_anc=LAMBDA_ANC_09,
        lambda_rad_anc=LAMBDA_RAD_ANC_09, m_rad=RAD_ANC_MARGIN_09,
        lambda_gromov=LAMBDA_GROMOV_09, lambda_root=LAMBDA_ROOT_09,
        lambda_rad=LAMBDA_RAD_09, lambda_eq=LAMBDA_EQ_09,
    )
    row["origem"] = "treinado_exp002_run_09"
    return row


def _bench_coordfreeze(model: Any, x: torch.Tensor, eps: float = 0.10, eta: float = 0.03, n_repeat: int = 3) -> Dict[str, float]:
    torch.set_num_threads(1)
    B = x.shape[0]
    model.eval()
    best = float("inf")
    with torch.no_grad():
        for _ in range(n_repeat):
            t0 = time.perf_counter()
            model.infer_adaptive_coord_freeze(x, eps=eps, eta=eta, max_steps=8)
            best = min(best, (time.perf_counter() - t0) / B * 1e6)
    return {"us_per_query": float(best)}


def _run_post_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    trees = _gen()
    tree = trees[cfg["tree"]]
    row, model = train_and_evaluate_single_run09(
        model_name=cfg["model"], tree=tree, hidden_dim=int(cfg["dim"]), c=float(cfg["c"]),
        seed=int(cfg["seed"]), steps=DEFAULT_STEPS, lr=RUN09_LR,
        lambda_dist=LAMBDA_DIST_09, lambda_anc=LAMBDA_ANC_09,
        lambda_rad_anc=LAMBDA_RAD_ANC_09, m_rad=RAD_ANC_MARGIN_09,
        lambda_gromov=LAMBDA_GROMOV_09, lambda_root=LAMBDA_ROOT_09,
        lambda_rad=LAMBDA_RAD_09, lambda_eq=LAMBDA_EQ_09, return_model=True,
    )
    post = post_training_evaluate_run09(
        model=model, tree=tree, seed=int(cfg["seed"]), eps_values=EPS_VALUES, extrap_iters=EXTRAP_ITERS
    )
    post["model"] = cfg["model"]; post["tree"] = cfg["tree"]; post["dim"] = int(cfg["dim"])
    post["c"] = float(cfg["c"]); post["seed"] = int(cfg["seed"])
    post["validacao_reprodutividade"] = {
        "mAP_diff": abs(float(post["R8_referencia"]["mAP_hard"]) - float(row["mAP_hard"])),
        "distortion_diff": abs(float(post["R8_referencia"]["distortion_val_hard"]) - float(row["distortion_val_hard"])),
    }
    splits = build_pair_splits(tree, seed=int(cfg["seed"]), val_ratio=0.20)
    other_tree = trees[ALL_TREES[(ALL_TREES.index(tree.name) + 1) % len(ALL_TREES)]]
    is_loop = isinstance(model, HypT3DualSparseAnisoModel)
    post["ood"] = evaluate_anti_alucination_ultrahard(
        model=model, tree=tree, splits=splits, seed=int(cfg["seed"]),
        R=8 if is_loop else 1, other_tree=other_tree, n_per_type=64,
    )
    x_lat = tree.features[:256]
    if is_loop:
        post["latency"] = {
            "loop": benchmark_latency(model, x_lat, "loop"),
            "adaptive": benchmark_latency(model, x_lat, "adaptive"),
            "zero_delta": benchmark_latency(model, x_lat, "zero_delta"),
            "coord_freeze": _bench_coordfreeze(model, x_lat, eps=0.10, eta=0.03),
        }
    else:
        post["latency"] = {"static": benchmark_latency(model, x_lat, "static")}
    return post


def build_post_tasks(selection_lookup: Dict[Any, Dict[str, Any]]) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in NEW_MODELS:
        for tree in TREES:
            rec = selection_lookup[(model, tree, 32)]
            for seed in SEEDS:
                tasks.append({"model": model, "tree": tree, "dim": 32, "c": float(rec["c_star_J"]), "seed": int(seed)})
    for tree in TREES:
        rec = selection_lookup[(STATIC_V9, tree, 32)]
        for seed in SEEDS:
            tasks.append({"model": STATIC_V9, "tree": tree, "dim": 32, "c": float(rec["c_star_J"]), "seed": int(seed)})
    return tasks


def _aggregate_parada(entries: List[Dict[str, Any]], n: int) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for eps in EPS_VALUES:
        key = f"{eps:.2f}"
        ents = [e[key] for e in entries]
        out[key] = {
            "eps": float(eps), "n_execucoes": n,
            "mean_steps": _stat_block([float(e["mean_steps"]) for e in ents]),
            "savings_fraction": _stat_block([float(e["savings_fraction"]) for e in ents]),
            "mAP_hard": _stat_block([float(e["mAP_hard"]) for e in ents]),
            "mAP_drop_vs_R8": _stat_block([float(e["mAP_drop_vs_R8"]) for e in ents]),
            "passos_profundidade_zero": _stat_block([float(e["passos_profundidade_zero"]) for e in ents]),
            "n_passam": int(sum(1 for e in ents if float(e["savings_fraction"]) >= 0.30 - 1e-12 and float(e["mAP_drop_vs_R8"]) <= 0.015 + 1e-12)),
            "adds_subs_est_mean": _stat_block([float(e["adds_subs_estimado_por_consulta"]) for e in ents]),
            "shifts_est_mean": _stat_block([float(e["shifts_estimado_por_consulta"]) for e in ents]),
        }
    return out


def aggregate_post_runs(post_runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_model: Dict[str, Any] = {}
    for model in ALL_MODELS:
        subset = [r for r in post_runs if r["model"] == model]
        if not subset:
            continue
        n = len(subset)
        is_loop = bool(subset[0].get("is_loop", True))
        ood_agg = _aggregate_ood([r["ood"] for r in subset if "ood" in r])
        ops_agg = _aggregate_ops([r["ops"] for r in subset if "ops" in r])
        lat_agg: Dict[str, Any] = {}
        for mode in (("loop", "adaptive", "zero_delta", "coord_freeze") if is_loop else ("static",)):
            vals = [float(r["latency"][mode]["us_per_query"]) for r in subset if "latency" in r and mode in r["latency"]]
            if vals:
                lat_agg[mode] = _stat_block(vals)
        r8_stats = {
            "mAP_hard": _stat_block([float(r["R8_referencia"]["mAP_hard"]) for r in subset]),
            "distortion_val_hard": _stat_block([float(r["R8_referencia"]["distortion_val_hard"]) for r in subset]),
            "lca_mae": _stat_block([float(r["R8_referencia"]["lca_mae"]) for r in subset]),
            "ancestry_auc_val_hard": _stat_block([float(r["R8_referencia"]["ancestry_auc_val_hard"]) for r in subset]),
        }
        reprod = {
            "mAP_diff_max": max(float(r["validacao_reprodutividade"]["mAP_diff"]) for r in subset),
            "distortion_diff_max": max(float(r["validacao_reprodutividade"]["distortion_diff"]) for r in subset),
        }
        if not is_loop:
            by_model[model] = {
                "is_loop": False, "n_execucoes": n, "extrapolacao_resumo": None,
                "parada_adaptativa_resumo": {}, "coord_freeze_resumo": {},
                "zero_delta_resumo": {"n_execucoes": n, "not_applicable": True},
                "criterio_B": None, "criterio_C": None, "curvas": {},
                "ood_agregado": ood_agg, "latency_agregado": lat_agg,
                "ops_agregado": ops_agg, "R8_referencia": r8_stats,
                "validacao_reprodutividade": reprod,
            }
            continue
        ex = [r["extrapolacao"] for r in subset]
        lambda_hat = [float(e["lambda_hat"]) for e in ex]
        mn32 = [float(e["max_norm_inf_t32"]) for e in ex]
        mn128 = [float(e["max_norm_inf_t128"]) for e in ex]
        d32 = [float(e["queda_mAP_t8_para_t32"]) for e in ex]
        d128 = [float(e["queda_mAP_t8_para_t128"]) for e in ex]
        pass_b = sum(1 for e in ex if e["max_norm_ok_t32"] and e["max_norm_ok_t128"] and e["lambda_negativo"] and e["queda_mAP_ok_t32"] and e["queda_mAP_ok_t128"])
        extrap = {
            "n_execucoes": n,
            "lambda_hat": _stat_block(lambda_hat),
            "lambda_hat_negativo_em_n": int(sum(1 for v in lambda_hat if v < 0)),
            "max_norm_inf_t32": _stat_block(mn32), "max_norm_inf_t128": _stat_block(mn128),
            "norm_bound_ok_t32_em_n": int(sum(1 for e in ex if e["max_norm_ok_t32"])),
            "norm_bound_ok_t128_em_n": int(sum(1 for e in ex if e["max_norm_ok_t128"])),
            "queda_mAP_t8_para_t32": _stat_block(d32), "queda_mAP_t8_para_t128": _stat_block(d128),
            "queda_mAP_le_0_02_t32_em_n": int(sum(1 for v in d32 if v <= 0.02 + 1e-12)),
            "queda_mAP_le_0_02_t128_em_n": int(sum(1 for v in d128 if v <= 0.02 + 1e-12)),
            "mAP_t8": _stat_block([float(e["mAP_t8"]) for e in ex]),
            "mAP_t32": _stat_block([float(e["mAP_t32"]) for e in ex]),
            "mAP_t128": _stat_block([float(e["mAP_t128"]) for e in ex]),
            "distortion_t8": _stat_block([float(e["distortion_t8"]) for e in ex]),
            "distortion_t32": _stat_block([float(e["distortion_t32"]) for e in ex]),
            "distortion_t128": _stat_block([float(e["distortion_t128"]) for e in ex]),
            "readout_index_vals": sorted(set(int(e.get("readout_hard", {}).get("index", -1)) for e in ex)),
            "delta_l1_t128": _stat_block([float(e["delta_l1_por_t"][-1]) for e in ex]),
            "conv_lt_1e6_em_n": int(sum(1 for e in ex if float(e["delta_l1_por_t"][-1]) < 1e-6)),
        }
        pass_conv = int(sum(1 for e in ex if float(e["delta_l1_por_t"][-1]) < 1e-6))
        b_model = {"confirmado": bool(pass_b == n and pass_conv == n and n > 0),
                   "passam_ambos_horizontes": int(pass_b), "conv_lt_1e6_em_n": int(pass_conv), "n": int(n)}
        parada = _aggregate_parada([r["parada_adaptativa"] for r in subset], n)
        # CoordFreeze agregado
        cf_keys = sorted({k for r in subset for k in (r.get("coord_freeze") or {})})
        cf_agg: Dict[str, Any] = {}
        for k in cf_keys:
            ents = [r["coord_freeze"][k] for r in subset if k in (r.get("coord_freeze") or {})]
            if not ents:
                continue
            cf_agg[k] = {
                "eps": ents[0]["eps"], "eta": ents[0]["eta"], "n": len(ents),
                "mean_steps": _stat_block([float(e["mean_steps"]) for e in ents]),
                "savings_steps_fraction": _stat_block([float(e["savings_steps_fraction"]) for e in ents]),
                "mean_frozen_fraction_final": _stat_block([float(e["mean_frozen_fraction_final"]) for e in ents]),
                "frozen_fraction_steps_mean": _stat_block([float(e["frozen_fraction_steps_mean"]) for e in ents]),
                "core_rows_saved_fraction": _stat_block([float(e["core_rows_saved_fraction"]) for e in ents]),
                "mAP_hard": _stat_block([float(e["mAP_hard"]) for e in ents]),
                "mAP_drop_vs_R8": _stat_block([float(e["mAP_drop_vs_R8"]) for e in ents]),
                "adds_subs_effective_est": _stat_block([float(e["adds_subs_effective_est"]) for e in ents]),
            }
        zd = [r["zero_delta"] for r in subset]
        zero_summary = {
            "n_execucoes": n,
            "todos_delta_x_zero": all(bool(z["delta_x_zero"]) for z in zd),
            "todos_steps_sum_zero": all(int(z["steps_executed_sum"]) == 0 for z in zd),
            "todos_core_ops_zero": all(int(z["core_ops"]) == 0 for z in zd),
            "todos_y_identico_ao_cache": all(bool(z["y_identico_ao_cache"]) for z in zd),
        }
        eps_sd, raiz_por_eps = [], {}
        for eps in EPS_VALUES:
            key = f"{eps:.2f}"
            p = parada[key]
            root_max = p["passos_profundidade_zero"]["max"]
            raiz_por_eps[key] = {"root_max": root_max, "root_mean": p["passos_profundidade_zero"]["mean"], "raiz_ok": bool(root_max is not None and root_max < 8.0 - 1e-9)}
            if p["savings_fraction"]["mean"] is not None and p["savings_fraction"]["mean"] >= 0.30 - 1e-12 and p["mAP_drop_vs_R8"]["mean"] is not None and p["mAP_drop_vs_R8"]["mean"] <= 0.015 + 1e-12:
                eps_sd.append(float(eps))
        eps_ok = [e for e in eps_sd if raiz_por_eps[f"{e:.2f}"]["raiz_ok"]]
        zero_ok = zero_summary["todos_delta_x_zero"] and zero_summary["todos_steps_sum_zero"] and zero_summary["todos_core_ops_zero"]
        c_model = {"confirmado_sem_ops": bool(eps_ok and zero_ok), "eps_savings_drop_ok": eps_sd, "eps_elegiveis": eps_ok, "raiz_por_eps": raiz_por_eps, "zero_delta_ok": bool(zero_ok)}
        n_t = len(ex[0]["delta_l1_por_t"])
        ts = ex[0].get("ts", [])
        curvas = {
            "delta_l1_por_t": [{"t": t + 1, **_stat_block([float(e["delta_l1_por_t"][t]) for e in ex])} for t in range(n_t)],
            "norm_inf_por_t": [{"t": t + 1, **_stat_block([float(e["norm_inf_por_t"][t]) for e in ex])} for t in range(n_t)],
            "mAP_por_t": [{"t": int(t), **_stat_block([float(e["mAP_por_t"][i]) for e in ex])} for i, t in enumerate(ts)],
            "distortion_por_t": [{"t": int(t), **_stat_block([float(e["distortion_por_t"][i]) for e in ex])} for i, t in enumerate(ts)],
        }
        by_model[model] = {
            "is_loop": True, "n_execucoes": n, "extrapolacao_resumo": extrap,
            "parada_adaptativa_resumo": parada, "coord_freeze_resumo": cf_agg,
            "zero_delta_resumo": zero_summary, "criterio_B": b_model, "criterio_C": c_model,
            "curvas": curvas, "ood_agregado": ood_agg, "latency_agregado": lat_agg,
            "ops_agregado": ops_agg, "R8_referencia": r8_stats, "validacao_reprodutividade": reprod,
        }
    return by_model


def compute_criterion_A9(summary: List[Dict[str, Any]], post_agg: Dict[str, Any]) -> Dict[str, Any]:
    details, any_pass = [], False
    for model in NEW_MODELS:
        e = _find_summary(summary, model, 32)
        if e is None:
            continue
        kb = float(e["effective_kb"]); kb_pct = 100.0 * kb / 24.5
        mAP = float(e["mAP_hard_mean"]); mAP_std = float(e.get("mAP_hard_std") or 0.0)
        dist = float(e["distortion_val_hard_mean"]); lca = float(e["lca_mae_mean"])
        mul0 = int(e.get("total_layer_muls") or 0) == 0
        oa = post_agg.get(model, {}).get("ood_agregado") or {}
        base_err = (oa.get("base_ancestry_error") or {}).get("mean")
        red80 = (oa.get("reduction_at_80_mean") or {}).get("ancestry_error_reduction", {}).get("mean")
        auc_ultra = (oa.get("auc_ultrahard_mean") or {}).get("mean")
        conds = {
            "bits_lt_3pct": kb_pct < 3.0,
            "mul_zero": bool(mul0),
            "mAP_ge_0_91": mAP >= 0.91 - 1e-12,
            "mAP_std_le_0_06": mAP_std <= 0.06 + 1e-12,
            "dist_le_0_23": dist <= 0.23 + 1e-12,
            "lca_le_0_65": lca <= 0.65 + 1e-12,
            "base_err_le_0_05": base_err is not None and float(base_err) <= 0.05 + 1e-12,
        }
        passa = bool(all(conds.values()))
        any_pass = any_pass or passa
        details.append({
            "model": model, "dim": 32, "effective_kb": kb, "bits_pct_vs_euc64": kb_pct,
            "mul_zero": mul0, "mAP_hard_mean": mAP, "mAP_hard_std": mAP_std,
            "distortion_val_hard_mean": dist, "lca_mae_mean": lca,
            "base_ancestry_error": base_err, "reduction_ancestry_80": red80,
            "auc_ood_ultrahard": auc_ultra, **conds, "passa": passa,
        })
    return {
        "avaliado": True, "confirmado": bool(any_pass),
        "regra": ("Em d=32 (<3.0% bits, MUL=0): mAP >= 0.91 (std <= 0.06), distorcao <= 0.23, "
                  "MAE LCA <= 0.65 e erro base de ancestralidade <= 0.05."),
        "detalhes": details,
    }


def compute_criterion_B9(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    by_model = {m: post_agg[m]["criterio_B"] for m in NEW_MODELS if m in post_agg}
    return {"avaliado": True, "confirmado": bool(by_model and all(v["confirmado"] for v in by_model.values())),
            "por_modelo": by_model,
            "regra": "Todas as execucoes por modelo em R=8->32 e R=8->128 com ||h_t||_inf<=Lambda, lambda_hat<0, queda mAP<=0.02 e delta_l1(t=128)<1e-6."}


def compute_criterion_C9(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    sv_ops = post_agg.get(STATIC_V9, {}).get("ops_agregado", {})
    static_adds = sv_ops.get("adds_subs_R8_mean")
    por: Dict[str, Any] = {}
    for model in NEW_MODELS:
        ag = post_agg.get(model, {})
        c = ag.get("criterio_C") or {}
        cf = ag.get("coord_freeze_resumo") or {}
        best_comp = None
        if cf:
            for k, v in cf.items():
                sav = ((v["savings_steps_fraction"] or {}).get("mean"))
                drp = ((v["mAP_drop_vs_R8"] or {}).get("mean"))
                adds = ((v["adds_subs_effective_est"] or {}).get("mean"))
                fz = ((v["mean_frozen_fraction_final"] or {}).get("mean"))
                if sav is None or drp is None or adds is None:
                    continue
                if sav >= 0.30 - 1e-12 and drp <= 0.015 + 1e-12:
                    cand = {"key": k, "eps": v["eps"], "eta": v["eta"], "savings": sav, "mAP_drop": drp, "adds_eff": adds, "frozen_final": fz,
                            "competitive": bool(static_adds is not None and adds <= float(static_adds) + 1e-9)}
                    if best_comp is None or adds < best_comp["adds_eff"]:
                        best_comp = cand
        # melhor eps sem freeze
        par = ag.get("parada_adaptativa_resumo") or {}
        best_nofreeze = None
        for k, v in par.items():
            sav = ((v["savings_fraction"] or {}).get("mean")); drp = ((v["mAP_drop_vs_R8"] or {}).get("mean")); adds = ((v["adds_subs_est_mean"] or {}).get("mean"))
            if sav is None or drp is None or adds is None:
                continue
            if sav >= 0.30 - 1e-12 and drp <= 0.015 + 1e-12:
                cand = {"eps": v["eps"], "savings": sav, "mAP_drop": drp, "adds": adds, "competitive": bool(static_adds is not None and adds <= float(static_adds) + 1e-9)}
                if best_nofreeze is None or adds < best_nofreeze["adds"]:
                    best_nofreeze = cand
        competitive = bool(best_comp is not None and static_adds is not None and float(best_comp["adds_eff"]) <= float(static_adds) + 1e-12)
        confirmado = bool(c.get("confirmado_sem_ops") and c.get("zero_delta_ok") and competitive)
        ops = ag.get("ops_agregado", {})
        por[model] = {
            "confirmado": confirmado, "eps_elegiveis": c.get("eps_elegiveis"),
            "raiz_por_eps": c.get("raiz_por_eps"), "zero_delta_ok": c.get("zero_delta_ok"),
            "zero_delta_resumo": ag.get("zero_delta_resumo"), "best_coord_freeze": best_comp,
            "best_no_freeze": best_nofreeze, "static_v9_adds_ref": static_adds,
            "adds_competitive_com_static": competitive,
            "ops_agregado": ops, "core_nnz_mean": ops.get("core_nnz_mean"),
        }
    return {"avaliado": True, "confirmado": bool(por and all(v["confirmado"] for v in por.values())),
            "confirmado_algum_modelo": bool(any(v["confirmado"] for v in por.values())), "por_modelo": por,
            "regra": ("Economia >=30% com queda mAP <=0.015, 0 ops em zero-delta, raiz <8 e "
                      "ADDs/SUBs adaptativos + CoordFreeze estritamente <= Static-v9.")}


def compute_criterion_D9(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    details, any_new = [], False
    for model in POST_MODELS:
        oa = post_agg.get(model, {}).get("ood_agregado")
        if not oa or "auc_ultrahard_mean" not in oa:
            continue
        auc_u = float(oa["auc_ultrahard_mean"]["mean"]); auc_core = float(oa["auc_ultrahard_core_mean"]["mean"])
        red = float(oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"])
        red_lca = float(oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"])
        base_err = float(oa["base_ancestry_error"]["mean"])
        passa = bool(auc_u >= 0.85 - 1e-12 and red >= 0.45 - 1e-12)
        if model in NEW_MODELS:
            any_new = any_new or passa
        details.append({
            "model": model, "is_control": model == STATIC_V9,
            "auc_ood_standard": float(oa["auc_standard_mean"]["mean"]),
            "auc_ood_hard": float(oa["auc_hard_mean"]["mean"]),
            "auc_ood_ultrahard": auc_u, "auc_ultrahard_core": auc_core,
            "auc_by_kind": {k: oa["auc_by_kind_mean"][k]["mean"] for k in ALL_OOD_KINDS},
            "base_ancestry_error": base_err, "reduction_ancestry_80": red, "reduction_lca_80": red_lca,
            "risk_coverage": {c: {"ancestry_error": oa["risk_coverage_mean"][c]["ancestry_error"]["mean"], "lca_mae": oa["risk_coverage_mean"][c]["lca_mae"]["mean"]} for c in ("1.0", "0.9", "0.8", "0.7")},
            "n_passam_individual": oa["n_passam_D4"], "n_execucoes": oa["n_execucoes"],
            "cond_auc_ultrahard_ge_0_85": bool(auc_u >= 0.85 - 1e-12),
            "cond_reducao_anc_ge_45pct": bool(red >= 0.45 - 1e-12), "passa": passa,
        })
    return {"avaliado": True, "confirmado": bool(any_new), "detalhes": details,
            "regra": "AUROC OOD-UltraHard >=0.85 e reducao de erro de ancestralidade >=45% em 80% de cobertura."}


STAT_METRICS = [
    ("mAP_hard", "mAP_hard"),
    ("distortion_val_hard", "distortion_val_hard"),
    ("lca_mae", "lca_mae"),
    ("ancestry_auc_val_hard", "ancestry_auc_val_hard"),
    ("r_tilde", "r_tilde"),
]


def _bootstrap_ci(vals: List[float], n_boot: int = 10000, seed: int = 2026) -> Dict[str, Any]:
    arr = np.asarray([float(v) for v in vals if v is not None and np.isfinite(float(v))], dtype=np.float64)
    if arr.size == 0:
        return {"n": 0, "mean": None, "ci_low": None, "ci_high": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(int(n_boot), int(arr.size)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"n": int(arr.size), "mean": float(arr.mean()), "ci_low": float(lo), "ci_high": float(hi)}


def _wilcoxon_pair(vals_a: List[float], vals_b: List[float], n_boot: int = 10000, seed: int = 2026) -> Dict[str, Any]:
    a = np.asarray(vals_a, dtype=np.float64)
    b = np.asarray(vals_b, dtype=np.float64)
    if a.size == 0 or b.size == 0 or a.size != b.size:
        return {"n": 0, "statistic": None, "p_value": None, "mean_diff": None, "median_diff": None,
                "ci_low_diff": None, "ci_high_diff": None, "significant_0_05": False}
    diff = a - b
    if np.allclose(diff, 0.0):
        stat, pval = 0.0, 1.0
    else:
        try:
            res = wilcoxon(diff, zero_method="wilcox", alternative="two-sided")
            stat, pval = float(res.statistic), float(res.pvalue)
        except Exception:
            stat, pval = None, None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, diff.size, size=(int(n_boot), int(diff.size)))
    bmeans = diff[idx].mean(axis=1)
    lo, hi = np.percentile(bmeans, [2.5, 97.5])
    return {
        "n": int(diff.size), "statistic": stat, "p_value": pval,
        "mean_diff": float(diff.mean()), "median_diff": float(np.median(diff)),
        "ci_low_diff": float(lo), "ci_high_diff": float(hi),
        "significant_0_05": bool(pval is not None and pval < 0.05),
    }


def compute_statistical_audit(
    selected_rows: List[Dict[str, Any]],
    post_agg: Dict[str, Any],
    n_boot: int = 10000,
    seed: int = 2026,
) -> Dict[str, Any]:
    """IC95% bootstrap (10k) + Wilcoxon pareado vs Static-v9 e Euc-FP32 d=64 + r_tilde/lambda."""
    # Euc baseline pareado por (tree, seed) da EXP-002 run_02 (12 execucoes, d=64)
    euc_lookup: Dict[Any, Dict[str, Any]] = {}
    run02_path = EXP_DIR / "resultados" / "run_02" / "resultado_exp002_run_02.json"
    euc_source = None
    if run02_path.exists():
        try:
            r02 = json.loads(run02_path.read_text(encoding="utf-8"))
            for r in r02.get("resultados_selecionados", []):
                if r.get("model") == "Euc-FP32-Static" and int(r.get("dim", 0)) == 64:
                    euc_lookup[(r["tree"], int(r["seed"]))] = r
            euc_source = "resultados/run_02/resultado_exp002_run_02.json"
        except Exception:
            euc_lookup = {}

    # baseline OOD historico do Euc (run_04)
    euc_ood = None
    run04_path = EXP_DIR / "resultados" / "run_04" / "resultado_exp002_run_04.json"
    if run04_path.exists():
        try:
            r04 = json.loads(run04_path.read_text(encoding="utf-8"))
            b = (r04.get("ood_ultrahard_baselines") or {}).get("Euc-FP32-Static")
            if b and "ood" in b:
                o = b["ood"]
                euc_ood = {
                    "auc_ultrahard": float(o.get("auc_ultrahard")),
                    "base_ancestry_error": float(o["risk_coverage"]["1.0"]["ancestry_error"]),
                    "reduction_ancestry_80": float(o["reduction_at_80"]["ancestry_error_reduction"]),
                    "source": "resultados/run_04/resultado_exp002_run_04.json (baseline historico)",
                }
        except Exception:
            euc_ood = None

    by_model_tree_seed: Dict[str, Dict[Any, Dict[str, Any]]] = {}
    for r in selected_rows:
        by_model_tree_seed.setdefault(r["model"], {})[(r["tree"], int(r["seed"]))] = r

    bootstrap: Dict[str, Any] = {}
    for model in ALL_MODELS:
        subset = [r for r in selected_rows if r["model"] == model]
        bootstrap[model] = {}
        for mk, _ in STAT_METRICS:
            if mk == "r_tilde" and model == "Euc-FP32-Static":
                bootstrap[model][mk] = {"n": 0, "mean": None, "ci_low": None, "ci_high": None}
                continue
            bootstrap[model][mk] = _bootstrap_ci([r.get(mk) for r in subset if r.get(mk) is not None], n_boot=n_boot, seed=seed)

    # Euc absoluto (12 execucoes pareadas por tree/seed da run_02)
    if euc_lookup:
        bootstrap["Euc-FP32-Static"] = {}
        for mk, _ in STAT_METRICS:
            if mk == "r_tilde":
                bootstrap["Euc-FP32-Static"][mk] = {"n": 0, "mean": None, "ci_low": None, "ci_high": None}
                continue
            bootstrap["Euc-FP32-Static"][mk] = _bootstrap_ci(
                [r.get(mk) for r in euc_lookup.values() if r.get(mk) is not None], n_boot=n_boot, seed=seed
            )

    wilcoxon_out: Dict[str, Any] = {}
    for model in NEW_MODELS:
        wilcoxon_out[model] = {}
        m_rows = by_model_tree_seed.get(model, {})
        # paired vs Static-v9
        s_rows = by_model_tree_seed.get(STATIC_V9, {})
        keys_common = sorted(set(m_rows) & set(s_rows), key=lambda k: (TREES.index(k[0]) if k[0] in TREES else 99, k[1]))
        wilcoxon_out[model][f"vs_{STATIC_V9}"] = {}
        for mk, _ in STAT_METRICS:
            a = [m_rows[k].get(mk) for k in keys_common if m_rows[k].get(mk) is not None and s_rows[k].get(mk) is not None]
            b = [s_rows[k].get(mk) for k in keys_common if m_rows[k].get(mk) is not None and s_rows[k].get(mk) is not None]
            wilcoxon_out[model][f"vs_{STATIC_V9}"][mk] = _wilcoxon_pair(a, b, n_boot=n_boot, seed=seed)
        # paired vs Euc-FP32 d=64 (run_02)
        e_keys = sorted(set(m_rows) & set(euc_lookup), key=lambda k: (TREES.index(k[0]) if k[0] in TREES else 99, k[1]))
        wilcoxon_out[model]["vs_Euc-FP32-d64"] = {}
        for mk, _ in STAT_METRICS:
            if mk == "r_tilde":
                wilcoxon_out[model]["vs_Euc-FP32-d64"][mk] = {
                    "n": 0, "statistic": None, "p_value": None, "mean_diff": None, "median_diff": None,
                    "ci_low_diff": None, "ci_high_diff": None, "significant_0_05": False,
                    "note": "Euc-FP32 nao possui r_tilde (euclidiano)",
                }
                continue
            a, b = [], []
            for k in e_keys:
                va = m_rows[k].get(mk); vb = euc_lookup[k].get(mk)
                if va is not None and vb is not None:
                    a.append(va); b.append(vb)
            wilcoxon_out[model]["vs_Euc-FP32-d64"][mk] = _wilcoxon_pair(a, b, n_boot=n_boot, seed=seed)

    # Analise formal de r_tilde e lambda_hat
    formal: Dict[str, Any] = {}
    for model in ALL_MODELS:
        subset = [r for r in selected_rows if r["model"] == model]
        entry: Dict[str, Any] = {"n_selecionados": len(subset)}
        if model != "Euc-FP32-Static":
            rt = np.asarray([float(r["r_tilde"]) for r in subset if r.get("r_tilde") is not None], dtype=np.float64)
            if rt.size:
                entry["r_tilde"] = {
                    "mean": float(rt.mean()), "std": float(rt.std(ddof=0)),
                    "cv": float(rt.std(ddof=0) / max(abs(rt.mean()), 1e-12)),
                    "min": float(rt.min()), "max": float(rt.max()),
                    "frac_in_shell_0_72_0_96": float(np.mean((rt >= 0.72) & (rt <= 0.96))),
                    "bootstrap_ci95": _bootstrap_ci(rt, n_boot=n_boot, seed=seed),
                }
        ex = (post_agg.get(model) or {}).get("extrapolacao_resumo")
        if ex and isinstance(ex.get("lambda_hat"), dict) and ex["lambda_hat"].get("mean") is not None:
            # usar valores por execucao do post_agg? extrapolacao_resumo guarda apenas agregado; reconstruir das curvas nao e direto.
            entry["lambda_hat_resumo"] = {
                "mean": float(ex["lambda_hat"]["mean"]), "std": float(ex["lambda_hat"].get("std") or 0.0),
                "n": int(ex.get("n_execucoes", 0)),
                "n_negativos": int(ex.get("lambda_hat_negativo_em_n", 0)),
                "all_negative": bool(ex.get("lambda_hat_negativo_em_n", 0) == ex.get("n_execucoes", -1)),
                "max_norm_inf_t128": float(ex["max_norm_inf_t128"]["max"]) if ex.get("max_norm_inf_t128") else None,
                "delta_l1_t128_mean": float(ex["delta_l1_t128"]["mean"]) if ex.get("delta_l1_t128") else None,
                "delta_l1_t128_max": float(ex["delta_l1_t128"]["max"]) if ex.get("delta_l1_t128") else None,
                "conv_lt_1e6_em_n": int(ex.get("conv_lt_1e6_em_n", 0)),
            }
        formal[model] = entry

    return {
        "n_bootstrap": int(n_boot), "ci": 0.95, "seed": int(seed),
        "metricas": [m for m, _ in STAT_METRICS],
        "baselines": [STATIC_V9, "Euc-FP32-d64"],
        "euc_baseline_source": euc_source,
        "euc_ood_baseline_run04": euc_ood,
        "bootstrap": bootstrap,
        "wilcoxon": wilcoxon_out,
        "formal_analysis": formal,
    }


def _stat_rows(stat_audit: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    boot_rows: List[Dict[str, Any]] = []
    for model, mets in stat_audit["bootstrap"].items():
        for mk, blk in mets.items():
            boot_rows.append({"model": model, "baseline": "absolute", "metric": mk, **blk})
    for model, bases in stat_audit["wilcoxon"].items():
        for base, mets in bases.items():
            for mk, blk in mets.items():
                boot_rows.append({
                    "model": model, "baseline": base + "_diff", "metric": mk,
                    "n": blk.get("n"), "mean": blk.get("mean_diff"),
                    "ci_low": blk.get("ci_low_diff"), "ci_high": blk.get("ci_high_diff"),
                })
    wil_rows: List[Dict[str, Any]] = []
    for model, bases in stat_audit["wilcoxon"].items():
        for base, mets in bases.items():
            for mk, blk in mets.items():
                wil_rows.append({"model": model, "baseline": base, "metric": mk, **blk})
    return boot_rows, wil_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 run_09 (DualSparse + AnisoCSD2-16/AnisoShift-8 + p_i + CoordFreeze)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--budget-seconds", type=float, default=900.0)
    parser.add_argument("--run-dir", type=str, default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        global TREES, SEEDS, CURVATURES
        TREES = ["bal_b2_L8"]; SEEDS = [42]; CURVATURES = [0.25]
        base.TREES = list(TREES); base.DIMS_HYP = [32]
    configure_deterministic_torch()
    run_dir = Path(args.run_dir).resolve(); run_dir.mkdir(parents=True, exist_ok=True)
    json_path = run_dir / "resultado_exp002_run_09.json"
    if json_path.exists() and not args.force:
        raise FileExistsError(f"{json_path} ja existe; use --force.")
    timestamp_inicio = _utc_now(); wall_start = time.perf_counter()
    prev_before = _prev_results_snapshot()
    tasks = build_train_tasks()
    print(f"Total de tarefas de treino: {len(tasks)}", flush=True)
    t0 = time.perf_counter(); train_results = _run_pool(_run_train_task, tasks, args.workers, "treino"); train_wall = time.perf_counter() - t0
    base.MODEL_ORDER = list(ALL_MODELS); train_results.sort(key=base._sort_key_train)
    cache_dir = Path(tempfile.gettempdir()) / "opencode"; cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_dir / "exp002_run09_cache_train.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(train_results), fh, ensure_ascii=False)
    print(f"Treino concluido: {len(train_results)} em {train_wall:.1f}s", flush=True)
    selection_records, selection_lookup = base.analyze_curvature_selection(train_results)
    selected_rows = base.build_selected_rows(train_results, selection_lookup)
    summary_tree_dim, summary_model_dim = base.group_selected_summaries(selected_rows, selection_lookup)
    post_tasks = build_post_tasks(selection_lookup)
    print(f"Pos-treino: {len(post_tasks)} execucoes", flush=True)
    t0 = time.perf_counter(); post_runs = _run_pool(_run_post_task, post_tasks, args.workers, "pos-treino"); post_wall = time.perf_counter() - t0
    post_runs.sort(key=lambda r: (r["model"], TREES.index(r["tree"]) if r["tree"] in TREES else 99, int(r["seed"])))
    with open(cache_dir / "exp002_run09_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_runs(post_runs)
    print(f"Pos-treino concluido em {post_wall:.1f}s", flush=True)
    A9 = compute_criterion_A9(summary_model_dim, post_agg)
    B9 = compute_criterion_B9(post_agg)
    C9 = compute_criterion_C9(post_agg)
    D9 = compute_criterion_D9(post_agg)
    portao1 = bool(A9["confirmado"] and B9["confirmado"] and C9["confirmado"] and D9["confirmado"])
    stat_audit = compute_statistical_audit(selected_rows, post_agg, n_boot=10000, seed=2026)
    boot_rows, wil_rows = _stat_rows(stat_audit)
    _write_csv(run_dir / "auditoria_estatistica_bootstrap.csv", boot_rows, None)
    _write_csv(run_dir / "auditoria_estatistica_wilcoxon.csv", wil_rows, None)
    # CSVs
    _write_csv(run_dir / "resultados_por_execucao.csv", train_results, None)
    _write_csv(run_dir / "resultados_selecionados.csv", selected_rows, None)
    sel_csv = []
    for rec in selection_records:
        for entry in rec["tabela_curvaturas"]:
            e = dict(entry); e.update({"model": rec["model"], "tree": rec["tree"], "dim": rec["dim"], "c_star_J": rec["c_star_J"], "c_star_mAP": rec["c_star_mAP"], "is_c_star_J": base._same_c(e.get("c"), rec["c_star_J"]), "is_c_star_mAP": base._same_c(e.get("c"), rec["c_star_mAP"])}); sel_csv.append(e)
    _write_csv(run_dir / "selecao_curvatura.csv", sel_csv, None)
    _write_csv(run_dir / "resumo_por_modelo_dim_arvore.csv", summary_tree_dim, None)
    _write_csv(run_dir / "resumo_por_modelo_dim.csv", summary_model_dim, None)
    for rkey, tkey, tlabel in (("32", "t32", 32), ("128", "t128", 128)):
        rows_out = []
        for r in post_runs:
            ex = r.get("extrapolacao")
            if ex is None: continue
            rows_out.append({"model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"], "max_norm_inf": ex[f"max_norm_inf_{tkey}"], "lambda_hat": ex["lambda_hat"], f"mAP_t{tlabel}": ex[f"mAP_t{tlabel}"], f"distortion_t{tlabel}": ex[f"distortion_t{tlabel}"], f"queda_mAP_t8_para_t{tlabel}": ex[f"queda_mAP_t8_para_{tkey}"], f"max_norm_ok_{tkey}": ex[f"max_norm_ok_{tkey}"], f"queda_mAP_ok_{tkey}": ex[f"queda_mAP_ok_{tkey}"], "lambda_negativo": ex["lambda_negativo"], "readout_version": (ex.get("readout_hard") or {}).get("table_version"), "readout_alpha_hard_mean": (ex.get("readout_hard") or {}).get("alpha_hard_mean")})
        _write_csv(run_dir / f"extrapolacao_r8_para_r{tlabel}.csv", rows_out, None)
    curves_rows = []
    for model, ag in post_agg.items():
        for metric, entries in ag.get("curvas", {}).items():
            for e in entries: curves_rows.append({"model": model, "metric": metric, **e})
    _write_csv(run_dir / "extrapolacao_curvas.csv", curves_rows, None)
    adaptive_rows, cf_rows = [], []
    for model, ag in post_agg.items():
        for key, p in (ag.get("parada_adaptativa_resumo") or {}).items():
            adaptive_rows.append({"model": model, "eps": p["eps"], "n": p["n_execucoes"], "mean_steps": p["mean_steps"]["mean"], "savings": p["savings_fraction"]["mean"], "mAP": p["mAP_hard"]["mean"], "mAP_drop": p["mAP_drop_vs_R8"]["mean"], "root_max": p["passos_profundidade_zero"]["max"], "adds_est": p["adds_subs_est_mean"]["mean"], "n_passam": p["n_passam"]})
        for k, v in (ag.get("coord_freeze_resumo") or {}).items():
            cf_rows.append({"model": model, "key": k, "eps": v["eps"], "eta": v["eta"], "mean_steps": v["mean_steps"]["mean"], "savings": v["savings_steps_fraction"]["mean"], "frozen_final": v["mean_frozen_fraction_final"]["mean"], "frozen_steps": v["frozen_fraction_steps_mean"]["mean"], "core_saved": v["core_rows_saved_fraction"]["mean"], "mAP": v["mAP_hard"]["mean"], "mAP_drop": v["mAP_drop_vs_R8"]["mean"], "adds_eff": v["adds_subs_effective_est"]["mean"]})
    _write_csv(run_dir / "parada_adaptativa_resumo.csv", adaptive_rows, None)
    _write_csv(run_dir / "coord_freeze_resumo.csv", cf_rows, None)
    zero_rows = [{"model": r["model"], "tree": r["tree"], "seed": r["seed"], **r["zero_delta"]} for r in post_runs]
    _write_csv(run_dir / "zero_delta.csv", zero_rows, None)
    ood_rows, ood_sum = [], []
    for r in post_runs:
        if "ood" not in r: continue
        o = r["ood"]; rc = o["risk_coverage"]
        row = {"model": r["model"], "tree": r["tree"], "seed": r["seed"], "auc_standard": o["auc_standard"], "auc_hard": o["auc_hard"], "auc_ultrahard": o["auc_ultrahard"], "auc_ultrahard_core": o["auc_ultrahard_core"], "ancestry_error_100": rc["1.0"]["ancestry_error"], "ancestry_error_80": rc["0.8"]["ancestry_error"], "reduction_ancestry_80": o["reduction_at_80"]["ancestry_error_reduction"], "reduction_lca_80": o["reduction_at_80"]["lca_mae_reduction"]}
        for k in ALL_OOD_KINDS: row[f"auc_{k}"] = o["auc_by_kind"].get(k)
        ood_rows.append(row)
    for model, ag in post_agg.items():
        oa = ag.get("ood_agregado") or {}
        if not oa or "auc_standard_mean" not in oa: continue
        ood_sum.append({"model": model, "n": oa["n_execucoes"], "auc_standard_mean": oa["auc_standard_mean"]["mean"], "auc_hard_mean": oa["auc_hard_mean"]["mean"], "auc_ultrahard_mean": oa["auc_ultrahard_mean"]["mean"], "base_ancestry_error_mean": oa["base_ancestry_error"]["mean"], "reduction_ancestry_80_mean": oa["reduction_at_80_mean"]["ancestry_error_reduction"]["mean"], "reduction_lca_80_mean": oa["reduction_at_80_mean"]["lca_mae_reduction"]["mean"], "n_passam": oa["n_passam_D4"]})
    _write_csv(run_dir / "ood_ultrahard_por_execucao.csv", ood_rows, None)
    _write_csv(run_dir / "ood_ultrahard_resumo.csv", ood_sum, None)
    lat_rows = []
    for model, ag in post_agg.items():
        for mode, blk in (ag.get("latency_agregado") or {}).items():
            lat_rows.append({"model": model, "mode": mode, "us_per_query_mean": blk["mean"], "us_per_query_std": blk["std"]})
    _write_csv(run_dir / "latencia_cpu.csv", lat_rows, None)
    crit_rows = [
        {"criterio": "A9", "confirmado": A9["confirmado"], "regra": A9["regra"]},
        {"criterio": "B9", "confirmado": B9["confirmado"], "regra": B9["regra"]},
        {"criterio": "C9", "confirmado": C9["confirmado"], "regra": C9["regra"]},
        {"criterio": "D9", "confirmado": D9["confirmado"], "regra": D9["regra"]},
        {"criterio": "PORTAO_1_4_4", "confirmado": portao1, "regra": "A9 e B9 e C9 e D9"},
    ]
    _write_csv(run_dir / "criterios_run09.csv", crit_rows, None)
    wall_total = time.perf_counter() - wall_start
    prev_after = _prev_results_snapshot()
    payload = {
        "experimento": "EXP-002-atrator-hiperbolico-laco", "run": RUN,
        "descricao": "EXP-002 run_09: DualSparse + readout anisotrópico AnisoCSD2-16/AnisoShift-8 + amortecimento p_i + tau0=4.0 + perda v9.",
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese_run09.md",
        "timestamp_inicio": timestamp_inicio, "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(wall_total),
        "tempo_treino_wall_segundos": float(train_wall), "tempo_pos_treino_wall_segundos": float(post_wall),
        "git_commit_inicio": base._get_git_commit(), "git_commit_fim": base._get_git_commit(),
        "seeds": SEEDS, "hardware": base._hardware_info(), "versoes_bibliotecas": base._library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS, "lr": RUN09_LR, "warmup_lr_steps": 30, "lr_min": 0.002,
            "grad_clip_norm": 2.0, "quant_warmup_steps": 80, "readout_quant_start": 80,
            "batch_dist_pairs": 2048, "batch_anc_pairs": 768, "batch_edge_pairs": 256,
            "estratos_dist": {"uniformes": 0.65, "locais_d_le_2": 0.15, "ancestrais": 0.20},
            "lambda_dist": LAMBDA_DIST_09, "lambda_anc": LAMBDA_ANC_09,
            "lambda_rad_anc": LAMBDA_RAD_ANC_09, "m_rad": RAD_ANC_MARGIN_09,
            "lambda_gromov": LAMBDA_GROMOV_09, "lambda_root": LAMBDA_ROOT_09,
            "lambda_rad": LAMBDA_RAD_09, "lambda_eq": LAMBDA_EQ_09,
            "radial_floor": RADIAL_FLOOR_09, "radial_ceil": RADIAL_CEIL_09,
            "Lambda_tangente": 4.0, "tau0_parada": 4.0, "root_eq_weight": 0.05,
            "dual_sparse": {"K_in": [10, 12], "K_core": [5, 7], "p_i": [1, 2], "p_bits": 32.0},
            "fwht": False, "g_spec": False,
            "aniso_csd2_16": {"bits_per_coord": 4.0, "bits_total": 128.0, "max_terms": 2,
                              "alpha_map": "0.125 + 1.375*sigmoid(u_i)", "alpha_init": 0.50,
                              "table": [0.125,0.15625,0.1875,0.21875,0.25,0.3125,0.375,0.4375,
                                        0.5,0.625,0.75,0.875,1.0,1.125,1.25,1.5]},
            "aniso_shift_8": {"bits_per_coord": 3.0, "bits_total": 96.0, "max_terms": 1,
                              "alpha_map": "0.125 + 1.875*sigmoid(u_i)", "alpha_init": 0.50,
                              "table": [0.125,0.25,0.5,1.0,2.0]},
            "coord_freeze_etas": COORD_FREEZE_ETAS, "eps_parada": EPS_VALUES,
            "R_extrapolacao": EXTRAP_ITERS, "dims": [32], "curvaturas": CURVATURES, "arvores": TREES,
            "seeds": SEEDS, "modelos_novos": NEW_MODELS, "controle": STATIC_V9,
            "auditoria_estatistica": {"bootstrap_n": 10000, "ci": 0.95, "wilcoxon": True,
                                      "baselines": [STATIC_V9, "Euc-FP32-Static"]},
        },
        "escopo": {
            "n_tarefas_treino": len(tasks), "n_execucoes_treino": len(train_results),
            "n_execucoes_nan": int(sum(1 for r in train_results if r.get("nan_detected"))),
            "n_pos_treino": len(post_runs), "n_selecionados": len(selected_rows),
            "modelos": ALL_MODELS, "politica_orcamento_aplicada": False,
        },
        "integridade_resultados_anteriores": {
            "n_arquivos_verificados": len(prev_before), "antes": prev_before, "depois": prev_after,
            "inalterado": bool(prev_before == prev_after),
        },
        "resultados_por_execucao": train_results, "selecao_curvatura": selection_records,
        "resultados_selecionados": selected_rows,
        "resumo_por_modelo_dim_arvore": summary_tree_dim, "resumo_por_modelo_dim": summary_model_dim,
        "criterios": {"A9": A9, "B9": B9, "C9": C9, "D9": D9, "portao_1_4_4": portao1},
        "pos_treino": {"modelos": POST_MODELS, "execucoes": post_runs, "agregado_por_modelo": post_agg},
        "auditoria_estatistica": stat_audit,
        "arquivos_gerados": [
            "resultado_exp002_run_09.json", "resultados_por_execucao.csv", "resultados_selecionados.csv",
            "selecao_curvatura.csv", "resumo_por_modelo_dim_arvore.csv", "resumo_por_modelo_dim.csv",
            "extrapolacao_r8_para_r32.csv", "extrapolacao_r8_para_r128.csv", "extrapolacao_curvas.csv",
            "parada_adaptativa_resumo.csv", "coord_freeze_resumo.csv", "zero_delta.csv",
            "ood_ultrahard_por_execucao.csv", "ood_ultrahard_resumo.csv", "latencia_cpu.csv", "criterios_run09.csv",
            "auditoria_estatistica_bootstrap.csv", "auditoria_estatistica_wilcoxon.csv",
            "grafico_01_precisao_e_variancia_run09.png", "grafico_02_extrapolacao_16x_aniso.png",
            "grafico_03_parada_coordfreeze_ops_run09.png", "grafico_04_ood_ultrahard_risco_run09.png",
            "grafico_05_auditoria_estatistica_run09.png",
        ],
    }
    payload = _sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)
    try:
        from . import plot_run09
        plot_run09.plot_01(payload, run_dir / "grafico_01_precisao_e_variancia_run09.png")
        plot_run09.plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_aniso.png")
        plot_run09.plot_03(payload, run_dir / "grafico_03_parada_coordfreeze_ops_run09.png")
        plot_run09.plot_04(payload, run_dir / "grafico_04_ood_ultrahard_risco_run09.png")
        plot_run09.plot_05(payload, run_dir / "grafico_05_auditoria_estatistica_run09.png")
        print("5 graficos gerados", flush=True)
    except Exception as exc:
        print(f"[aviso] falha graficos: {type(exc).__name__}: {exc}", flush=True)
    print(f"Concluido em {wall_total:.1f}s | A9={A9['confirmado']} B9={B9['confirmado']} C9={C9['confirmado']} D9={D9['confirmado']} PORTAO1_4_4={portao1}", flush=True)


if __name__ == "__main__":
    main()
