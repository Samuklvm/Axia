"""Ponte de reutilizacao dos utilitarios do EXP-001 sem modificar o EXP-001.

Carrega os modulos poincare.py, trees.py e layers.py de
experimentos/EXP-001-tropical-ternario-hiperbolico/src sob o pacote alias
`exp001_ref`, preservando as importacoes relativas internas e o codigo original.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

EXP001_SRC = (
    Path(__file__).resolve().parents[2]
    / "EXP-001-tropical-ternario-hiperbolico"
    / "src"
)


def _ensure_exp001_package() -> None:
    if "exp001_ref" not in sys.modules:
        pkg = types.ModuleType("exp001_ref")
        pkg.__path__ = [str(EXP001_SRC)]
        pkg.__package__ = "exp001_ref"
        sys.modules["exp001_ref"] = pkg
    for name in ("poincare", "trees", "layers"):
        full = f"exp001_ref.{name}"
        if full in sys.modules:
            continue
        path = EXP001_SRC / f"{name}.py"
        spec = importlib.util.spec_from_file_location(full, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Nao foi possivel carregar {path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[full] = mod
        spec.loader.exec_module(mod)


_ensure_exp001_package()

from exp001_ref.layers import (  # noqa: E402
    DyadicShiftSTE,
    HyperbolicTernaryShiftLayer,
    TernaryGatesMonotonicSTE,
    TwoLayerCompetitor,
    audit_model_ops_and_memory,
    quantize_ternary,
)
from exp001_ref.metrics import (  # noqa: E402
    compute_ancestry_auc,
    compute_hierarchical_map,
    compute_mean_relative_distortion,
)
from exp001_ref.poincare import (  # noqa: E402
    exp0,
    hyperbolic_radius,
    log0,
    poincare_dist_matrix,
    poincare_dist_pairs,
    project_poincare,
)
from exp001_ref.trees import (  # noqa: E402
    TreeDataset,
    build_pair_splits,
    generate_all_trees,
)

__all__ = [
    "DyadicShiftSTE",
    "HyperbolicTernaryShiftLayer",
    "TernaryGatesMonotonicSTE",
    "TwoLayerCompetitor",
    "TreeDataset",
    "audit_model_ops_and_memory",
    "build_pair_splits",
    "compute_ancestry_auc",
    "compute_hierarchical_map",
    "compute_mean_relative_distortion",
    "exp0",
    "generate_all_trees",
    "hyperbolic_radius",
    "log0",
    "poincare_dist_matrix",
    "poincare_dist_pairs",
    "project_poincare",
    "quantize_ternary",
]
