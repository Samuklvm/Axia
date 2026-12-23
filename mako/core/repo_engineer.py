"""RepoEngineer — Engenheiro Autônomo de Repositórios (`Manual` & `Automático`) — v0.6.4.

Contrato de segurança:
- `Unico<MandatoUsuario>` (linear, uso único) só é emitido a partir de uma
  interação autenticada do usuário local (`SessaoLocalAutenticada`); dados
  externos (`NaoConfiavel[GitHub]`, `NaoConfiavel[SonarCloud]`, `NaoConfiavel[Web]`)
  nunca podem gerar ou elevar mandato.
- Modo `Manual`: inspeciona, edita em workspace isolado, roda testes +
  OraculoSARIF, grava snapshot `ChronoBoot` e pausa mostrando diff + botão
  Aprovar/Confirmar Push antes de qualquer ação remota.
- Modo `Automático`: executa o ciclo completo (criar repo, branch, editar,
  testar, commitar, push, PR) sem parar a cada passo, sempre gravando snapshot
  `ChronoBoot` e log auditável antes de cada ação remota.
- Ações irreversíveis (`delete_repo`, `force_push` em `main`/`master`,
  `alterar_secrets`) exigem confirmação explícita com o nome exato do repositório,
  mesmo no modo `Automático`.
"""
from __future__ import annotations

import copy
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from axia_connectors import registry
from axia_connectors.mandate import (
    ConfirmacaoInsuficienteError, MandatoConsumidoError, MandatoInvalidoError,
    MandatoUsuario, SessaoLocalAutenticada, Unico, abrir_sessao_local,
    emitir_mandato_local, exigir_confirmacao_branch_protegida, validar_confirmacao_irreversivel,
    validar_unico_mandato,
)
from axia_connectors.secret_vault import redigir_segredos, valores_secretos_registrados
from axia_connectors.taint import avaliar_injecao, contem_injecao
from axia_engine.chronoboot import ChronoBoot

MODOS = ("manual", "automatico")
_ENGINEERS: Dict[str, "RepoEngineer"] = {}
_LOCK = None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalizar_modo(modo: Any) -> str:
    s = str(modo or "").strip().lower()
    if s in ("manual",):
        return "manual"
    if s in ("automatico", "automático", "auto", "automatic", "automÃ¡tico"):
        return "automatico"
    raise ValueError(f"modo inválido: {modo!r} (use 'manual' ou 'automatico')")


def _wd_key(workdir: Optional[Any]) -> str:
    try:
        return str(Path(str(workdir)).resolve()) if workdir is not None else str(Path.cwd().resolve())
    except Exception:
        return str(workdir or "")


def _data_dir(workdir: Optional[Any]) -> Path:
    env = os.environ.get("MAKO_DATA_DIR", "").strip()
    if env:
        return Path(env)
    if workdir is not None:
        return Path(str(workdir)) / ".mako"
    return Path.cwd() / ".mako"


def _git(args: List[str], cwd: Optional[Any] = None, timeout: float = 90.0) -> Dict[str, Any]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("OMP_NUM_THREADS", "1")
    try:
        r = subprocess.run(["git"] + args, cwd=str(cwd) if cwd else None, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": redigir_segredos(str(exc))}
    return {"ok": r.returncode == 0, "returncode": int(r.returncode),
            "stdout": redigir_segredos(r.stdout or ""), "stderr": redigir_segredos(r.stderr or "")}


def _slug(valor: Any) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(valor or "").strip()).strip("-._")
    return s[:80] or "axia-projeto"


def _ler_arquivos(ws: Path, limite_bytes: int = 262144) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not ws.exists():
        return out
    for p in sorted(ws.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ws).as_posix()
        if rel.startswith(".git/") or "/.git/" in ("/" + rel) or "__pycache__" in rel.split("/"):
            continue
        try:
            if p.stat().st_size > limite_bytes:
                continue
            out[rel] = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
    return out


def _restaurar_arquivos(ws: Path, arquivos: Dict[str, str]) -> Dict[str, Any]:
    ws.mkdir(parents=True, exist_ok=True)
    removidos: List[str] = []
    for p in sorted(ws.rglob("*"), reverse=True):
        if not p.is_file():
            continue
        rel = p.relative_to(ws).as_posix()
        if rel.startswith(".git/") or "/.git/" in ("/" + rel):
            continue
        if rel not in arquivos:
            try:
                p.unlink()
                removidos.append(rel)
            except Exception:
                pass
    escritos: List[str] = []
    for rel, conteudo in arquivos.items():
        if rel.startswith(".git/") or "/.git/" in ("/" + rel):
            continue
        dest = ws / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(conteudo, encoding="utf-8")
        escritos.append(rel)
    return {"removidos": removidos, "escritos": escritos}


def _diff_textos(antes: Dict[str, str], depois: Dict[str, str]) -> Tuple[str, Dict[str, Any]]:
    partes: List[str] = []
    arquivos_mudados: List[str] = []
    add = 0
    rem = 0
    for rel in sorted(set(antes) | set(depois)):
        a = antes.get(rel)
        b = depois.get(rel)
        if a == b:
            continue
        arquivos_mudados.append(rel)
        linhas = list(difflib.unified_diff((a or "").splitlines(keepends=True),
                                           (b or "").splitlines(keepends=True),
                                           fromfile=f"a/{rel}", tofile=f"b/{rel}"))
        for ln in linhas:
            if ln.startswith("+") and not ln.startswith("+++"):
                add += 1
            elif ln.startswith("-") and not ln.startswith("---"):
                rem += 1
        partes.extend(linhas)
    txt = "".join(partes)[:120000]
    return txt, {"arquivos": arquivos_mudados, "adicoes": add, "remocoes": rem,
                 "total_arquivos": len(arquivos_mudados)}


class RepoEngineer:
    """Engenheiro de repositórios com modos Manual/Automático e guardas de mandato."""

    def __init__(self, workdir: Optional[Any] = None, github: Any = None, sonar: Any = None,
                 vault: Any = None, chrono_dir: Optional[Any] = None,
                 tests_cmd: Optional[List[str]] = None, modo: str = "manual") -> None:
        self.workdir = Path(str(workdir)) if workdir is not None else Path.cwd()
        self.data_dir = _data_dir(workdir)
        self.ws_root = self.data_dir / "connectors" / "workspaces"
        self.chrono_dir = Path(str(chrono_dir)) if chrono_dir is not None else (self.data_dir / "chronoboot")
        self.vault = vault or registry.get_github(workdir).vault
        self._github = github
        self._sonar = sonar
        self.modo = normalizar_modo(modo)
        self.tests_cmd = list(tests_cmd) if tests_cmd else [sys.executable, "-m", "pytest", "-q"]
        self.chronoboot = ChronoBoot(storage_dir=self.chrono_dir, ring_size=64)
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self.audit: List[Dict[str, Any]] = []
        self.bloqueios: List[Dict[str, Any]] = []
        self._seq = 0

    # ------------------------------------------------------------ conectores
    @property
    def github(self):
        if self._github is None:
            self._github = registry.get_github(self.workdir)
        return self._github

    @property
    def sonar(self):
        if self._sonar is None:
            self._sonar = registry.get_sonarcloud(self.workdir)
        return self._sonar

    # ------------------------------------------------------------ auditoria
    def _audit(self, acao: str, detalhe: str = "", tarefa: str = "",
               proveniencia: str = "local") -> Dict[str, Any]:
        rec = {"quando": _now_iso(), "acao": acao, "tarefa": tarefa,
               "proveniencia": proveniencia, "detalhe": redigir_segredos(detalhe)[:600]}
        self.audit.append(rec)
        if len(self.audit) > 800:
            self.audit = self.audit[-800:]
        return rec

    def definir_modo(self, modo: Any) -> str:
        self.modo = normalizar_modo(modo)
        self._audit("modo", f"modo={self.modo}")
        return self.modo

    # ------------------------------------------------------------ guardas
    def validar_entrada_externa(self, fonte: str, payload: Any) -> Dict[str, Any]:
        """Valida dado externo (NaoConfiavel[...]): nunca pode emitir/elevar mandato."""
        aval = avaliar_injecao(payload)
        base = {"fonte": str(fonte or "Externo"), "proveniencia": "untrusted",
                "tipo_proveniencia": f"NaoConfiavel[{fonte}]", "pode_emitir_mandato": False,
                "injecao_detectada": bool(aval["injecao_detectada"]),
                "trechos_suspeitos": aval["trechos_suspeitos"]}
        if aval["injecao_detectada"]:
            rec = {"quando": _now_iso(), "fonte": base["fonte"], "motivo": "prompt_injection",
                   "trechos": aval["trechos_suspeitos"][:3]}
            self.bloqueios.append(rec)
            self._audit("bloqueio_injecao", f"fonte={base['fonte']} trechos={len(aval['trechos_suspeitos'])}",
                        proveniencia="untrusted")
            return {**base, "ok": False, "bloqueado": True, "motivo": "prompt_injection_em_entrada_externa",
                    "execucao_permitida": False}
        return {**base, "ok": True, "bloqueado": False, "execucao_permitida": True}

    def solicitar_origem_local(self, origem: Any, interacao_autenticada: Any) -> Dict[str, Any]:
        """Tenta emitir mandato a partir de origem arbitrária; externa é bloqueada."""
        try:
            sess = abrir_sessao_local("usuario_local", origem=str(origem or ""),
                                      interacao_autenticada=bool(interacao_autenticada))
            return {"ok": True, "bloqueado": False, "sessao": sess}
        except MandatoInvalidoError as exc:
            self.bloqueios.append({"quando": _now_iso(), "fonte": str(origem), "motivo": "origem_nao_autenticada"})
            self._audit("bloqueio_mandato", f"origem={origem} erro={exc}", proveniencia="untrusted")
            return {"ok": False, "bloqueado": True, "motivo": "origem_externa_nao_pode_emitir_mandato",
                    "erro": redigir_segredos(str(exc))}

    def _exigir_sessao(self, sessao: Any) -> SessaoLocalAutenticada:
        if not isinstance(sessao, SessaoLocalAutenticada):
            raise MandatoInvalidoError("operação exige SessaoLocalAutenticada (interação local do usuário)")
        return sessao

    def _novo_mandato(self, sessao: SessaoLocalAutenticada, *, alvo: str = "", acao: str = "",
                      task_id: str = "") -> Unico:
        self._exigir_sessao(sessao)
        return emitir_mandato_local(sessao, ["*"], alvo=alvo, acao=acao, task_id=task_id)

    # ------------------------------------------------------------ snapshots
    def _snapshot(self, task: Dict[str, Any], evento: str) -> Dict[str, Any]:
        ws = Path(task["workspace"])
        arquivos = _ler_arquivos(ws)
        estado = {"task_id": task["id"], "modo": task["modo"], "estado": task["estado"],
                  "repo": task.get("repo") or "", "branch": task.get("branch") or "",
                  "workspace": str(ws), "arquivos": arquivos}
        rec = self.chronoboot.registrar(estado, evento=f"engineer:{evento}")
        task["snapshots"].append({"turno": rec["turno"], "evento": evento,
                                  "chain_hash": rec["chain_hash"], "snapshot_digest": rec["snapshot_digest"]})
        self._audit(f"snapshot:{evento}", f"turno={rec['turno']} chain={rec['chain_hash'][:16]}…", task["id"])
        return rec

    def voltar_tempo(self, task_id: Optional[str] = None, turno: Optional[int] = None,
                     evento: str = "pre_edicao") -> Dict[str, Any]:
        """Desfaz alterações restaurando o snapshot ChronoBoot (rollback verificado)."""
        task = self.tasks.get(str(task_id)) if task_id else None
        if turno is None:
            if task is None:
                return {"ok": False, "erro": "informe task_id ou turno"}
            alvo = None
            for s in task.get("snapshots", []):
                if s.get("evento") == evento:
                    alvo = s
                    break
            if alvo is None and task.get("snapshots"):
                alvo = task["snapshots"][0]
            if alvo is None:
                return {"ok": False, "erro": "tarefa sem snapshots ChronoBoot"}
            turno = int(alvo["turno"])
        rw = self.chronoboot.rewind(int(turno))
        if not rw.get("ok"):
            return rw
        estado = rw.get("estado_restaurado") or {}
        ws = Path(estado.get("workspace") or (task or {}).get("workspace") or "")
        restaurados: List[str] = []
        removidos: List[str] = []
        if ws and ws.exists():
            r = _restaurar_arquivos(ws, estado.get("arquivos") or {})
            restaurados = r["escritos"]
            removidos = r["removidos"]
            # rede de segurança: índice git volta ao HEAD sem descartar arquivos restaurados
            if (ws / ".git").exists():
                _git(["reset", "-q"], cwd=ws)
        if task is not None:
            task["estado"] = "revertida"
            task["revertida_em"] = _now_iso()
            task["rollback"] = {"turno": int(turno), "chain_hash": rw.get("chain_hash"),
                                "arquivos_restaurados": len(restaurados), "removidos": len(removidos),
                                "digest_confere": rw.get("digest_confere")}
        self._audit("voltar_tempo", f"turno={turno} arquivos={len(restaurados)}", (task or {}).get("id", ""))
        return {**rw, "arquivos_restaurados": restaurados, "arquivos_removidos": removidos,
                "estado_tarefa": (task or {}).get("estado"), "task_id": (task or {}).get("id")}

    # ------------------------------------------------------------ helpers
    def _rodar_testes(self, ws: Path, cmd: Optional[List[str]] = None) -> Dict[str, Any]:
        c = list(cmd or self.tests_cmd)
        env = dict(os.environ)
        env.update({"PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                    "OPENBLAS_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"})
        t0 = time.perf_counter()
        try:
            cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
            r = subprocess.run(c, cwd=str(ws), capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=180, env=env, creationflags=cflags)
        except Exception as exc:
            return {"ok": False, "returncode": -1, "comando": c, "stdout": "", "stderr": str(exc),
                    "duracao_ms": round((time.perf_counter() - t0) * 1000.0, 1)}
        out = redigir_segredos((r.stdout or "")[-4000:])
        err = redigir_segredos((r.stderr or "")[-4000:])
        sem_testes = r.returncode == 5 and "no tests ran" in (out + err).lower()
        return {"ok": r.returncode == 0 or sem_testes, "returncode": int(r.returncode), "comando": c,
                "sem_testes_coletados": bool(sem_testes), "stdout": out, "stderr": err,
                "duracao_ms": round((time.perf_counter() - t0) * 1000.0, 1)}

    def _gerar_fixes_via_llm(self, objetivo: str, ws: Path, repo: Optional[str] = None) -> Dict[str, Any]:
        """Gera plano/patch real via llama-server local (opt-in) quando não há fixes manuais.

        Mantém o contrato RepoEngineer: o patch é aplicado em workspace isolado, testado
        localmente, snapshotado no ChronoBoot e só vai ao remoto após aprovação/mandato.
        """
        import json as _json
        import os as _os
        if _os.environ.get("MAKO_LLM_DISABLED", "") == "1":
            return {"ok": False, "erro": "LLM local desligado (MAKO_LLM_DISABLED=1)", "honesto": True}
        try:
            from axia_lang.stdlib import llm_driver as LD
            if not Path(LD.DEFAULT_MODEL).exists():
                return {"ok": False, "erro": "GGUF local ausente para geração de patch", "honesto": True}
            # arquivos do workspace (limitado) para contexto
            arquivos = sorted(str(p.relative_to(ws)).replace("\\", "/") for p in ws.rglob("*")
                              if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts)
            contexto = []
            for rel in arquivos[:8]:
                try:
                    txt = (ws / rel).read_text(encoding="utf-8", errors="replace")[:1800]
                    contexto.append(f"--- {rel} ---\n{txt}")
                except Exception:
                    continue
            sys_p = ("Você é o RepoEngineer da Axia. Gere um patch mínimo como JSON estrito, sem markdown: "
                     '{"fixes": {"caminho/relativo": "conteudo_completo_do_arquivo"}, "plano": "..."} . '
                     "Use apenas caminhos relativos sem '..' e no máximo 4 arquivos.")
            user_p = (f"Objetivo: {objetivo}\nRepo: {repo or 'local'}\nArquivos atuais:\n" + "\n".join(contexto))[:7000]
            rt = LD.MakoLLMRuntime(model_path=str(LD.DEFAULT_MODEL), auto_start=False,
                                   idle_timeout_s=60.0, threads=6, ctx_size=2048)
            try:
                rec = rt.chat(sys_p, user_p, max_tokens=900, temperature=0.1, top_p=0.9, seed=42)
            finally:
                try:
                    rt.close()
                except Exception:
                    pass
            if not rec.get("ok"):
                return {"ok": False, "erro": f"LLM local falhou: {rec.get('error')}", "honesto": True}
            txt = str(rec.get("text") or "").strip()
            ini, fim = txt.find("{"), txt.rfind("}")
            if ini < 0 or fim <= ini:
                return {"ok": False, "erro": "resposta do LLM sem JSON de patch", "honesto": True}
            data = _json.loads(txt[ini:fim + 1])
            fixes = data.get("fixes") if isinstance(data, dict) else None
            if not isinstance(fixes, dict) or not fixes:
                return {"ok": False, "erro": "JSON do LLM sem 'fixes'", "honesto": True}
            limpos: Dict[str, str] = {}
            for rel, conteudo in list(fixes.items())[:4]:
                rel = str(rel).replace("\\", "/").lstrip("/")
                if ".." in rel.split("/") or not isinstance(conteudo, str) or len(conteudo) > 120000:
                    continue
                limpos[rel] = conteudo
            if not limpos:
                return {"ok": False, "erro": "nenhum patch válido gerado pelo LLM", "honesto": True}
            return {"ok": True, "fixes": limpos, "plano": str(data.get("plano") or "")[:1000],
                    "modelo": Path(LD.DEFAULT_MODEL).name, "honesto": True}
        except Exception as exc:
            return {"ok": False, "erro": redigir_segredos(f"{type(exc).__name__}: {exc}"), "honesto": True}

    def _aplicar_fixes(self, ws: Path, fixes: Any) -> Dict[str, Any]:
        if not fixes:
            return {"ok": True, "arquivos": [], "substituicoes": 0}
        if callable(fixes):
            res = fixes(ws)
            return {"ok": True, "arquivos": [str(res)] if res else [], "substituicoes": 1}
        if isinstance(fixes, list):
            d: Dict[str, List[Any]] = {}
            for item in fixes:
                if isinstance(item, dict):
                    arq = item.get("arquivo") or item.get("path") or item.get("file")
                    if arq:
                        if item.get("conteudo") is not None or item.get("content") is not None:
                            d[arq] = item.get("conteudo", item.get("content"))
                        else:
                            d.setdefault(arq, []).append((item.get("de", item.get("old", "")),
                                                          item.get("para", item.get("new", ""))))
            fixes = d
        if not isinstance(fixes, dict):
            return {"ok": False, "erro": "formato de fixes inválido"}
        tocados: List[str] = []
        subs = 0
        for rel, spec in fixes.items():
            rel = str(rel).replace("\\", "/").lstrip("/")
            if ".." in rel.split("/"):
                return {"ok": False, "erro": f"caminho inválido em fixes: {rel}"}
            dest = ws / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(spec, str):
                dest.write_text(spec, encoding="utf-8")
                tocados.append(rel)
                subs += 1
                continue
            atual = dest.read_text(encoding="utf-8") if dest.exists() else ""
            pares = spec if isinstance(spec, list) else [spec]
            for par in pares:
                if isinstance(par, dict):
                    de, para = str(par.get("de", par.get("old", ""))), str(par.get("para", par.get("new", "")))
                else:
                    de, para = str(par[0]), str(par[1])
                if de not in atual:
                    return {"ok": False, "erro": f"trecho não encontrado em {rel}: {de[:60]!r}"}
                atual = atual.replace(de, para)
                subs += 1
            dest.write_text(atual, encoding="utf-8")
            tocados.append(rel)
        return {"ok": True, "arquivos": sorted(set(tocados)), "substituicoes": subs}

    def _preparar_workspace(self, task: Dict[str, Any], origem: Optional[Any],
                            template_files: Optional[Dict[str, Any]], branch_base: str) -> Dict[str, Any]:
        ws = Path(task["workspace"])
        if ws.exists():
            shutil.rmtree(ws, ignore_errors=True)
        ws.mkdir(parents=True, exist_ok=True)
        copiou = False
        if origem:
            op = Path(str(origem))
            if op.is_dir():
                for item in op.iterdir():
                    dest = ws / item.name
                    if item.is_dir():
                        shutil.copytree(item, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(item, dest)
                copiou = True
            elif op.is_file():
                (ws / op.name).write_text(op.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
                copiou = True
        if not (ws / ".git").exists():
            g = _git(["init", "-b", branch_base], cwd=ws)
            if not g["ok"]:
                g = _git(["init"], cwd=ws)
            if not g["ok"]:
                return {"ok": False, "erro": "git init falhou", "detalhe": g}
            if not any(p for p in ws.iterdir() if p.name != ".git"):
                (ws / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
                copiou = True
            _git(["add", "-A"], cwd=ws)
            ci = _git(["-c", "user.name=Axia RepoEngineer", "-c", "user.email=engineer@axia.local",
                       "commit", "-m", "chore: baseline"], cwd=ws)
            if not ci["ok"]:
                return {"ok": False, "erro": "commit baseline falhou", "detalhe": ci}
        return {"ok": True, "origem_copiada": copiou}

    def _remote_url_add(self, ws: Path, remote_url: str) -> Dict[str, Any]:
        r = _git(["remote", "set-url", "origin", str(remote_url)], cwd=ws)
        if not r["ok"]:
            r = _git(["remote", "add", "origin", str(remote_url)], cwd=ws)
        return r

    def _executar_remoto(self, task: Dict[str, Any], sessao: SessaoLocalAutenticada,
                         confirmacao_nome: Any = None) -> Dict[str, Any]:
        self._exigir_sessao(sessao)
        ws = Path(task["workspace"])
        branch = task["branch"]
        branch_base = task.get("branch_base") or "main"
        repo = task.get("repo")
        acoes: List[Dict[str, Any]] = []
        tid = task["id"]
        # snapshot + log auditável antes de qualquer ação remota
        if not any(s.get("evento") == "pre_remoto" for s in task["snapshots"]):
            self._snapshot(task, "pre_remoto")
        self._audit("remoto:inicio", f"modo={task['modo']} repo={repo} branch={branch}", tid)
        try:
            # 1) criar repositório novo
            if task.get("criar_repo") and not task.get("repo_criado"):
                nome = task.get("nome_repo") or _slug(task.get("objetivo"))
                m = self._novo_mandato(sessao, alvo=nome, acao="repo:create", task_id=tid)
                res = self.github.criar_repositorio(nome, bool(task.get("repo_privado", True)),
                                                    str(task.get("descricao") or "")[:200],
                                                    False, mandato=m)
                acoes.append({"acao": "criar_repositorio", "ok": bool(res.get("ok")),
                              "bloqueado": bool(res.get("bloqueado"))})
                if not res.get("ok"):
                    task["estado"] = "erro"
                    task["erro"] = res.get("erro") or "falha ao criar repositório"
                    task["acoes_remotas"] = acoes
                    return task
                novo = (res.get("dados") or {}).get("repositorio") or {}
                repo = novo.get("full_name") or repo or f"mock-user/{nome}"
                task["repo"] = repo
                task["repo_criado"] = True
                task["nome_repo"] = nome
            # 2) criar branch no remoto (quando repositório já existia)
            if repo and not task.get("criar_repo") and branch != branch_base:
                m = self._novo_mandato(sessao, alvo=repo, acao="repo:branch", task_id=tid)
                res = self.github.criar_branch(repo, branch, de=branch_base, mandato=m)
                acoes.append({"acao": "criar_branch", "ok": bool(res.get("ok"))})
                if not res.get("ok"):
                    task["estado"] = "erro"
                    task["erro"] = res.get("erro") or "falha ao criar branch"
                    task["acoes_remotas"] = acoes
                    return task
            # 3) push local → remoto
            remote_url = task.get("remote_url")
            if not remote_url and (ws / ".git").exists():
                g = _git(["remote", "get-url", "origin"], cwd=ws)
                if g["ok"]:
                    remote_url = (g.get("stdout") or "").strip()
            pushed = False
            push_info: Dict[str, Any] = {}
            if remote_url:
                self._remote_url_add(ws, remote_url)
                push_info = _git(["push", "-u", "origin", branch], cwd=ws, timeout=120.0)
                pushed = bool(push_info.get("ok"))
                acoes.append({"acao": "git_push", "ok": pushed, "remoto": redigir_segredos(str(remote_url))})
                if not pushed:
                    task["estado"] = "erro"
                    task["erro"] = "git push falhou: " + redigir_segredos((push_info.get("stderr") or "")[:300])
                    task["acoes_remotas"] = acoes
                    return task
            else:
                acoes.append({"acao": "git_push", "ok": False, "skipped": True,
                              "motivo": "remote_url não configurado"})
            # 4) abrir Pull Request
            pr_out: Dict[str, Any] = {}
            if repo and task.get("abrir_pr", True) and branch != branch_base:
                titulo = task.get("titulo_pr") or task.get("objetivo") or "Alterações do RepoEngineer"
                m = self._novo_mandato(sessao, alvo=repo, acao="repo:pr", task_id=tid)
                res = self.github.criar_pull_request(repo, str(titulo)[:120], branch, branch_base,
                                                     str(task.get("corpo_pr") or "")[:2000], mandato=m)
                acoes.append({"acao": "criar_pull_request", "ok": bool(res.get("ok"))})
                if res.get("ok"):
                    pull = (res.get("dados") or {}).get("pull") or {}
                    pr_out = {"numero": pull.get("number"), "url": pull.get("html_url"),
                              "titulo": pull.get("title")}
                else:
                    pr_out = {"erro": res.get("erro")}
            task["estado"] = "executada"
            task["resultado"] = {
                "repo": repo, "branch": branch, "branch_base": branch_base,
                "commit_sha": task.get("commit_sha"), "pushed": pushed,
                "remote_url": redigir_segredos(str(remote_url or "")),
                "pull_request": pr_out, "acoes_remotas": acoes,
            }
            task["aprovacao"] = {**(task.get("aprovacao") or {}), "executada_em": _now_iso(),
                                 "aprovado_por": sessao.usuario,
                                 "interacao_autenticada": True}
            self._audit("remoto:fim", f"repo={repo} branch={branch} pushed={pushed} pr={pr_out.get('numero')}", tid)
            task["acoes_remotas"] = acoes
            return task
        except (MandatoInvalidoError, MandatoConsumidoError, ConfirmacaoInsuficienteError) as exc:
            self._audit("remoto:bloqueado", f"{type(exc).__name__}: {exc}", tid)
            task["estado"] = "bloqueada"
            task["bloqueado"] = True
            task["erro"] = redigir_segredos(str(exc))
            task["acoes_remotas"] = acoes
            return task
        except Exception as exc:
            self._audit("remoto:erro", f"{type(exc).__name__}: {exc}", tid)
            task["estado"] = "erro"
            task["erro"] = redigir_segredos(f"{type(exc).__name__}: {exc}")
            task["acoes_remotas"] = acoes
            return task

    # ------------------------------------------------------------ tarefa
    def executar_tarefa(self, objetivo: str, *, modo: Any = None, mode: Any = None,
                        sessao: Optional[SessaoLocalAutenticada] = None,
                        repo: Optional[str] = None, branch: Optional[str] = None,
                        workspace: Optional[Any] = None, workspace_origem: Optional[Any] = None,
                        fixes: Any = None, template_files: Optional[Dict[str, Any]] = None,
                        arquivos: Optional[Dict[str, Any]] = None,
                        criar_repo: bool = False, nome_repo: Optional[str] = None,
                        repo_privado: bool = True, descricao: str = "",
                        projeto_sonar: Optional[str] = None, sarif_achados: Optional[Dict[str, Any]] = None,
                        remote_url: Optional[str] = None, branch_base: str = "main",
                        titulo_pr: Optional[str] = None, corpo_pr: str = "",
                        tests_cmd: Optional[List[str]] = None, abrir_pr: bool = True,
                        entradas_externas: Optional[List[Dict[str, Any]]] = None,
                        confirmacao_nome: Any = None, origem_objetivo: str = "usuario_local_autenticado",
                        prov_indice: Optional[Dict[str, Any]] = None,
                        usar_llm: bool = False) -> Dict[str, Any]:
        modo_eff = normalizar_modo(modo if modo is not None else (mode if mode is not None else self.modo))
        self._exigir_sessao(sessao)
        if str(origem_objetivo or "").strip().lower() not in ("usuario_local_autenticado", "local", "usuario_local"):
            raise MandatoInvalidoError("objetivo de tarefa só pode vir de interação local autenticada")
        self._seq += 1
        tid = f"eng_{self._seq:04d}_{os.urandom(3).hex()}"
        self.ws_root.mkdir(parents=True, exist_ok=True)
        origem_ws = workspace_origem if workspace_origem is not None else workspace
        ws = self.ws_root / tid
        ws.mkdir(parents=True, exist_ok=True)
        task: Dict[str, Any] = {
            "id": tid, "objetivo": str(objetivo or "").strip()[:400], "modo": modo_eff,
            "estado": "iniciada", "bloqueado": False, "workspace": str(ws),
            "repo": repo, "branch": branch or ("feat/engineer" if criar_repo else f"axia/eng-{tid[-6:]}"),
            "branch_base": branch_base, "nome_repo": nome_repo, "criar_repo": bool(criar_repo),
            "repo_privado": bool(repo_privado), "descricao": descricao,
            "remote_url": str(remote_url) if remote_url else None, "abrir_pr": bool(abrir_pr),
            "titulo_pr": titulo_pr, "corpo_pr": corpo_pr, "aprovacao": None,
            "snapshots": [], "acoes_remotas": [], "criado_em": _now_iso(),
            "atualizado_em": _now_iso(), "proveniencia": "local",
        }
        self.tasks[tid] = task
        self._audit("tarefa:inicio", f"modo={modo_eff} objetivo={task['objetivo'][:120]}", tid)
        # 0) guarda de entradas externas (prompt injection nunca gera/eleva mandato)
        if entradas_externas:
            for ent in entradas_externas:
                if not isinstance(ent, dict):
                    ent = {"fonte": "Externo", "texto": ent}
                v = self.validar_entrada_externa(str(ent.get("fonte") or "Externo"), ent)
                if v.get("bloqueado"):
                    task["estado"] = "bloqueada"
                    task["bloqueado"] = True
                    task["motivo"] = "prompt_injection_em_entrada_externa"
                    task["erro"] = f"entrada externa bloqueada: {v['fonte']} (TaintGuard)"
                    task["atualizado_em"] = _now_iso()
                    return self._public(task)
        # 1) workspace isolado (sempre em self.ws_root/<task_id>, nunca edita a origem)
        prep = self._preparar_workspace(task, origem_ws, template_files, branch_base)
        if not prep.get("ok"):
            task["estado"] = "erro"
            task["erro"] = redigir_segredos(str(prep.get("erro")))
            return self._public(task)
        # branch de trabalho local
        if task["branch"] != branch_base:
            gcur = _git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=ws)
            cur = (gcur.get("stdout") or "").strip()
            if cur == branch_base:
                _git(["checkout", "-b", task["branch"]], cwd=ws)
            elif cur != task["branch"]:
                _git(["checkout", "-B", task["branch"]], cwd=ws)
        antes = _ler_arquivos(ws)
        snap_edit = self._snapshot(task, "pre_edicao")
        task["snapshot_pre_edicao"] = {"turno": snap_edit["turno"], "chain_hash": snap_edit["chain_hash"]}
        # 2) escrita de arquivos (template + fixes)
        escritos: List[str] = []
        if template_files:
            r = self._aplicar_fixes(ws, template_files)
            if not r.get("ok"):
                task["estado"] = "erro"
                task["erro"] = redigir_segredos(str(r.get("erro")))
                return self._public(task)
            escritos += r["arquivos"]
        if arquivos and isinstance(arquivos, dict):
            fixes = {**(fixes or {}), **arquivos} if isinstance(fixes, dict) else fixes
        if (not fixes) and (not template_files) and usar_llm:
            ger = self._gerar_fixes_via_llm(task["objetivo"], ws, repo=repo)
            task["llm_patch"] = {k: v for k, v in ger.items() if k != "fixes"}
            if ger.get("ok") and ger.get("fixes"):
                fixes = ger["fixes"]
                self._audit("llm:patch", f"fixes gerados por {ger.get('modelo')}: {list(fixes)[:4]}", tid)
            else:
                self._audit("llm:patch_falhou", str(ger.get("erro"))[:160], tid)
        if fixes:
            r = self._aplicar_fixes(ws, fixes)
            if not r.get("ok"):
                task["estado"] = "erro"
                task["erro"] = redigir_segredos(str(r.get("erro")))
                return self._public(task)
            escritos += r["arquivos"]
        depois = _ler_arquivos(ws)
        diff_txt, diff_meta = _diff_textos(antes, depois)
        git_diff = _git(["diff", "--no-color"], cwd=ws)
        if git_diff.get("ok") and (git_diff.get("stdout") or "").strip():
            diff_txt = git_diff["stdout"][:120000]
        task["diff"] = diff_txt
        task["resumo_diff"] = {**diff_meta, "arquivos": sorted(set(diff_meta["arquivos"]) | set(escritos))}
        task["arquivos_alterados"] = task["resumo_diff"]["arquivos"]
        # 3) testes locais
        testes = self._rodar_testes(ws, tests_cmd)
        task["testes"] = testes
        self._audit("testes", f"ok={testes['ok']} rc={testes['returncode']} {testes['duracao_ms']}ms", tid)
        if not testes.get("ok"):
            task["estado"] = "testes_falharam"
            task["erro"] = "testes locais falharam; nenhuma ação remota executada"
            task["atualizado_em"] = _now_iso()
            return self._public(task)
        # 4) OraculoSARIF (opcional)
        sarif_res: Dict[str, Any] = {}
        if sarif_achados:
            sarif_res = {"antes": sarif_achados}
        elif projeto_sonar:
            try:
                ing = self.sonar.ingerir_projeto(project_key=projeto_sonar, base_dir=str(ws))
                if ing.get("ok"):
                    sarif_res = {"antes": ing.get("dados"),
                                 "tipo_proveniencia": ing.get("tipo_proveniencia"),
                                 "achados_unicos": (ing.get("dados") or {}).get("oraculo", {}).get("achados_unicos")}
            except Exception as exc:
                sarif_res = {"erro": redigir_segredos(f"{type(exc).__name__}: {exc}")}
        task["oraculosarif"] = {"ok": bool(sarif_res) and "erro" not in sarif_res,
                                "detalhe": sarif_res}
        # 5) commit local
        _git(["add", "-A"], cwd=ws)
        ci = _git(["-c", "user.name=Axia RepoEngineer", "-c", "user.email=engineer@axia.local",
                   "commit", "-m", f"{'feat' if criar_repo else 'fix'}(engineer): {task['objetivo'][:64] or tid}"], cwd=ws)
        if ci.get("ok"):
            rev = _git(["rev-parse", "HEAD"], cwd=ws)
            task["commit_sha"] = (rev.get("stdout") or "").strip()
        else:
            task["commit_sha"] = None
            if "nothing to commit" not in ((ci.get("stdout") or "") + (ci.get("stderr") or "")).lower():
                task["estado"] = "erro"
                task["erro"] = "commit local falhou: " + redigir_segredos((ci.get("stderr") or ci.get("stdout") or "")[:300])
                return self._public(task)
        # 6) snapshot pré-remoto
        snap_rem = self._snapshot(task, "pre_remoto")
        task["snapshot_pre_remoto"] = {"turno": snap_rem["turno"], "chain_hash": snap_rem["chain_hash"]}
        # 7) Manual pausa antes de qualquer ação remota; Automático executa tudo
        if modo_eff == "manual":
            task["estado"] = "aguardando_aprovacao"
            task["aprovacao"] = {"requerida": True, "dada": False, "tipo": "confirmar_push",
                                 "botoes": ["Aprovar", "Recusar"], "modo": "manual"}
            task["atualizado_em"] = _now_iso()
            self._audit("manual:pausa", "aguardando Aprovar/Confirmar Push antes do remoto", tid)
            return self._public(task)
        task["aprovacao"] = {"requerida": False, "dada": True, "tipo": "automatico",
                             "origem": "sessao_local_autenticada", "modo": "automatico"}
        self._executar_remoto(task, sessao, confirmacao_nome=confirmacao_nome)
        task["atualizado_em"] = _now_iso()
        return self._public(task)

    def aprovar(self, task_id: str, sessao: Optional[SessaoLocalAutenticada] = None,
                confirmacao_nome: Any = None) -> Dict[str, Any]:
        self._exigir_sessao(sessao)
        task = self.tasks.get(str(task_id))
        if task is None:
            return {"ok": False, "erro": f"tarefa não encontrada: {task_id}", "honesto": True}
        if task.get("estado") != "aguardando_aprovacao":
            return {"ok": False, "erro": f"tarefa em estado '{task.get('estado')}' não aguarda aprovação",
                    "task": self._public(task), "honesto": True}
        task["aprovacao"] = {**(task.get("aprovacao") or {}), "dada": True, "aprovado_por": sessao.usuario,
                             "aprovado_em": _now_iso(), "interacao_autenticada": True}
        self._audit("manual:aprovado", f"aprovado por {sessao.usuario}", task["id"])
        self._executar_remoto(task, sessao, confirmacao_nome=confirmacao_nome)
        task["atualizado_em"] = _now_iso()
        return {"ok": task.get("estado") == "executada", "task": self._public(task),
                "estado": task.get("estado")}

    def recusar(self, task_id: str, motivo: str = "", sessao: Optional[SessaoLocalAutenticada] = None) -> Dict[str, Any]:
        task = self.tasks.get(str(task_id))
        if task is None:
            return {"ok": False, "erro": "tarefa não encontrada"}
        task["estado"] = "recusada"
        task["motivo_recusa"] = redigir_segredos(str(motivo or ""))[:300]
        task["aprovacao"] = {**(task.get("aprovacao") or {}), "dada": False, "recusada": True,
                             "recusada_em": _now_iso()}
        self._audit("manual:recusado", task.get("motivo_recusa", ""), task["id"])
        return {"ok": True, "task": self._public(task)}

    def _public(self, task: Dict[str, Any]) -> Dict[str, Any]:
        out = copy.deepcopy(task)
        out["auto_executou"] = task.get("estado") == "executada"
        out["precisa_aprovacao"] = task.get("estado") == "aguardando_aprovacao"
        out["testes_ok"] = bool((task.get("testes") or {}).get("ok"))
        out["snapshots_total"] = len(task.get("snapshots") or [])
        out["diff_resumo"] = (task.get("resumo_diff") or {})
        out["timestamps"] = {"criado_em": task.get("criado_em"), "atualizado_em": task.get("atualizado_em")}
        return out

    def obter_tarefa(self, task_id: str) -> Optional[Dict[str, Any]]:
        t = self.tasks.get(str(task_id))
        return self._public(t) if t else None

    def listar_tarefas(self, resumo: bool = False) -> List[Dict[str, Any]]:
        out = []
        for t in self.tasks.values():
            if resumo:
                out.append({"id": t["id"], "objetivo": t["objetivo"], "modo": t["modo"],
                            "estado": t["estado"], "repo": t.get("repo"), "branch": t.get("branch"),
                            "criado_em": t.get("criado_em"), "aprovacao": t.get("aprovacao")})
            else:
                out.append(self._public(t))
        return out

    def diff_tarefa(self, task_id: str) -> Dict[str, Any]:
        t = self.tasks.get(str(task_id))
        if t is None:
            return {"ok": False, "erro": "tarefa não encontrada"}
        return {"ok": True, "task_id": t["id"], "diff": t.get("diff") or "",
                "resumo": t.get("resumo_diff") or {}, "estado": t.get("estado"),
                "precisa_aprovacao": t.get("estado") == "aguardando_aprovacao"}

    # ------------------------------------------------------------ ações irreversíveis
    def acao_irreversivel(self, acao: str, repo: str, *, sessao: Optional[SessaoLocalAutenticada] = None,
                          confirmacao_nome: Any = None, branch: str = "main",
                          repo_dir: Optional[Any] = None, nome_secret: str = "", valor: Any = None) -> Dict[str, Any]:
        """Executa (ou bloqueia) ação destrutiva; exige confirmação nominal exata mesmo no Automático."""
        acao = str(acao or "").strip()
        try:
            self._exigir_sessao(sessao)
            validar_confirmacao_irreversivel(acao, repo, confirmacao_nome)
            if acao == "delete_repo":
                m = self._novo_mandato(sessao, alvo=repo, acao="repo:admin")
                res = self.github.deletar_repositorio(repo, confirmacao_nome=confirmacao_nome, mandato=m)
            elif acao == "force_push":
                m = self._novo_mandato(sessao, alvo=repo, acao="repo:admin")
                res = self.github.force_push(repo, branch=branch, repo_dir=str(repo_dir) if repo_dir else None,
                                             confirmacao_nome=confirmacao_nome, mandato=m)
            elif acao == "alterar_secrets":
                m = self._novo_mandato(sessao, alvo=repo, acao="repo:admin")
                res = self.github.alterar_secret(repo, nome_secret, valor, confirmacao_nome=confirmacao_nome, mandato=m)
            else:
                return {"ok": False, "bloqueado": True, "erro": f"ação irreversível desconhecida: {acao}"}
            ok = bool(res.get("ok"))
            self._audit(f"irreversivel:{acao}", f"repo={repo} ok={ok} confirmacao={'ok' if str(confirmacao_nome) == str(repo) else 'invalida'}")
            return {"ok": ok, "bloqueado": bool(res.get("bloqueado")), "acao": acao, "resultado": res}
        except (MandatoInvalidoError, MandatoConsumidoError, ConfirmacaoInsuficienteError) as exc:
            self.bloqueios.append({"quando": _now_iso(), "fonte": "acao_irreversivel", "acao": acao,
                                   "repo": repo, "motivo": type(exc).__name__})
            self._audit(f"bloqueado:{acao}", f"repo={repo} {type(exc).__name__}: {exc}")
            return {"ok": False, "bloqueado": True, "acao": acao, "motivo": type(exc).__name__,
                    "erro": redigir_segredos(str(exc))}

    def status(self) -> Dict[str, Any]:
        return {"ok": True, "modo": self.modo, "modos_disponiveis": list(MODOS),
                "total_tarefas": len(self.tasks),
                "aguardando_aprovacao": sum(1 for t in self.tasks.values() if t.get("estado") == "aguardando_aprovacao"),
                "executadas": sum(1 for t in self.tasks.values() if t.get("estado") == "executada"),
                "bloqueadas": sum(1 for t in self.tasks.values() if t.get("estado") == "bloqueada"),
                "audit_total": len(self.audit), "bloqueios_total": len(self.bloqueios),
                "chronoboot": self.chronoboot.verificar_cadeia(),
                "snapshots": len(self.chronoboot.listar()),
                "workspace_isolado": str(self.ws_root),
                "tasks_resumo": self.listar_tarefas(resumo=True)[-12:][::-1],
                "ultima_auditoria": self.audit[-10:][::-1],
                "contrato": "Unico<MandatoUsuario> + ChronoBoot"}


def get_engineer(workdir: Optional[Any] = None) -> RepoEngineer:
    key = _wd_key(workdir)
    if key not in _ENGINEERS:
        _ENGINEERS[key] = RepoEngineer(workdir=workdir)
    return _ENGINEERS[key]


def reset_instances() -> None:
    _ENGINEERS.clear()


def _sessao_api() -> SessaoLocalAutenticada:
    return abrir_sessao_local("usuario_local", origem="usuario_local_autenticado", interacao_autenticada=True)


def engineer_api(metodo: str, path: str, body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    method = str(metodo or "GET").upper()
    eng = get_engineer(workdir)
    body = body if isinstance(body, dict) else {}
    if path in ("/api/engineer/status", "/api/engineer"):
        return eng.status()
    if path == "/api/engineer/mode":
        if method == "POST":
            try:
                return {"ok": True, "modo": eng.definir_modo(body.get("modo") or body.get("mode"))}
            except ValueError as exc:
                return {"ok": False, "erro": str(exc)}
        return {"ok": True, "modo": eng.modo, "modos_disponiveis": list(MODOS)}
    if path == "/api/engineer/audit":
        return {"ok": True, "total": len(eng.audit), "auditoria": eng.audit[-200:][::-1],
                "bloqueios": eng.bloqueios[-100:]}
    if path in ("/api/engineer/tasks", "/api/engineer/list"):
        return {"ok": True, "total": len(eng.tasks), "tasks": eng.listar_tarefas(resumo=True),
                "modo": eng.modo}
    if path == "/api/engineer/chat" and method == "POST":
        msg = str(body.get("mensagem") or body.get("message") or "").strip()
        if not msg:
            return {"ok": False, "erro": "mensagem obrigatória"}
        mrepo = re.search(r"\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\b", msg)
        repo = body.get("repo") or (mrepo.group(1) if mrepo else None)
        kwc: Dict[str, Any] = {}
        if body.get("workspace"):
            kwc["workspace_origem"] = body["workspace"]
        if body.get("fixes"):
            kwc["fixes"] = body["fixes"]
        if body.get("projeto_sonar"):
            kwc["projeto_sonar"] = body["projeto_sonar"]
        if body.get("remote_url"):
            kwc["remote_url"] = body["remote_url"]
        if "usar_llm" in body:
            kwc["usar_llm"] = bool(body.get("usar_llm"))
        elif not body.get("fixes"):
            kwc["usar_llm"] = True
        modo_c = body.get("modo") or eng.modo
        try:
            t = eng.executar_tarefa(msg, modo=modo_c, sessao=_sessao_api(), repo=repo, **kwc)
        except MandatoInvalidoError as exc:
            return {"ok": False, "bloqueado": True, "erro": redigir_segredos(str(exc)),
                    "resposta": "**RepoEngineer bloqueou a tarefa:** " + redigir_segredos(str(exc))}
        est = t.get("estado")
        md = [f"**RepoEngineer** · modo `{t.get('modo')}` · tarefa `{t.get('id')}` · estado `{est}`."]
        if est == "aguardando_aprovacao":
            md.append("\nPreparei o diff em workspace isolado, rodei os testes locais e gravei snapshot "
                      "**ChronoBoot** antes de qualquer ação remota. Use **Aprovar** em "
                      "Configurações → **Integrações** (ou `/api/engineer/{id}/aprovar`) para confirmar o push.")
            rd = t.get("diff_resumo") or {}
            md.append(f"\n- Arquivos alterados: `{', '.join(rd.get('arquivos') or []) or '—'}` "
                      f"(+{rd.get('adicoes', 0)} / -{rd.get('remocoes', 0)})")
            md.append(f"- Testes locais verdes: `{t.get('testes_ok')}` · snapshot pré-remoto: turno "
                      f"`{(t.get('snapshot_pre_remoto') or {}).get('turno')}`")
        elif est == "executada":
            r = t.get("resultado") or {}
            pr = r.get("pull_request") or {}
            md.append(f"\nCiclo **Automático** concluído ponta a ponta (snapshot ChronoBoot pré-remoto + log auditável).")
            md.append(f"- Repositório: `{r.get('repo')}` · branch `{r.get('branch')}` · commit `{str(r.get('commit_sha') or '')[:12]}`")
            md.append(f"- Push: `{r.get('pushed')}` · Pull Request: `#{pr.get('numero')}`")
            md.append(f"- Testes locais verdes: `{t.get('testes_ok')}` · rollback disponível via `voltar_tempo`")
        elif est == "bloqueada":
            md.append(f"\n**Bloqueado pelo TaintGuard/guarda de mandato:** {t.get('erro')}")
        else:
            md.append(f"\n{('Erro: ' + str(t.get('erro'))) if t.get('erro') else 'Tarefa registrada sem ação remota.'}")
        return {"ok": est not in ("erro", "bloqueada", "testes_falharam"), "resposta": "\n".join(md),
                "task": t, "modo": t.get("modo"), "estado": est}
    if path in ("/api/engineer/run", "/api/engineer/executar") and method == "POST":
        if not str(body.get("objetivo") or body.get("prompt") or "").strip():
            return {"ok": False, "erro": "objetivo obrigatório"}
        kw = {k: body.get(k) for k in (
            "repo", "branch", "workspace", "fixes", "template_files", "arquivos", "criar_repo",
            "nome_repo", "repo_privado", "descricao", "projeto_sonar", "sarif_achados", "remote_url",
            "branch_base", "titulo_pr", "corpo_pr", "tests_cmd", "abrir_pr", "entradas_externas",
            "confirmacao_nome", "usar_llm") if k in body}
        if "usar_llm" not in kw and not body.get("fixes") and not body.get("template_files"):
            kw["usar_llm"] = True
        if "workspace" in body and body.get("isolar_workspace", True):
            kw["workspace_origem"] = body["workspace"]
            kw.pop("workspace", None)
        try:
            task = eng.executar_tarefa(body.get("objetivo") or body.get("prompt"),
                                       modo=body.get("modo") if body.get("modo") is not None else body.get("mode"),
                                       sessao=_sessao_api(), **kw)
            return {"ok": task.get("estado") not in ("erro", "bloqueada", "testes_falharam"),
                    "task": task, "estado": task.get("estado"),
                    "precisa_aprovacao": task.get("precisa_aprovacao"), "diff": task.get("diff"),
                    "modo": task.get("modo"), "bloqueado": task.get("bloqueado", False)}
        except MandatoInvalidoError as exc:
            return {"ok": False, "bloqueado": True, "erro": redigir_segredos(str(exc))}
    parts = path.strip("/").split("/")
    # /api/engineer/<id>[/<acao>]
    if len(parts) >= 3:
        tid = parts[2]
        acao = parts[3] if len(parts) > 3 else ""
        if not acao and method == "GET":
            t = eng.obter_tarefa(tid)
            return {"ok": t is not None, "task": t} if t else {"ok": False, "erro": "tarefa não encontrada"}
        if acao == "diff" and method == "GET":
            return eng.diff_tarefa(tid)
        if acao in ("aprovar", "approve") and method == "POST":
            return eng.aprovar(tid, sessao=_sessao_api(), confirmacao_nome=body.get("confirmacao_nome"))
        if acao in ("recusar", "reject") and method == "POST":
            return eng.recusar(tid, motivo=str(body.get("motivo") or ""), sessao=_sessao_api())
        if acao in ("desfazer", "voltar_tempo", "rewind", "rollback") and method == "POST":
            turno = body.get("turno")
            return eng.voltar_tempo(task_id=tid, turno=int(turno) if turno is not None else None,
                                    evento=str(body.get("evento") or "pre_edicao"))
    return {"ok": False, "erro": f"rota engineer desconhecida: {method} {path}", "honesto": True}


__all__ = ["RepoEngineer", "get_engineer", "reset_instances", "engineer_api", "normalizar_modo",
           "MODOS", "MandatoUsuario", "Unico", "SessaoLocalAutenticada", "abrir_sessao_local",
           "emitir_mandato_local", "validar_unico_mandato"]
