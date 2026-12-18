"""Compila os kernels nativos da EXP-002c com ziglang (clang/LLVM) no .venv.

Uso:
    python src/build_native.py

Gera em build/:
  - axia_q16_v3.dll, kernel_axia_q16_v3.s  (run_03: DualSparse + p_i + tau0=4.0 + AVX2 batch)
  - axia_q16.dll, kernel_axia_q16.s        (run_02 legado v7, preservado para reprodutibilidade)
  - euc_fp32.dll                           (baseline Euc-FP32 d=64)

Flags: -O3 -march=native -shared (DLLs); -O3 -march=native -S (assembly para auditoria).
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
    # run_04: kernel v4 / DualSparse / AnisoCSD2-16 por coordenada / AVX2 batch64
    run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o", str(BUILD / "axia_q16_v4.dll"), str(SRC / "kernel_axia_q16_v4.c")])
    run([py, "-m", "ziglang", "cc", *FLAGS, "-S", "-o", str(BUILD / "kernel_axia_q16_v4.s"), str(SRC / "kernel_axia_q16_v4.c")])
    # run_03: kernel v3 / DualSparse / p_i / tau0=4.0 / AVX2 batch64 (preservado)
    run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o", str(BUILD / "axia_q16_v3.dll"), str(SRC / "kernel_axia_q16.c")])
    run([py, "-m", "ziglang", "cc", *FLAGS, "-S", "-o", str(BUILD / "kernel_axia_q16_v3.s"), str(SRC / "kernel_axia_q16.c")])
    # legado v7 (run_02) para manter test_exp002c_run02 reprodutivel em build limpo
    run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o", str(BUILD / "axia_q16.dll"), str(SRC / "kernel_axia_q16_v7_legacy.c")])
    run([py, "-m", "ziglang", "cc", *FLAGS, "-S", "-o", str(BUILD / "kernel_axia_q16.s"), str(SRC / "kernel_axia_q16_v7_legacy.c")])
    # baseline FP32
    run([py, "-m", "ziglang", "cc", *FLAGS, "-shared", "-o", str(BUILD / "euc_fp32.dll"), str(SRC / "kernel_euc_fp32.c")])
    return {
        "compilador": "ziglang cc (clang/LLVM)",
        "compiler_version": compiler_version,
        "flags": FLAGS + ["-shared"],
        "dll_axia_v4": str((BUILD / "axia_q16_v4.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_v4": str((BUILD / "kernel_axia_q16_v4.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "dll_axia_v3": str((BUILD / "axia_q16_v3.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_v3": str((BUILD / "kernel_axia_q16_v3.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "dll_axia_legacy_v7": str((BUILD / "axia_q16.dll").relative_to(EXP_DIR)).replace("\\", "/"),
        "asm_axia_legacy_v7": str((BUILD / "kernel_axia_q16.s").relative_to(EXP_DIR)).replace("\\", "/"),
        "dll_euc": str((BUILD / "euc_fp32.dll").relative_to(EXP_DIR)).replace("\\", "/"),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(build_all(), ensure_ascii=False, indent=2))
