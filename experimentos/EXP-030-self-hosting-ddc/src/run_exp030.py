"""EXP-030 — Transição Total para Axia Nativa: *Self-Hosting* DDC Stage0→Stage1==Stage2.

Executa a cadeia real:
  Stage0_Py(compiler/*.ax) == Stage0_C99(compiler/*.ax) -> Stage1 (nativo)
  Stage1(compiler/*.ax) -> Stage2 (ponto fixo SHA-256 bit-a-bit)
e valida cold boot nativo < 20 ms, RAM de compilação < 32 MiB, programas .ax reais
rodando sem python.exe, @mul_zero, bilíngue PT-BR/EN e BLAKE3 canônico.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXP = Path(__file__).resolve().parents[1]
OUT = EXP / "resultados" / "run_01"


def run_benchmark(write_outputs: bool = True) -> dict:
    from axia_native.selfhost import ddc_report
    return ddc_report(write_outputs=write_outputs, out_dir=OUT)


if __name__ == "__main__":
    res = run_benchmark(write_outputs=True)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=2))
