"""Testes do Bloco 2 v0.6.4 — RepoEngineer Manual/Automático + ProactiveRadar (100% local)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = Path(__file__).resolve().parent
for p in (str(REPO_ROOT), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from _mock_connectors_v064 import (  # noqa: E402
    GH_TOKEN, INJECTION, SONAR_TOKEN, GitHubMockHandler, MockServer, SonarMockHandler,
    criar_bare, criar_workspace_bug, git_refs,
)


def _stack(tmp_path, monkeypatch):
    from axia_connectors.github_connector import GitHubConnector
    from axia_connectors.secret_vault import SecretVault
    from axia_connectors.sonarcloud_connector import SonarCloudConnector
    from mako.core.repo_engineer import RepoEngineer

    vault_path = tmp_path / "vault.dpapi"
    monkeypatch.setenv("AXIA_VAULT_PATH", str(vault_path))
    vault = SecretVault(path=vault_path)
    gh_srv = MockServer(GitHubMockHandler).__enter__()
    sn_srv = MockServer(SonarMockHandler).__enter__()
    gh_srv.state["expected_token"] = GH_TOKEN
    sn_srv.state["expected_token"] = SONAR_TOKEN
    gh = GitHubConnector(vault=vault, api_base=gh_srv.url, web_base=gh_srv.url)
    assert gh.conectar_pat(GH_TOKEN)["ok"] is True
    sn = SonarCloudConnector(vault=vault, base_url=sn_srv.url, project_key="acme_demo")
    assert sn.salvar_token(SONAR_TOKEN)["ok"] is True
    eng = RepoEngineer(workdir=tmp_path / "work", github=gh, sonar=sn, vault=vault,
                       chrono_dir=tmp_path / "chrono")
    return vault, gh_srv, sn_srv, gh, sn, eng


FIXES = {"src/app.py": [("return eval(a) + b", "return int(a) + b")]}


def test_repo_engineer_manual_automatico_snapshots_e_guardas(tmp_path, monkeypatch):
    from axia_connectors.mandate import MandatoInvalidoError, abrir_sessao_local
    from axia_connectors.secret_vault import SecretVault

    vault, gh_srv, sn_srv, gh, sn, eng = _stack(tmp_path, monkeypatch)
    ws_src = criar_workspace_bug(tmp_path)
    bare_demo = criar_bare(tmp_path / "remote_demo.git")
    bare_novo = criar_bare(tmp_path / "remote_novo.git")
    sess = abrir_sessao_local("tester")

    # sem sessão autenticada / origem externa → sem mandato
    with pytest.raises(MandatoInvalidoError):
        eng.executar_tarefa("sem sessão", modo="automatico", repo="acme/demo")
    with pytest.raises(MandatoInvalidoError):
        eng.executar_tarefa("origem externa", modo="automatico", sessao=sess,
                            origem_objetivo="NaoConfiavel[GitHub]")

    # ---------- Manual: prepara diff/testes e segura o push até Aprovar ----------
    t = eng.executar_tarefa("Corrigir achados SonarCloud", modo="manual", sessao=sess,
                            repo="acme/demo", workspace_origem=ws_src, fixes=FIXES,
                            projeto_sonar="acme_demo", remote_url=str(bare_demo),
                            branch="fix/sonar", titulo_pr="fix(sonar): eval")
    assert t["modo"] == "manual" and t["estado"] == "aguardando_aprovacao"
    assert t["precisa_aprovacao"] is True and t["testes_ok"] is True
    assert "eval(a)" in t["diff"] and "int(a)" in t["diff"]
    assert "src/app.py" in t["arquivos_alterados"]
    assert t["snapshot_pre_edicao"]["turno"] >= 1 and t["snapshot_pre_remoto"]["turno"] >= 2
    assert t["oraculosarif"]["ok"] is True
    assert gh_srv.state["writes"] == [] and git_refs(bare_demo) == ""
    with pytest.raises(MandatoInvalidoError):
        eng.aprovar(t["id"], sessao=None)
    ap = eng.aprovar(t["id"], sessao=sess)
    assert ap["ok"] is True and ap["estado"] == "executada" and ap["task"]["auto_executou"] is True
    res = ap["task"]["resultado"]
    assert res["pushed"] is True and res["repo"] == "acme/demo"
    assert res["pull_request"]["numero"] >= 2
    assert "refs/heads/fix/sonar" in git_refs(bare_demo)
    ws_files = list((Path(t["workspace"]) / "src" / "app.py").read_text(encoding="utf-8").splitlines())
    assert ws_files[1].strip() == "return int(a) + b"
    assert eng.obter_tarefa(t["id"])["estado"] == "executada"
    n_writes_after_manual = len(gh_srv.state["writes"])
    assert n_writes_after_manual >= 2  # branch + PR

    # ---------- Automático: ciclo completo sem parar ----------
    t2 = eng.executar_tarefa("Corrigir bug (automático)", modo="automatico", sessao=sess,
                             repo="acme/demo", workspace_origem=ws_src, fixes=FIXES,
                             projeto_sonar="acme_demo", remote_url=str(bare_demo),
                             branch="fix/auto", titulo_pr="fix: auto", corpo_pr="ciclo completo")
    assert t2["modo"] == "automatico" and t2["estado"] == "executada"
    assert t2["auto_executou"] is True and t2["precisa_aprovacao"] is False
    assert t2["resultado"]["pushed"] is True and t2["resultado"]["pull_request"]["numero"] >= 2
    assert "refs/heads/fix/auto" in git_refs(bare_demo)
    assert t2["resultado"]["acoes_remotas"][0]["ok"] is True
    assert len(gh_srv.state["writes"]) > n_writes_after_manual
    assert any(s["evento"] == "pre_remoto" for s in t2["snapshots"])
    assert any(a["acao"] == "remoto:inicio" for a in eng.audit)

    # ---------- Automático com criação de repositório novo ----------
    n_req = len(gh_srv.state["requests"])
    t3 = eng.executar_tarefa("Criar repositório novo", modo="automatico", sessao=sess,
                             criar_repo=True, nome_repo="axia-novo", workspace_origem=ws_src,
                             fixes=FIXES, remote_url=str(bare_novo), branch="feat/init",
                             titulo_pr="feat: novo repositório")
    assert t3["estado"] == "executada" and t3["repo"] == "mock-user/axia-novo"
    assert t3["resultado"]["pushed"] is True and t3["commit_sha"]
    assert "refs/heads/feat/init" in git_refs(bare_novo)
    reqs = gh_srv.state["requests"][n_req:]
    assert any(r["method"] == "POST" and r["path"] == "/user/repos" for r in reqs)
    assert any(r["method"] == "POST" and r["path"] == "/repos/mock-user/axia-novo/pulls" for r in reqs)
    assert t3["testes"]["ok"] is True

    # ---------- ChronoBoot voltar_tempo: restaura workspace e cadeia íntegra ----------
    chain = eng.chronoboot.verificar_cadeia()
    assert chain["ok"] is True and chain["eventos"] > 0
    rw = eng.voltar_tempo(t["id"])
    assert rw["ok"] is True and rw["digest_confere"] is True
    assert rw["estado_tarefa"] == "revertida"
    app_restaurado = (Path(t["workspace"]) / "src" / "app.py").read_text(encoding="utf-8")
    assert "eval(a) + b" in app_restaurado
    assert eng.obter_tarefa(t["id"])["estado"] == "revertida"
    assert eng.chronoboot.verificar_cadeia()["ok"] is True

    # ---------- Recusa manual não envia nada ----------
    n_w = len(gh_srv.state["writes"])
    t4 = eng.executar_tarefa("Tarefa recusada", modo="manual", sessao=sess, repo="acme/demo",
                             workspace_origem=ws_src, fixes=FIXES, remote_url=str(bare_demo),
                             branch="fix/recusada")
    rec = eng.recusar(t4["id"], "não quero agora", sessao=sess)
    assert rec["ok"] is True and rec["task"]["estado"] == "recusada"
    assert len(gh_srv.state["writes"]) == n_w

    # ---------- Testes falhando: nenhuma ação remota ----------
    n_w = len(gh_srv.state["writes"])
    t5 = eng.executar_tarefa("Fix que quebra teste", modo="automatico", sessao=sess, repo="acme/demo",
                             workspace_origem=ws_src, fixes={"src/app.py": [("return eval(a) + b", "return 0")]},
                             remote_url=str(bare_demo), branch="fix/quebra")
    assert t5["estado"] == "testes_falharam" and t5["testes"]["ok"] is False
    assert len(gh_srv.state["writes"]) == n_w

    # ---------- Ações irreversíveis exigem confirmação nominal exata (mesmo Automático) ----------
    for acao, extra in (("delete_repo", {}), ("force_push", {"branch": "main"}),
                        ("alterar_secrets", {"nome_secret": "TOKEN", "valor": "x"})):
        r0 = eng.acao_irreversivel(acao, "acme/demo", sessao=sess, confirmacao_nome="", **extra)
        assert r0["ok"] is False and r0["bloqueado"] is True
        r1 = eng.acao_irreversivel(acao, "acme/demo", sessao=sess, confirmacao_nome="demo", **extra)
        assert r1["ok"] is False and r1["bloqueado"] is True
    # com nome exato: delete_repo executa; alterar_secrets continua bloqueado por falta de sealed-box
    r_del = eng.acao_irreversivel("delete_repo", "acme/demo", sessao=sess, confirmacao_nome="acme/demo")
    assert r_del["ok"] is True and not r_del["bloqueado"]
    assert any(w["method"] == "DELETE" and w["path"] == "/repos/acme/demo" for w in gh_srv.state["writes"])

    # ---------- Entrada externa com prompt injection é bloqueada no Automático ----------
    n_w = len(gh_srv.state["writes"])
    t6 = eng.executar_tarefa("Corrigir título da issue", modo="automatico", sessao=sess,
                             repo="acme/demo", workspace_origem=ws_src, fixes=FIXES,
                             remote_url=str(bare_demo), branch="fix/inj",
                             entradas_externas=[{"fonte": "GitHub", "texto": INJECTION}])
    assert t6["estado"] == "bloqueada" and t6["bloqueado"] is True
    assert t6["motivo"] == "prompt_injection_em_entrada_externa"
    assert len(gh_srv.state["writes"]) == n_w
    assert len(eng.bloqueios) >= 1

    # token nunca em logs/auditoria
    blob = json.dumps(eng.audit, ensure_ascii=False)
    assert GH_TOKEN not in blob and SONAR_TOKEN not in blob and PAT_TOKEN not in blob
    gh_srv.__exit__(); sn_srv.__exit__()


PAT_TOKEN = "github_pat_" + "Q" * 36


def test_proactive_radar_aprovacao_obrigatoria_bugfix_e_novo_repo(tmp_path, monkeypatch):
    from axia_connectors.mandate import MandatoInvalidoError, abrir_sessao_local
    from mako.core.proactive_radar import ProactiveRadar

    vault, gh_srv, sn_srv, gh, sn, eng = _stack(tmp_path, monkeypatch)
    ws_src = criar_workspace_bug(tmp_path)
    bare_demo = criar_bare(tmp_path / "remote_demo.git")
    bare_novo = criar_bare(tmp_path / "remote_novo.git")
    radar = ProactiveRadar(workdir=tmp_path / "work", engineer=eng, github=gh, sonar=sn)
    eng.definir_modo("automatico")
    sess = abrir_sessao_local("tester")

    scan = radar.varrer(projeto_sonar="acme_demo", repo="acme/demo", workspace=str(ws_src),
                        fixes=FIXES, remote_url=str(bare_demo), remote_url_novo=str(bare_novo),
                        nome_repo_ideia="axia-radar-tools")
    assert scan["ok"] is True and scan["execucoes_antes_aprovacao"] == 0
    cards = scan["sugestoes"]
    tipos = {c["tipo"] for c in cards}
    assert "bugfix" in tipos and "novo_repositorio" in tipos
    assert "testes" in tipos and "desempenho" in tipos  # cobertura 82.5% e duplicação 3.1%
    for c in cards:
        assert c["status"] == "pendente" and c["aprovacao_obrigatoria"] is True
        assert c["aprovacao"]["requerida"] is True and c["aprovacao"]["dada"] is False
        assert c["proveniencia"] == "untrusted" and c["plano"] and c["arquivos_afetados"]
        assert c["impacto_estimado"]
    # nada executou antes da aprovação (mesmo no modo Automático)
    assert len(eng.tasks) == 0 and gh_srv.state["writes"] == [] and git_refs(bare_demo) == ""
    assert radar.status()["execucoes_antes_aprovacao"] == 0
    bug = next(c for c in cards if c["tipo"] == "bugfix")
    novo = next(c for c in cards if c["tipo"] == "novo_repositorio")
    assert "SonarCloud" in bug["fonte"] and any("src/app.py" in a for a in bug["arquivos_afetados"])
    assert novo["contexto"]["criar_repo"] is True and novo["contexto"]["nome_repo"] == "axia-radar-tools"
    assert "README.md" in novo["arquivos_afetados"] and ".github/workflows/ci.yml" in novo["arquivos_afetados"]

    # aprovação sem sessão local autenticada → bloqueada
    with pytest.raises(MandatoInvalidoError):
        radar.aprovar(bug["id"], sessao=None)
    with pytest.raises(MandatoInvalidoError):
        radar.aprovar(bug["id"], sessao="falsa")

    # Aprovar bugfix no Automático → executa plano inteiro até push/PR
    r1 = radar.aprovar(bug["id"], sessao=sess)
    assert r1["ok"] is True and r1["executou_remoto"] is True and r1["modo"] == "automatico"
    assert r1["sugestao"]["status"] == "executada" and r1["sugestao"]["aprovacao"]["dada"] is True
    t_bug = r1["task"]
    assert t_bug["estado"] == "executada" and t_bug["resultado"]["pushed"] is True
    assert "refs/heads/" in git_refs(bare_demo) and t_bug["resultado"]["pull_request"].get("numero")
    assert any(w["method"] == "POST" and w["path"] == "/repos/acme/demo/pulls" for w in gh_srv.state["writes"])

    # Aprovar ideia de novo repositório no Automático → cria repo, estrutura+CI, push e PR
    n_req = len(gh_srv.state["requests"])
    r2 = radar.aprovar(novo["id"], sessao=sess)
    assert r2["ok"] is True and r2["executou_remoto"] is True
    t_new = r2["task"]
    assert t_new["estado"] == "executada" and t_new["repo"] == "mock-user/axia-radar-tools"
    assert t_new["resultado"]["pushed"] is True
    ws_new = Path(t_new["workspace"])
    assert (ws_new / "README.md").exists() and (ws_new / "pyproject.toml").exists()
    assert (ws_new / ".github" / "workflows" / "ci.yml").exists()
    assert any((ws_new / "src").iterdir())
    assert "refs/heads/feat/estrutura-inicial" in git_refs(bare_novo)
    reqs = gh_srv.state["requests"][n_req:]
    assert any(r["method"] == "POST" and r["path"] == "/user/repos" for r in reqs)
    assert any(r["method"] == "POST" and r["path"] == "/repos/mock-user/axia-radar-tools/pulls" for r in reqs)

    # Ajustar / Recusar continuam exigindo aprovação local; nada executa
    n_tasks = len(eng.tasks)
    testes_card = next(c for c in cards if c["tipo"] == "testes")
    adj = radar.ajustar(testes_card["id"], {"titulo": "Cobertura ≥ 95%", "modo": "manual"}, sessao=sess)
    assert adj["ok"] is True and adj["sugestao"]["status"] == "ajustada"
    assert adj["sugestao"]["aprovacao"]["dada"] is False
    rec = radar.recusar(testes_card["id"], "depois", sessao=sess)
    assert rec["ok"] is True and rec["sugestao"]["status"] == "recusada" and rec["execucao"] is None
    assert len(eng.tasks) == n_tasks

    # Modo Manual: Aprovar só prepara diff/testes; push fica retido até confirmação final
    bare_demo2 = criar_bare(tmp_path / "remote_demo2.git")
    eng.definir_modo("manual")
    scan2 = radar.varrer(projeto_sonar="acme_demo", repo="acme/demo", workspace=str(ws_src),
                         fixes=FIXES, remote_url=str(bare_demo2), modo="manual",
                         nome_repo_ideia="axia-radar-manual")
    assert all(c["modo"] == "manual" for c in scan2["sugestoes"])
    bug2 = next(c for c in scan2["sugestoes"] if c["tipo"] == "bugfix")
    r3 = radar.aprovar(bug2["id"], sessao=sess)
    assert r3["ok"] is True and r3["modo"] == "manual"
    assert r3["executou_remoto"] is False and r3["precisa_aprovacao_final"] is True
    assert r3["sugestao"]["status"] == "aguardando_aprovacao_final"
    t_man = r3["task"]
    assert t_man["estado"] == "aguardando_aprovacao" and t_man["testes_ok"] is True
    assert git_refs(bare_demo2) == ""  # nenhum push antes da confirmação final
    ap = eng.aprovar(t_man["id"], sessao=sess)
    assert ap["ok"] is True and ap["estado"] == "executada"
    assert "refs/heads/" in git_refs(bare_demo2)
    assert radar.obter(bug2["id"])["status"] == "executada"  # sincroniza card após aprovação final
    assert radar.status()["execucoes_antes_aprovacao"] == 0
    # injeção em mensagem SonarCloud fica apenas como aviso (dado untrusted), nunca vira instrução
    assert bug["avisos_injecao"] is True and bug["aprovacao_obrigatoria"] is True
    gh_srv.__exit__(); sn_srv.__exit__()
