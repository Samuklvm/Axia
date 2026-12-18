"""Orquestrador da run_08 do EXP-002 (DualSparse + IsoCSD-16 v8 + p_i + CoordFreeze)."""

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
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from .exp001_bridge import build_pair_splits, generate_all_trees
from .layers_run08 import (
    S5D10 as S5,
    S5D12,
    S7D12 as S7,
    STATIC_V8 as STATIC_V7,
    HypT3DualSparseIso16Model,
    audit_dualsparse_iso16_ops_and_memory,
)
from .ood_ultrahard_run04 import ALL_OOD_KINDS, evaluate_anti_alucination_ultrahard
from .post_run08 import COORD_FREEZE_ETAS, post_training_evaluate_run08
from .run_experiment_exp002 import (
    _find_summary, _sanitize_json, _run_pool, _utc_now, _write_csv,
)
from .run_experiment_exp002_run02 import benchmark_latency
from .run_experiment_exp002_run04 import _aggregate_ood, _aggregate_ops, _stat_block
from .train_exp002 import configure_deterministic_torch
from .train_run02 import RUN02_EPS_STOP
from .train_run08 import (
    LAMBDA_ANC_08, LAMBDA_DIST_08, LAMBDA_EQ_08, LAMBDA_GROMOV_08,
    LAMBDA_RAD_08, LAMBDA_RAD_ANC_08, LAMBDA_ROOT_08, RAD_ANC_MARGIN_08,
    RADIAL_FLOOR_08, RADIAL_CEIL_08, RUN08_LR, RUN08_MODELS as NEW_MODELS,
    train_and_evaluate_single_run08,
)
import src.run_experiment_exp002 as base

RUN = "run_08"
SEEDS = [42, 137, 2026]
TREES = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
ALL_TREES = list(TREES)
DIMS_HYP = [32]
CURVATURES = [0.05, 0.1, 0.25, 0.5]
ALL_MODELS = list(NEW_MODELS) + [STATIC_V7]
POST_MODELS = list(NEW_MODELS) + [STATIC_V7]
EPS_VALUES = list(RUN02_EPS_STOP)
EXTRAP_ITERS = 128
DEFAULT_STEPS = 450
STATIC_DIM = 32

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
EXP001_DIR = REPO_ROOT / "experimentos" / "EXP-001-tropical-ternario-hiperbolico"
DEFAULT_RUN_DIR = EXP_DIR / "resultados" / RUN
RUN04_JSON_PATH = EXP_DIR / "resultados" / "run_04" / "resultado_exp002_run_04.json"
RUN05_JSON_PATH = EXP_DIR / "resultados" / "run_05" / "resultado_exp002_run_05.json"
RUN08_JSON_PATH = EXP_DIR / "resultados" / "run_08" / "resultado_exp002_run_08.json"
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
            if "/resultados/run_08/" in rel or rel.endswith("/resultados/run_08"):
                continue
            out[rel] = _sha256_file(p)
    return out


def build_train_tasks() -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = []
    for model in NEW_MODELS + [STATIC_V7]:
        for tree in TREES:
            for c in CURVATURES:
                for seed in SEEDS:
                    tasks.append({"model": model, "tree": tree, "dim": STATIC_DIM, "c": float(c), "seed": int(seed)})
    return tasks


def _run_train_task(cfg: Dict[str, Any]) -> Dict[str, Any]:
    configure_deterministic_torch()
    from .exp001_bridge import generate_all_trees as _gen

    tree = _gen()[cfg["tree"]]
    row = train_and_evaluate_single_run08(
        model_name=cfg["model"], tree=tree, hidden_dim=int(cfg["dim"]), c=float(cfg["c"]),
        seed=int(cfg["seed"]), steps=DEFAULT_STEPS, lr=RUN08_LR,
        lambda_dist=LAMBDA_DIST_08, lambda_anc=LAMBDA_ANC_08,
        lambda_rad_anc=LAMBDA_RAD_ANC_08, m_rad=RAD_ANC_MARGIN_08,
        lambda_gromov=LAMBDA_GROMOV_08, lambda_root=LAMBDA_ROOT_08,
        lambda_rad=LAMBDA_RAD_08, lambda_eq=LAMBDA_EQ_08,
    )
    row["origem"] = "treinado_exp002_run_08"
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
    row, model = train_and_evaluate_single_run08(
        model_name=cfg["model"], tree=tree, hidden_dim=int(cfg["dim"]), c=float(cfg["c"]),
        seed=int(cfg["seed"]), steps=DEFAULT_STEPS, lr=RUN08_LR,
        lambda_dist=LAMBDA_DIST_08, lambda_anc=LAMBDA_ANC_08,
        lambda_rad_anc=LAMBDA_RAD_ANC_08, m_rad=RAD_ANC_MARGIN_08,
        lambda_gromov=LAMBDA_GROMOV_08, lambda_root=LAMBDA_ROOT_08,
        lambda_rad=LAMBDA_RAD_08, lambda_eq=LAMBDA_EQ_08, return_model=True,
    )
    post = post_training_evaluate_run08(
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
    is_loop = isinstance(model, HypT3DualSparseIso16Model)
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
        rec = selection_lookup[(STATIC_V7, tree, 32)]
        for seed in SEEDS:
            tasks.append({"model": STATIC_V7, "tree": tree, "dim": 32, "c": float(rec["c_star_J"]), "seed": int(seed)})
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


def compute_criterion_A8(summary: List[Dict[str, Any]], post_agg: Dict[str, Any]) -> Dict[str, Any]:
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


def compute_criterion_B8(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    by_model = {m: post_agg[m]["criterio_B"] for m in NEW_MODELS if m in post_agg}
    return {"avaliado": True, "confirmado": bool(by_model and all(v["confirmado"] for v in by_model.values())),
            "por_modelo": by_model,
            "regra": "Todas as execucoes por modelo em R=8->32 e R=8->128 com ||h_t||_inf<=Lambda, lambda_hat<0, queda mAP<=0.02 e delta_l1(t=128)<1e-6."}


def compute_criterion_C8(post_agg: Dict[str, Any]) -> Dict[str, Any]:
    sv_ops = post_agg.get(STATIC_V7, {}).get("ops_agregado", {})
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
        competitive = bool((best_comp and best_comp["competitive"]) or (best_nofreeze and best_nofreeze["competitive"]))
        confirmado = bool(c.get("confirmado_sem_ops") and c.get("zero_delta_ok") and competitive)
        ops = ag.get("ops_agregado", {})
        por[model] = {
            "confirmado": confirmado, "eps_elegiveis": c.get("eps_elegiveis"),
            "raiz_por_eps": c.get("raiz_por_eps"), "zero_delta_ok": c.get("zero_delta_ok"),
            "zero_delta_resumo": ag.get("zero_delta_resumo"), "best_coord_freeze": best_comp,
            "best_no_freeze": best_nofreeze, "static_v8_adds_ref": static_adds,
            "adds_competitive_com_static": competitive,
            "ops_agregado": ops, "core_nnz_mean": ops.get("core_nnz_mean"),
        }
    return {"avaliado": True, "confirmado": bool(por and all(v["confirmado"] for v in por.values())),
            "confirmado_algum_modelo": bool(any(v["confirmado"] for v in por.values())), "por_modelo": por,
            "regra": ("Economia >=30% com queda mAP <=0.015, 0 ops em zero-delta, raiz <8 e "
                      "ADDs/SUBs adaptativos + CoordFreeze competitivos ou menores que Static-v8.")}


def compute_criterion_D8(post_agg: Dict[str, Any]) -> Dict[str, Any]:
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
            "model": model, "is_control": model == STATIC_V7,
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


def main() -> None:
    parser = argparse.ArgumentParser(description="EXP-002 run_08 (DualSparse + IsoCSD-16 v8 + p_i + CoordFreeze)")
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
    json_path = run_dir / "resultado_exp002_run_08.json"
    if json_path.exists() and not args.force:
        raise FileExistsError(f"{json_path} ja existe; use --force.")
    timestamp_inicio = _utc_now(); wall_start = time.perf_counter()
    prev_before = _prev_results_snapshot()
    tasks = build_train_tasks()
    print(f"Total de tarefas de treino: {len(tasks)}", flush=True)
    t0 = time.perf_counter(); train_results = _run_pool(_run_train_task, tasks, args.workers, "treino"); train_wall = time.perf_counter() - t0
    base.MODEL_ORDER = list(ALL_MODELS); train_results.sort(key=base._sort_key_train)
    cache_dir = Path(tempfile.gettempdir()) / "opencode"; cache_dir.mkdir(parents=True, exist_ok=True)
    with open(cache_dir / "exp002_run08_cache_train.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(train_results), fh, ensure_ascii=False)
    print(f"Treino concluido: {len(train_results)} em {train_wall:.1f}s", flush=True)
    selection_records, selection_lookup = base.analyze_curvature_selection(train_results)
    selected_rows = base.build_selected_rows(train_results, selection_lookup)
    summary_tree_dim, summary_model_dim = base.group_selected_summaries(selected_rows, selection_lookup)
    post_tasks = build_post_tasks(selection_lookup)
    print(f"Pos-treino: {len(post_tasks)} execucoes", flush=True)
    t0 = time.perf_counter(); post_runs = _run_pool(_run_post_task, post_tasks, args.workers, "pos-treino"); post_wall = time.perf_counter() - t0
    post_runs.sort(key=lambda r: (r["model"], TREES.index(r["tree"]) if r["tree"] in TREES else 99, int(r["seed"])))
    with open(cache_dir / "exp002_run08_cache_post.json", "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(post_runs), fh, ensure_ascii=False)
    post_agg = aggregate_post_runs(post_runs)
    print(f"Pos-treino concluido em {post_wall:.1f}s", flush=True)
    A8 = compute_criterion_A8(summary_model_dim, post_agg)
    B8 = compute_criterion_B8(post_agg)
    C8 = compute_criterion_C8(post_agg)
    D8 = compute_criterion_D8(post_agg)
    portao1 = bool(A8["confirmado"] and B8["confirmado"] and C8["confirmado"] and D8["confirmado"])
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
            rows_out.append({"model": r["model"], "tree": r["tree"], "dim": r["dim"], "c": r["c"], "seed": r["seed"], "max_norm_inf": ex[f"max_norm_inf_{tkey}"], "lambda_hat": ex["lambda_hat"], f"mAP_t{tlabel}": ex[f"mAP_t{tlabel}"], f"distortion_t{tlabel}": ex[f"distortion_t{tlabel}"], f"queda_mAP_t8_para_t{tlabel}": ex[f"queda_mAP_t8_para_{tkey}"], f"max_norm_ok_{tkey}": ex[f"max_norm_ok_{tkey}"], f"queda_mAP_ok_{tkey}": ex[f"queda_mAP_ok_{tkey}"], "lambda_negativo": ex["lambda_negativo"], "iso16_index": (ex.get("readout_hard") or {}).get("index")})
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
        {"criterio": "A8", "confirmado": A8["confirmado"], "regra": A8["regra"]},
        {"criterio": "B8", "confirmado": B8["confirmado"], "regra": B8["regra"]},
        {"criterio": "C8", "confirmado": C8["confirmado"], "regra": C8["regra"]},
        {"criterio": "D8", "confirmado": D8["confirmado"], "regra": D8["regra"]},
        {"criterio": "PORTAO_1_4_4", "confirmado": portao1, "regra": "A8 e B8 e C8 e D8"},
    ]
    _write_csv(run_dir / "criterios_run08.csv", crit_rows, None)
    wall_total = time.perf_counter() - wall_start
    prev_after = _prev_results_snapshot()
    payload = {
        "experimento": "EXP-002-atrator-hiperbolico-laco", "run": RUN,
        "descricao": "EXP-002 run_08: DualSparse (W_in Top-K_in 10/12 + W_core K 5/7) + IsoCSD-16 v8 unimodular + amortecimento diádico p_i + tau0=4.0 + perda v8.",
        "teoria": "docs/teoria/02_atrator_hiperbolico_ternario_delta.md",
        "hipotese": "experimentos/EXP-002-atrator-hiperbolico-laco/hipotese_run08.md",
        "timestamp_inicio": timestamp_inicio, "timestamp_conclusao": _utc_now(),
        "tempo_execucao_segundos": float(wall_total),
        "tempo_treino_wall_segundos": float(train_wall), "tempo_pos_treino_wall_segundos": float(post_wall),
        "git_commit_inicio": base._get_git_commit(), "git_commit_fim": base._get_git_commit(),
        "seeds": SEEDS, "hardware": base._hardware_info(), "versoes_bibliotecas": base._library_versions(),
        "hiperparametros": {
            "steps": DEFAULT_STEPS, "lr": RUN08_LR, "warmup_lr_steps": 25, "lr_min": 0.004,
            "grad_clip_norm": 2.0, "quant_warmup_steps": 80, "readout_quant_start": 80,
            "batch_dist_pairs": 2048, "batch_anc_pairs": 512, "batch_edge_pairs": 256,
            "estratos_dist": {"uniformes": 0.65, "locais_d_le_2": 0.15, "ancestrais": 0.20},
            "lambda_dist": LAMBDA_DIST_08, "lambda_anc": LAMBDA_ANC_08,
            "lambda_rad_anc": LAMBDA_RAD_ANC_08, "m_rad": RAD_ANC_MARGIN_08,
            "lambda_gromov": LAMBDA_GROMOV_08, "lambda_root": LAMBDA_ROOT_08,
            "lambda_rad": LAMBDA_RAD_08, "lambda_eq": LAMBDA_EQ_08,
            "radial_floor": RADIAL_FLOOR_08, "radial_ceil": RADIAL_CEIL_08,
            "Lambda_tangente": 4.0, "tau0_parada": 4.0, "root_eq_weight": 0.05,
            "dual_sparse": {"K_in": [10, 12], "K_core": [5, 7], "p_i": [1, 2], "p_bits": 32.0},
            "fwht": False, "g_spec": False,
            "iso16_v8": {"bits": 4.0, "alpha_soft_init": 0.50, "wd_alpha": 0.0,
                         "alpha_map": "0.25 + 1.25*sigmoid(u)",
                         "table": [0.25,0.3125,0.34375,0.375,0.40625,0.4375,0.5,0.5625,
                                   0.625,0.75,0.875,1.0,1.125,1.25,1.375,1.5]},
            "coord_freeze_etas": COORD_FREEZE_ETAS, "eps_parada": EPS_VALUES,
            "R_extrapolacao": EXTRAP_ITERS, "dims": [32], "curvaturas": CURVATURES, "arvores": TREES,
            "seeds": SEEDS, "modelos_novos": NEW_MODELS, "controle": STATIC_V7,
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
        "criterios": {"A8": A8, "B8": B8, "C8": C8, "D8": D8, "portao_1_4_4": portao1},
        "pos_treino": {"modelos": POST_MODELS, "execucoes": post_runs, "agregado_por_modelo": post_agg},
        "arquivos_gerados": [
            "resultado_exp002_run_08.json", "resultados_por_execucao.csv", "resultados_selecionados.csv",
            "selecao_curvatura.csv", "resumo_por_modelo_dim_arvore.csv", "resumo_por_modelo_dim.csv",
            "extrapolacao_r8_para_r32.csv", "extrapolacao_r8_para_r128.csv", "extrapolacao_curvas.csv",
            "parada_adaptativa_resumo.csv", "coord_freeze_resumo.csv", "zero_delta.csv",
            "ood_ultrahard_por_execucao.csv", "ood_ultrahard_resumo.csv", "latencia_cpu.csv", "criterios_run08.csv",
            "grafico_01_precisao_e_variancia_run08.png", "grafico_02_extrapolacao_16x_dualsparse.png",
            "grafico_03_parada_coordfreeze_ops_run08.png", "grafico_04_ood_ultrahard_risco_run08.png",
        ],
    }
    payload = _sanitize_json(payload)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"JSON salvo em {json_path}", flush=True)
    try:
        from . import plot_run08
        plot_run08.plot_01(payload, run_dir / "grafico_01_precisao_e_variancia_run08.png")
        plot_run08.plot_02(payload, run_dir / "grafico_02_extrapolacao_16x_dualsparse.png")
        plot_run08.plot_03(payload, run_dir / "grafico_03_parada_coordfreeze_ops_run08.png")
        plot_run08.plot_04(payload, run_dir / "grafico_04_ood_ultrahard_risco_run08.png")
        print("4 graficos gerados", flush=True)
    except Exception as exc:
        print(f"[aviso] falha graficos: {type(exc).__name__}: {exc}", flush=True)
    print(f"Concluido em {wall_total:.1f}s | A8={A8['confirmado']} B8={B8['confirmado']} C8={C8['confirmado']} D8={D8['confirmado']} PORTAO1_4_4={portao1}", flush=True)


if __name__ == "__main__":
    main()
