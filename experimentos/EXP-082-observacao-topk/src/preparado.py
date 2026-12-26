"""Rodadas 03 e 04 da EXP-082. Índice preparado e controle no mesmo binário."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
import tempfile
from time import perf_counter_ns

import numpy as np

from observar import (EXAMPLE, HERE, ROOT, capture, check, digest, latencies,
                      temporary_library, timed)
from axia_topk import PreparedTopK

SRC = ROOT / "experimentos/EXP-002c-microkernel-nativo/src"


def measure(lib, base, queries, extra, ids):
    # Uma construção de aquecimento. Cada amostra inclui a cópia dos vetores.
    index = PreparedTopK(lib, base)
    costs = []
    for _ in range(17):
        before = perf_counter_ns()
        prepared = PreparedTopK(lib, base)
        costs.append(perf_counter_ns() - before)
        del prepared
    return {
        "linhas": len(base), "sha256_indice": digest(base), "grupos": index.groups,
        "bytes_codigos": index._codes.nbytes, "bytes_persistentes": index.nbytes,
        "preparos_ns": costs, "preparo_com_copia_ns": statistics.median(costs),
        "exemplo_ax": check(index, queries, captured=ids),
        "perturbadas": check(index, extra),
        "tempos_perturbadas": timed(index, extra),
        "latencia_unitaria_us": latencies(index, extra),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, default=910247)
    cli.add_argument("--cc")
    cli.add_argument("--portatil", action="store_true")
    cli.add_argument("--revisao", required=True)
    cli.add_argument("--saida", type=Path, required=True)
    args = cli.parse_args()
    if len(args.revisao) != 40 or any(c not in "0123456789abcdef" for c in args.revisao):
        cli.error("Use o identificador completo do commit")
    if args.saida.exists():
        cli.error("O arquivo de saída já existe")
    with tempfile.TemporaryDirectory() as td, temporary_library(td, not args.portatil, args.cc) as lib:
        base, q, ids, extra = capture(td, args.seed)
        paths = (Path(__file__), HERE / "observar.py", HERE / "filtro.c", EXAMPLE,
                 SRC / "axia_topk_index.h", SRC / "axia_topk.py", SRC / "kernel_axia_q16_v5.c")
        result = {
            "git_commit": args.revisao, "timestamp": datetime.now(timezone.utc).isoformat(),
            "sistema": platform.system(), "cpu": platform.machine(),
            "compilador": lib.compiler, "flags": lib.build_flags, "numpy": np.__version__,
            "python": platform.python_version(), "largura_bloco": lib.axia_q16_index_width(),
            "seeds": {"exemplo_ax": 2026, "perturbadas": args.seed},
            "arquivos_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            **measure(lib, base, q, extra, ids),
        }
        # Controle com vetores distintos. Evita extrapolar ganhos de repetição.
        uniq = np.unique(base.view("V128").ravel(), return_index=True)[1]
        clean = PreparedTopK(lib, base[np.sort(uniq)])
        result["controle_sem_duplicatas"] = {
            "linhas": len(uniq), "sha256_indice": digest(clean._base),
            "controle": check(clean, extra), "tempos": timed(clean, extra),
        }
    with args.saida.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
