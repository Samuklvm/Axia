"""Compila os kernels nativos da EXP-002c com ziglang (clang/LLVM) no .venv.

Uso:
    python src/build_native.py

Gera em build/:
  - axia_q16.dll, euc_fp32.dll  (compiladas com -O3 -march=native -shared)
  - kernel_axia_q16.s           (assembly para auditoria de 0 multiplicacoes)
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parents[1]
SRC = EXP_DIR / "src"
BUILD = EXP_DIR / "build"
FLAGS = ["-O3", "-march=native"]


def run(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"comando falhou: {' '.join(cmd)}\n{res.stderr}\n{res.stdout}")
    return res


def build_all() -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    ver = run([py, "-m", "ziglang", "cc", "--version"])
    compiler_version = (ver.stdout or ver.stderr).strip().splitlines()[0]
    run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o", str(BUILD / "axia_q16.dll"), str(SRC / "kernel_axia_q16.c")])
    run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o", str(BUILD / "euc_fp32.dll"), str(SRC / "kernel_euc_fp32.c")])
    run([py, "-m", "ziglang", "cc", *FLAGS, "-S", "-o", str(BUILD / "kernel_axia_q16.s"), str(SRC / "kernel_axia_q16.c")])
    return {
        "compilador": "ziglang cc (clang/LLVM)",
        "compiler_version": compiler_version,
        "flags": FLAGS + ["-shared"],
        "dll_axia": str((BUILD / "axia_q16.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "dll_euc": str((BUILD / "euc_fp32.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_path": str((BUILD / "kernel_axia_q16.s").relative_to(EXP_DIR)).replace("\\", "/"),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(build_all(), ensure_ascii=False, indent=2))
