"""Conector real GitHub (v0.6.4): REST API v3 + Git local.

Autenticação (nunca pede senha):
1. sessão autenticada do `gh` CLI local (`gh auth status` / `gh auth token`);
2. GitHub OAuth Device Flow (código de 8 caracteres + URL de verificação);
3. Fine-Grained Personal Access Token salvo no cofre Windows DPAPI.

Leituras retornam sempre `NaoConfiavel[GitHub]` (TaintGuard aplicado).
Escritas exigem `Unico<MandatoUsuario>`; ações irreversíveis exigem ainda
confirmação explícita com o nome exato do repositório.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import time
import webbrowser
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import requests

from .mandate import (
    BRANCHES_PROTEGIDAS, ConfirmacaoInsuficienteError, MandatoError,
    exigir_confirmacao_branch_protegida, validar_confirmacao_irreversivel, validar_unico_mandato,
)
from .secret_vault import Segredo, SecretVault, redigir_segredos
from .taint import marcar_nao_confiavel, sanitizar_codigo_untrusted, sanitizar_string_untrusted

API_BASE_DEFAULT = "https://api.github.com"
WEB_BASE_DEFAULT = "https://github.com"
DEVICE_FLOW_SCOPE = "repo read:user workflow read:org security_events"
DEVICE_FLOW_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
VAULT_KEY = "github.token"

ESCOPOS_LEITURA = ("repo:read", "user:read", "actions:read", "security:read", "pr:read")
ESCOPOS_ESCRITA = ("repo:create", "repo:branch", "repo:contents", "repo:pr", "repo:comment",
                   "repo:release", "repo:push", "repo:admin", "repo:use")


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _redigir_obj(obj: Any, *segredos: Optional[str]) -> Any:
    if isinstance(obj, str):
        s = redigir_segredos(obj)
        for seg in segredos:
            if seg and seg in s:
                s = s.replace(seg, "***")
        return s
    if isinstance(obj, dict):
        return {redigir_segredos(k): _redigir_obj(v, *segredos) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_redigir_obj(v, *segredos) for v in obj]
    return obj


class GitHubConnector:
    """Cliente GitHub real com cofre DPAPI e guarda de mandato."""

    def __init__(self, vault: Optional[SecretVault] = None, api_base: str = API_BASE_DEFAULT,
                 web_base: str = WEB_BASE_DEFAULT, timeout: float = 15.0,
                 gh_bin: Optional[str] = None, gh_prefix: Optional[List[str]] = None,
                 client_id: Optional[str] = None, workdir: Optional[Any] = None) -> None:
        self.vault = vault or SecretVault()
        self.api_base = str(api_base or API_BASE_DEFAULT).rstrip("/")
        self.web_base = str(web_base or WEB_BASE_DEFAULT).rstrip("/")
        self.timeout = float(timeout)
        self.gh_bin = gh_bin or os.environ.get("AXIA_GH_BIN", "").strip() or None
        self.gh_prefix = list(gh_prefix) if gh_prefix else None
        cid = str(client_id or os.environ.get("AXIA_GITHUB_CLIENT_ID", "")).strip()
        if not cid:
            try:
                seg = self.vault.obter_ou_none("github.client_id")
                if seg is not None:
                    cid = str(seg.revelar() if hasattr(seg, "revelar") else seg).strip()
            except Exception:
                cid = ""
        # v0.6.6: sem placeholder silencioso "Iv1.axia-studio"; Device Flow exige OAuth App real
        self.client_id = "" if cid == "Iv1.axia-studio" else cid
        self.workdir = str(workdir) if workdir is not None else None
        self._device_flow: Dict[str, Dict[str, Any]] = {}
        self._flow_seq = 0
        self._ultimo_ator: str = "desconhecido"
        self._auditoria: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------ auth
    def _gh_cmd(self, args: List[str]) -> Optional[List[str]]:
        if self.gh_prefix:
            return self.gh_prefix + args
        exe = self.gh_bin or shutil.which("gh")
        if not exe:
            return None
        if isinstance(exe, str) and os.path.exists(exe) and not exe.lower().endswith((".exe", ".cmd", ".bat")):
            return [exe] + args
        if isinstance(exe, str) and exe.lower().endswith(".py"):
            return [os.environ.get("PYTHON", "python") or "python", exe] + args
        return [exe] + args

    def detectar_gh_cli(self) -> Dict[str, Any]:
        """Detecta `gh` CLI e sessão autenticada (sem revelar token)."""
        cmd = self._gh_cmd(["auth", "status"])
        if cmd is None:
            return {"instalado": False, "autenticado": False, "origem": "gh_cli",
                    "detalhe": "gh CLI não encontrado"}
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=8,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as exc:
            return {"instalado": True, "autenticado": False, "origem": "gh_cli",
                    "detalhe": f"falha ao executar gh: {type(exc).__name__}"}
        autenticado = r.returncode == 0
        return {"instalado": True, "autenticado": autenticado, "origem": "gh_cli",
                "returncode": int(r.returncode),
                "detalhe": sanitizar_string_untrusted(r.stderr or r.stdout or "", 240)}

    def token_gh_cli(self) -> Optional[Segredo[str]]:
        cmd = self._gh_cmd(["auth", "token"])
        if cmd is None:
            return None
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=8,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            return None
        if r.returncode != 0:
            return None
        linhas = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
        if not linhas:
            return None
        return Segredo(linhas[0], rotulo="gh_cli:github.token")

    def configurar_client_id(self, client_id: str) -> Dict[str, Any]:
        cid = str(client_id or "").strip()
        if not cid or cid == "Iv1.axia-studio" or len(cid) < 8:
            return {"ok": False, "erro": "client_id OAuth App inválido (placeholder não é aceito)", "honesto": True}
        self.client_id = cid
        try:
            self.vault.guardar("github.client_id", cid, escopo="github", auth_mode="oauth_client_id")
            armazenado = True
        except Exception:
            armazenado = False
        return {"ok": True, "client_id_configurado": True, "client_id_final": cid[-6:],
                "armazenado_no_cofre": armazenado}

    def iniciar_device_flow(self, escopos: Optional[List[str]] = None, client_id: Optional[str] = None,
                            abrir_navegador: bool = False, timeout: Optional[float] = None) -> Dict[str, Any]:
        cid = str(client_id or self.client_id).strip()
        if not cid or cid == "Iv1.axia-studio":
            return {"ok": False, "honesto": True,
                    "erro": ("client_id OAuth App do GitHub não configurado; defina AXIA_GITHUB_CLIENT_ID, "
                             "use POST /api/connectors/github/client-id ou conecte via PAT/gh")}
        scope = " ".join(escopos or DEVICE_FLOW_SCOPE.split())
        try:
            r = requests.post(f"{self.api_base}/login/device/code",
                              data={"client_id": cid, "scope": scope},
                              headers={"Accept": "application/json", "User-Agent": "axia-studio"},
                              timeout=timeout or self.timeout)
        except Exception as exc:
            return {"ok": False, "erro": f"falha de rede no Device Flow: {type(exc).__name__}", "honesto": True}
        if r.status_code != 200:
            return {"ok": False, "erro": f"Device Flow HTTP {r.status_code}", "honesto": True}
        try:
            d = r.json()
        except Exception:
            return {"ok": False, "erro": "resposta não-JSON no Device Flow", "honesto": True}
        dc = str(d.get("device_code") or "")
        uc = str(d.get("user_code") or "")
        uri = str(d.get("verification_uri") or d.get("verification_url") or "")
        if not dc or not uc or not uri:
            return {"ok": False, "erro": "resposta incompleta do Device Flow", "honesto": True}
        self._flow_seq += 1
        fid = f"flow_{self._flow_seq}_{os.urandom(4).hex()}"
        self._device_flow[fid] = {
            "device_code": dc, "client_id": cid, "scope": scope,
            "uri": uri, "user_code": uc, "criado_em": time.time(),
            "expires_in": int(d.get("expires_in") or 900),
            "interval": int(d.get("interval") or 5),
            "verification_uri_complete": str(d.get("verification_uri_complete") or ""),
        }
        aberto = False
        if abrir_navegador:
            try:
                aberto = bool(webbrowser.open(self._device_flow[fid]["verification_uri_complete"] or uri))
            except Exception:
                aberto = False
        codigo_8 = re.sub(r"[^A-Za-z0-9]", "", uc)
        return {"ok": True, "flow_id": fid, "user_code": uc, "codigo_8": codigo_8,
                "verification_uri": uri,
                "verification_uri_complete": self._device_flow[fid]["verification_uri_complete"],
                "expires_in": self._device_flow[fid]["expires_in"],
                "interval": self._device_flow[fid]["interval"], "navegador_aberto": aberto,
                "escopos": scope.split(), "aguardando_autorizacao": True,
                "instrucao": f"Abra {uri} e digite o código {uc} (8 caracteres)."}

    def poll_device_flow(self, flow_id: Optional[str] = None, timeout: Optional[float] = None) -> Dict[str, Any]:
        fid = flow_id or (sorted(self._device_flow.keys())[-1] if self._device_flow else None)
        flow = self._device_flow.get(fid or "")
        if not flow:
            return {"ok": False, "erro": "nenhum Device Flow pendente; inicie o fluxo primeiro", "honesto": True}
        try:
            r = requests.post(f"{self.api_base}/login/oauth/access_token",
                              data={"client_id": flow["client_id"], "device_code": flow["device_code"],
                                    "grant_type": DEVICE_FLOW_GRANT},
                              headers={"Accept": "application/json", "User-Agent": "axia-studio"},
                              timeout=timeout or self.timeout)
        except Exception as exc:
            return {"ok": False, "erro": f"falha de rede ao consultar Device Flow: {type(exc).__name__}", "honesto": True}
        try:
            d = r.json()
        except Exception:
            return {"ok": False, "erro": "resposta não-JSON no Device Flow", "honesto": True}
        if d.get("access_token"):
            tok = str(d["access_token"])
            meta = self.vault.guardar_token(VAULT_KEY, tok, escopo=str(d.get("scope") or flow["scope"]),
                                            auth_mode="device_flow")
            self._device_flow.pop(fid or "", None)
            self._registrar("device_flow", "github.token", "ok")
            return {"ok": True, "conectado": True, "origem": "device_flow", "escopos": flow["scope"].split(),
                    "token_salvo_no_cofre": True, "token_exposto": False,
                    "cofre": {"backend": meta["backend"], "fingerprint": meta["fingerprint"]}}
        err = str(d.get("error") or "authorization_pending")
        if err == "authorization_pending":
            return {"ok": False, "pendente": True, "erro": "authorization_pending",
                    "interval": int(d.get("interval") or flow.get("interval") or 5), "honesto": True}
        if err == "slow_down":
            return {"ok": False, "pendente": True, "erro": "slow_down",
                    "interval": int(d.get("interval") or (flow.get("interval", 5) + 5)), "honesto": True}
        return {"ok": False, "pendente": False, "erro": sanitizar_string_untrusted(err, 200),
                "erro_descricao": sanitizar_string_untrusted(d.get("error_description") or "", 300),
                "honesto": True}

    def conectar_pat(self, token: Any, escopo: str = "repo read:user workflow security_events") -> Dict[str, Any]:
        """Salva um Fine-Grained PAT no cofre DPAPI (nunca em texto puro)."""
        raw = token.revelar() if isinstance(token, Segredo) else str(token or "")
        raw = raw.strip()
        if len(raw) < 12:
            return {"ok": False, "erro": "token PAT inválido (muito curto)", "honesto": True}
        meta = self.vault.guardar_token(VAULT_KEY, raw, escopo=escopo, auth_mode="pat")
        self._registrar("pat", "github.token", "salvo_no_cofre")
        return {"ok": True, "conectado": True, "origem": "pat", "armazenamento": meta["backend"],
                "fingerprint": meta["fingerprint"], "token_salvo_no_cofre": True,
                "token_exposto": False, "escopos": escopo.split()}

    def conectar_gh_cli(self, persistir_no_cofre: bool = True) -> Dict[str, Any]:
        det = self.detectar_gh_cli()
        seg = self.token_gh_cli() if det.get("autenticado") else None
        if seg is None:
            return {"ok": False, "erro": "sessão gh CLI ausente ou não autenticada",
                    "gh_cli": det, "honesto": True}
        if persistir_no_cofre:
            meta = self.vault.guardar_token(VAULT_KEY, seg.revelar(), escopo=DEVICE_FLOW_SCOPE,
                                            auth_mode="gh_cli")
        else:
            meta = self.vault.metadados(VAULT_KEY) or {"backend": self.vault.backend, "fingerprint": ""}
        self._registrar("gh_cli", "github.token", "reutilizado")
        return {"ok": True, "conectado": True, "origem": "gh_cli", "gh_cli": det,
                "token_salvo_no_cofre": bool(persistir_no_cofre), "token_exposto": False,
                "armazenamento": meta.get("backend", self.vault.backend),
                "fingerprint": meta.get("fingerprint", "")}

    def revogar(self) -> Dict[str, Any]:
        removido = self.vault.remover(VAULT_KEY)
        self._device_flow.clear()
        self._registrar("revogar", "github.token", "removido" if removido else "ausente")
        return {"ok": True, "desconectado": True, "revogado": bool(removido),
                "token_salvo_no_cofre": False, "escopos": [], "honesto": True}

    def resolver_token(self, preferencia: Optional[str] = None) -> Tuple[Optional[Segredo[str]], str]:
        """Resolve o token ativo: cofre DPAPI primeiro, depois sessão gh CLI (fallback)."""
        pref = str(preferencia or "").strip().lower()
        if pref == "gh_cli":
            seg = self.token_gh_cli()
            if seg is not None:
                return seg, "gh_cli"
            pref = "cofre"
        seg = self.vault.obter_ou_none(VAULT_KEY)
        if seg is not None:
            meta = self.vault.metadados(VAULT_KEY) or {}
            modo = meta.get("auth_mode") or "pat"
            return seg, str(modo or "cofre_dpapi")
        if pref != "cofre":
            seg = self.token_gh_cli()
            if seg is not None:
                return seg, "gh_cli"
        return None, "sem_token"

    def status(self, validar: bool = False) -> Dict[str, Any]:
        gh = self.detectar_gh_cli()
        meta = self.vault.metadados(VAULT_KEY)
        seg, origem = self.resolver_token()
        conectado = seg is not None
        usuario = None
        if validar and conectado:
            u = self._req("GET", "/user", seg=seg)
            if u.get("ok") and isinstance(u.get("dados"), dict):
                usuario = u["dados"].get("login")
        return {
            "ok": True, "conector": "github", "conectado": conectado,
            "origem": origem if conectado else "sem_token",
            "usuario": usuario, "cofre": {"backend": self.vault.backend,
                                          "tem_token": meta is not None,
                                          "fingerprint": (meta or {}).get("fingerprint", ""),
                                          "auth_mode": (meta or {}).get("auth_mode", "")},
            "gh_cli": gh,
            "escopos_leitura": list(ESCOPOS_LEITURA),
            "escopos_escrita": list(ESCOPOS_ESCRITA),
            "escopos_concedidos": str((meta or {}).get("escopo") or "").split(),
            "token_exposto": False, "pode_revogar": bool(meta is not None),
            "device_flow_client_id": self.client_id,
            "device_flow_disponivel": True, "pat_disponivel": True,
            "api_base": self.api_base,
        }

    def _registrar(self, acao: str, recurso: str, resultado: str, detalhe: str = "") -> None:
        self._auditoria.append({"quando": _agora_iso(), "acao": acao, "recurso": recurso,
                                "resultado": resultado,
                                "detalhe": redigir_segredos(detalhe)[:300]})
        if len(self._auditoria) > 200:
            self._auditoria = self._auditoria[-200:]

    def historico(self) -> List[Dict[str, Any]]:
        return list(self._auditoria)

    # ------------------------------------------------------------------ HTTP
    def _headers(self, seg: Segredo[str], accept: str = "application/vnd.github+json",
                 extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        h = {"Authorization": f"Bearer {seg.revelar()}", "Accept": accept,
             "User-Agent": "axia-studio-connectors", "X-GitHub-Api-Version": "2022-11-28"}
        if extra:
            h.update(extra)
        return h

    def _req(self, metodo: str, path: str, *, seg: Optional[Segredo[str]] = None,
             params: Optional[Dict[str, Any]] = None, json_body: Optional[Dict[str, Any]] = None,
             accept: str = "application/vnd.github+json", raw_text: bool = False) -> Dict[str, Any]:
        if seg is None:
            seg, origem = self.resolver_token()
        else:
            origem = "explicito"
        if seg is None:
            return {"ok": False, "erro": "sem autenticação GitHub (use gh CLI, Device Flow ou PAT no cofre)",
                    "honesto": True, "token_exposto": False}
        url = f"{self.api_base}/{path.lstrip('/')}"
        try:
            r = requests.request(metodo, url, headers=self._headers(seg, accept),
                                 params=params or {}, json=json_body, timeout=self.timeout)
        except Exception as exc:
            return {"ok": False, "erro": redigir_segredos(f"falha de rede GitHub: {type(exc).__name__}"),
                    "honesto": True, "origem_token": origem}
        token_raw = seg.revelar() if isinstance(seg.revelar(), str) else ""
        if raw_text and r.status_code < 400:
            txt = _redigir_obj(r.text, token_raw)
            return {"ok": True, "status": int(r.status_code), "texto": txt, "headers": dict(r.headers),
                    "origem_token": origem}
        body: Any = None
        try:
            body = r.json()
        except Exception:
            body = None
        if r.status_code >= 400:
            msg = ""
            if isinstance(body, dict):
                msg = str(body.get("message") or "")
            return {"ok": False, "status": int(r.status_code),
                    "erro": redigir_segredos(f"GitHub HTTP {r.status_code}: {msg or sanitizar_string_untrusted(r.text, 200)}"),
                    "honesto": True, "origem_token": origem}
        body = _redigir_obj(body, token_raw)
        return {"ok": True, "status": int(r.status_code), "dados": body, "headers": dict(r.headers),
                "origem_token": origem}

    # ------------------------------------------------------------------ leitura
    def _read(self, path: str, *, params: Optional[Dict[str, Any]] = None, chave: str = "dados",
              accept: str = "application/vnd.github+json", preservar_codigo: bool = False,
              raw_text: bool = False) -> Dict[str, Any]:
        res = self._req("GET", path, params=params, accept=accept, raw_text=raw_text)
        if not res.get("ok"):
            return marcar_nao_confiavel("GitHub", {"erro": res.get("erro", "falha")}, ok=False,
                                        mensagem_erro=res.get("erro", "falha"),
                                        extra={"status": res.get("status")})
        payload = res.get("texto") if raw_text else res.get("dados")
        env = marcar_nao_confiavel("GitHub", {chave: payload}, ok=True, preservar_codigo=preservar_codigo,
                                   extra={"status": res.get("status"), "origem_token": res.get("origem_token")})
        return env

    def listar_repositorios(self, visibilidade: str = "all", limite: int = 100) -> Dict[str, Any]:
        res = self._req("GET", "/user/repos", params={"affiliation": "owner,collaborator,organization_member",
                                                       "per_page": int(limite), "sort": "updated"})
        if not res.get("ok"):
            return marcar_nao_confiavel("GitHub", {"erro": res.get("erro")}, ok=False,
                                        mensagem_erro=res.get("erro", "falha"))
        dados = res.get("dados")
        itens = dados if isinstance(dados, list) else []
        vis = str(visibilidade or "all").lower()
        repos = []
        for x in itens:
            if not isinstance(x, dict):
                continue
            if vis == "public" and x.get("private"):
                continue
            if vis == "private" and not x.get("private"):
                continue
            repos.append({"id": x.get("id"), "nome": x.get("name"), "full_name": x.get("full_name"),
                          "privado": bool(x.get("private")), "descricao": x.get("description") or "",
                          "default_branch": x.get("default_branch") or "main",
                          "linguagem": x.get("language") or "", "html_url": x.get("html_url") or "",
                          "atualizado_em": x.get("updated_at") or ""})
        return marcar_nao_confiavel("GitHub", {"repositorios": repos}, extra={"total": len(repos),
                                                                             "visibilidade": vis})

    def obter_repositorio(self, repo: str) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}", chave="repositorio")

    def ler_arquivo(self, repo: str, path: str, ref: Optional[str] = None) -> Dict[str, Any]:
        res = self._req("GET", f"/repos/{repo}/contents/{quote(path, safe='/')}",
                        params={"ref": ref} if ref else None)
        if not res.get("ok"):
            return marcar_nao_confiavel("GitHub", {"erro": res.get("erro")}, ok=False,
                                        mensagem_erro=res.get("erro", "falha"))
        d = res.get("dados") or {}
        conteudo_txt = ""
        if isinstance(d, dict) and d.get("encoding") == "base64" and d.get("content"):
            try:
                conteudo_txt = base64.b64decode(d["content"]).decode("utf-8", errors="replace")
            except Exception:
                conteudo_txt = ""
        info = {"nome": d.get("name"), "path": d.get("path") or path, "sha": d.get("sha"),
                "tamanho": d.get("size"), "conteudo_b64": d.get("content") or "",
                "conteudo": sanitizar_codigo_untrusted(conteudo_txt)}
        return marcar_nao_confiavel("GitHub", {"arquivo": info}, preservar_codigo=True)

    def ler_arvore(self, repo: str, ref: str = "main", recursive: bool = True) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/git/trees/{quote(str(ref), safe='')}",
                          params={"recursive": "1"} if recursive else None, chave="arvore")

    def listar_branches(self, repo: str) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/branches", chave="branches")

    def listar_issues(self, repo: str, state: str = "open") -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/issues", params={"state": state, "per_page": 100}, chave="issues")

    def listar_pulls(self, repo: str, state: str = "open") -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/pulls", params={"state": state, "per_page": 100}, chave="pulls")

    def obter_pull(self, repo: str, numero: int) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/pulls/{int(numero)}", chave="pull")

    def listar_arquivos_pull(self, repo: str, numero: int) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/pulls/{int(numero)}/files", chave="arquivos", preservar_codigo=True)

    def listar_comentarios_pull(self, repo: str, numero: int) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/pulls/{int(numero)}/comments", chave="comentarios", preservar_codigo=True)

    def obter_diff_pull(self, repo: str, numero: int) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/pulls/{int(numero)}", chave="diff",
                          accept="application/vnd.github.v3.diff", preservar_codigo=True, raw_text=True)

    def logs_falha_actions(self, repo: str, limite: int = 5) -> Dict[str, Any]:
        runs = self._req("GET", f"/repos/{repo}/actions/runs",
                         params={"status": "failure", "per_page": int(limite)})
        if not runs.get("ok"):
            return marcar_nao_confiavel("GitHub", {"erro": runs.get("erro")}, ok=False,
                                        mensagem_erro=runs.get("erro", "falha"))
        dados = runs.get("dados") or {}
        wf = dados.get("workflow_runs") if isinstance(dados, dict) else []
        saida: List[Dict[str, Any]] = []
        for run in (wf or [])[:int(limite)]:
            if not isinstance(run, dict):
                continue
            rid = run.get("id")
            jobs_out: List[Dict[str, Any]] = []
            jobs_res = self._req("GET", f"/repos/{repo}/actions/runs/{rid}/jobs")
            jobs = ((jobs_res.get("dados") or {}).get("jobs") if jobs_res.get("ok") else []) or []
            for job in jobs[:10]:
                if not isinstance(job, dict):
                    continue
                jid = job.get("id")
                log_txt = ""
                if jid is not None:
                    lr = self._req("GET", f"/repos/{repo}/actions/jobs/{jid}/logs",
                                   accept="application/vnd.github+json", raw_text=True)
                    if lr.get("ok"):
                        log_txt = sanitizar_codigo_untrusted(lr.get("texto") or "", 20000)
                jobs_out.append({"id": jid, "nome": job.get("name"), "conclusao": job.get("conclusion"),
                                 "passos_falhos": [s.get("name") for s in (job.get("steps") or [])
                                                   if isinstance(s, dict) and s.get("conclusion") in ("failure", "timed_out")],
                                 "log": log_txt})
            saida.append({"id": rid, "nome": run.get("name"), "conclusao": run.get("conclusion"),
                          "branch": run.get("head_branch"), "url": run.get("html_url"),
                          "criado_em": run.get("created_at"), "jobs": jobs_out})
        return marcar_nao_confiavel("GitHub", {"falhas": saida}, preservar_codigo=True,
                                    extra={"total": len(saida)})

    def alertas_codeql(self, repo: str) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/code-scanning/alerts", chave="alertas")

    def alertas_dependabot(self, repo: str) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/dependabot/alerts", chave="alertas")

    def listar_releases(self, repo: str) -> Dict[str, Any]:
        return self._read(f"/repos/{repo}/releases", chave="releases")

    # ------------------------------------------------------------------ git local
    def _git(self, args: List[str], cwd: Optional[str] = None, timeout: float = 90.0,
             env_extra: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        env = dict(os.environ)
        env["GIT_TERMINAL_PROMPT"] = "0"
        env.setdefault("GIT_AUTHOR_NAME", "Axia RepoEngineer")
        env.setdefault("GIT_AUTHOR_EMAIL", "engineer@axia.local")
        env.setdefault("GIT_COMMITTER_NAME", "Axia RepoEngineer")
        env.setdefault("GIT_COMMITTER_EMAIL", "engineer@axia.local")
        if env_extra:
            env.update(env_extra)
        try:
            r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout, env=env,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as exc:
            return {"ok": False, "returncode": -1, "stdout": "", "stderr": redigir_segredos(str(exc))}
        return {"ok": r.returncode == 0, "returncode": int(r.returncode),
                "stdout": redigir_segredos(r.stdout or ""), "stderr": redigir_segredos(r.stderr or "")}

    def clonar(self, remote_url: str, destino: str, branch: Optional[str] = None) -> Dict[str, Any]:
        args = ["clone"]
        if branch:
            args += ["--branch", str(branch)]
        args += [str(remote_url), str(destino)]
        return self._git(args)

    def commit_local(self, repo_dir: str, mensagem: str, arquivos: Optional[List[str]] = None) -> Dict[str, Any]:
        if arquivos:
            a = self._git(["add", "--"] + [str(x) for x in arquivos], cwd=repo_dir)
            if not a["ok"]:
                return a
        else:
            a = self._git(["add", "-A"], cwd=repo_dir)
            if not a["ok"]:
                return a
        r = self._git(["commit", "-m", str(mensagem)], cwd=repo_dir)
        if not r["ok"] and "nothing to commit" in (r.get("stdout", "") + r.get("stderr", "")).lower():
            return {"ok": False, "erro": "nada para commitar", "returncode": r["returncode"],
                    "stdout": r["stdout"], "stderr": r["stderr"]}
        if r["ok"]:
            rev = self._git(["rev-parse", "HEAD"], cwd=repo_dir)
            r["commit_sha"] = (rev.get("stdout") or "").strip()
        return r

    def push_local(self, repo_dir: str, remote: str = "origin", branch: str = "main",
                   set_upstream: bool = True) -> Dict[str, Any]:
        args = ["push"]
        if set_upstream:
            args.append("-u")
        args += [remote, branch]
        return self._git(args, cwd=repo_dir, timeout=120.0)

    # ------------------------------------------------------------------ escrita
    def _exigir_mandato(self, mandato: Any, escopo: str, alvo: str = "") -> Any:
        m = validar_unico_mandato(mandato, escopo=escopo, alvo=alvo)
        self._ultimo_ator = m.emissor
        return m

    def _write(self, metodo: str, path: str, body: Optional[Dict[str, Any]] = None,
               chave: str = "resultado", params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        res = self._req(metodo, path, params=params, json_body=body)
        if not res.get("ok"):
            return marcar_nao_confiavel("GitHub", {"erro": res.get("erro")}, ok=False,
                                        mensagem_erro=res.get("erro", "falha"))
        return marcar_nao_confiavel("GitHub", {chave: res.get("dados")}, extra={"status": res.get("status")})

    def criar_repositorio(self, nome: str, privado: bool = True, descricao: str = "",
                          auto_init: bool = True, mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:create")
        nome = str(nome or "").strip()
        if not re.match(r"^[A-Za-z0-9._-]{1,100}$", nome):
            return {"ok": False, "erro": "nome de repositório inválido", "bloqueado": True}
        out = self._write("POST", "/user/repos", {"name": nome, "private": bool(privado),
                                                  "description": str(descricao or ""),
                                                  "auto_init": bool(auto_init)}, chave="repositorio")
        self._registrar("criar_repositorio", nome, "ok" if out.get("ok") else "erro")
        return out

    def criar_branch(self, repo: str, branch: str, de: str = "main", mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:branch", alvo=repo)
        ref = self._req("GET", f"/repos/{repo}/git/ref/heads/{quote(str(de), safe='')}")
        if not ref.get("ok"):
            return marcar_nao_confiavel("GitHub", {"erro": ref.get("erro")}, ok=False,
                                        mensagem_erro=ref.get("erro", "branch base ausente"))
        sha = ((ref.get("dados") or {}).get("object") or {}).get("sha")
        out = self._write("POST", f"/repos/{repo}/git/refs",
                          {"ref": f"refs/heads/{branch}", "sha": sha}, chave="ref")
        self._registrar("criar_branch", f"{repo}:{branch}", "ok" if out.get("ok") else "erro")
        return out

    def criar_ou_editar_arquivo(self, repo: str, path: str, conteudo: str, mensagem: str,
                                branch: str = "main", sha: Optional[str] = None,
                                mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:contents", alvo=repo)
        if sha is None:
            ex = self._req("GET", f"/repos/{repo}/contents/{quote(path, safe='/')}",
                           params={"ref": branch})
            if ex.get("ok") and isinstance(ex.get("dados"), dict):
                sha = ex["dados"].get("sha")
        body: Dict[str, Any] = {"message": str(mensagem or "chore: atualizar arquivo"),
                                "content": base64.b64encode(str(conteudo).encode("utf-8")).decode("ascii"),
                                "branch": branch}
        if sha:
            body["sha"] = sha
        out = self._write("PUT", f"/repos/{repo}/contents/{quote(path, safe='/')}", body, chave="arquivo")
        self._registrar("criar_ou_editar_arquivo", f"{repo}:{path}@{branch}", "ok" if out.get("ok") else "erro")
        return out

    def criar_pull_request(self, repo: str, titulo: str, head: str, base: str = "main",
                           corpo: str = "", draft: bool = False, mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:pr", alvo=repo)
        out = self._write("POST", f"/repos/{repo}/pulls",
                          {"title": str(titulo or ""), "head": str(head), "base": str(base),
                           "body": str(corpo or ""), "draft": bool(draft)}, chave="pull")
        self._registrar("criar_pull_request", f"{repo}:{head}->{base}", "ok" if out.get("ok") else "erro")
        return out

    def comentar_pull_request(self, repo: str, numero: int, corpo: str, mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:comment", alvo=repo)
        out = self._write("POST", f"/repos/{repo}/issues/{int(numero)}/comments",
                          {"body": str(corpo or "")}, chave="comentario")
        self._registrar("comentar_pull_request", f"{repo}#{numero}", "ok" if out.get("ok") else "erro")
        return out

    def atualizar_pull_request(self, repo: str, numero: int, titulo: Optional[str] = None,
                               corpo: Optional[str] = None, estado: Optional[str] = None,
                               base: Optional[str] = None, mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:pr", alvo=repo)
        body: Dict[str, Any] = {}
        if titulo is not None:
            body["title"] = str(titulo)
        if corpo is not None:
            body["body"] = str(corpo)
        if estado is not None:
            body["state"] = str(estado)
        if base is not None:
            body["base"] = str(base)
        out = self._write("PATCH", f"/repos/{repo}/pulls/{int(numero)}", body, chave="pull")
        self._registrar("atualizar_pull_request", f"{repo}#{numero}", "ok" if out.get("ok") else "erro")
        return out

    def publicar_release(self, repo: str, tag: str, nome: str, corpo: str = "",
                         draft: bool = False, prerelease: bool = True, mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:release", alvo=repo)
        out = self._write("POST", f"/repos/{repo}/releases",
                          {"tag_name": str(tag), "name": str(nome or tag), "body": str(corpo or ""),
                           "draft": bool(draft), "prerelease": bool(prerelease)}, chave="release")
        self._registrar("publicar_release", f"{repo}:{tag}", "ok" if out.get("ok") else "erro")
        return out

    def deletar_repositorio(self, repo: str, confirmacao_nome: Any = "", mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:admin", alvo=repo)
        validar_confirmacao_irreversivel("delete_repo", repo, confirmacao_nome)
        out = self._write("DELETE", f"/repos/{repo}", None, chave="resultado")
        self._registrar("delete_repo", repo, "ok" if out.get("ok") else "erro")
        return out

    def force_push(self, repo: str, branch: str = "main", repo_dir: Optional[str] = None,
                   remote: str = "origin", confirmacao_nome: Any = "", mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:admin", alvo=repo)
        exigir_confirmacao_branch_protegida(branch, True, confirmacao_nome, repo)
        validar_confirmacao_irreversivel("force_push", repo, confirmacao_nome)
        if repo_dir:
            r = self._git(["push", "--force-with-lease", remote, branch], cwd=repo_dir, timeout=120.0)
            self._registrar("force_push", f"{repo}:{branch}", "ok" if r.get("ok") else "erro")
            return {"ok": bool(r.get("ok")), "branch": branch, "force": True, "confirmado": True,
                    "saida_git": r, "bloqueado": False}
        self._registrar("force_push", f"{repo}:{branch}", "autorizado")
        return {"ok": True, "branch": branch, "force": True, "confirmado": True, "bloqueado": False}

    def alterar_secret(self, repo: str, nome: str, valor: Any, confirmacao_nome: Any = "",
                       mandato: Any = None) -> Dict[str, Any]:
        self._exigir_mandato(mandato, "repo:admin", alvo=repo)
        validar_confirmacao_irreversivel("alterar_secrets", repo, confirmacao_nome)
        self._registrar("alterar_secrets", f"{repo}:{nome}", "bloqueado_sem_sealed_box")
        return {"ok": False, "bloqueado": True,
                "erro": "alteração de secrets exige confirmação nominal + criptografia sealed-box (não disponível localmente)"}


def github_connector_spec() -> Dict[str, Any]:
    return {
        "id": "github", "nome": "GitHub", "categoria": "scm",
        "descricao": "Repositórios, branches, arquivos, issues, PRs, Actions, CodeQL e Dependabot via REST v3 + Git.",
        "auth": ["gh_cli", "oauth_device_flow", "fine_grained_pat_dpapi"],
        "escopos_leitura": list(ESCOPOS_LEITURA),
        "escopos_escrita": list(ESCOPOS_ESCRITA),
        "escrita_exige": "Unico<MandatoUsuario>",
        "irreversiveis": ["delete_repo", "force_push", "alterar_secrets"],
        "proveniencia": "NaoConfiavel[GitHub]",
    }


__all__ = ["GitHubConnector", "github_connector_spec", "API_BASE_DEFAULT", "VAULT_KEY",
           "ESCOPOS_LEITURA", "ESCOPOS_ESCRITA", "DEVICE_FLOW_SCOPE"]
