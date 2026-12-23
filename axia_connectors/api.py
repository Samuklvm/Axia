"""Endpoints REST dos conectores/engenheiro/radar (`/api/connectors/*`, `/api/engineer/*`, `/api/radar/*`).

Retorna `''` quando a rota não pertence a estes prefixos (o dispatcher `.ax`
continua para os próximos módulos). Todo token é tratado apenas em memória e
salvo no cofre DPAPI; nunca é devolvido nem logado.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

from . import registry
from .secret_vault import Segredo, SecretVault, redigir_segredos

_PREFIXOS = ("/api/connectors", "/api/engineer", "/api/radar")


def _json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def _parse_body(corpo: Any) -> Dict[str, Any]:
    if isinstance(corpo, dict):
        return dict(corpo)
    try:
        d = json.loads(corpo or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _query(rota: str) -> Dict[str, str]:
    q = parse_qs(urlparse(rota).query)
    return {k: v[0] for k, v in q.items() if v}


def _connectors_route(metodo: str, path: str, query: Dict[str, str], body: Dict[str, Any],
                      workdir: Any) -> str:
    if path in ("/api/connectors", "/api/connectors/status"):
        return _json({"ok": True, "conectores": registry.status_conectores(workdir),
                      "modos": ["manual", "automatico"],
                      "cofre": {"backend": SecretVault().backend, "dpapi_nativo": SecretVault().backend == "windows_dpapi",
                                "fora_do_repositorio": True, "token_exposto": False},
                      "revogar_tudo_disponivel": True})
    if path == "/api/connectors/revoke_all" and metodo == "POST":
        out = registry.revogar_tudo(workdir)
        try:
            from axia_connectors import api as _self  # noqa: F401
        except Exception:
            pass
        return _json(out)
    if path == "/api/connectors/history" and metodo == "GET":
        gh = registry.get_github(workdir).historico()
        sn = registry.get_sonarcloud(workdir).historico()
        hist = ([{"conector": "github", **h} for h in gh] +
                [{"conector": "sonarcloud", **h} for h in sn])
        hist.sort(key=lambda x: str(x.get("quando") or ""), reverse=True)
        return _json({"ok": True, "total": len(hist), "historico": hist[:100]})

    partes = path.strip("/").split("/")
    # /api/connectors/<cid>/<acao>[/<sub>]
    if len(partes) < 3:
        return ""
    cid = partes[2].lower()
    acao = partes[3] if len(partes) > 3 else ""
    sub = partes[4] if len(partes) > 4 else ""

    if cid == "github":
        gh = registry.get_github(workdir)
        if metodo == "GET" and acao == "status":
            return _json(gh.status(validar=bool(query.get("validar"))))
        if metodo == "POST" and acao in ("client-id", "client_id"):
            res = gh.configurar_client_id(body.get("client_id") or body.get("clientId") or "")
            return _json({**res, "status": gh.status()})
        if metodo == "POST" and acao == "gh":
            res = gh.conectar_gh_cli(persistir_no_cofre=bool(body.get("persistir", True)))
            return _json({**res, "status": gh.status()})
        if metodo == "POST" and acao == "device" and sub == "start":
            res = gh.iniciar_device_flow(escopos=body.get("escopos"),
                                         abrir_navegador=bool(body.get("abrir_navegador", False)))
            return _json(res)
        if metodo == "POST" and acao == "device" and sub == "poll":
            return _json(gh.poll_device_flow(flow_id=body.get("flow_id")))
        if metodo == "POST" and acao == "pat":
            res = gh.conectar_pat(body.get("token") or "")
            return _json({**res, "status": gh.status()})
        if (metodo == "POST" and acao in ("revoke", "revogar", "disconnect", "desconectar")) or \
           (metodo == "DELETE" and acao == ""):
            res = registry.revogar_conector("github", workdir)
            return _json(res)
        if metodo == "GET" and acao in ("repos", "repositories"):
            out = gh.listar_repositorios(visibilidade=query.get("visibilidade", "all"))
            if out.get("ok") and isinstance(out.get("dados"), dict):
                out["repositorios"] = out["dados"].get("repositorios", [])
            return _json(out)
        if metodo == "GET" and acao == "repo" and sub:
            repo = f"{sub}/{partes[5]}" if len(partes) > 5 else sub
            return _json(gh.obter_repositorio(repo))
        if metodo == "GET" and acao == "issues":
            rp = query.get("repo")
            if not rp:
                return _json({"ok": False, "erro": "repo obrigatório"})
            return _json(gh.listar_issues(rp, state=query.get("state", "open")))
        if metodo == "GET" and acao == "pulls":
            rp = query.get("repo")
            if not rp:
                return _json({"ok": False, "erro": "repo obrigatório"})
            return _json(gh.listar_pulls(rp, state=query.get("state", "open")))
        if metodo == "GET" and acao == "actions" and sub == "failures":
            rp = query.get("repo")
            if not rp:
                return _json({"ok": False, "erro": "repo obrigatório"})
            return _json(gh.logs_falha_actions(rp, limite=int(query.get("limite", "5") or 5)))
        if metodo == "GET" and acao == "alerts" and sub == "codeql":
            rp = query.get("repo")
            if not rp:
                return _json({"ok": False, "erro": "repo obrigatório"})
            return _json(gh.alertas_codeql(rp))
        if metodo == "GET" and acao == "alerts" and sub == "dependabot":
            rp = query.get("repo")
            if not rp:
                return _json({"ok": False, "erro": "repo obrigatório"})
            return _json(gh.alertas_dependabot(rp))
        return _json({"ok": False, "erro": f"rota github desconhecida: {metodo} {path}"})

    if cid in ("huggingface", "hf"):
        try:
            vault = SecretVault()
            if metodo == "GET" and acao == "status":
                seg = vault.obter_ou_none("huggingface.token")
                meta = vault.metadados("huggingface.token") or {}
                return _json({"ok": True, "id": "huggingface", "configurado": seg is not None,
                              "token_exposto": False, "cofre": vault.status(),
                              "metadados": {k: meta.get(k) for k in ("escopo", "auth_mode", "atualizado_em", "criado_em") if k in meta},
                              "nota": "token opcional; repositórios abertos (ungated) funcionam sem token"})
            if metodo == "POST" and acao in ("token", "connect", "conectar"):
                token = str(body.get("token") or "").strip()
                if not token:
                    return _json({"ok": False, "erro": "token Hugging Face vazio"})
                vault.guardar_token("huggingface.token", token, escopo="huggingface", auth_mode="hf_token")
                return _json({"ok": True, "configurado": True, "token_exposto": False,
                              "cofre": vault.status()})
            if (metodo == "POST" and acao in ("revoke", "revogar", "disconnect", "desconectar")) or metodo == "DELETE":
                removed = vault.remover("huggingface.token")
                return _json({"ok": True, "removido": bool(removed), "configurado": vault.contem("huggingface.token")})
            return _json({"ok": False, "erro": f"rota huggingface desconhecida: {metodo} {path}"})
        except Exception as exc:
            return _json({"ok": False, "erro": redigir_segredos(f"{type(exc).__name__}: {exc}"), "honesto": True})

    if cid == "sonarcloud":
        sn = registry.get_sonarcloud(workdir)
        if metodo == "GET" and acao == "status":
            return _json(sn.status(validar=bool(query.get("validar"))))
        if metodo == "POST" and acao in ("token", "connect", "conectar"):
            res = sn.salvar_token(body.get("token") or "", escopo=str(body.get("escopo") or "api"))
            if body.get("organization") is not None or body.get("project_key") is not None:
                sn.selecionar(body.get("organization"), body.get("project_key"))
            return _json({**res, "status": sn.status()})
        if metodo == "POST" and acao in ("select", "selecionar"):
            sel = sn.selecionar(body.get("organization"), body.get("project_key"))
            return _json({**sel, "status": sn.status()})
        if (metodo == "POST" and acao in ("revoke", "revogar", "disconnect", "desconectar")) or \
           (metodo == "DELETE" and acao == ""):
            return _json(registry.revogar_conector("sonarcloud", workdir))
        if metodo == "GET" and acao in ("orgs", "organizations"):
            return _json(sn.listar_organizacoes())
        if metodo == "GET" and acao in ("projects", "projetos"):
            return _json(sn.listar_projetos(query.get("organization") or query.get("org")))
        if metodo == "GET" and acao in ("ingest", "ingerir", "sarif"):
            pk = query.get("project_key") or sn.project_key
            res = sn.ingerir_projeto(project_key=pk, base_dir=query.get("base_dir") or workdir)
            return _json(res)
        if metodo == "POST" and acao in ("ingest", "ingerir"):
            pk = body.get("project_key") or sn.project_key
            res = sn.ingerir_projeto(project_key=pk, base_dir=body.get("base_dir") or workdir)
            return _json(res)
        if metodo == "GET" and acao == "qualitygate":
            return _json(sn.obter_quality_gate(query.get("project_key")))
        if metodo == "GET" and acao == "issues":
            return _json(sn.listar_issues(query.get("project_key")))
        if metodo == "GET" and acao == "hotspots":
            return _json(sn.listar_hotspots(query.get("project_key")))
        if metodo == "GET" and acao == "measures":
            return _json(sn.obter_medidas(query.get("project_key")))
        return _json({"ok": False, "erro": f"rota sonarcloud desconhecida: {metodo} {path}"})

    spec = registry.obter_spec(cid)
    if spec is not None:
        return _json({"ok": False, "erro": f"conector '{cid}' planejado/indisponível nesta versão",
                      "spec": spec, "honesto": True})
    return _json({"ok": False, "erro": f"conector desconhecido: {cid}"})


def connectors_api(metodo: str, rota: str, corpo: str = "", workdir: Any = None) -> str:
    method = str(metodo or "GET").upper()
    path = urlparse(str(rota or "")).path.rstrip("/") or "/"
    if not any(path == p or path.startswith(p + "/") for p in _PREFIXOS):
        return ""
    body = _parse_body(corpo)
    query = _query(str(rota or ""))
    try:
        if path.startswith("/api/connectors"):
            return _connectors_route(method, path, query, body, workdir)
        if path.startswith("/api/engineer"):
            from mako.core import repo_engineer as RE  # type: ignore
            return _json(RE.engineer_api(method, path, body, workdir=workdir))
        if path.startswith("/api/radar"):
            from mako.core import proactive_radar as PR  # type: ignore
            return _json(PR.radar_api(method, path, body, workdir=workdir))
        return _json({"ok": False, "erro": "rota desconhecida"})
    except Exception as exc:
        return _json({"ok": False, "erro": redigir_segredos(f"{type(exc).__name__}: {exc}"),
                      "honesto": True})


__all__ = ["connectors_api"]
