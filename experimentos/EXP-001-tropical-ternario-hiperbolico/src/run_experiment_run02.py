"""Orquestrador da rodada run_02 do EXP-001 (sem tocar em resultados/run_01/).

Treina os 3 novos modelos:
  - Hyp-T3-Shift      (escala diadica por neuronio via bit-shift 2^k, STE monotonico)
  - Hyp-T3-Shift-RMS  (idem + normalizacao tangente RMS por potencia de 2)
  - Hyp-T3-MaxBlock   (2 blocos ternarios com bit-shift + max-pooling)
e compara com resultados ja existentes de Euc-FP32, Euc-T3 e Hyp-FP32 (run_01),
reutilizando os resultados da run_01 sem retreina-los.

Uso:
    python -m src.run_experiment_run02
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import concurrent.futures
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch

from .parallel_worker import init_worker
from .run_experiment import (
    BALANCED_TREES,
    CURVATURES,
    DEFAULT_HP,
    DIMS,
    EXP_DIR,
    HIGH_DIMS,
    LOW_DIMS,
    SEEDS,
    TREES,
    _get_git_commit,
    _hardware_info,
    _library_versions,
    _mean,
    _run_tasks,
    _sanitize_json,
    _std,
    _utc_now,
    _write_csv,
    build_tasks,
    select_best_c,
)

NEW_MODELS = ["Hyp-T3-Shift", "Hyp-T3-Shift-RMS", "Hyp-T3-MaxBlock"]
BASELINE_MODELS = ["Euc-FP32", "Euc-T3", "Hyp-FP32"]
ALL_MODELS = BASELINE_MODELS + NEW_MODELS
HYPER_MODELS_V2 = ["Hyp-FP32"] + NEW_MODELS


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1_048_576), b""):
            h.update(chunk)
    return h.hexdigest()


def _rows_for(
    results: List[Dict[str, Any]],
    model: str,
    tree: str,
    dim: Optional[int] = None,
    c: Optional[float] = None,
) -> List[Dict[str, Any]]:
    out = []
    for row in results:
        if row["model"] != model or row["tree"] != tree:
            continue
        if dim is not None and int(row["dim"]) != int(dim):
            continue
        if c is not None:
            row_c = row.get("c")
            row_c_val = 0.0 if row_c is None else float(row_c)
            if abs(row_c_val - float(c)) > 1e-12:
                continue
        out.append(row)
    return out


def compute_invariant_analysis(
    results: List[Dict[str, Any]], hyper_models: List[str]
) -> Dict[str, Any]:
    """Analise de c*, chi, r_tilde=sqrt(c*) r_med e sqrt(c*) R_hyp por (arvore, dim)."""
    analysis: Dict[str, Any] = {}

    def _cv_block(values: List[float]) -> Dict[str, Any]:
        if not values:
            return {"n": 0, "mean": None, "std": None, "cv": None, "abaixo_15pct": None}
        mean_v = float(np.mean(values))
        std_v = float(np.std(values, ddof=0))
        cv = float(std_v / mean_v) if mean_v != 0.0 else None
        return {
            "n": len(values),
            "mean": mean_v,
            "std": std_v,
            "cv": cv,
            "cv_pct": float(cv * 100.0) if cv is not None else None,
            "abaixo_15pct": bool(cv is not None and cv < 0.15),
            "valores": values,
        }

    for model in hyper_models:
        records: List[Dict[str, Any]] = []
        c_star_detail: Dict[str, Any] = {}
        for tree in TREES:
            c_star_detail[tree] = {}
            available_dims = sorted(
                {
                    int(r["dim"])
                    for r in results
                    if r["model"] == model
                    and r["tree"] == tree
                    and r.get("c") is not None
                }
            )
            for dim in available_dims:
                rows = _rows_for(results, model, tree, dim=dim)
                if not rows:
                    continue
                c_star, summary = select_best_c(rows)
                best_rows = [
                    r for r in rows if abs(float(r["c"]) - c_star) <= 1e-12
                ]
                sqrt_c = math.sqrt(float(c_star))
                chi_values = [
                    float(r["chi"])
                    for r in best_rows
                    if r.get("chi") is not None and math.isfinite(float(r["chi"]))
                ]
                r_med_values = [
                    float(r["r_med"])
                    for r in best_rows
                    if r.get("r_med") is not None and math.isfinite(float(r["r_med"]))
                ]
                r_hyp_values = [
                    float(r["r_hyp_from_rmed"])
                    for r in best_rows
                    if r.get("r_hyp_from_rmed") is not None
                    and math.isfinite(float(r["r_hyp_from_rmed"]))
                ]
                r_med_mean = float(np.mean(r_med_values)) if r_med_values else None
                r_hyp_mean = float(np.mean(r_hyp_values)) if r_hyp_values else None
                chi_mean = float(np.mean(chi_values)) if chi_values else None
                chi_std = float(np.std(chi_values, ddof=0)) if chi_values else None
                r_tilde_seeds = [sqrt_c * v for v in r_med_values]
                sqrt_c_r_hyp_seeds = [sqrt_c * v for v in r_hyp_values]
                r_tilde_mean = sqrt_c * r_med_mean if r_med_mean is not None else None
                sqrt_c_r_hyp_mean = (
                    sqrt_c * r_hyp_mean if r_hyp_mean is not None else None
                )
                record = {
                    "model": model,
                    "tree": tree,
                    "depth_max": int(best_rows[0]["depth_max"]),
                    "n_nodes": int(best_rows[0]["n_nodes"]),
                    "b_effective": float(best_rows[0]["b_effective"]),
                    "dim": int(dim),
                    "c_star": float(c_star),
                    "r_med_mean": r_med_mean,
                    "r_hyp_from_rmed_mean": r_hyp_mean,
                    "chi_mean": chi_mean,
                    "chi_std_seeds": chi_std,
                    "r_tilde_mean": r_tilde_mean,
                    "r_tilde_std_seeds": _std(r_tilde_seeds),
                    "sqrt_c_r_hyp_mean": sqrt_c_r_hyp_mean,
                    "sqrt_c_r_hyp_std_seeds": _std(sqrt_c_r_hyp_seeds),
                    "mAP_hard_mean": summary["mAP_hard_mean"],
                    "distortion_val_hard_mean": summary["distortion_val_hard_mean"],
                    "ancestry_auc_val_hard_mean": summary["ancestry_auc_val_hard_mean"],
                    "selecao_c": summary["tabela_curvaturas"],
                }
                records.append(record)
                c_star_detail[tree][str(dim)] = {
                    "c_star": float(c_star),
                    "chi_mean": chi_mean,
                    "r_tilde_mean": r_tilde_mean,
                    "sqrt_c_r_hyp_mean": sqrt_c_r_hyp_mean,
                }

        low_records = [r for r in records if int(r["dim"]) in LOW_DIMS]
        balanced_low = [r for r in low_records if r["tree"] in BALANCED_TREES]
        balanced_all = [r for r in records if r["tree"] in BALANCED_TREES]
        variants = {
            "dims_4_8_16_todas_arvores": low_records,
            "dims_4_8_16_arvores_balanceadas": balanced_low,
            "todas_dims_arvores_balanceadas": balanced_all,
            "todas_dims_todas_arvores": records,
        }

        def _triple_cv(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
            return {
                "chi": _cv_block(
                    [
                        float(r["chi_mean"])
                        for r in recs
                        if r.get("chi_mean") is not None
                        and math.isfinite(float(r["chi_mean"]))
                    ]
                ),
                "r_tilde": _cv_block(
                    [
                        float(r["r_tilde_mean"])
                        for r in recs
                        if r.get("r_tilde_mean") is not None
                        and math.isfinite(float(r["r_tilde_mean"]))
                    ]
                ),
                "sqrt_c_r_hyp": _cv_block(
                    [
                        float(r["sqrt_c_r_hyp_mean"])
                        for r in recs
                        if r.get("sqrt_c_r_hyp_mean") is not None
                        and math.isfinite(float(r["sqrt_c_r_hyp_mean"]))
                    ]
                ),
            }

        analysis[model] = {
            "registros_por_arvore_dim": records,
            "c_star_por_arvore_dim": c_star_detail,
            "cv": {name: _triple_cv(recs) for name, recs in variants.items()},
        }
    return analysis


def compute_model_dim_summary_v2(
    results: List[Dict[str, Any]], inv_analysis: Dict[str, Any]
) -> List[Dict[str, Any]]:
    chosen_c: Dict[Tuple[str, str, int], float] = {}
    for model, info in inv_analysis.items():
        detail = info["c_star_por_arvore_dim"]
        for tree, dim_map in detail.items():
            for dim_str, rec in dim_map.items():
                chosen_c[(model, tree, int(dim_str))] = float(rec["c_star"])

    summary: List[Dict[str, Any]] = []
    for model in ALL_MODELS:
        is_hyp = model.startswith("Hyp-")
        for dim in DIMS:
            rows: List[Dict[str, Any]] = []
            for tree in TREES:
                if is_hyp:
                    key = (model, tree, int(dim))
                    if key not in chosen_c:
                        continue
                    rows.extend(
                        _rows_for(results, model, tree, dim=dim, c=chosen_c[key])
                    )
                else:
                    rows.extend(_rows_for(results, model, tree, dim=dim, c=0.0))
            if not rows:
                continue
            sample = rows[0]
            summary.append(
                {
                    "model": model,
                    "dim": int(dim),
                    "n_runs": len(rows),
                    "mAP_hard_mean": _mean(r.get("mAP_hard") for r in rows),
                    "mAP_hard_std": _std(r.get("mAP_hard") for r in rows),
                    "distortion_all_hard_mean": _mean(
                        r.get("distortion_all_hard") for r in rows
                    ),
                    "distortion_val_hard_mean": _mean(
                        r.get("distortion_val_hard") for r in rows
                    ),
                    "distortion_val_hard_std": _std(
                        r.get("distortion_val_hard") for r in rows
                    ),
                    "ancestry_auc_val_hard_mean": _mean(
                        r.get("ancestry_auc_val_hard") for r in rows
                    ),
                    "ancestry_auc_val_hard_std": _std(
                        r.get("ancestry_auc_val_hard") for r in rows
                    ),
                    "mAP_soft_mean": _mean(r.get("mAP_soft") for r in rows),
                    "gap_mAP_soft_minus_hard_mean": _mean(
                        r.get("gap_mAP_soft_minus_hard") for r in rows
                    ),
                    "effective_kb": float(sample["effective_kb"]),
                    "theoretical_weight_bits": float(
                        sample["theoretical_weight_bits"]
                    ),
                    "effective_bits": float(sample["effective_bits"]),
                    "matrix_muls": int(sample["matrix_muls"]),
                    "scalar_muls": int(sample["scalar_muls"]),
                    "total_layer_muls": int(sample["total_layer_muls"]),
                    "shifts": int(sample.get("shifts", 0)),
                    "rms_shifts": int(sample.get("rms_shifts", 0)),
                    "total_shifts": int(sample.get("total_shifts", 0)),
                    "adds_subs": int(sample["adds_subs"]),
                    "max_cmps": int(sample["max_cmps"]),
                    "weight_zero_fraction_mean": _mean(
                        r.get("weight_zero_fraction") for r in rows
                    ),
                    "eta_bit_mean": _mean(r.get("eta_bit") for r in rows),
                }
            )
    return summary


def compute_curvature_summary_d16(
    results: List[Dict[str, Any]], models: List[str]
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for model in models:
        rows: List[Dict[str, Any]] = []
        for tree in TREES:
            rows.extend(_rows_for(results, model, tree, dim=16))
        per_c: List[Dict[str, Any]] = []
        for c in CURVATURES:
            group = [
                r
                for r in rows
                if r.get("c") is not None and abs(float(r["c"]) - c) < 1e-12
            ]
            if not group:
                continue
            per_c.append(
                {
                    "c": float(c),
                    "n_runs": len(group),
                    "mAP_hard_mean": _mean(r.get("mAP_hard") for r in group),
                    "mAP_hard_std": _std(r.get("mAP_hard") for r in group),
                    "distortion_val_hard_mean": _mean(
                        r.get("distortion_val_hard") for r in group
                    ),
                    "ancestry_auc_val_hard_mean": _mean(
                        r.get("ancestry_auc_val_hard") for r in group
                    ),
                    "ancestry_auc_val_hard_std": _std(
                        r.get("ancestry_auc_val_hard") for r in group
                    ),
                }
            )
        out[model] = per_c
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestrador run_02 EXP-001")
    parser.add_argument(
        "--scope",
        choices=["auto", "budget", "full"],
        default="auto",
    )
    parser.add_argument("--budget-seconds", type=float, default=1200.0)
    parser.add_argument(
        "--workers",
        type=int,
        default=min(8, max(1, os.cpu_count() or 1)),
    )
    parser.add_argument("--steps", type=int, default=DEFAULT_HP["steps"])
    parser.add_argument("--lr", type=float, default=DEFAULT_HP["lr"])
    parser.add_argument(
        "--batch-dist-pairs", type=int, default=DEFAULT_HP["batch_dist_pairs"]
    )
    parser.add_argument(
        "--batch-anc-pairs", type=int, default=DEFAULT_HP["batch_anc_pairs"]
    )
    parser.add_argument("--tau-start", type=float, default=DEFAULT_HP["tau_start"])
    parser.add_argument("--tau-end", type=float, default=DEFAULT_HP["tau_end"])
    parser.add_argument("--lambda-anc", type=float, default=DEFAULT_HP["lambda_anc"])
    parser.add_argument("--lambda-root", type=float, default=DEFAULT_HP["lambda_root"])
    parser.add_argument(
        "--run-dir",
        type=str,
        default=str(EXP_DIR / "resultados" / "run_02"),
    )
    args = parser.parse_args()

    t_start_total = time.perf_counter()
    timestamp = _utc_now()
    run_dir = Path(args.run_dir)
    if not run_dir.is_absolute():
        run_dir = EXP_DIR / run_dir
    result_json = run_dir / "resultado_exp001_run_02.json"
    if result_json.exists():
        raise FileExistsError(
            f"Resultado da run_02 ja existe e nao pode ser sobrescrito: {result_json}"
        )
    run_dir.mkdir(parents=True, exist_ok=True)

    run01_json = EXP_DIR / "resultados" / "run_01" / "resultado_exp001_run_01.json"
    if not run01_json.exists():
        raise FileNotFoundError(f"run_01 JSON nao encontrado: {run01_json}")
    run01_sha_before = _sha256_file(run01_json)
    with open(run01_json, "r", encoding="utf-8") as fh:
        run01_payload = json.load(fh)
    baseline_rows = [
        dict(r) for r in run01_payload["resultados"] if r["model"] in BASELINE_MODELS
    ]
    for row in baseline_rows:
        row["origem"] = "run_01"
    print(
        f"[run_02] baselines reutilizados de run_01: {len(baseline_rows)} execucoes",
        flush=True,
    )

    hyperparams = {
        "steps": int(args.steps),
        "lr": float(args.lr),
        "batch_dist_pairs": int(args.batch_dist_pairs),
        "batch_anc_pairs": int(args.batch_anc_pairs),
        "tau_start": float(args.tau_start),
        "tau_end": float(args.tau_end),
        "lambda_anc": float(args.lambda_anc),
        "lambda_root": float(args.lambda_root),
    }
    stage1_tasks = build_tasks(
        NEW_MODELS, TREES, LOW_DIMS, hyperparams, curvatures=CURVATURES, seeds=SEEDS
    )
    full_remaining_tasks = build_tasks(
        NEW_MODELS, TREES, HIGH_DIMS, hyperparams, curvatures=CURVATURES, seeds=SEEDS
    )
    total_full_new_tasks = len(stage1_tasks) + len(full_remaining_tasks)

    workers = max(1, int(args.workers))
    torch.set_num_threads(1)
    t0 = time.perf_counter()
    stage1_results: List[Dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers, initializer=init_worker
    ) as executor:
        stage1_results = _run_tasks(executor, stage1_tasks, "run02_estagio1_d4_8_16")
        stage1_wall = time.perf_counter() - t0

        best_c_by_model_tree: Dict[Tuple[str, str], float] = {}
        best_c_details: Dict[str, Dict[str, Any]] = {}
        for model in NEW_MODELS:
            best_c_details[model] = {}
            for tree in TREES:
                rows = _rows_for(stage1_results, model, tree)
                c_star, summary = select_best_c(rows)
                best_c_by_model_tree[(model, tree)] = c_star
                best_c_details[model][tree] = {
                    "c_star": c_star,
                    "mAP_hard_mean": summary["mAP_hard_mean"],
                    "distortion_val_hard_mean": summary["distortion_val_hard_mean"],
                    "ancestry_auc_val_hard_mean": summary[
                        "ancestry_auc_val_hard_mean"
                    ],
                }

        avg_task_cpu = float(
            np.mean([float(r["elapsed_sec"]) for r in stage1_results])
        )
        high_dim_cost_factor = 3.0
        projected_remaining_cpu = (
            avg_task_cpu * high_dim_cost_factor * len(full_remaining_tasks)
        )
        projected_remaining_wall = projected_remaining_cpu / workers
        projected_total_wall = stage1_wall + projected_remaining_wall

        if args.scope == "full":
            apply_budget_policy = False
        elif args.scope == "budget":
            apply_budget_policy = True
        else:
            apply_budget_policy = projected_total_wall > float(args.budget_seconds)

        print(
            f"[run_02 orcamento] estagio1_wall={stage1_wall:.1f}s "
            f"avg_run_cpu={avg_task_cpu:.2f}s "
            f"proj_grade_completa_novos={projected_total_wall:.1f}s "
            f"budget={args.budget_seconds:.0f}s -> "
            f"{'POLITICA_ORCAMENTO' if apply_budget_policy else 'GRADE_COMPLETA'}",
            flush=True,
        )

        if apply_budget_policy:
            high_tasks = build_tasks(
                NEW_MODELS,
                TREES,
                HIGH_DIMS,
                hyperparams,
                curvatures=CURVATURES,
                seeds=SEEDS,
                best_c_by_model_tree=best_c_by_model_tree,
            )
            scope_mode = "varredura_completa_c_em_d_4_8_16_e_d_32_64_nos_melhores_c_estrela"
        else:
            high_tasks = full_remaining_tasks
            scope_mode = "grade_completa_todas_dimensoes_e_curvaturas"

        t1 = time.perf_counter()
        high_results = _run_tasks(executor, high_tasks, "run02_estagio2_d32_64")
        stage2_wall = time.perf_counter() - t1

    for row in stage1_results + high_results:
        row["origem"] = "run_02"
    new_results = stage1_results + high_results
    combined_results = new_results + baseline_rows
    print(
        f"[run_02] novas execucoes: {len(new_results)} | combinadas: {len(combined_results)}",
        flush=True,
    )

    inv_analysis = compute_invariant_analysis(combined_results, HYPER_MODELS_V2)
    model_dim_summary = compute_model_dim_summary_v2(combined_results, inv_analysis)
    curvature_summary = compute_curvature_summary_d16(new_results, NEW_MODELS)

    reference_rows = [
        r
        for r in baseline_rows
        if r["model"] == "Euc-FP32" and int(r["dim"]) == 64
    ]
    reference = {
        "model": "Euc-FP32",
        "dim": 64,
        "n_runs": len(reference_rows),
        "mAP_hard_mean": _mean(r.get("mAP_hard") for r in reference_rows),
        "distortion_val_hard_mean": _mean(
            r.get("distortion_val_hard") for r in reference_rows
        ),
        "ancestry_auc_val_hard_mean": _mean(
            r.get("ancestry_auc_val_hard") for r in reference_rows
        ),
        "effective_kb": (
            float(reference_rows[0]["effective_kb"]) if reference_rows else None
        ),
        "matrix_muls": (
            int(reference_rows[0]["matrix_muls"]) if reference_rows else None
        ),
        "total_layer_muls": (
            int(reference_rows[0]["total_layer_muls"]) if reference_rows else None
        ),
    }

    def _passa_desempenho(row: Dict[str, Any]) -> Dict[str, Any]:
        ref_map = reference["mAP_hard_mean"]
        ref_dist = reference["distortion_val_hard_mean"]
        ref_auc = reference["ancestry_auc_val_hard_mean"]
        mAP = row.get("mAP_hard_mean")
        dist = row.get("distortion_val_hard_mean")
        auc = row.get("ancestry_auc_val_hard_mean")
        passa_map = bool(
            mAP is not None and ref_map is not None and mAP >= ref_map
        )
        passa_dist_auc = bool(
            dist is not None
            and auc is not None
            and ref_dist is not None
            and ref_auc is not None
            and dist <= ref_dist
            and auc >= ref_auc
        )
        return {
            "passa_mAP": passa_map,
            "passa_distorcao_e_auc": passa_dist_auc,
            "passa_desempenho": bool(passa_map or passa_dist_auc),
        }

    def _bits_e_muls_ok(row: Dict[str, Any]) -> Dict[str, Any]:
        ref_kb = reference["effective_kb"]
        kb = row.get("effective_kb")
        bits_ok = bool(
            kb is not None
            and ref_kb is not None
            and float(kb) < 0.05 * float(ref_kb)
        )
        muls_ok = int(row.get("total_layer_muls", -1)) == 0
        return {
            "kb": kb,
            "fracao_bits_vs_ref": (
                float(kb) / float(ref_kb) if kb is not None and ref_kb else None
            ),
            "bits_menos_5pct": bits_ok,
            "mul_zero": muls_ok,
            "ok_orcamento": bool(bits_ok and muls_ok),
        }

    candidates_new = [s for s in model_dim_summary if s["model"] in NEW_MODELS]
    candidates_d_le_16 = [s for s in candidates_new if int(s["dim"]) <= 16]
    criticos_le16 = []
    for row in sorted(
        candidates_d_le_16, key=lambda r: r.get("mAP_hard_mean") or -1.0, reverse=True
    ):
        entry = dict(row)
        entry.update(_bits_e_muls_ok(row))
        entry.update(_passa_desempenho(row))
        entry["passa_criterio_1"] = bool(
            entry["ok_orcamento"] and entry["passa_desempenho"]
        )
        criticos_le16.append(entry)

    criticos_pareto = []
    for row in sorted(
        candidates_new, key=lambda r: r.get("mAP_hard_mean") or -1.0, reverse=True
    ):
        if int(row["dim"]) == 32:
            entry = dict(row)
            entry.update(_bits_e_muls_ok(row))
            entry.update(_passa_desempenho(row))
            entry["passa_criterio_1b"] = bool(
                entry["ok_orcamento"] and entry["passa_desempenho"]
            )
            criticos_pareto.append(entry)
    d32_orcamento = [
        x for x in criticos_pareto if x["bits_menos_5pct"] and x["mul_zero"]
    ]

    criterion1 = {
        "referencia_euc_fp32_d64": reference,
        "bit_budget_5pct_kb": (
            0.05 * reference["effective_kb"]
            if reference["effective_kb"] is not None
            else None
        ),
        "candidatos_d_ate_16": criticos_le16,
        "melhor_d_ate_16": criticos_le16[0] if criticos_le16 else None,
        "passa_algum_modelo_novo": any(
            x["passa_criterio_1"] for x in criticos_le16
        ),
    }
    criterion1b = {
        "referencia_euc_fp32_d64": reference,
        "bit_budget_5pct_kb": criterion1["bit_budget_5pct_kb"],
        "candidatos_d32_no_orcamento_bits": d32_orcamento,
        "passa_algum_modelo_d32": any(
            x["passa_criterio_1b"] for x in d32_orcamento
        ),
    }

    criterion2b = {}
    for model in HYPER_MODELS_V2:
        cv = inv_analysis[model]["cv"]
        summary_model = {}
        for var_name, blocks in cv.items():
            rt = blocks["r_tilde"]
            summary_model[var_name] = {
                "r_tilde_cv": rt["cv"],
                "r_tilde_cv_pct": rt["cv_pct"],
                "r_tilde_mean": rt["mean"],
                "r_tilde_std": rt["std"],
                "abaixo_15pct": rt["abaixo_15pct"],
                "sqrt_c_r_hyp_cv": blocks["sqrt_c_r_hyp"]["cv"],
                "chi_cv": blocks["chi"]["cv"],
            }
        criterion2b[model] = summary_model

    elapsed_total = time.perf_counter() - t_start_total
    run01_sha_after = _sha256_file(run01_json)
    if run01_sha_after != run01_sha_before:
        raise RuntimeError("run_01 foi modificado durante a run_02 — abortando!")

    audit_path = run_dir / "auditoria_r_tilde_run01.json"
    audit_payload = None
    if audit_path.exists():
        with open(audit_path, "r", encoding="utf-8") as fh:
            audit_payload = json.load(fh)

    black_box = {
        "experimento": "EXP-001-tropical-ternario-hiperbolico",
        "run": "run_02",
        "git_commit": _get_git_commit(),
        "timestamp": timestamp,
        "timestamp_conclusao": _utc_now(),
        "seeds": SEEDS,
        "hardware": _hardware_info(),
        "versoes_bibliotecas": _library_versions(),
        "hiperparametros": {
            **hyperparams,
            "in_dim": 32,
            "novos_modelos": NEW_MODELS,
            "modelos_referencia_run01": BASELINE_MODELS,
            "trees": TREES,
            "dims": DIMS,
            "curvatures": CURVATURES,
            "seeds": SEEDS,
            "arquitetura": "2 camadas 32 -> d -> d",
            "selecao_c_estrela": (
                "maximizar mAP_hard medio; desempate: menor distortion_val_hard, "
                "maior ancestry_auc_val_hard, menor c"
            ),
            "workers": workers,
            "scope_solicitado": args.scope,
            "budget_seconds": float(args.budget_seconds),
        },
        "tempo_execucao_segundos": float(elapsed_total),
        "run_01_integridade": {
            "json_sha256_inicio": run01_sha_before,
            "json_sha256_fim": run01_sha_after,
            "intacto": True,
            "git_commit_run_01": run01_payload.get("git_commit"),
        },
        "escopo": {
            "modo": scope_mode,
            "politica_de_orcamento_aplicada": bool(apply_budget_policy),
            "dims_varredura_completa_c": LOW_DIMS,
            "dims_avaliadas": DIMS,
            "dims_alta_dimensao": HIGH_DIMS,
            "curvaturas": CURVATURES,
            "n_execucoes_novas_estagio1": len(stage1_results),
            "n_execucoes_novas_estagio2": len(high_results),
            "n_execucoes_novas_total": len(new_results),
            "n_execucoes_referencia_run01_reutilizadas": len(baseline_rows),
            "n_execucoes_combinadas_total": len(combined_results),
            "n_grade_completa_novos_teorica": total_full_new_tasks,
            "tempo_estagio1_segundos": float(stage1_wall),
            "tempo_estagio2_segundos": float(stage2_wall),
            "tempo_estimado_grade_completa_novos_segundos": float(
                projected_total_wall
            ),
            "orcamento_segundos": float(args.budget_seconds),
            "baselines_reutilizados": BASELINE_MODELS,
            "c_star_por_modelo_arvore_usado_em_d32_64": (
                {
                    model: {tree: info for tree, info in tree_map.items()}
                    for model, tree_map in best_c_details.items()
                }
                if apply_budget_policy
                else {}
            ),
            "observacao": (
                "run_02 treina apenas os 3 novos modelos; Euc-FP32, Euc-T3 e Hyp-FP32 "
                "sao carregados de run_01 (mesmas arvores, seeds e protocolo)."
            ),
        },
        "auditoria_r_tilde_run01": audit_payload,
        "criterio1_original": criterion1,
        "criterio1b_pareto_puro": criterion1b,
        "criterio2b_invariante_revisado": criterion2b,
        "analise_invariantes": inv_analysis,
        "resumo_por_modelo_dim": model_dim_summary,
        "resumo_curvatura_d16": curvature_summary,
        "resultados_run_02": new_results,
        "resultados_referencia_run_01": baseline_rows,
    }

    json_path = result_json
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(black_box), fh, indent=2, ensure_ascii=False)

    _write_csv(
        run_dir / "resultados_brutos_run_02.csv",
        _sanitize_json(new_results),
    )
    _write_csv(
        run_dir / "resultados_comparacao_run_02.csv",
        _sanitize_json(combined_results),
    )
    _write_csv(
        run_dir / "resumo_por_modelo_dim_run02.csv",
        _sanitize_json(model_dim_summary),
    )
    print(f"[run_02] JSON salvo em {json_path}", flush=True)

    from .plot_results_run02 import generate_plots

    plot_paths = generate_plots(run_dir)
    print(f"[run_02] graficos gerados: {[p.name for p in plot_paths]}", flush=True)

    black_box["tempo_execucao_segundos"] = float(time.perf_counter() - t_start_total)
    black_box["timestamp_conclusao"] = _utc_now()
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(black_box), fh, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
