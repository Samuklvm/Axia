from __future__ import annotations

import os
import sys


def _lock_blas_threads_early(argv: list[str]) -> None:
    """Trava OpenBLAS/OMP/MKL ANTES de importar NumPy na forja local anti-crash."""
    if "forge-local-k31" not in argv:
        return
    t = 3
    for i, a in enumerate(argv):
        if a == "--threads" and i + 1 < len(argv):
            try:
                t = max(1, min(4, int(argv[i + 1])))
            except Exception:
                pass
        elif a.startswith("--threads="):
            try:
                t = max(1, min(4, int(a.split("=", 1)[1])))
            except Exception:
                pass
    s = str(t)
    for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ.setdefault(var, s)


_lock_blas_threads_early(sys.argv[1:])

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
