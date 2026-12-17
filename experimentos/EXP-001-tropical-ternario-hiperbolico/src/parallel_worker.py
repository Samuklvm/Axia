"""Worker isolado (1 thread BLAS) para execucao paralela deterministica do EXP-001."""

from __future__ import annotations

import os

# Deve ser definido antes de importar torch/numpy em cada processo filho.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import torch  # noqa: E402

from .train import train_and_evaluate_single  # noqa: E402
from .trees import generate_all_trees  # noqa: E402

_TREES = None


def init_worker() -> None:
    """Inicializa threads e cacheia as 4 arvores uma unica vez por processo."""
    global _TREES
    torch.set_num_threads(1)
    if _TREES is None:
        _TREES = generate_all_trees()


def run_task(task: dict) -> dict:
    """Executa uma configuracao (modelo, arvore, dimensao, curvatura, seed)."""
    global _TREES
    if _TREES is None:
        init_worker()
    tree = _TREES[task["tree"]]
    hp = task["hyperparams"]
    result = train_and_evaluate_single(
        model_name=task["model"],
        tree=tree,
        hidden_dim=int(task["dim"]),
        c=float(task["c"]),
        seed=int(task["seed"]),
        steps=int(hp["steps"]),
        lr=float(hp["lr"]),
        batch_dist_pairs=int(hp["batch_dist_pairs"]),
        batch_anc_pairs=int(hp["batch_anc_pairs"]),
        tau_start=float(hp["tau_start"]),
        tau_end=float(hp["tau_end"]),
        lambda_anc=float(hp["lambda_anc"]),
        lambda_root=float(hp["lambda_root"]),
    )
    return result
