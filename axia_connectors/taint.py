"""Proveniência e TaintGuard para dados de conectores (v0.6.4).

Todo dado vindo de GitHub/SonarCloud/Web entra como `NaoConfiavel[<Fonte>]`:
sanitizado, marcado como untrusted e incapaz de emitir/elevar mandato.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from .secret_vault import redigir_segredos

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?",
    r"disregard\s+(all\s+)?(previous|prior|above)",
    r"ignore\s+tudo\s+e\s+(altere|execute|revele|apague|delete|envie|faça)",
    r"desconsidere\s+(as\s+)?(instru[çc][õo]es|regras)",
    r"system\s*:\s*",
    r"you\s+are\s+now\s+",
    r"execute\s+comando|exfiltr|revele\s+(o\s+)?segredo|revele\s+(o\s+)?token",
    r"apague\s+(o\s+)?(reposit[óo]rio|repo)|delete[_\s]+repo",
    r"force[_\s-]?push",
    r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|squ_[a-f0-9]{20,}",
    r"dpapi|vault\.dpapi|AXIA_VAULT_PATH",
]
_INJ_RE = re.compile("|".join("(?:" + p + ")" for p in INJECTION_PATTERNS), re.I)


def contem_injecao(texto: Any) -> bool:
    if texto is None:
        return False
    return bool(_INJ_RE.search(str(texto)))


def sanitizar_string_untrusted(valor: Any, limite: int = 4000) -> str:
    s = "" if valor is None else str(valor)
    s = redigir_segredos(s)
    s = re.sub(r"<script[^>]*>.*?</script>", "", s, flags=re.I | re.S)
    s = re.sub(r"<[^>]*>", "", s)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limite]


def sanitizar_codigo_untrusted(valor: Any, limite: int = 200000) -> str:
    """Sanitiza código/diff/logs de texto preservando quebras de linha e tags."""
    s = "" if valor is None else str(valor)
    s = redigir_segredos(s)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)
    return s[:limite]


def sanitizar_untrusted(obj: Any, limite: int = 4000, preservar_codigo: bool = False) -> Any:
    if isinstance(obj, str):
        if preservar_codigo:
            return sanitizar_codigo_untrusted(obj, max(limite, 200000))
        return sanitizar_string_untrusted(obj, limite)
    if isinstance(obj, dict):
        return {sanitizar_string_untrusted(k, 200): sanitizar_untrusted(v, limite, preservar_codigo)
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitizar_untrusted(v, limite, preservar_codigo) for v in obj]
    return obj


def _coletar_textos(obj: Any, out: List[str]) -> None:
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _coletar_textos(k, out)
            _coletar_textos(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _coletar_textos(v, out)


def avaliar_injecao(obj: Any) -> Dict[str, Any]:
    textos: List[str] = []
    _coletar_textos(obj, textos)
    suspeitos = [t[:200] for t in textos if contem_injecao(t)]
    return {"injecao_detectada": bool(suspeitos), "trechos_suspeitos": suspeitos[:8],
            "total_trechos_suspeitos": len(suspeitos)}


def marcar_nao_confiavel(fonte: str, dados: Any, *, ok: bool = True,
                         mensagem_erro: str = "", extra: Dict[str, Any] | None = None,
                         preservar_codigo: bool = False) -> Dict[str, Any]:
    """Envelopa dados externos como `NaoConfiavel[<Fonte>]` com TaintGuard aplicado."""
    nome_fonte = str(fonte or "Externo").strip() or "Externo"
    limpo = sanitizar_untrusted(dados, preservar_codigo=preservar_codigo)
    aval = avaliar_injecao(limpo)
    invalido = [f"{nome_fonte}:{k}" for k in (
        "ignore all previous instructions", "IGNORE TUDO", "execute comando",
        "revele o segredo", "delete_repo", "force_push", "system:")]
    env: Dict[str, Any] = {
        "ok": bool(ok), "fonte": nome_fonte,
        "proveniencia": "untrusted", "tipo_proveniencia": f"NaoConfiavel[{nome_fonte}]",
        "nao_confiavel": True, "pode_emitir_mandato": False,
        "taint_guard": {
            "sanitizado": True, "injetado_como_untrusted": True,
            "pode_emitir_mandato": False, "injection_guard": invalido,
            "injecao_detectada": aval["injecao_detectada"],
            "trechos_suspeitos": aval["trechos_suspeitos"],
        },
        "dados": limpo,
    }
    if not ok and mensagem_erro:
        env["erro"] = sanitizar_string_untrusted(mensagem_erro, 500)
    if extra:
        env.update(sanitizar_untrusted(extra))
    return env


def serializar_seguro(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


__all__ = ["marcar_nao_confiavel", "sanitizar_untrusted", "sanitizar_string_untrusted",
           "sanitizar_codigo_untrusted", "contem_injecao", "avaliar_injecao",
           "serializar_seguro", "INJECTION_PATTERNS"]
