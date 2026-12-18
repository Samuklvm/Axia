"""Compila o kernel nativo v5 da EXP-002c (run_05) sem tocar nos artefatos v3/v4.

Uso:
    python src/build_native_v5.py

Gera em build/:
  - axia_q16_v5.dll, kernel_axia_q16_v5.s
    (kernel v4 AnisoCSD2-16/DualSparse/p_i/AVX2 batch64 + axia_q16_topk_l1_avx2)

O baseline euc_fp32.dll só é compilado se ainda não existir (preserva o build v4).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

EXP_DIR = Path(__file__).resolve().parents[1]
SRC = EXP_DIR / "src"
BUILD = EXP_DIR / "build"
FLAGS = ["-O3", "-march=native"]


def _run(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"comando falhou: {' '.join(cmd)}\n{res.stderr}\n{res.stdout}")
    return res


def build_v5() -> Dict[str, Any]:
    BUILD.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    ver = _run([py, "-m", "ziglang", "cc", "--version"])
    compiler_version = (ver.stdout or ver.stderr).strip().splitlines()[0]
    _run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o",
          str(BUILD / "axia_q16_v5.dll"), str(SRC / "kernel_axia_q16_v5.c")])
    _run([py, "-m", "ziglang", "cc", *FLAGS, "-S", "-o",
          str(BUILD / "kernel_axia_q16_v5.s"), str(SRC / "kernel_axia_q16_v5.c")])
    if not (BUILD / "euc_fp32.dll").exists():
        _run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o",
              str(BUILD / "euc_fp32.dll"), str(SRC / "kernel_euc_fp32.c")])
    return {
        "compilador": "ziglang cc (clang/LLVM)",
        "compiler_version": compiler_version,
        "flags": FLAGS + ["-shared"],
        "dll_axia_v5": str((BUILD / "axia_q16_v5.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_v5": str((BUILD / "kernel_axia_q16_v5.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "fonte_axia_v5": "src/kernel_axia_q16_v5.c",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(build_v5(), ensure_ascii=False, indent=2))
