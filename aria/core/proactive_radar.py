"""ProactiveRadar — Radar Proativo de Sugestões do Aria Duet (v0.6.4).

Analisa repositórios conectados, Quality Gate/issues do SonarCloud, falhas
recentes do GitHub Actions e workspaces locais; gera cartões concretos de
sugestão (plano, arquivos afetados, impacto estimado) para:
  (i) correção de bugs/vulnerabilidades/smells;
  (ii) desempenho/testes/documentação;
  (iii) ideias de criação de novos repositórios (módulo reutilizável + CI).

Regra inviolável: TODA sugestão proativa SEMPRE exige aprovação inicial do
usuário (`Aprovar` / `Ajustar` / `Recusar`), tanto no modo `Manual` quanto no
modo `Automático`. Nenhuma sugestão executa nada antes do clique em Aprovar.
Após `Aprovar`: no modo `Automático`, o RepoEngineer executa o plano inteiro
até push/PR/criação do repositório; no modo `Manual`, prepara diff/testes e
pede confirmação final antes do remoto.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from axia_connectors import registry
from axia_connectors.mandate import MandatoInvalidoError, SessaoLocalAutenticada, abrir_sessao_local
from axia_connectors.secret_vault import redigir_segredos
from axia_connectors.taint import avaliar_injecao
from axia_lang import merkle_abt

from .repo_engineer import get_engineer, normalizar_modo

_RADARS: Dict[str, "ProactiveRadar"] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _wd_key(workdir: Optional[Any]) -> str:
    try:
        return str(Path(str(workdir)).resolve()) if workdir is not None else str(Path.cwd().resolve())
    except Exception:
        return str(workdir or "")


def _slug(valor: Any) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(valor or "").strip()).strip("-._")
    return s.lower()[:60] or "axia-modulo"


def _scan_workspace(workspace: Optional[Any]) -> Dict[str, Any]:
    info: Dict[str, Any] = {"existe": False, "modulos": [], "tem_testes": False, "tem_ci": False,
                            "tem_readme": False, "arquivos_py": 0}
    if not workspace:
        return info
    p = Path(str(workspace))
    if not p.is_dir():
        return info
    info["existe"] = True
    for f in p.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(p).as_posix()
        if rel.startswith(".git/") or "__pycache__" in rel:
            continue
        if rel.endswith(".py"):
            info["arquivos_py"] += 1
        if rel.endswith("__init__.py"):
            partes = rel.split("/")
            nome = partes[-2] if len(partes) >= 2 else f.stem
            if nome not in info["modulos"] and nome != "tests":
                info["modulos"].append(nome)
        if rel.startswith("tests/") and rel.endswith(".py"):
            info["tem_testes"] = True
        if rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml")):
            info["tem_ci"] = True
        if rel.lower() in ("readme.md", "readme.rst", "readme.txt"):
            info["tem_readme"] = True
    info["modulos"] = sorted(set(info["modulos"]))
    return info


class ProactiveRadar:
    def __init__(self, workdir: Optional[Any] = None, engineer: Any = None,
                 github: Any = None, sonar: Any = None) -> None:
        self.workdir = Path(str(workdir)) if workdir is not None else Path.cwd()
        self._engineer = engineer
        self._github = github
        self._sonar = sonar
        self.suggestions: Dict[str, Dict[str, Any]] = {}
        self._por_chave: Dict[str, str] = {}
        self._seq = 0
        self.ultima_varredura: Optional[str] = None
        self.execucoes_antes_aprovacao = 0
        self.audit: List[Dict[str, Any]] = []

    @property
    def engineer(self):
        if self._engineer is None:
            self._engineer = get_engineer(self.workdir)
        return self._engineer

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

    def _audit(self, acao: str, detalhe: str = "", sug_id: str = "") -> None:
        self.audit.append({"quando": _now_iso(), "acao": acao, "sugestao": sug_id,
                           "detalhe": redigir_segredos(detalhe)[:400]})
        if len(self.audit) > 400:
            self.audit = self.audit[-400:]

    # ------------------------------------------------------------ cards
    def _novo_card(self, *, tipo: str, titulo: str, descricao: str, fonte: str,
                   plano: List[str], arquivos_afetados: List[str], impacto_estimado: Dict[str, Any],
                   contexto: Dict[str, Any], modo: str = "manual",
                   avisos_injecao: bool = False) -> Dict[str, Any]:
        chave = merkle_abt.blake3_hex(f"{tipo}|{titulo}|{contexto.get('repo') or ''}|"
                                      f"{contexto.get('projeto_sonar') or ''}|"
                                      f"{contexto.get('nome_repo') or ''}".encode("utf-8"))[:16]
        existente = self._por_chave.get(chave)
        if existente and existente in self.suggestions:
            card = self.suggestions[existente]
            if card.get("status") in ("pendente", "ajustada"):
                card["plano"] = plano
                card["arquivos_afetados"] = arquivos_afetados
                card["impacto_estimado"] = impacto_estimado
                card["contexto"] = {**card.get("contexto", {}), **contexto}
                card["modo"] = normalizar_modo(modo)
                card["atualizado_em"] = _now_iso()
                card["avisos_injecao"] = bool(avisos_injecao)
                return card
            # sugestões já decididas (executada/recusada/erro) não são reabertas:
            # uma nova varredura gera um novo cartão pendente com novo id
        self._seq += 1
        sid = f"sug_{self._seq:04d}"
        card = {
            "id": sid, "chave": chave, "tipo": tipo, "titulo": titulo, "descricao": descricao,
            "fonte": fonte, "proveniencia": "untrusted",
            "tipo_proveniencia": f"NaoConfiavel[{fonte}]", "nao_confiavel": True,
            "plano": plano, "arquivos_afetados": arquivos_afetados,
            "impacto_estimado": impacto_estimado, "modo": normalizar_modo(modo),
            "status": "pendente", "aprovacao_obrigatoria": True,
            "aprovacao": {"requerida": True, "dada": False,
                          "botoes": ["Aprovar", "Ajustar", "Recusar"]},
            "contexto": contexto, "task_id": None, "execucao": None,
            "avisos_injecao": bool(avisos_injecao),
            "criado_em": _now_iso(), "atualizado_em": _now_iso(), "historico": [],
        }
        self.suggestions[sid] = card
        self._por_chave[chave] = sid
        return card

    # ------------------------------------------------------------ varredura
    def varrer(self, *, projeto_sonar: Optional[str] = None, repo: Optional[str] = None,
               workspace: Optional[Any] = None, dados_sonar: Optional[Dict[str, Any]] = None,
               falhas_actions: Optional[Any] = None, modo: Optional[str] = None,
               fixes: Optional[Any] = None, remote_url: Optional[str] = None,
               remote_url_novo: Optional[str] = None,
               nome_repo_ideia: Optional[str] = None, repo_privado: bool = True,
               projeto_sonar_nome: Optional[str] = None) -> Dict[str, Any]:
        modo_eff = normalizar_modo(modo if modo is not None else self.engineer.modo)
        t0 = time.perf_counter()
        fontes: Dict[str, Any] = {}
        cards: List[Dict[str, Any]] = []
        ws_info = _scan_workspace(workspace)
        # ---- (1) SonarCloud ----
        sonar_env = dados_sonar
        pk = projeto_sonar or self.sonar.project_key or projeto_sonar_nome
        if sonar_env is None and pk and self.sonar.vault.obter_ou_none("sonarcloud.token") is not None:
            try:
                ing = self.sonar.ingerir_projeto(project_key=pk, base_dir=workspace or self.workdir)
                if ing.get("ok"):
                    sonar_env = ing
            except Exception as exc:
                fontes["sonarcloud"] = {"ok": False, "erro": redigir_segredos(str(exc))}
        if isinstance(sonar_env, dict) and sonar_env.get("ok"):
            dados_s = sonar_env.get("dados") if isinstance(sonar_env.get("dados"), dict) else sonar_env
            orac = dados_s.get("oraculo") or {}
            resumo = dados_s.get("resumo") or {}
            achados = orac.get("achados") or []
            arquivos_s = sorted({str(a.get("arquivo") or "") for a in achados if a.get("arquivo")})
            msgs = [str(a.get("mensagem") or "") for a in achados]
            aval = avaliar_injecao(msgs)
            fontes["sonarcloud"] = {"ok": True, "projeto": pk or dados_s.get("projeto"),
                                    "achados": len(achados), "quality_gate": resumo.get("quality_gate"),
                                    "injecao_detectada": aval["injecao_detectada"]}
            n_bugs = int(resumo.get("bugs") or 0); n_vuln = int(resumo.get("vulnerabilidades") or 0)
            n_smells = int(resumo.get("code_smells") or 0); n_hs = int(resumo.get("hotspots") or 0)
            total = int(resumo.get("achados_sarif") or len(achados) or (n_bugs + n_vuln + n_smells + n_hs))
            if total > 0:
                card = self._novo_card(
                    tipo="bugfix",
                    titulo=f"Corrigir {total} achados SonarCloud em {pk or 'projeto'} "
                           f"({n_bugs} bugs, {n_vuln} vulnerabilidades, {n_smells} smells, {n_hs} hotspots)",
                    descricao="Correção guiada por OraculoSARIF 2.1.0 (achados ancorados no MerkleABT) "
                              "com testes locais e snapshot ChronoBoot antes do remoto.",
                    fonte="SonarCloud",
                    plano=["Inspecionar arquivos afetados e achados OraculoSARIF",
                           "Aplicar correções em workspace isolado",
                           "Rodar testes locais + revalidar OraculoSARIF",
                           "Gravar snapshot ChronoBoot (voltar_tempo)",
                           "Criar branch, commit e abrir Pull Request"],
                    arquivos_afetados=arquivos_s or ["(ver achados SonarCloud)"],
                    impacto_estimado={"quality_gate": resumo.get("quality_gate"),
                                      "achados_resolvidos": total,
                                      "bugs": n_bugs, "vulnerabilidades": n_vuln,
                                      "code_smells": n_smells, "hotspots": n_hs,
                                      "obrigacoes_ltx_hoare": int(resumo.get("obrigacoes_ltx_hoare") or 0)},
                    contexto={"projeto_sonar": pk, "workspace_origem": str(workspace) if workspace else None,
                              "repo": repo, "fixes": fixes, "remote_url": remote_url,
                              "branch_base": "main", "titulo_pr": f"fix(sonar): corrigir {total} achados"},
                    modo=modo_eff, avisos_injecao=bool(aval["injecao_detectada"]),
                )
                cards.append(card)
            # testes (cobertura)
            cob = resumo.get("cobertura")
            try:
                cob_f = float(cob) if cob is not None else None
            except Exception:
                cob_f = None
            if cob_f is not None and cob_f < 90.0:
                cards.append(self._novo_card(
                    tipo="testes", titulo=f"Aumentar cobertura de testes de {cob_f:.1f}% para ≥ 90%",
                    descricao="Sugestão proativa baseada nas medidas do SonarCloud.",
                    fonte="SonarCloud",
                    plano=["Mapear linhas sem cobertura", "Adicionar testes unitários críticos",
                           "Rodar testes locais e revalidar cobertura"],
                    arquivos_afetados=["tests/"], impacto_estimado={"cobertura_atual": cob_f, "meta": 90.0},
                    contexto={"projeto_sonar": pk, "workspace_origem": str(workspace) if workspace else None,
                              "repo": repo, "fixes": fixes},
                    modo=modo_eff))
            # desempenho (duplicação)
            dup = resumo.get("duplicacao")
            try:
                dup_f = float(dup) if dup is not None else None
            except Exception:
                dup_f = None
            if dup_f is not None and dup_f > 1.0:
                cards.append(self._novo_card(
                    tipo="desempenho", titulo=f"Reduzir duplicação de código ({dup_f:.1f}%)",
                    descricao="Extrair funções/módulos compartilhados para reduzir linhas duplicadas.",
                    fonte="SonarCloud",
                    plano=["Identificar blocos duplicados", "Extrair utilitário comum", "Rodar testes locais"],
                    arquivos_afetados=arquivos_s or ["src/"],
                    impacto_estimado={"duplicacao_atual_pct": dup_f, "meta_pct": 1.0},
                    contexto={"projeto_sonar": pk, "workspace_origem": str(workspace) if workspace else None,
                              "repo": repo, "fixes": fixes},
                    modo=modo_eff))
        elif sonar_env is not None:
            fontes["sonarcloud"] = {"ok": False, "erro": redigir_segredos(str((sonar_env or {}).get("erro") or ""))}
        # documentação (workspace local sem README)
        if ws_info["existe"] and not ws_info["tem_readme"]:
            cards.append(self._novo_card(
                tipo="documentacao", titulo="Adicionar README.md com uso, arquitetura e testes",
                descricao="Workspace local sem documentação de entrada detectada pelo radar.",
                fonte="Workspace", plano=["Criar README.md conciso", "Documentar comandos de teste e uso"],
                arquivos_afetados=["README.md"], impacto_estimado={"onboarding": "alto"},
                contexto={"workspace_origem": str(workspace)}, modo=modo_eff))
        # ---- (2) falhas GitHub Actions ----
        falhas_env = falhas_actions
        if falhas_env is None and repo and self.github.vault.obter_ou_none("github.token") is not None:
            try:
                r = self.github.logs_falha_actions(repo, limite=3)
                if r.get("ok"):
                    falhas_env = r
            except Exception as exc:
                fontes["github_actions"] = {"ok": False, "erro": redigir_segredos(str(exc))}
        if isinstance(falhas_env, dict) and falhas_env.get("ok"):
            dados_f = falhas_env.get("dados") if isinstance(falhas_env.get("dados"), dict) else falhas_env
            runs = dados_f.get("falhas") or []
            logs = [str(j.get("log") or "") for run in runs for j in (run.get("jobs") or [])]
            aval_f = avaliar_injecao(logs)
            fontes["github_actions"] = {"ok": True, "falhas": len(runs),
                                        "injecao_detectada": aval_f["injecao_detectada"]}
            for run in runs[:3]:
                nome = str(run.get("nome") or "CI")
                arquivos_f: List[str] = []
                for m in re.finditer(r"FAILED\s+([^\s:]+)", " ".join(logs)):
                    if m.group(1) not in arquivos_f:
                        arquivos_f.append(m.group(1))
                cards.append(self._novo_card(
                    tipo="bugfix", titulo=f"Corrigir falha recente do GitHub Actions: {nome}",
                    descricao=f"Run {run.get('id')} no branch {run.get('branch')} concluiu com falha "
                              f"({run.get('conclusao')}).",
                    fonte="GitHub",
                    plano=["Ler log do job falhando", "Reproduzir teste localmente", "Corrigir em workspace isolado",
                           "Rodar testes locais + OraculoSARIF", "Snapshot ChronoBoot", "Commit, push e PR"],
                    arquivos_afetados=arquivos_f or ["(ver log do job)"],
                    impacto_estimado={"runs_falhando": len(runs), "ci": "restaurado"},
                    contexto={"repo": repo, "workspace_origem": str(workspace) if workspace else None,
                              "branch_base": str(run.get("branch") or "main"), "fixes": fixes,
                              "remote_url": remote_url},
                    modo=modo_eff, avisos_injecao=bool(aval_f["injecao_detectada"])))
        # ---- (3) ideia de novo repositório (módulo reutilizável + estrutura + CI) ----
        if workspace or repo:
            slug_base = _slug((ws_info["modulos"][0] if ws_info["modulos"] else None)
                              or (str(repo).split("/")[-1] if repo else None)
                              or (Path(str(workspace)).name if workspace else "axia"))
            nome_novo = _slug(nome_repo_ideia or f"{slug_base}-tools")
            pkg = _slug(ws_info["modulos"][0] if ws_info["modulos"] else slug_base).replace("-", "_")
            template_files = self._template_novo_repo(nome_novo, pkg)
            cards.append(self._novo_card(
                tipo="novo_repositorio",
                titulo=f"Criar novo repositório `{nome_novo}` (módulo reutilizável + estrutura + CI)",
                descricao="Extrair módulo reutilizável com projeto novo: src/, tests/, README, pyproject e "
                          "workflow de CI propostos, além de branch/commit/push/PR automatizados após aprovação.",
                fonte="Radar",
                plano=[f"Criar repositório `{nome_novo}` no GitHub",
                       "Gerar estrutura src/, tests/, README.md, pyproject.toml e .github/workflows/ci.yml",
                       "Rodar testes locais", "Gravar snapshot ChronoBoot",
                       "Commit, push e abrir Pull Request inicial"],
                arquivos_afetados=sorted(template_files.keys()),
                impacto_estimado={"novo_repositorio": nome_novo, "reutilizacao": "alto",
                                  "ci_incluida": True, "arquivos": len(template_files)},
                contexto={"criar_repo": True, "nome_repo": nome_novo, "repo_privado": bool(repo_privado),
                          "template_files": template_files, "branch": "feat/estrutura-inicial",
                          "branch_base": "main", "workspace_origem": None,
                          "remote_url": remote_url_novo if remote_url_novo is not None else remote_url,
                          "titulo_pr": f"feat: estrutura inicial do repositório {nome_novo}",
                          "descricao": f"Módulo reutilizável {pkg} com estrutura + CI (Axia ProactiveRadar)"},
                modo=modo_eff))
        self.ultima_varredura = _now_iso()
        self._audit("varredura", f"modo={modo_eff} cards={len(cards)} execucoes=0")
        return {"ok": True, "modo": modo_eff, "total": len(cards),
                "sugestoes": [self._sync_card(c) for c in cards],
                "cards": [self._sync_card(c) for c in cards],
                "fontes": fontes, "execucoes_antes_aprovacao": 0,
                "duracao_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                "ultima_varredura": self.ultima_varredura,
                "aviso": "toda sugestão exige aprovação inicial do usuário (Aprovar / Ajustar / Recusar)"}

    def _template_novo_repo(self, nome: str, pkg: str) -> Dict[str, str]:
        pkg = re.sub(r"[^a-zA-Z0-9_]", "_", pkg) or "axia_modulo"
        return {
            "README.md": (f"# {nome}\n\nMódulo reutilizável gerado pelo Aria ProactiveRadar (Axia v0.6.4).\n\n"
                          f"## Uso\n\n```python\nimport {pkg}\n```\n\n## Testes\n\n```bash\npytest -q\n```\n"),
            "pyproject.toml": (f"[project]\nname = \"{nome}\"\nversion = \"0.1.0\"\n"
                               f"description = \"Módulo reutilizável {nome}\"\nrequires-python = \">=3.10\"\n"),
            f"src/{pkg}/__init__.py": (f"\"\"\"{nome} — módulo reutilizável (estrutura inicial).\"\"\"\n\n"
                                       f"__version__ = \"0.1.0\"\n\n\ndef identidade(valor):\n    return valor\n"),
            "tests/test_smoke.py": (f"def test_smoke_{pkg}():\n    assert True\n"),
            ".github/workflows/ci.yml": ("name: CI\non: [push, pull_request]\njobs:\n  test:\n"
                                         "    runs-on: ubuntu-latest\n    steps:\n"
                                         "      - uses: actions/checkout@v4\n"
                                         "      - uses: actions/setup-python@v5\n"
                                         "        with:\n          python-version: '3.12'\n"
                                         "      - run: python -m pytest -q\n"),
            ".gitignore": "__pycache__/\n*.pyc\n.pytest_cache/\n",
        }

    def _sync_card(self, card: Dict[str, Any]) -> Dict[str, Any]:
        tid = card.get("task_id")
        if tid and card.get("status") == "aguardando_aprovacao_final":
            t = self.engineer.obter_tarefa(tid)
            if t is not None and t.get("estado") == "executada":
                card["status"] = "executada"
                card["execucao"] = self._resumo_execucao(t)
                card["atualizado_em"] = _now_iso()
                self._audit("sincronizada_executada", f"task={tid}", card["id"])
        return card

    def _resumo_execucao(self, task: Dict[str, Any]) -> Dict[str, Any]:
        r = task.get("resultado") or {}
        return {"task_id": task.get("id"), "estado": task.get("estado"), "modo": task.get("modo"),
                "repo": r.get("repo") or task.get("repo"), "branch": r.get("branch") or task.get("branch"),
                "commit_sha": r.get("commit_sha") or task.get("commit_sha"),
                "pushed": bool(r.get("pushed")), "pull_request": r.get("pull_request") or {},
                "testes_ok": bool((task.get("testes") or {}).get("ok")),
                "acoes_remotas": r.get("acoes_remotas") or task.get("acoes_remotas") or []}

    # ------------------------------------------------------------ decisões
    def obter(self, sug_id: str) -> Optional[Dict[str, Any]]:
        c = self.suggestions.get(str(sug_id))
        return self._sync_card(c) if c else None

    def listar(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        out = [self._sync_card(c) for c in self.suggestions.values()]
        if status:
            out = [c for c in out if c.get("status") == status]
        return out

    def ajustar(self, sug_id: str, ajustes: Optional[Dict[str, Any]] = None,
                sessao: Optional[SessaoLocalAutenticada] = None) -> Dict[str, Any]:
        if sessao is not None and not isinstance(sessao, SessaoLocalAutenticada):
            raise MandatoInvalidoError("Ajustar exige interação local autenticada")
        card = self.suggestions.get(str(sug_id))
        if card is None:
            return {"ok": False, "erro": "sugestão não encontrada"}
        if card.get("status") == "executada":
            return {"ok": False, "erro": "sugestão já executada"}
        ajustes = dict(ajustes or {})
        for k in ("titulo", "descricao", "plano", "arquivos_afetados", "impacto_estimado"):
            if k in ajustes and ajustes[k] is not None:
                card[k] = ajustes[k]
        if isinstance(ajustes.get("contexto"), dict):
            card["contexto"] = {**card.get("contexto", {}), **ajustes["contexto"]}
        if "modo" in ajustes and ajustes["modo"] is not None:
            card["modo"] = normalizar_modo(ajustes["modo"])
        card["status"] = "ajustada"
        card["aprovacao"] = {**(card.get("aprovacao") or {}), "requerida": True, "dada": False,
                             "ajustada_em": _now_iso()}
        card["ajustes"] = ajustes
        card["atualizado_em"] = _now_iso()
        card.setdefault("historico", []).append({"quando": _now_iso(), "acao": "ajustar",
                                                 "campos": sorted(ajustes.keys())})
        self._audit("ajustar", f"campos={sorted(ajustes.keys())}", card["id"])
        return {"ok": True, "sugestao": card}

    def recusar(self, sug_id: str, motivo: str = "",
                sessao: Optional[SessaoLocalAutenticada] = None) -> Dict[str, Any]:
        if sessao is not None and not isinstance(sessao, SessaoLocalAutenticada):
            raise MandatoInvalidoError("Recusar exige interação local autenticada")
        card = self.suggestions.get(str(sug_id))
        if card is None:
            return {"ok": False, "erro": "sugestão não encontrada"}
        card["status"] = "recusada"
        card["motivo_recusa"] = redigir_segredos(str(motivo or ""))[:300]
        card["aprovacao"] = {**(card.get("aprovacao") or {}), "dada": False, "recusada": True,
                             "recusada_em": _now_iso()}
        card["atualizado_em"] = _now_iso()
        card.setdefault("historico", []).append({"quando": _now_iso(), "acao": "recusar"})
        self._audit("recusar", card.get("motivo_recusa", ""), card["id"])
        return {"ok": True, "sugestao": card, "execucao": None}

    def aprovar(self, sug_id: str, sessao: Optional[SessaoLocalAutenticada] = None,
                ajustes: Optional[Dict[str, Any]] = None,
                modo: Optional[str] = None) -> Dict[str, Any]:
        """Aprovação inicial obrigatória: só aqui (clique local) a sugestão pode executar."""
        if not isinstance(sessao, SessaoLocalAutenticada):
            raise MandatoInvalidoError("Aprovar sugestão exige interação autenticada do usuário local")
        card = self.suggestions.get(str(sug_id))
        if card is None:
            return {"ok": False, "erro": "sugestão não encontrada"}
        if card.get("status") in ("recusada",):
            return {"ok": False, "erro": "sugestão recusada não pode ser aprovada"}
        if card.get("status") == "executada":
            return {"ok": False, "erro": "sugestão já executada", "sugestao": card}
        if ajustes:
            self.ajustar(sug_id, ajustes, sessao=sessao)
        modo_eff = normalizar_modo(modo if modo is not None else self.engineer.modo)
        card["aprovacao"] = {**(card.get("aprovacao") or {}), "requerida": True, "dada": True,
                             "aprovado_por": sessao.usuario, "aprovada_em": _now_iso(),
                             "interacao_autenticada": True}
        card["status"] = "executando"
        card["modo"] = modo_eff
        card["atualizado_em"] = _now_iso()
        card.setdefault("historico", []).append({"quando": _now_iso(), "acao": "aprovar",
                                                 "modo": modo_eff, "por": sessao.usuario})
        self._audit("aprovar", f"modo={modo_eff} tipo={card['tipo']}", card["id"])
        ctx = card.get("contexto") or {}
        kw: Dict[str, Any] = {}
        for k in ("repo", "branch", "workspace_origem", "fixes", "template_files", "criar_repo",
                  "nome_repo", "repo_privado", "descricao", "projeto_sonar", "remote_url",
                  "branch_base", "titulo_pr", "corpo_pr", "tests_cmd", "abrir_pr"):
            if ctx.get(k) is not None:
                kw[k] = ctx[k]
        if kw.get("workspace_origem") is None:
            kw.pop("workspace_origem", None)
        if not kw.get("fixes") and card["tipo"] == "bugfix" and not kw.get("criar_repo"):
            kw.pop("fixes", None)
        try:
            task = self.engineer.executar_tarefa(card["titulo"], modo=modo_eff, sessao=sessao, **kw)
        except MandatoInvalidoError as exc:
            card["status"] = "bloqueada"
            card["atualizado_em"] = _now_iso()
            return {"ok": False, "bloqueado": True, "erro": redigir_segredos(str(exc)), "sugestao": card}
        card["task_id"] = task.get("id")
        est = task.get("estado")
        if est == "executada":
            card["status"] = "executada"
            card["execucao"] = self._resumo_execucao(task)
        elif est == "aguardando_aprovacao":
            card["status"] = "aguardando_aprovacao_final"
            card["execucao"] = {"task_id": task.get("id"), "estado": est, "modo": modo_eff,
                                "diff_resumo": task.get("resumo_diff"),
                                "testes_ok": bool((task.get("testes") or {}).get("ok")),
                                "aguardando": "Confirmar Push (modo Manual)"}
        else:
            card["status"] = "erro" if est != "bloqueada" else "bloqueada"
            card["execucao"] = {"task_id": task.get("id"), "estado": est, "erro": task.get("erro")}
        card["aprovacao"]["executada_em"] = _now_iso() if est == "executada" else None
        card["atualizado_em"] = _now_iso()
        ok = est in ("executada", "aguardando_aprovacao")
        return {"ok": ok, "sugestao": card, "task": task, "modo": modo_eff,
                "executou_remoto": est == "executada",
                "precisa_aprovacao_final": est == "aguardando_aprovacao"}

    def status(self) -> Dict[str, Any]:
        cards = self.listar()
        por = {}
        for c in cards:
            por[c["status"]] = por.get(c["status"], 0) + 1
        return {"ok": True, "modo": self.engineer.modo, "total": len(cards),
                "por_status": por, "pendentes": por.get("pendente", 0) + por.get("ajustada", 0),
                "aprovadas": por.get("executando", 0) + por.get("aguardando_aprovacao_final", 0) + por.get("executada", 0),
                "recusadas": por.get("recusada", 0), "executadas": por.get("executada", 0),
                "execucoes_antes_aprovacao": 0, "ultima_varredura": self.ultima_varredura,
                "aprovacao_obrigatoria": True,
                "regra": "toda sugestão proativa exige Aprovar/Ajustar/Recusar antes de executar"}


def get_radar(workdir: Optional[Any] = None) -> ProactiveRadar:
    key = _wd_key(workdir)
    if key not in _RADARS:
        _RADARS[key] = ProactiveRadar(workdir=workdir)
    return _RADARS[key]


def reset_instances() -> None:
    _RADARS.clear()


def _sessao_api() -> SessaoLocalAutenticada:
    return abrir_sessao_local("usuario_local", origem="usuario_local_autenticado", interacao_autenticada=True)


def radar_api(metodo: str, path: str, body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    method = str(metodo or "GET").upper()
    body = body if isinstance(body, dict) else {}
    radar = get_radar(workdir)
    if path in ("/api/radar/status", "/api/radar"):
        return radar.status()
    if path in ("/api/radar/scan", "/api/radar/varrer") and method == "POST":
        kw = {k: body.get(k) for k in (
            "projeto_sonar", "repo", "workspace", "dados_sonar", "falhas_actions", "modo",
            "fixes", "remote_url", "remote_url_novo", "nome_repo_ideia", "repo_privado",
            "projeto_sonar_nome") if k in body}
        try:
            return radar.varrer(**kw)
        except Exception as exc:
            return {"ok": False, "erro": redigir_segredos(f"{type(exc).__name__}: {exc}")}
    if path in ("/api/radar/suggestions", "/api/radar/listar", "/api/radar/sugestoes") and method == "GET":
        cards = radar.listar()
        return {"ok": True, "total": len(cards), "sugestoes": cards, "suggestions": cards,
                "modo": radar.engineer.modo, "execucoes_antes_aprovacao": 0}
    parts = path.strip("/").split("/")
    if len(parts) >= 3:
        sid = parts[2]
        acao = parts[3] if len(parts) > 3 else ""
        if not acao and method == "GET":
            c = radar.obter(sid)
            return {"ok": c is not None, "sugestao": c} if c else {"ok": False, "erro": "sugestão não encontrada"}
        if acao in ("aprovar", "approve") and method == "POST":
            try:
                return radar.aprovar(sid, sessao=_sessao_api(), ajustes=body.get("ajustes"),
                                     modo=body.get("modo"))
            except MandatoInvalidoError as exc:
                return {"ok": False, "bloqueado": True, "erro": redigir_segredos(str(exc))}
        if acao in ("ajustar", "adjust") and method == "POST":
            return radar.ajustar(sid, ajustes=body.get("ajustes") or body, sessao=_sessao_api())
        if acao in ("recusar", "reject") and method == "POST":
            return radar.recusar(sid, motivo=str(body.get("motivo") or ""), sessao=_sessao_api())
    return {"ok": False, "erro": f"rota radar desconhecida: {method} {path}", "honesto": True}


__all__ = ["ProactiveRadar", "get_radar", "reset_instances", "radar_api"]
