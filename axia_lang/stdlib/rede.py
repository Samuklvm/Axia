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


def sanitizar_notas(valor: Any) -> str:
    """Sanitiza notas de release (untrusted -> trusted), preservando quebras de linha Markdown."""
    s = "" if valor is None else str(valor)
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()[:12000]


RELEASE_URL_PREFIX = "https://github.com/Samuklvm/Axia/releases/"
RELEASE_DOWNLOAD_PREFIX = "https://github.com/Samuklvm/Axia/releases/download/"


def _release_json_dict(bruto_json: Any) -> Dict[str, Any]:
    try:
        data = json.loads(str(bruto_json))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def notas_release(bruto_json: Any, idioma: str = "pt") -> str:
    """Extrai e sanitiza a secao de notas da Release no idioma pedido (pt/en/zh-CN/ja)."""
    data = _release_json_dict(bruto_json)
    body = str(data.get("body") or "")
    idi = str(idioma or "pt").strip()
    m0 = f"<!-- lang:{idi} -->"
    m1 = f"<!-- /lang:{idi} -->"
    sec = ""
    i0 = body.find(m0)
    if i0 >= 0:
        i1 = body.find(m1, i0 + len(m0))
        if i1 >= 0:
            sec = body[i0 + len(m0):i1]
    if not sec and idi == "pt":
        sec = body
    return sanitizar_notas(sec)


def asset_release(bruto_json: Any, prefixo: str = "Axia-Aria-Setup-") -> str:
    """Devolve JSON {nome,url} do primeiro asset da Release que comeca com o prefixo (URL allowlist)."""
    data = _release_json_dict(bruto_json)
    assets = data.get("assets")
    if not isinstance(assets, list):
        return json.dumps({"nome": "", "url": ""}, ensure_ascii=False)
    pref = str(prefixo or "")
    for a in assets:
        if not isinstance(a, dict):
            continue
        nome = str(a.get("name") or "")
        if not pref or not nome.startswith(pref):
            continue
        if "/" in nome or "\\" in nome or ".." in nome:
            continue
        url = str(a.get("browser_download_url") or "")
        if not url.startswith(RELEASE_DOWNLOAD_PREFIX):
            continue
        return json.dumps({"nome": nome, "url": url}, ensure_ascii=False)
    return json.dumps({"nome": "", "url": ""}, ensure_ascii=False)


def release_mais_recente(bruto_json: Any) -> str:
    """Aceita objeto de release ou lista /releases e devolve o JSON do release de maior semver (inclui prereleases)."""
    try:
        data = json.loads(str(bruto_json))
    except Exception:
        return ""
    if isinstance(data, dict):
        return json.dumps(data, ensure_ascii=False)
    if not isinstance(data, list):
        return ""
    def _key(rel: Dict[str, Any]):
        tag = str(rel.get("tag_name") or "").strip().lstrip("vV")
        main = tag.split("-", 1)[0]
        nums = []
        for part in main.split("."):
            try:
                nums.append(int(re.sub(r"[^0-9].*$", "", part) or 0))
            except Exception:
                nums.append(0)
        while len(nums) < 3:
            nums.append(0)
        pre = tag.split("-", 1)[1] if "-" in tag else ""
        # estável (sem sufixo) > prerelease para o mesmo número; alpha/beta lexical
        return (nums[0], nums[1], nums[2], 1 if not pre else 0, pre)
    rels = [r for r in data if isinstance(r, dict) and not r.get("draft")]
    if not rels:
        return ""
    best = max(rels, key=_key)
    return json.dumps(best, ensure_ascii=False)


def html_release(bruto_json: Any) -> str:
    data = _release_json_dict(bruto_json)
    url = str(data.get("html_url") or "").strip()
    return url if url.startswith(RELEASE_URL_PREFIX) else ""


def inteiro(valor: Any) -> int:
    try:
        return int(float(str(valor).strip() or 0))
    except Exception:
        return 0


__all__ = [
    "MAX_TIMEOUT_S", "buscar_web", "ler_pagina", "inteiro", "json_campo", "json_escapar",
    "json_inserir", "json_lista", "json_obj", "obter_json",
    "reset_http_transport", "sanitizar_notas", "sanitizar_texto", "set_http_transport",
    "notas_release", "asset_release", "html_release", "release_mais_recente", "RELEASE_URL_PREFIX", "RELEASE_DOWNLOAD_PREFIX",
]


# ---------------------------------------------------------------------------
# Helpers JSON genéricos (v0.5) — usados pelos módulos .ax de threads/duet/mesh
# ---------------------------------------------------------------------------
def json_itens(texto_json: str) -> List[str]:
    try:
        data = json.loads(str(texto_json))
    except Exception:
        return []
    if not isinstance(data, list):
        return []
    return [json.dumps(item, ensure_ascii=False) for item in data]


def json_chaves(texto_json: str) -> List[str]:
    try:
        data = json.loads(str(texto_json))
    except Exception:
        return []
    if not isinstance(data, dict):
        return []
    return [str(k) for k in data.keys()]


def json_tem_campo(texto_json: str, chave: str) -> bool:
    try:
        data = json.loads(str(texto_json))
    except Exception:
        return False
    return isinstance(data, dict) and str(chave) in data


def json_valor_bruto(texto_json: str, chave: str) -> str:
    try:
        data = json.loads(str(texto_json))
    except Exception:
        return ""
    if not isinstance(data, dict) or str(chave) not in data:
        return ""
    return json.dumps(data[str(chave)], ensure_ascii=False)


def _merge_json(a: Any, b: Any) -> Any:
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            if k in out and isinstance(out[k], dict) and isinstance(v, dict):
                out[k] = _merge_json(out[k], v)
            else:
                out[k] = v
        return out
    return b


def json_mesclar(padrao_json: str, salvo_json: str) -> str:
    try:
        padrao = json.loads(str(padrao_json))
    except Exception:
        padrao = {}
    try:
        salvo = json.loads(str(salvo_json))
    except Exception:
        salvo = {}
    if not isinstance(padrao, dict):
        padrao = {}
    if not isinstance(salvo, dict):
        salvo = {}
    return json.dumps(_merge_json(padrao, salvo), ensure_ascii=False)
