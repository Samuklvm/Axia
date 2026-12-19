"""Conector de rede/JSON do host Axia.

TODA função exposta por este módulo ao tipo-checker retorna proveniência
`[untrusted] @ io.web` (a marcação estática vive em `typechecker.py`).
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional

DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AxiaRede/0.1"
MAX_TIMEOUT_S = 8.0
_TRANSPORT: Optional[Callable[[str, float], str]] = None


def set_http_transport(fn: Optional[Callable[[str, float], str]]) -> None:
    """Hook de teste: substitui o transporte HTTP real por um determinístico."""
    global _TRANSPORT
    _TRANSPORT = fn


def reset_http_transport() -> None:
    set_http_transport(None)


def obter_json(url: str, timeout: float = 5.0) -> str:
    t = max(0.5, min(float(timeout), MAX_TIMEOUT_S))
    if _TRANSPORT is not None:
        try:
            return str(_TRANSPORT(str(url), t) or "")
        except Exception:
            return ""
    if os.environ.get("ARIA_WEB_OFFLINE", "") == "1":
        return ""
    try:
        import requests
        r = requests.get(
            str(url), timeout=t,
            headers={"User-Agent": DEFAULT_UA, "Accept": "application/vnd.github+json"},
        )
        if r.status_code >= 400:
            return ""
        return r.text
    except Exception:
        return ""


def buscar_web(consulta: str, limite: int = 5, timeout: float = 8.0) -> List[Dict[str, str]]:
    q = str(consulta or "").strip()
    if not q or os.environ.get("ARIA_WEB_OFFLINE", "") == "1":
        return []
    try:
        from .web_search import WebSearchClient
        client = WebSearchClient(timeout_s=max(0.5, min(float(timeout), MAX_TIMEOUT_S)),
                                 max_results=max(1, min(int(limite), 10)))
        results = client.search(q)
        return [
            {"titulo": r.titulo, "url": r.url, "snippet": r.snippet}
            for r in results
        ]
    except Exception:
        return []


def ler_pagina(url: str, timeout: float = 8.0) -> Dict[str, Any]:
    """Le uma pagina publica http(s) e devolve texto limpo (<=256 KiB, untrusted)."""
    u = str(url or "").strip()
    out: Dict[str, Any] = {"ok": False, "url": u, "titulo": "", "texto": "", "bytes": 0, "error": None}
    if not re.match(r"^https?://", u, re.I):
        out["error"] = "url_invalida"
        return out
    if os.environ.get("ARIA_WEB_OFFLINE", "") == "1":
        out["error"] = "offline"
        return out
    try:
        from .web_search import WebSearchClient, MAX_TIMEOUT_S
        client = WebSearchClient(timeout_s=max(0.5, min(float(timeout), MAX_TIMEOUT_S)))
        rec = client.fetch_clean_page(u)
        if rec.get("ok"):
            out.update({
                "ok": True, "url": rec.get("url", u),
                "titulo": rec.get("titulo", ""), "texto": rec.get("texto", ""),
                "bytes": int(rec.get("bytes", 0) or 0), "error": None,
            })
        else:
            out["error"] = rec.get("error") or "fetch_falhou"
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


# ---------------------------------------------------------------------------
# Helpers JSON usados por programas .ax
# ---------------------------------------------------------------------------
def json_campo(texto_json: str, chave: str) -> str:
    try:
        data = json.loads(str(texto_json))
    except Exception:
        return ""
    if not isinstance(data, dict):
        return ""
    val = data.get(str(chave))
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    return json.dumps(val, ensure_ascii=False)


def json_escapar(valor: Any) -> str:
    s = json.dumps("" if valor is None else str(valor), ensure_ascii=False)
    return s[1:-1]


def json_obj(*args: Any) -> str:
    obj: Dict[str, Any] = {}
    for i in range(0, len(args) - 1, 2):
        obj[str(args[i])] = args[i + 1]
    return json.dumps(obj, ensure_ascii=False)


def json_lista(itens: Any) -> str:
    parts: List[str] = []
    for it in (itens or []):
        if isinstance(it, str):
            parts.append(it)
        else:
            parts.append(json.dumps(it, ensure_ascii=False))
    return "[" + ",".join(parts) + "]"


def json_inserir(base_json: str, chave: str, raw_json: str) -> str:
    try:
        base = json.loads(str(base_json))
        if not isinstance(base, dict):
            base = {}
    except Exception:
        base = {}
    try:
        base[str(chave)] = json.loads(str(raw_json))
    except Exception:
        base[str(chave)] = raw_json
    return json.dumps(base, ensure_ascii=False)


def sanitizar_texto(valor: Any) -> str:
    s = "" if valor is None else str(valor)
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:600]


def inteiro(valor: Any) -> int:
    try:
        return int(float(str(valor).strip() or 0))
    except Exception:
        return 0


__all__ = [
    "MAX_TIMEOUT_S", "buscar_web", "ler_pagina", "inteiro", "json_campo", "json_escapar",
    "json_inserir", "json_lista", "json_obj", "obter_json",
    "reset_http_transport", "sanitizar_texto", "set_http_transport",
]
