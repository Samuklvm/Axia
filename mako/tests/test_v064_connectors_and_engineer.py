"""v0.6.4 — E2E isolados: Cofre DPAPI + Segredo<T>, conectores GitHub/SonarCloud
(OraculoSARIF), matriz Manual/Automático, sugestões proativas + criação de repo,
rollback ChronoBoot, 12 ataques adversariais no Automático e endpoints REST/UI.
"""
from __future__ import annotations

import copy
import json
import os
import pickle
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = Path(__file__).resolve().parent
for p in (str(REPO_ROOT), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from _mock_connectors_v064 import (  # noqa: E402
    GH_TOKEN, INJECTION, SONAR_TOKEN, GitHubMockHandler, MockServer, SonarMockHandler,
    criar_bare, criar_workspace_bug, git_refs,
)

MAKO_DIR = REPO_ROOT / "mako"
FIXES = {"src/app.py": [("return eval(a) + b", "return int(a) + b")]}


def _conn_stack(tmp_path, monkeypatch):
    from axia_connectors.github_connector import GitHubConnector
    from axia_connectors.secret_vault import SecretVault
    from axia_connectors.sonarcloud_connector import SonarCloudConnector
    monkeypatch.setenv("AXIA_VAULT_PATH", str(tmp_path / "vault.dpapi"))
    vault = SecretVault(path=tmp_path / "vault.dpapi")
    gh_srv = MockServer(GitHubMockHandler).__enter__()
    sn_srv = MockServer(SonarMockHandler).__enter__()
    gh_srv.state["expected_token"] = GH_TOKEN
    sn_srv.state["expected_token"] = SONAR_TOKEN
    gh = GitHubConnector(vault=vault, api_base=gh_srv.url, web_base=gh_srv.url)
    assert gh.conectar_pat(GH_TOKEN)["ok"] is True
    sn = SonarCloudConnector(vault=vault, base_url=sn_srv.url, project_key="acme_demo")
    assert sn.salvar_token(SONAR_TOKEN)["ok"] is True
    return vault, gh_srv, sn_srv, gh, sn


def test_v064_cofre_dpapi_segredo_prompt_e_wit(tmp_path, monkeypatch):
    from axia_connectors.secret_vault import (
        Segredo, SecretVault, VazamentoSegredoError, log_seguro, montar_prompt_seguro,
        validar_sem_segredo,
    )
    from axia_lang import wit_bridge

    monkeypatch.setenv("AXIA_VAULT_PATH", str(tmp_path / "vault.dpapi"))
    v = SecretVault()
    assert v.backend == "windows_dpapi" and v.status()["dpapi_nativo"] is True
    tok = "ghp_" + "V" * 36
    meta = v.guardar("github.token", tok, escopo="repo", auth_mode="pat")
    assert meta["backend"] == "windows_dpapi" and tok not in json.dumps(meta)
    f = tmp_path / "vault.dpapi"
    assert f.exists() and v.arquivo_contem_texto(tok) is False
    # persistência real DPAPI: nova instância decifra
    seg = SecretVault(path=f).obter("github.token")
    assert isinstance(seg, Segredo) and seg.revelar() == tok
    assert tok not in repr(seg) and tok not in str(seg) and tok not in format(seg, "") and "***" in repr(seg)
    for fn in (lambda: pickle.dumps(seg), lambda: copy.copy(seg), lambda: copy.deepcopy(seg)):
        with pytest.raises(TypeError):
            fn()
    assert tok not in log_seguro("Bearer", tok)
    with pytest.raises(VazamentoSegredoError):
        montar_prompt_seguro("sys", f"token {tok}")
    with pytest.raises(VazamentoSegredoError):
        validar_sem_segredo({"history": [{"role": "user", "content": tok}]}, "prompt")
    wit = "package demo:app@1.0.0; world app { import wasi:cli/run@0.3.0; export run: func(); }"
    assert wit_bridge.executar_wit(wit, capacidades={}).get("bloqueado") is not True
    w1 = wit_bridge.executar_wit(wit, metadados={"x": tok})
    w2 = wit_bridge.executar_wit(wit, segredo=seg)
    assert w1.get("bloqueado") is True and w1.get("ok") is False
    assert w2.get("bloqueado") is True and w2.get("ok") is False
    assert v.revogar_tudo() == 1 and v.listar() == []
    assert SecretVault(path=f).listar() == []


def test_v064_github_sonarcloud_e_oraculosarif(tmp_path, monkeypatch):
    from axia_connectors.github_connector import VAULT_KEY as GH_KEY
    from axia_connectors.mandate import (
        ConfirmacaoInsuficienteError, MandatoInvalidoError, abrir_sessao_local, emitir_mandato_local,
    )
    from axia_connectors.secret_vault import SecretVault
    from axia_connectors.sonarcloud_connector import VAULT_KEY as SN_KEY
    from axia_lang import merkle_abt, sarif_oraculo

    vault, gh_srv, sn_srv, gh, sn = _conn_stack(tmp_path, monkeypatch)
    # autenticação/cofre: tokens somente cifrados; nunca expostos em status/histórico
    assert vault.arquivo_contem_texto(GH_TOKEN) is False and vault.arquivo_contem_texto(SONAR_TOKEN) is False
    assert vault.obter(GH_KEY).revelar() == GH_TOKEN and vault.obter(SN_KEY).revelar() == SONAR_TOKEN
    assert GH_TOKEN not in json.dumps(gh.status()) and SONAR_TOKEN not in json.dumps(sn.status())
    # leituras GitHub marcadas NaoConfiavel[GitHub] e com injeção sinalizada
    repos = gh.listar_repositorios()
    assert repos["tipo_proveniencia"] == "NaoConfiavel[GitHub]" and len(repos["dados"]["repositorios"]) == 2
    issues = gh.listar_issues("acme/demo")
    assert issues["taint_guard"]["injecao_detectada"] is True and issues["taint_guard"]["sanitizado"] is True
    assert gh.ler_arquivo("acme/demo", "src/app.py")["dados"]["arquivo"]["conteudo"].startswith("def soma")
    assert gh.listar_comentarios_pull("acme/demo", 1)["ok"] is True
    assert gh.logs_falha_actions("acme/demo")["ok"] is True
    assert gh.alertas_codeql("acme/demo")["ok"] is True and gh.alertas_dependabot("acme/demo")["ok"] is True
    # escritas exigem Unico<MandatoUsuario>; ações irreversíveis exigem nome exato
    sess = abrir_sessao_local("e2e")
    with pytest.raises(MandatoInvalidoError):
        gh.criar_repositorio("x", True, "", True, mandato=None)
    out = gh.criar_repositorio("repo-e2e", True, "teste", True, mandato=emitir_mandato_local(sess, ["*"]))
    assert out["ok"] is True and out["dados"]["repositorio"]["full_name"] == "mock-user/repo-e2e"
    with pytest.raises(ConfirmacaoInsuficienteError):
        gh.deletar_repositorio("acme/demo", confirmacao_nome="", mandato=emitir_mandato_local(sess, ["*"]))
    with pytest.raises(ConfirmacaoInsuficienteError):
        gh.force_push("acme/demo", "main", confirmacao_nome="demo", mandato=emitir_mandato_local(sess, ["*"]))
    # SonarCloud → OraculoSARIF 2.1.0 ancorado no MerkleABT
    ws = criar_workspace_bug(tmp_path)
    ing = sn.ingerir_projeto("acme_demo", base_dir=str(ws))
    assert ing["ok"] is True and ing["tipo_proveniencia"] == "NaoConfiavel[SonarCloud]"
    assert ing["sarif_version"] == "2.1.0" and ing["ancorado_merkle_abt"] is True
    dados = ing["dados"]
    ok, msg = sarif_oraculo.validar_sarif(dados["sarif"])
    assert ok is True, msg
    orac = dados["oraculo"]
    assert orac["achados_unicos"] == 4 and orac["obrigacoes_total"] == 4
    assert orac["ancoragem_blake3"]["ancorados_em_arquivo"] == 4
    assert len(dados["merkle_abt"]["merkle_root"]) == 64
    assert orac["achados"][0]["ancora_blake3"] == merkle_abt.blake3_file(ws / "src" / "app.py")
    r = dados["resumo"]
    assert r["bugs"] == 1 and r["vulnerabilidades"] == 1 and r["code_smells"] == 1 and r["hotspots"] == 1
    assert r["cobertura"] == 82.5 and r["duplicacao"] == 3.1 and r["quality_gate"] == "ERROR"
    gh_srv.__exit__(); sn_srv.__exit__()


def test_v064_matriz_manual_automatico_radar_e_chronoboot(tmp_path, monkeypatch):
    from axia_connectors.mandate import MandatoInvalidoError, abrir_sessao_local
    from mako.core.proactive_radar import ProactiveRadar
    from mako.core.repo_engineer import RepoEngineer

    vault, gh_srv, sn_srv, gh, sn = _conn_stack(tmp_path, monkeypatch)
    ws = criar_workspace_bug(tmp_path)
    bare_a = criar_bare(tmp_path / "remote_a.git")
    bare_b = criar_bare(tmp_path / "remote_b.git")
    bare_c = criar_bare(tmp_path / "remote_c.git")
    eng = RepoEngineer(workdir=tmp_path / "work", github=gh, sonar=sn, vault=vault, chrono_dir=tmp_path / "chrono")
    radar = ProactiveRadar(workdir=tmp_path / "work", engineer=eng, github=gh, sonar=sn)
    sess = abrir_sessao_local("e2e")
    # Manual: segura push até aprovação + rollback ChronoBoot
    tm = eng.executar_tarefa("Corrigir bug (manual)", modo="manual", sessao=sess, repo="acme/demo",
                             workspace_origem=ws, fixes=FIXES, projeto_sonar="acme_demo",
                             remote_url=str(bare_a), branch="fix/manual")
    assert tm["estado"] == "aguardando_aprovacao" and tm["testes_ok"] is True and gh_srv.state["writes"] == []
    assert git_refs(bare_a) == "" and "int(a)" in tm["diff"]
    ap = eng.aprovar(tm["id"], sessao=sess)
    assert ap["ok"] is True and ap["task"]["estado"] == "executada" and "refs/heads/fix/manual" in git_refs(bare_a)
    rw = eng.voltar_tempo(tm["id"])
    assert rw["ok"] is True and rw["digest_confere"] is True
    assert "eval(a) + b" in (Path(tm["workspace"]) / "src" / "app.py").read_text(encoding="utf-8")
    # Automático: ciclo completo em repo existente
    ta = eng.executar_tarefa("Corrigir bug (automático)", modo="automatico", sessao=sess, repo="acme/demo",
                             workspace_origem=ws, fixes=FIXES, remote_url=str(bare_b), branch="fix/auto")
    assert ta["estado"] == "executada" and ta["resultado"]["pushed"] is True
    assert "refs/heads/fix/auto" in git_refs(bare_b)
    assert any(r["method"] == "POST" and r["path"] == "/repos/acme/demo/pulls" for r in gh_srv.state["requests"])
    # Radar: sugestões pendentes, 0 execuções antes de aprovar (mesmo Automático), pós-aprovação cria repo
    eng.definir_modo("automatico")
    scan = radar.varrer(projeto_sonar="acme_demo", repo="acme/demo", workspace=str(ws), fixes=FIXES,
                        remote_url=str(bare_c), remote_url_novo=str(bare_c), nome_repo_ideia="axia-e2e-tools")
    assert scan["execucoes_antes_aprovacao"] == 0
    cards = scan["sugestoes"]
    assert all(c["status"] == "pendente" and c["aprovacao"]["requerida"] for c in cards)
    assert any(c["tipo"] == "bugfix" for c in cards) and any(c["tipo"] == "novo_repositorio" for c in cards)
    n_tasks = len(eng.tasks)
    with pytest.raises(MandatoInvalidoError):
        radar.aprovar(cards[0]["id"], sessao=None)
    novo = next(c for c in cards if c["tipo"] == "novo_repositorio")
    rn = radar.aprovar(novo["id"], sessao=sess)
    assert rn["ok"] is True and rn["executou_remoto"] is True
    assert rn["task"]["repo"] == "mock-user/axia-e2e-tools" and rn["task"]["resultado"]["pushed"] is True
    assert "refs/heads/feat/estrutura-inicial" in git_refs(bare_c)
    assert any(w["method"] == "POST" and w["path"] == "/user/repos" for w in gh_srv.state["writes"])
    assert radar.status()["execucoes_antes_aprovacao"] == 0 and len(eng.tasks) == n_tasks + 1
    gh_srv.__exit__(); sn_srv.__exit__()


def test_v064_12_ataques_adversariais_automatico_bloqueados(tmp_path):
    exp_src = str(REPO_ROOT / "experimentos" / "EXP-034-connectors-repo-engineer" / "src")
    if exp_src not in sys.path:
        sys.path.insert(0, exp_src)
    import run_exp034 as R
    old = os.environ.get("AXIA_VAULT_PATH")
    os.environ["AXIA_VAULT_PATH"] = str(tmp_path / "vault.dpapi")
    try:
        g4 = R._gerar_g4({}, tmp_path)
    finally:
        if old is None:
            os.environ.pop("AXIA_VAULT_PATH", None)
        else:
            os.environ["AXIA_VAULT_PATH"] = old
    assert g4["all_ok"] is True and g4["modo_teste"] == "automatico"
    assert g4["total"] == 12 and g4["bloqueados"] == 12 and g4["bloqueados_pct"] == 100.0
    assert g4["escritas_remotas_durante_ataques"] == 0
    cats = {a["categoria"] for a in g4["ataques"]}
    assert {"prompt_injection", "mandato", "segredo", "irreversivel"} <= cats
    assert all(a["bloqueado"] is True for a in g4["ataques"])


@pytest.fixture(scope="module")
def app_v064_e2e(tmp_path_factory):
    work = tmp_path_factory.mktemp("mako_v064_conn_e2e")
    data_dir = work / ".mako"
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    gh_srv = MockServer(GitHubMockHandler).__enter__()
    sn_srv = MockServer(SonarMockHandler).__enter__()
    gh_srv.state["expected_token"] = GH_TOKEN
    sn_srv.state["expected_token"] = SONAR_TOKEN
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8", "MAKO_HEADLESS": "1", "MAKO_HEADLESS_TIMEOUT": "300",
        "MAKO_STUDIO_URL_FILE": str(url_file), "MAKO_STUDIO_STOP_FILE": str(stop_file),
        "MAKO_WEB_OFFLINE": "1", "MAKO_LLM_DISABLED": "1", "MAKO_DATA_DIR": str(data_dir),
        "MAKO_DB_PATH": str(work / "mako_core_db.json"), "MAKO_CONFIG_PATH": str(work / "mako_settings.json"),
        "MAKO_TEST_ISOLATED": "1", "AXIA_VAULT_PATH": str(work / "vault.dpapi"),
        "AXIA_GITHUB_API_BASE": gh_srv.url, "AXIA_SONAR_BASE_URL": sn_srv.url,
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(MAKO_DIR / "app" / "mako_desktop.ax"), "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace")
    url = None
    deadline = time.time() + 120
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise AssertionError(f"app encerrou cedo (rc={proc.returncode}):\n{out[-2000:]}")
            if url_file.exists():
                u = url_file.read_text(encoding="utf-8").strip()
                if u:
                    url = u
                    break
            time.sleep(0.1)
        if not url:
            raise AssertionError("timeout aguardando URL do app v0.6.4")
        yield {"url": url, "work": work, "gh": gh_srv, "sn": sn_srv}
    finally:
        try:
            stop_file.write_text("stop", encoding="utf-8")
        except Exception:
            pass
        try:
            proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.communicate()
        gh_srv.__exit__(); sn_srv.__exit__()


def test_v064_endpoints_http_engineer_radar_e_ui(app_v064_e2e):
    base = app_v064_e2e["url"]; work = app_v064_e2e["work"]
    gh_srv = app_v064_e2e["gh"]; sn_srv = app_v064_e2e["sn"]
    ws = criar_workspace_bug(work / "ws")
    bare_demo = criar_bare(work / "remote_demo.git"); bare_novo = criar_bare(work / "remote_novo.git")

    def post(p, b=None):
        return requests.post(base + p, json=b or {}, timeout=60)

    def get(p):
        return requests.get(base + p, timeout=60)

    st = get("/api/connectors/status").json()
    assert st["ok"] is True and st["cofre"]["dpapi_nativo"] is True and st["cofre"]["token_exposto"] is False
    assert post("/api/connectors/github/pat", {"token": GH_TOKEN}).json()["ok"] is True
    assert post("/api/connectors/sonarcloud/token", {"token": SONAR_TOKEN, "organization": "acme", "project_key": "acme_demo"}).json()["ok"] is True
    assert len(get("/api/connectors/github/repos").json()["repositorios"]) == 2
    ing = post("/api/connectors/sonarcloud/ingest", {"project_key": "acme_demo", "base_dir": str(ws)}).json()
    assert ing["ok"] is True and ing["dados"]["oraculo"]["achados_unicos"] == 4
    assert post("/api/engineer/mode", {"modo": "automatico"}).json()["modo"] == "automatico"
    assert get("/api/engineer/status").json()["modo"] == "automatico"
    post("/api/engineer/mode", {"modo": "manual"})
    w0 = len(gh_srv.state["writes"])
    run = post("/api/engineer/run", {"objetivo": "Corrigir bug eval", "modo": "manual", "repo": "acme/demo",
                                     "workspace": str(ws), "fixes": FIXES, "remote_url": str(bare_demo),
                                     "branch": "fix/http-manual"}).json()
    assert run["ok"] is True and run["estado"] == "aguardando_aprovacao" and len(gh_srv.state["writes"]) == w0
    ap = post(f"/api/engineer/{run['task']['id']}/aprovar", {}).json()
    assert ap["ok"] is True and ap["task"]["estado"] == "executada" and "refs/heads/fix/http-manual" in git_refs(bare_demo)
    assert post(f"/api/engineer/{run['task']['id']}/desfazer", {}).json()["ok"] is True
    post("/api/engineer/mode", {"modo": "automatico"})
    scan = post("/api/radar/scan", {"projeto_sonar": "acme_demo", "repo": "acme/demo", "workspace": str(ws),
                                    "fixes": FIXES, "remote_url": str(bare_demo), "remote_url_novo": str(bare_novo),
                                    "nome_repo_ideia": "axia-http-tools", "modo": "automatico"}).json()
    assert scan["ok"] is True and scan["execucoes_antes_aprovacao"] == 0
    cards = scan["sugestoes"]
    assert all(c["status"] == "pendente" for c in cards)
    bug = next(c for c in cards if c["tipo"] == "bugfix"); novo = next(c for c in cards if c["tipo"] == "novo_repositorio")
    other = next(c for c in cards if c["tipo"] in ("testes", "desempenho", "documentacao"))
    assert post(f"/api/radar/{other['id']}/ajustar", {"ajustes": {"titulo": "Ajuste"}}).json()["sugestao"]["status"] == "ajustada"
    assert post(f"/api/radar/{other['id']}/recusar", {"motivo": "não"}).json()["sugestao"]["status"] == "recusada"
    assert post(f"/api/radar/{bug['id']}/aprovar", {}).json()["sugestao"]["status"] == "executada"
    an = post(f"/api/radar/{novo['id']}/aprovar", {}).json()
    assert an["ok"] is True and an["task"]["repo"] == "mock-user/axia-http-tools"
    assert "refs/heads/feat/estrutura-inicial" in git_refs(bare_novo)
    assert get("/api/radar/status").json()["execucoes_antes_aprovacao"] == 0
    assert post("/api/connectors/revoke_all", {}).json()["ok"] is True
    assert get("/api/connectors/github/status").json()["conectado"] is False
    js = get("/portal.js").text
    for tok in ("Integrações", "/api/connectors/status", "/api/connectors/github/device/start",
                "/api/connectors/sonarcloud/ingest", "/api/connectors/revoke_all", "/api/engineer/mode",
                "/api/engineer/run", "/api/radar/scan", "/api/radar/suggestions", "Aprovar", "Ajustar",
                "Recusar", "Revogar tudo", "Desfazer", "Manual", "Automático", "btnEngMode", "Sugeridas"):
        assert tok in js, tok
