"""Primitivas de sistema do host Axia (somente leitura/local)."""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import psutil

REPO_ROOT = Path(__file__).resolve().parents[2]
AXIA_VERSION = "0.1.0"


def versao() -> str:
    return AXIA_VERSION


def commit_git() -> str:
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO_ROOT),
            capture_output=True, text=True, timeout=5,
        )
        return (r.stdout or "").strip() or "unknown"
    except Exception:
        return "unknown"


def resolver_caminho(caminho: str, workdir: Any = None) -> Path:
    p = Path(str(caminho))
    if p.is_absolute():
        return p
    if workdir is not None:
        cand = Path(workdir) / p
        if cand.exists():
            return cand
    cand2 = REPO_ROOT / p
    if cand2.exists():
        return cand2
    return p


def ler_config(caminho: str, workdir: Any = None) -> Dict[str, Any]:
    p = resolver_caminho(caminho, workdir)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def ler_texto(caminho: str, workdir: Any = None) -> str:
    p = resolver_caminho(caminho, workdir)
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return ""


def tempo_ms() -> float:
    return time.perf_counter() * 1000.0


def hora() -> str:
    return datetime.now().strftime("%H:%M:%S")


def ram_processo_mb() -> float:
    try:
        return float(psutil.Process().memory_info().rss) / 1e6
    except Exception:
        return 0.0


__all__ = [
    "AXIA_VERSION", "REPO_ROOT", "commit_git", "hora", "ler_config",
    "ler_texto", "ram_processo_mb", "resolver_caminho", "tempo_ms", "versao",
]
