"""Runner único de testes do repositório Axia (raiz).

Cada experimento tem seu próprio pacote `src/` e seus testes foram escritos
para rodar com o diretório do experimento no `sys.path` (ex.: `from src...`,
`from datasets_real import ...`). Rodar `pytest` uma única vez da raiz colide
os nomes de módulo (`src`, `test_expXXX`) entre experimentos. Este runner
descobre todos os `test_*.py` de `axia_lang/tests/` e `experimentos/*/src/` e
executa o pytest isoladamente em cada diretório, agregando o resultado.

Uso (da raiz do repositório):
    python scripts/run_all_tests.py            # suíte completa offline (live skip)
    python scripts/run_all_tests.py --live     # inclui teste live do chat (llama-server)
    python scripts/run_all_tests.py -v         # saída completa do pytest por arquivo

Saída: código 0 somente se todos os arquivos passarem (100% verde).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {
    ".venv", "venv", "__pycache__", ".git", ".cache_models", ".pytest_cache",
    "build", "dist", "resultados", "axia_lang_out", ".axia_chat", "node_modules",
}
SUMMARY_RE = re.compile(
    r"(\d+)\s+(passed|failed|skipped|errors?|xfailed|xpassed)"
)
WARNINGS_RE = re.compile(r"(\d+)\s+warnings?", re.I)


def discover_tests() -> List[Path]:
    files: List[Path] = []
    for p in sorted(REPO_ROOT.rglob("test_*.py")):
        rel = p.relative_to(REPO_ROOT)
        if set(rel.parts) & EXCLUDE_DIRS:
            continue
        if "src" in rel.parts or "tests" in rel.parts:
            files.append(p)
    return files


def parse_summary(output: str) -> Dict[str, int]:
    totals = {"passed": 0, "failed": 0, "skipped": 0, "error": 0, "warnings": 0}
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    # a última linha de resumo do pytest contém os contadores da sessão
    for ln in reversed(lines):
        found = SUMMARY_RE.findall(ln)
        if found:
            for count, kind in found:
                key = "error" if kind.startswith("error") else kind
                if key in totals:
                    totals[key] += int(count)
            wm = WARNINGS_RE.search(ln)
            if wm:
                totals["warnings"] += int(wm.group(1))
            break
    return totals


def last_meaningful_line(output: str) -> str:
    for ln in reversed([x.strip() for x in output.splitlines() if x.strip()]):
        if SUMMARY_RE.search(ln):
            return ln
    return ""


def run_one(test_file: Path, live: bool, verbose: bool, timeout_s: int) -> Tuple[int, str, Dict[str, int]]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    # v0.5.0: isolamento obrigatório do banco/config reais da Mako em todo subprocesso de teste
    iso_root = Path(tempfile.mkdtemp(prefix="mako_test_iso_"))
    env["MAKO_DATA_DIR"] = str(iso_root / ".mako")
    env["MAKO_DB_PATH"] = str(iso_root / "mako_core_db.json")
    env["MAKO_CONFIG_PATH"] = str(iso_root / "mako_settings.json")
    env["MAKO_TEST_ISOLATED"] = "1"
    env["AXIA_STORAGE_CONFIG"] = str(iso_root / "storage_paths.json")
    env["AXIA_VAULT_PATH"] = str(iso_root / "vault.dpapi")
    env.setdefault("AXIA_FORGE_RAM_WATCHDOG_DISABLE", "1")
    if live:
        env["AXIA_TEST_LIVE_LLM"] = "1"
    else:
        env.pop("AXIA_TEST_LIVE_LLM", None)
    cmd = [sys.executable, "-m", "pytest", test_file.name, "-q", "--no-header",
           "-W", "default", "-p", "no:cacheprovider"]
    t0 = time.perf_counter()
    try:
        try:
            proc = subprocess.run(
                cmd, cwd=str(test_file.parent), env=env, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout_s,
            )
            rc = proc.returncode
            out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        except subprocess.TimeoutExpired:
            rc = 124
            out = f"TIMEOUT apos {timeout_s}s"
        elapsed = time.perf_counter() - t0
        if verbose and rc != 0:
            print(out)
        summary = parse_summary(out)
        line = last_meaningful_line(out) or f"rc={rc}"
        line = f"{line} [{elapsed:.2f}s]"
        return rc, line, summary
    finally:
        shutil.rmtree(iso_root, ignore_errors=True)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Runner único de testes do repositório Axia")
    ap.add_argument("--live", action="store_true",
                    help="habilita AXIA_TEST_LIVE_LLM=1 (teste live do chat com llama-server)")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="imprime a saída completa do pytest para arquivos com falha")
    ap.add_argument("--timeout", type=int, default=600, help="timeout por arquivo (s)")
    args = ap.parse_args(argv)

    files = discover_tests()
    if not files:
        print("nenhum teste descoberto", file=sys.stderr)
        return 2

    print(f"Runner Axia — {len(files)} arquivo(s) de teste (raiz: {REPO_ROOT})")
    print(f"modo: {'LIVE (inclui llama-server no chat)' if args.live else 'offline (live skip)'}")
    print("-" * 78)
    t_all = time.perf_counter()
    totals = {"passed": 0, "failed": 0, "skipped": 0, "error": 0, "warnings": 0}
    failures: List[str] = []
    for f in files:
        rel = f.relative_to(REPO_ROOT).as_posix()
        rc, line, sm = run_one(f, args.live, args.verbose, args.timeout)
        status = "OK " if rc == 0 else "ERR"
        print(f"[{status}] {rel} | {line}")
        for k in totals:
            totals[k] += sm.get(k, 0)
        if rc != 0:
            failures.append(rel)

    elapsed = time.perf_counter() - t_all
    print("-" * 78)
    print(
        f"TOTAL: {totals['passed']} passed, {totals['failed']} failed, "
        f"{totals['skipped']} skipped, {totals['error']} errors, "
        f"{totals['warnings']} warnings "
        f"em {len(files)} arquivos | {elapsed:.2f}s"
    )
    if failures:
        print(f"FALHAS ({len(failures)}):")
        for rel in failures:
            print(f"  - {rel}")
        return 1
    print("RESULTADO: 100% VERDE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
