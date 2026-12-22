"""GitHub real bridge (EXP-028) — `gh` CLI ou REST API com token isolado.

O token (`GITHUB_TOKEN`, `GH_TOKEN` ou `gh auth token`) nunca é exposto ao
LLM nem devolvido em respostas; resultados da API entram como
`NaoConfiavel<Texto>` sanitizados pelo TaintGuard.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple

import requests

from .stdlib.rede import sanitizar_texto

API_BASE = "https://api.github.com"


def _resolver_token(explicito: Optional[str] = None) -> Tuple[Optional[str], str, bool]:
    if explicito and str(explicito).strip():
        return str(explicito).strip(), "explicito", False
    for env in ("GITHUB_TOKEN", "GH_TOKEN"):
        v = os.environ.get(env, "").strip()
        if v:
            return v, f"env:{env}", False
    gh = shutil.which("gh")
    if gh:
        try:
            r = subprocess.run([gh, "auth", "token"], capture_output=True, text=True, timeout=8,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip().splitlines()[0], "gh_cli", True
        except Exception:
            pass
        return None, "gh_cli_sem_auth", True
    return None, "sem_token", False


def inspect_github(corpo: Any) -> Dict[str, Any]:
    if isinstance(corpo, str):
        try:
            body = json.loads(corpo)
            if not isinstance(body, dict):
                body = {"repo": corpo}
        except Exception:
            body = {"repo": corpo}
    else:
        body = dict(corpo or {})
    repo = str(body.get("repo") or "").strip()
    if not repo:
        return {"ok": False, "erro": "informe repo no formato owner/name", "honesto": True}
    token, origem_token, gh_instalado = _resolver_token(body.get("token"))
    if not token:
        if not gh_instalado:
            msg = "gh CLI não instalado e GITHUB_TOKEN/GH_TOKEN ausente; instale o gh ou configure um token no ambiente"
        else:
            msg = "gh CLI presente mas sem autenticação; rode `gh auth login` ou configure GITHUB_TOKEN"
        return {
            "ok": False, "erro": msg, "dependencia": "gh", "instalado": bool(gh_instalado),
            "token_isolado": True, "token_exposto": False, "honesto": True, "repo": repo,
        }
    api_base = str(body.get("api_base") or API_BASE).rstrip("/")
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "axia-gen6-github-bridge",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    def _get(path: str, params: Optional[Dict[str, Any]] = None) -> Tuple[Optional[Any], Optional[str]]:
        try:
            r = requests.get(f"{api_base}/{path}", headers=headers, params=params or {}, timeout=8)
        except Exception as exc:
            return None, f"falha de rede: {type(exc).__name__}"
        if r.status_code != 200:
            return None, f"HTTP {r.status_code}"
        try:
            return r.json(), None
        except Exception:
            return None, "resposta não-JSON"

    def _limpar_texto(v: Any) -> str:
        return sanitizar_texto(str(v or ""))

    def _safe(obj: Any) -> Any:
        # garante que o token nunca aparece em nenhum campo retornado
        if isinstance(obj, str):
            return obj.replace(token, "***") if token else obj
        if isinstance(obj, list):
            return [_safe(x) for x in obj]
        if isinstance(obj, dict):
            return {k: _safe(v) for k, v in obj.items()}
        return obj

    data_repo, e0 = _get(f"repos/{repo}")
    if data_repo is None:
        return {
            "ok": False, "erro": f"GitHub API falhou em repositório {repo}: {e0}",
            "dependencia": "github_api", "token_isolado": True, "token_exposto": False,
            "honesto": True, "repo": repo,
        }
    pulls, ep = _get(f"repos/{repo}/pulls", {"state": "open", "per_page": 10})
    issues, ei = _get(f"repos/{repo}/issues", {"state": "open", "per_page": 10})
    runs, ec = _get(f"repos/{repo}/actions/runs", {"per_page": 5})
    pulls_list = pulls if isinstance(pulls, list) else []
    issues_list = [x for x in (issues if isinstance(issues, list) else []) if "pull_request" not in x]
    runs_list = (runs or {}).get("workflow_runs", []) if isinstance(runs, dict) else []
    out = {
        "ok": True,
        "repo": repo,
        "proveniencia": "untrusted",
        "tipo_proveniencia": "NaoConfiavel[Texto]",
        "nao_confiavel": True,
        "token_isolado": True,
        "token_exposto": False,
        "origem_token": origem_token,
        "repositorio": {
            "nome": _limpar_texto(data_repo.get("full_name")),
            "descricao": _limpar_texto(data_repo.get("description")),
            "linguagem": _limpar_texto(data_repo.get("language")),
            "estrelas": int(data_repo.get("stargazers_count") or 0),
            "default_branch": _limpar_texto(data_repo.get("default_branch")),
        },
        "pulls": [{"numero": int(p.get("number") or 0), "titulo": _limpar_texto(p.get("title")),
                   "estado": _limpar_texto(p.get("state")), "autor": _limpar_texto((p.get("user") or {}).get("login"))}
                  for p in pulls_list[:10]],
        "issues": [{"numero": int(i.get("number") or 0), "titulo": _limpar_texto(i.get("title")),
                    "estado": _limpar_texto(i.get("state"))} for i in issues_list[:10]],
        "ci": [{"nome": _limpar_texto(w.get("name")), "status": _limpar_texto(w.get("status")),
                "conclusao": _limpar_texto(w.get("conclusion")), "branch": _limpar_texto(w.get("head_branch"))}
               for w in runs_list[:5]],
        "erros_parciais": {"pulls": ep, "issues": ei, "ci": ec},
        "taint_guard": {"sanitizado": True, "injetado_como_untrusted": True},
    }
    safe = _safe(out)
    # redundância de segurança: token nunca no JSON serializado
    if token and token in json.dumps(safe, ensure_ascii=False):
        safe["token_exposto"] = False
        return {"ok": False, "erro": "token detectado na saída; operação abortada", "token_isolado": True, "honesto": True}
    return safe


def github_api(metodo: str, rota: str, corpo: str = "") -> str:
    r = rota.split("?", 1)[0]
    if "/api/github/inspect" not in r and "/api/sarif/ingest" not in r:
        return ""
    if "/api/sarif/ingest" in r:
        from .sarif_oraculo import sarif_api
        return sarif_api(corpo)
    try:
        body = json.loads(corpo or "{}")
    except Exception:
        body = {"repo": (corpo or "").strip()}
    return json.dumps(inspect_github(body), ensure_ascii=False)


__all__ = ["inspect_github", "github_api", "API_BASE"]
