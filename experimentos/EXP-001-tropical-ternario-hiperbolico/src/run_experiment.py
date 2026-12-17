"""Orquestrador deterministico do EXP-001 (grade completa + politica de orcamento CPU).

Uso tipico (a partir da pasta do experimento):
    python -m src.run_experiment

O runner:
1. Executa a grade completa em d in {4, 8, 16} para os 5 competidores, 8 curvaturas
   (modelos hiperbolicos), 4 arvores e 3 seeds fixas [42, 137, 2026].
2. Estima o custo da grade completa em d in {32, 64}. Se exceder ~20 minutos
   (--budget-seconds 1200), aplica a politica pre-registrada em hipotese.md:
   avalia d in {32, 64} nos melhores c* encontrados para cada (modelo, arvore).
3. Grava metadados obrigatorios + resultados brutos (.json e .csv) em
   resultados/run_XX/ (nunca sobrescreve uma rodada existente).
4. Gera os 4 graficos PNG chamando src.plot_results.
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import argparse
import concurrent.futures
import csv
import ctypes
import importlib
import json
import math
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import torch

from .parallel_worker import init_worker, run_task

EXPERIMENT_ID = "EXP-001-tropical-ternario-hiperbolico"
SEEDS: List[int] = [42, 137, 2026]
TREES: List[str] = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5", "irregular_n600"]
BALANCED_TREES: List[str] = ["bal_b2_L8", "bal_b3_L6", "bal_b4_L5"]
MODELS: List[str] = ["Euc-FP32", "Euc-T3", "Hyp-FP32", "Hyp-T3-Lin", "Hyp-T3-Trop"]
HYPER_MODELS: List[str] = ["Hyp-FP32", "Hyp-T3-Lin", "Hyp-T3-Trop"]
DIMS: List[int] = [4, 8, 16, 32, 64]
LOW_DIMS: List[int] = [4, 8, 16]
HIGH_DIMS: List[int] = [32, 64]
CURVATURES: List[float] = [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0]

DEFAULT_HP: Dict[str, Any] = {
    "steps": 300,
    "lr": 2e-2,
    "batch_dist_pairs": 2048,
    "batch_anc_pairs": 512,
    "tau_start": 1.0,
    "tau_end": 0.05,
    "lambda_anc": 0.5,
    "lambda_root": 0.1,
}

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True
        ).strip()
    except Exception:
        return "unknown"


def _total_ram_gb() -> Optional[float]:
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return float(round(stat.ullTotalPhys / (1024.0 ** 3), 2))
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    kb = float(line.split()[1])
                    return float(round(kb / (1024.0 ** 2), 2))
    except Exception:
        pass
    return None


def _hardware_info() -> Dict[str, Any]:
    cpu_model = (
        platform.processor()
        or os.environ.get("PROCESSOR_IDENTIFIER", "")
        or platform.uname().processor
        or "unknown"
    )
    info: Dict[str, Any] = {
        "cpu": cpu_model,
        "cpu_logical_cores": os.cpu_count(),
        "gpu": "CUDA unavailable",
        "ram_gb": _total_ram_gb(),
        "platform": platform.platform(),
    }
    if torch.cuda.is_available():
        info["gpu"] = torch.cuda.get_device_name(0)
    return info


def _library_versions() -> Dict[str, str]:
    versions: Dict[str, str] = {"python": platform.python_version()}
    for module_name in [
        "torch",
        "numpy",
        "scipy",
        "sklearn",
        "matplotlib",
        "pandas",
        "pytest",
    ]:
        try:
            mod = importlib.import_module(module_name)
            versions[module_name] = str(getattr(mod, "__version__", "unknown"))
        except Exception:
            versions[module_name] = "not_installed"
    return versions


def _next_run_dir(base_dir: Path) -> Path:
    existing = []
    if base_dir.exists():
        for child in base_dir.iterdir():
            if child.is_dir() and child.name.startswith("run_"):
                suffix = child.name[len("run_") :]
                if suffix.isdigit():
                    existing.append(int(suffix))
    next_idx = (max(existing) + 1) if existing else 1
    return base_dir / f"run_{next_idx:02d}"


def _mean(values: Iterable[Optional[float]]) -> Optional[float]:
    clean = [
        float(v)
        for v in values
        if v is not None and isinstance(v, (int, float)) and math.isfinite(float(v))
    ]
    if not clean:
        return None
    return float(np.mean(clean))


def _std(values: Iterable[Optional[float]]) -> Optional[float]:
    clean = [
        float(v)
        for v in values
        if v is not None and isinstance(v, (int, float)) and math.isfinite(float(v))
    ]
    if not clean:
        return None
    return float(np.std(clean, ddof=0))


def _sanitize_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _sanitize_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_json(v) for v in value]
    if isinstance(value, (np.floating, float)):
        fv = float(value)
        return fv if math.isfinite(fv) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def build_tasks(
    models: List[str],
    trees: List[str],
    dims: List[int],
    hyperparams: Dict[str, Any],
    curvatures: List[float] = CURVATURES,
    seeds: List[int] = SEEDS,
    best_c_by_model_tree: Optional[Dict[Tuple[str, str], float]] = None,
) -> List[Dict[str, Any]]:
    """Constroi a lista deterministica de tarefas."""
    tasks: List[Dict[str, Any]] = []
    for tree in trees:
        for model in models:
            is_hyp = model.startswith("Hyp-")
            for dim in dims:
                if is_hyp:
                    if best_c_by_model_tree is not None:
                        c_values = [best_c_by_model_tree[(model, tree)]]
                    else:
                        c_values = curvatures
                else:
                    c_values = [0.0]
                for c in c_values:
                    for seed in seeds:
                        tasks.append(
                            {
                                "tree": tree,
                                "model": model,
                                "dim": int(dim),
                                "c": float(c),
                                "seed": int(seed),
                                "hyperparams": hyperparams,
                            }
                        )
    return tasks


def _run_tasks(
    executor: concurrent.futures.ProcessPoolExecutor,
    tasks: List[Dict[str, Any]],
    label: str,
) -> List[Dict[str, Any]]:
    if not tasks:
        return []
    print(f"[{label}] iniciando {len(tasks)} execucoes...", flush=True)
    t0 = time.perf_counter()
    futures = {executor.submit(run_task, task): idx for idx, task in enumerate(tasks)}
    results: List[Optional[Dict[str, Any]]] = [None] * len(tasks)
    done = 0
    report_step = max(1, len(tasks) // 20)
    for fut in concurrent.futures.as_completed(futures):
        idx = futures[fut]
        results[idx] = fut.result()
        done += 1
        if done % report_step == 0 or done == len(tasks):
            elapsed = time.perf_counter() - t0
            print(
                f"[{label}] {done}/{len(tasks)} concluidas em {elapsed:.1f}s "
                f"({elapsed / done:.2f}s/tarefa)",
                flush=True,
            )
    return [r for r in results if r is not None]


def select_best_c(rows: List[Dict[str, Any]]) -> Tuple[float, Dict[str, Any]]:
    """Seleciona c* maximizando mAP_hard; desempata por menor distorcao, maior AUC e menor c."""
    by_c: Dict[float, List[Dict[str, Any]]] = {}
    for row in rows:
        by_c.setdefault(float(row["c"]), []).append(row)

    best_c: Optional[float] = None
    best_key: Optional[Tuple[float, float, float, float]] = None
    best_summary: Dict[str, Any] = {}
    table: List[Dict[str, Any]] = []
    for c, group in sorted(by_c.items()):
        mAP = _mean(r["mAP_hard"] for r in group) or 0.0
        dist = _mean(r["distortion_val_hard"] for r in group)
        auc = _mean(r["ancestry_auc_val_hard"] for r in group)
        dist_score = -(dist if dist is not None else float("inf"))
        auc_score = auc if auc is not None else 0.0
        key = (mAP, dist_score, auc_score, -c)
        entry = {
            "c": c,
            "n_runs": len(group),
            "mAP_hard_mean": mAP,
            "distortion_val_hard_mean": dist,
            "ancestry_auc_val_hard_mean": auc,
        }
        table.append(entry)
        if best_key is None or key > best_key:
            best_key = key
            best_c = c
            best_summary = entry
    if best_c is None:
        raise ValueError("Nao ha linhas para selecionar c*")
    best_summary = dict(best_summary)
    best_summary["tabela_curvaturas"] = table
    return float(best_c), best_summary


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
            # Modelos euclidianos gravam c=None; para fins de filtragem equivalem a c=0.
            row_c_val = 0.0 if row_c is None else float(row_c)
            if abs(row_c_val - float(c)) > 1e-12:
                continue
        out.append(row)
    return out


def compute_chi_analysis(
    results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Calcula c* por (modelo, arvore, dimensao) e CV(chi*) por modelo."""
    analysis: Dict[str, Any] = {}
    for model in HYPER_MODELS:
        records: List[Dict[str, Any]] = []
        c_star_detail: Dict[str, Any] = {}
        for tree in TREES:
            tree_key = tree
            c_star_detail[tree_key] = {}
            available_dims = sorted(
                {
                    int(r["dim"])
                    for r in results
                    if r["model"] == model and r["tree"] == tree and r.get("c") is not None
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
                chi_values = [
                    float(r["chi"])
                    for r in best_rows
                    if r.get("chi") is not None and math.isfinite(float(r["chi"]))
                ]
                chi_mean = float(np.mean(chi_values)) if chi_values else None
                chi_std = float(np.std(chi_values, ddof=0)) if chi_values else None
                r_med_mean = _mean(r.get("r_med") for r in best_rows)
                r_hyp_mean = _mean(r.get("r_hyp_from_rmed") for r in best_rows)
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
                    "mAP_hard_mean": summary["mAP_hard_mean"],
                    "distortion_val_hard_mean": summary["distortion_val_hard_mean"],
                    "ancestry_auc_val_hard_mean": summary["ancestry_auc_val_hard_mean"],
                    "selecao_c": summary["tabela_curvaturas"],
                }
                records.append(record)
                c_star_detail[tree_key][str(dim)] = {
                    "c_star": float(c_star),
                    "chi_mean": chi_mean,
                    "r_med_mean": r_med_mean,
                    "r_hyp_from_rmed_mean": r_hyp_mean,
                }

        def _cv_block(recs: List[Dict[str, Any]]) -> Dict[str, Any]:
            vals = [
                float(r["chi_mean"])
                for r in recs
                if r.get("chi_mean") is not None and math.isfinite(float(r["chi_mean"]))
            ]
            if not vals:
                return {"n": 0, "mean": None, "std": None, "cv": None}
            mean_v = float(np.mean(vals))
            std_v = float(np.std(vals, ddof=0))
            return {
                "n": len(vals),
                "mean": mean_v,
                "std": std_v,
                "cv": float(std_v / mean_v) if mean_v != 0.0 else None,
                "valores_chi": vals,
            }

        low_records = [r for r in records if int(r["dim"]) in LOW_DIMS]
        balanced_low_records = [
            r for r in low_records if r["tree"] in BALANCED_TREES
        ]
        balanced_all_records = [
            r for r in records if r["tree"] in BALANCED_TREES
        ]
        analysis[model] = {
            "registros_por_arvore_dim": records,
            "c_star_por_arvore_dim": c_star_detail,
            "cv_chi_dims_4_8_16_todas_arvores": _cv_block(low_records),
            "cv_chi_dims_4_8_16_arvores_balanceadas": _cv_block(balanced_low_records),
            "cv_chi_todas_dims_arvores_balanceadas": _cv_block(balanced_all_records),
            "cv_chi_todas_dims_todas_arvores": _cv_block(records),
        }
    return analysis


def compute_model_dim_summary(
    results: List[Dict[str, Any]],
    chi_analysis: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Resumo por (modelo, dimensao) usando c* por (modelo, arvore, dim) para hiperbolicos."""
    # Mapa (model, tree, dim) -> c* escolhido
    chosen_c: Dict[Tuple[str, str, int], float] = {}
    for model in HYPER_MODELS:
        detail = chi_analysis[model]["c_star_por_arvore_dim"]
        for tree, dim_map in detail.items():
            for dim_str, info in dim_map.items():
                chosen_c[(model, tree, int(dim_str))] = float(info["c_star"])

    summary: List[Dict[str, Any]] = []
    for model in MODELS:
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
                    rows.extend(
                        _rows_for(results, model, tree, dim=dim, c=0.0)
                    )
            if not rows:
                continue
            audit_sample = rows[0]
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
                    "gap_mAP_soft_minus_hard_mean": _mean(
                        r.get("gap_mAP_soft_minus_hard") for r in rows
                    ),
                    "effective_kb": float(audit_sample["effective_kb"]),
                    "theoretical_weight_bits": float(
                        audit_sample["theoretical_weight_bits"]
                    ),
                    "effective_bits": float(audit_sample["effective_bits"]),
                    "matrix_muls": int(audit_sample["matrix_muls"]),
                    "scalar_muls": int(audit_sample["scalar_muls"]),
                    "total_layer_muls": int(audit_sample["total_layer_muls"]),
                    "adds_subs": int(audit_sample["adds_subs"]),
                    "max_cmps": int(audit_sample["max_cmps"]),
                    "weight_zero_fraction_mean": _mean(
                        r.get("weight_zero_fraction") for r in rows
                    ),
                    "eta_bit_mean": _mean(r.get("eta_bit") for r in rows),
                }
            )
    return summary


def compute_curvature_summary_d16(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Resumo para o grafico de varredura de curvatura (d=16, agregado arvores/seeds)."""
    out: Dict[str, Any] = {}
    for model in HYPER_MODELS:
        rows: List[Dict[str, Any]] = []
        for tree in TREES:
            rows.extend(_rows_for(results, model, tree, dim=16))
        per_c: List[Dict[str, Any]] = []
        for c in CURVATURES:
            group = [
                r for r in rows if r.get("c") is not None and abs(float(r["c"]) - c) < 1e-12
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


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    fieldnames = sorted({key for row in rows for key in row.keys()})
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k) for k in fieldnames})


def main() -> None:
    parser = argparse.ArgumentParser(description="Orquestrador EXP-001")
    parser.add_argument(
        "--scope",
        choices=["auto", "budget", "full"],
        default="auto",
        help="auto: aplica politica de orcamento se grade completa > budget; full: forca grade completa",
    )
    parser.add_argument("--budget-seconds", type=float, default=1200.0)
    parser.add_argument(
        "--workers",
        type=int,
        default=min(8, max(1, os.cpu_count() or 1)),
        help="Numero de processos trabalhadores (1 thread BLAS cada)",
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
        "--output-dir",
        type=str,
        default=None,
        help="Diretorio da rodada; padrao: resultados/run_XX inedito",
    )
    args = parser.parse_args()

    t_start_total = time.perf_counter()
    timestamp = _utc_now()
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

    if args.output_dir is not None:
        run_dir = Path(args.output_dir)
        if not run_dir.is_absolute():
            run_dir = EXP_DIR / run_dir
        if run_dir.exists() and any(run_dir.iterdir()):
            raise FileExistsError(
                f"Rodada ja existe e nao pode ser sobrescrita: {run_dir}. "
                "Use outro diretorio run_XX."
            )
    else:
        run_dir = _next_run_dir(EXP_DIR / "resultados")
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"[EXP-001] rodada de saida: {run_dir}", flush=True)

    stage1_tasks = build_tasks(
        MODELS, TREES, LOW_DIMS, hyperparams, curvatures=CURVATURES, seeds=SEEDS
    )
    full_remaining_tasks = build_tasks(
        MODELS, TREES, HIGH_DIMS, hyperparams, curvatures=CURVATURES, seeds=SEEDS
    )
    total_full_grid_tasks = len(stage1_tasks) + len(full_remaining_tasks)

    workers = max(1, int(args.workers))
    torch.set_num_threads(1)
    t0 = time.perf_counter()
    stage1_results: List[Dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers, initializer=init_worker
    ) as executor:
        stage1_results = _run_tasks(executor, stage1_tasks, "estagio1_d4_8_16")
        stage1_wall = time.perf_counter() - t0

        # c* por (modelo hiperbolico, arvore) agregando dims 4,8,16 e seeds
        best_c_by_model_tree: Dict[Tuple[str, str], float] = {}
        best_c_details: Dict[str, Dict[str, Any]] = {}
        for model in HYPER_MODELS:
            best_c_details[model] = {}
            for tree in TREES:
                rows = _rows_for(stage1_results, model, tree)
                c_star, summary = select_best_c(rows)
                best_c_by_model_tree[(model, tree)] = c_star
                best_c_details[model][tree] = {
                    "c_star": c_star,
                    "mAP_hard_mean": summary["mAP_hard_mean"],
                    "distortion_val_hard_mean": summary[
                        "distortion_val_hard_mean"
                    ],
                    "ancestry_auc_val_hard_mean": summary[
                        "ancestry_auc_val_hard_mean"
                    ],
                }

        # Decide escopo da etapa 2
        avg_task_cpu = float(
            np.mean([float(r["elapsed_sec"]) for r in stage1_results])
        )
        high_dim_cost_factor = 3.0  # fator conservador para d in {32, 64}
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
            f"[orcamento] estagio1_wall={stage1_wall:.1f}s "
            f"avg_run_cpu={avg_task_cpu:.2f}s "
            f"proj_grade_completa_total={projected_total_wall:.1f}s "
            f"budget={args.budget_seconds:.0f}s -> "
            f"{'POLITICA_ORCAMENTO' if apply_budget_policy else 'GRADE_COMPLETA'}",
            flush=True,
        )

        if apply_budget_policy:
            high_tasks = build_tasks(
                MODELS,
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
        high_results = _run_tasks(executor, high_tasks, "estagio2_d32_64")
        stage2_wall = time.perf_counter() - t1

    all_results = stage1_results + high_results
    print(f"[EXP-001] total de execucoes: {len(all_results)}", flush=True)

    # Analises e resumos
    chi_analysis = compute_chi_analysis(all_results)
    model_dim_summary = compute_model_dim_summary(all_results, chi_analysis)
    curvature_summary = compute_curvature_summary_d16(all_results)

    # Criterio 1 (resumo numerico; interpretacao fica em conclusao.md)
    reference_rows = [
        r for r in all_results if r["model"] == "Euc-FP32" and int(r["dim"]) == 64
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
    ternary_low_dim = [
        r
        for r in all_results
        if r["model"] in ("Hyp-T3-Lin", "Hyp-T3-Trop") and int(r["dim"]) <= 16
    ]
    # Melhor configuracao (modelo, arvore, dim, c) por mAP medio; reporta tambem media por modelo/dim
    best_ternary_by_model_dim = sorted(
        [s for s in model_dim_summary if s["model"] in ("Hyp-T3-Lin", "Hyp-T3-Trop")],
        key=lambda s: s["mAP_hard_mean"] or -1.0,
        reverse=True,
    )
    criterion1 = {
        "referencia_euc_fp32_d64": reference,
        "melhores_hip_t3_baixa_dimensao": best_ternary_by_model_dim[:10],
        "bit_budget_5pct_kb": (
            0.05 * reference["effective_kb"]
            if reference["effective_kb"] is not None
            else None
        ),
        "n_runs_hip_t3_d_ate_16": len(ternary_low_dim),
    }

    elapsed_total = time.perf_counter() - t_start_total
    black_box = {
        "experimento": EXPERIMENT_ID,
        "run": run_dir.name,
        "git_commit": _get_git_commit(),
        "timestamp": timestamp,
        "timestamp_conclusao": _utc_now(),
        "seeds": SEEDS,
        "hardware": _hardware_info(),
        "versoes_bibliotecas": _library_versions(),
        "hiperparametros": {
            **hyperparams,
            "in_dim": 32,
            "models": MODELS,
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
        "escopo": {
            "modo": scope_mode,
            "politica_de_orcamento_aplicada": bool(apply_budget_policy),
            "dims_varredura_completa_c": LOW_DIMS,
            "dims_avaliadas": DIMS if not apply_budget_policy else LOW_DIMS + HIGH_DIMS,
            "dims_alta_dimensao": HIGH_DIMS,
            "curvaturas": CURVATURES,
            "n_execucoes_estagio1": len(stage1_results),
            "n_execucoes_estagio2": len(high_results),
            "n_execucoes_total": len(all_results),
            "n_grade_completa_teorica": total_full_grid_tasks,
            "tempo_estagio1_segundos": float(stage1_wall),
            "tempo_estagio2_segundos": float(stage2_wall),
            "tempo_estimado_grade_completa_segundos": float(projected_total_wall),
            "orcamento_segundos": float(args.budget_seconds),
            "observacao": (
                "Politica pre-registrada em hipotese.md secao 2.5: varredura completa "
                "de c em d in {4,8,16} e avaliacao de d in {32,64} nos melhores c* "
                "por (modelo, arvore)."
                if apply_budget_policy
                else "Grade completa executada em todas as dimensoes e curvaturas."
            ),
            "c_star_por_modelo_arvore_usado_em_d32_64": (
                {
                    model: {tree: info for tree, info in tree_map.items()}
                    for model, tree_map in best_c_details.items()
                }
                if apply_budget_policy
                else {}
            ),
        },
        "criterio1_comparacao": criterion1,
        "analise_chi": chi_analysis,
        "resumo_por_modelo_dim": model_dim_summary,
        "resumo_curvatura_d16": curvature_summary,
        "resultados": all_results,
    }

    json_path = run_dir / f"resultado_exp001_{run_dir.name}.json"
    csv_path = run_dir / f"resultados_brutos_{run_dir.name}.csv"
    sanitized = _sanitize_json(black_box)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(sanitized, fh, indent=2, ensure_ascii=False)

    csv_rows = []
    for row in all_results:
        clean = {}
        for k, v in _sanitize_json(row).items():
            clean[k] = v
        csv_rows.append(clean)
    _write_csv(csv_path, csv_rows)
    _write_csv(run_dir / "resumo_por_modelo_dim.csv", _sanitize_json(model_dim_summary))
    print(f"[EXP-001] JSON salvo em {json_path}", flush=True)

    # Gera os 4 graficos na mesma rodada
    from .plot_results import generate_plots

    plot_paths = generate_plots(run_dir)
    print(f"[EXP-001] graficos gerados: {[p.name for p in plot_paths]}", flush=True)

    # Atualiza tempo total incluindo geracao de graficos
    black_box["tempo_execucao_segundos"] = float(time.perf_counter() - t_start_total)
    black_box["timestamp_conclusao"] = _utc_now()
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(black_box), fh, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
