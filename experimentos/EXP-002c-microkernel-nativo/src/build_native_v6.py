"""Compila o kernel nativo v6 da EXP-002c (run_06) sem tocar em v3/v4/v5.

Gera apenas build/axia_q16_v6.dll e build/kernel_axia_q16_v6.s.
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


def build_v6() -> Dict[str, Any]:
    BUILD.mkdir(parents=True, exist_ok=True)
    # (re)gera a fonte v6 a partir de v5 + despachante MT nativo
    _run([sys.executable, str(SRC / "make_v6_source.py")])
    py = sys.executable
    ver = _run([py, "-m", "ziglang", "cc", "--version"])
    compiler_version = (ver.stdout or ver.stderr).strip().splitlines()[0]
    _run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o",
          str(BUILD / "axia_q16_v6.dll"), str(SRC / "kernel_axia_q16_v6.c")])
    _run([py, "-m", "ziglang", "cc", *FLAGS, "-S", "-o",
          str(BUILD / "kernel_axia_q16_v6.s"), str(SRC / "kernel_axia_q16_v6.c")])
    if not (BUILD / "euc_fp32.dll").exists():
        _run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o",
              str(BUILD / "euc_fp32.dll"), str(SRC / "kernel_euc_fp32.c")])
    return {
        "compilador": "ziglang cc (clang/LLVM)",
        "compiler_version": compiler_version,
        "flags": FLAGS + ["-shared"],
        "dll_axia_v6": str((BUILD / "axia_q16_v6.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_v6": str((BUILD / "kernel_axia_q16_v6.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "fonte_axia_v6": "src/kernel_axia_q16_v6.c",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(build_v6(), ensure_ascii=False, indent=2))
