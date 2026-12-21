"""Registro plugável de conectores da Axia (v0.6.4).

Interface unificada (`ConnectorSpec`) com escopos explícitos de leitura/escrita,
status de conexão e botão Revogar/Desconectar. Pronto para plugar futuramente
Hugging Face, Sentry, Vercel, Cloudflare e Linear.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .github_connector import GitHubConnector, github_connector_spec
from .secret_vault import SecretVault
from .sonarcloud_connector import SonarCloudConnector, sonarcloud_connector_spec


@dataclass
class ConnectorSpec:
    id: str
    nome: str
    categoria: str
    descricao: str
    auth: List[str] = field(default_factory=list)
    escopos_leitura: List[str] = field(default_factory=list)
    escopos_escrita: List[str] = field(default_factory=list)
    proveniencia: str = ""
    escrita_exige: str = ""
    irreversiveis: List[str] = field(default_factory=list)
    disponivel: bool = True
    planejado: bool = False
    fabrica: str = ""

    def para_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "nome": self.nome, "categoria": self.categoria,
            "descricao": self.descricao, "auth": list(self.auth),
            "escopos_leitura": list(self.escopos_leitura),
            "escopos_escrita": list(self.escopos_escrita),
            "proveniencia": self.proveniencia, "escrita_exige": self.escrita_exige,
            "irreversiveis": list(self.irreversiveis), "disponivel": bool(self.disponivel),
            "planejado": bool(self.planejado), "fabrica": self.fabrica,
        }


_SPECS: Dict[str, ConnectorSpec] = {}
_LOCK = threading.RLock()
_CACHE: Dict[str, Dict[str, Any]] = {}


def registrar(spec: ConnectorSpec) -> ConnectorSpec:
    with _LOCK:
        _SPECS[spec.id] = spec
    return spec


def registrar_conectores_padrao() -> None:
    with _LOCK:
        if _SPECS:
            return
    for d in (github_connector_spec(), sonarcloud_connector_spec()):
        registrar(ConnectorSpec(**{k: v for k, v in d.items() if k in ConnectorSpec.__dataclass_fields__}))
    planejados = [
        ("huggingface", "Hugging Face", "modelos", "Hub de modelos, datasets e Spaces (token em cofre DPAPI)."),
        ("sentry", "Sentry", "observabilidade", "Erros, releases e performance (auth token em cofre DPAPI)."),
        ("vercel", "Vercel", "deploy", "Projetos, deploys e domínios."),
        ("cloudflare", "Cloudflare", "infra", "Workers, Pages, DNS e R2."),
        ("linear", "Linear", "tarefas", "Issues, projetos e ciclos de engenharia."),
    ]
    for cid, nome, cat, desc in planejados:
        if cid not in _SPECS:
            registrar(ConnectorSpec(id=cid, nome=nome, categoria=cat, descricao=desc,
                                    escopos_leitura=["read"], escopos_escrita=["write"],
                                    proveniencia=f"NaoConfiavel[{nome}]", disponivel=False, planejado=True))


def listar_specs() -> List[Dict[str, Any]]:
    registrar_conectores_padrao()
    with _LOCK:
        ordem = {"github": 0, "sonarcloud": 1}
        return [s.para_dict() for k, s in sorted(_SPECS.items(), key=lambda kv: (ordem.get(kv[0], 9), kv[0]))]


def obter_spec(cid: str) -> Optional[Dict[str, Any]]:
    registrar_conectores_padrao()
    with _LOCK:
        s = _SPECS.get(str(cid))
        return s.para_dict() if s else None


def _wd_key(workdir: Optional[Any]) -> str:
    try:
        return str(Path(str(workdir)).resolve()) if workdir is not None else str(Path.cwd().resolve())
    except Exception:
        return str(workdir or "")


def _cache_slot(workdir: Optional[Any]) -> Dict[str, Any]:
    with _LOCK:
        return _CACHE.setdefault(_wd_key(workdir), {})


def get_github(workdir: Optional[Any] = None, vault: Optional[SecretVault] = None,
               api_base: Optional[str] = None, web_base: Optional[str] = None,
               gh_bin: Optional[str] = None, gh_prefix: Optional[List[str]] = None) -> GitHubConnector:
    registrar_conectores_padrao()
    slot = _cache_slot(workdir)
    base = api_base or os.environ.get("AXIA_GITHUB_API_BASE", "").strip() or None
    chave = f"github|{base or ''}|{gh_bin or ''}"
    cached = slot.get(chave)
    if cached is not None and vault is None and gh_prefix is None and not gh_bin:
        return cached
    conn = GitHubConnector(vault=vault, api_base=base or "https://api.github.com",
                           web_base=web_base or os.environ.get("AXIA_GITHUB_WEB_BASE", "") or "https://github.com",
                           gh_bin=gh_bin or os.environ.get("AXIA_GH_BIN", "").strip() or None,
                           gh_prefix=gh_prefix, workdir=workdir)
    if vault is None and gh_prefix is None:
        slot[chave] = conn
    return conn


def get_sonarcloud(workdir: Optional[Any] = None, vault: Optional[SecretVault] = None,
                   base_url: Optional[str] = None) -> SonarCloudConnector:
    registrar_conectores_padrao()
    slot = _cache_slot(workdir)
    base = base_url or os.environ.get("AXIA_SONAR_BASE_URL", "").strip() or None
    chave = f"sonarcloud|{base or ''}"
    cached = slot.get(chave)
    if cached is not None and vault is None:
        return cached
    conn = SonarCloudConnector(vault=vault, base_url=base or "https://sonarcloud.io", workdir=workdir)
    if vault is None:
        slot[chave] = conn
    return conn


def status_conectores(workdir: Optional[Any] = None, validar: bool = False) -> List[Dict[str, Any]]:
    registrar_conectores_padrao()
    gh = get_github(workdir).status(validar=False)
    sn = get_sonarcloud(workdir).status(validar=False)
    out: List[Dict[str, Any]] = []
    for spec in listar_specs():
        cid = spec["id"]
        if cid == "github":
            item = {**spec, **gh, "spec": spec}
            out.append(item)
        elif cid == "sonarcloud":
            item = {**spec, **sn, "spec": spec}
            out.append(item)
        else:
            out.append({**spec, "ok": True, "conectado": False, "origem": "planejado",
                        "token_exposto": False, "pode_revogar": False, "spec": spec})
    return out


def revogar_conector(cid: str, workdir: Optional[Any] = None) -> Dict[str, Any]:
    cid = str(cid or "").strip().lower()
    if cid == "github":
        res = get_github(workdir).revogar()
    elif cid == "sonarcloud":
        res = get_sonarcloud(workdir).revogar()
    else:
        return {"ok": False, "erro": f"conector desconhecido ou não conectável: {cid}", "honesto": True}
    # limpa cache de instâncias para forçar nova leitura do cofre
    with _LOCK:
        _CACHE.pop(_wd_key(workdir), None)
    res["conector"] = cid
    res["acao"] = "revogar"
    return res


def revogar_tudo(workdir: Optional[Any] = None) -> Dict[str, Any]:
    gh = get_github(workdir).revogar()
    sn = get_sonarcloud(workdir).revogar()
    with _LOCK:
        _CACHE.pop(_wd_key(workdir), None)
    return {"ok": True, "acao": "revogar_tudo", "github": gh.get("revogado", False),
            "sonarcloud": sn.get("revogado", False), "conectores_revogados": 2,
            "token_exposto": False, "honesto": True}


def reset_cache() -> None:
    with _LOCK:
        _CACHE.clear()


__all__ = ["ConnectorSpec", "registrar", "registrar_conectores_padrao", "listar_specs",
           "obter_spec", "get_github", "get_sonarcloud", "status_conectores",
           "revogar_conector", "revogar_tudo", "reset_cache"]
