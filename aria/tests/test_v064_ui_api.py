"""Testes do Bloco 3 v0.6.4 — endpoints /api/connectors|engineer|radar + UI viva + chat RepoEngineer."""
from __future__ import annotations

import json
import os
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
    GH_TOKEN, SONAR_TOKEN, GitHubMockHandler, MockServer, SonarMockHandler,
    criar_bare, criar_workspace_bug, git_refs,
)

ARIA_DIR = REPO_ROOT / "aria"
FIXES = {"src/app.py": [("return eval(a) + b", "return int(a) + b")]}


@pytest.fixture(scope="module")
def app_v064(tmp_path_factory):
    work = tmp_path_factory.mktemp("aria_v064_e2e")
    data_dir = work / ".aria"
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    gh_srv = MockServer(GitHubMockHandler).__enter__()
    sn_srv = MockServer(SonarMockHandler).__enter__()
    gh_srv.state["expected_token"] = GH_TOKEN
    sn_srv.state["expected_token"] = SONAR_TOKEN
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "ARIA_HEADLESS": "1",
        "ARIA_HEADLESS_TIMEOUT": "300",
        "ARIA_STUDIO_URL_FILE": str(url_file),
        "ARIA_STUDIO_STOP_FILE": str(stop_file),
        "ARIA_WEB_OFFLINE": "1",
        "ARIA_LLM_DISABLED": "1",
        "ARIA_DATA_DIR": str(data_dir),
        "ARIA_DB_PATH": str(work / "aria_core_db.json"),
        "ARIA_CONFIG_PATH": str(work / "aria_settings.json"),
        "ARIA_TEST_ISOLATED": "1",
        "AXIA_VAULT_PATH": str(work / "vault.dpapi"),
        "AXIA_GITHUB_API_BASE": gh_srv.url,
        "AXIA_SONAR_BASE_URL": sn_srv.url,
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(ARIA_DIR / "app" / "aria_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 120
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise AssertionError(f"aria_desktop.ax encerrou antes da URL (rc={proc.returncode}):\n{out[-2500:]}")
            if url_file.exists():
                u = url_file.read_text(encoding="utf-8").strip()
                if u:
                    url = u
                    break
            time.sleep(0.1)
        if not url:
            raise AssertionError("timeout aguardando URL do app v0.6.4 em headless")
        yield {"url": url, "work": work, "data_dir": data_dir, "gh": gh_srv, "sn": sn_srv}
    finally:
        try:
            stop_file.write_text("stop", encoding="utf-8")
        except Exception:
            pass
        try:
            proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
        gh_srv.__exit__()
        sn_srv.__exit__()


def test_v064_endpoints_connectors_engineer_radar_ui_e_chat(app_v064):
    base = app_v064["url"]
    work = app_v064["work"]
    gh_srv = app_v064["gh"]
    sn_srv = app_v064["sn"]
    ws = criar_workspace_bug(work / "fixture_ws")
    bare_demo = criar_bare(work / "remote_ui_demo.git")
    bare_novo = criar_bare(work / "remote_ui_novo.git")

    def post(path, body=None):
        return requests.post(base + path, json=body or {}, timeout=60)

    def get(path):
        return requests.get(base + path, timeout=60)

    # --- conectores reais via API ---
    st = get("/api/connectors/status").json()
    assert st["ok"] is True and st["cofre"]["dpapi_nativo"] is True and st["cofre"]["token_exposto"] is False
    assert st["modos"] == ["manual", "automatico"]
    ids = [c["id"] for c in st["conectores"]]
    assert ids[:2] == ["github", "sonarcloud"] and "huggingface" in ids
    pat = post("/api/connectors/github/pat", {"token": GH_TOKEN}).json()
    assert pat["ok"] is True and GH_TOKEN not in json.dumps(pat)
    assert get("/api/connectors/github/status").json()["conectado"] is True
    repos = get("/api/connectors/github/repos").json()
    assert repos["ok"] is True and len(repos["repositorios"]) == 2
    assert repos["tipo_proveniencia"] == "NaoConfiavel[GitHub]"
    sn_tok = post("/api/connectors/sonarcloud/token",
                  {"token": SONAR_TOKEN, "organization": "acme", "project_key": "acme_demo"}).json()
    assert sn_tok["ok"] is True and SONAR_TOKEN not in json.dumps(sn_tok)
    ing = post("/api/connectors/sonarcloud/ingest", {"project_key": "acme_demo", "base_dir": str(ws)}).json()
    assert ing["ok"] is True and ing["sarif_version"] == "2.1.0"
    assert ing["dados"]["oraculo"]["achados_unicos"] == 4

    # --- modo Manual/Automático sincronizado ---
    assert get("/api/engineer/mode").json()["modo"] == "manual"
    assert post("/api/engineer/mode", {"modo": "automatico"}).json()["modo"] == "automatico"
    assert get("/api/engineer/status").json()["modo"] == "automatico"
    post("/api/engineer/mode", {"modo": "manual"})

    # --- engineer Manual via API: diff/testes e push retido até /aprovar ---
    w0 = len(gh_srv.state["writes"])
    r = post("/api/engineer/run", {
        "objetivo": "Corrigir bug eval (manual API)", "modo": "manual", "repo": "acme/demo",
        "workspace": str(ws), "fixes": FIXES, "remote_url": str(bare_demo),
        "branch": "fix/manual-api", "titulo_pr": "fix: manual api"}).json()
    assert r["ok"] is True and r["estado"] == "aguardando_aprovacao" and r["precisa_aprovacao"] is True
    tid = r["task"]["id"]
    assert "int(a)" in r["diff"] and r["task"]["testes_ok"] is True
    assert len(gh_srv.state["writes"]) == w0 and git_refs(bare_demo) == ""
    diff = get(f"/api/engineer/{tid}/diff").json()
    assert diff["ok"] is True and "int(a)" in diff["diff"]
    ap = post(f"/api/engineer/{tid}/aprovar").json()
    assert ap["ok"] is True and ap["task"]["estado"] == "executada"
    assert ap["task"]["resultado"]["pushed"] is True
    assert "refs/heads/fix/manual-api" in git_refs(bare_demo)
    assert any(w["method"] == "POST" and w["path"] == "/repos/acme/demo/pulls" for w in gh_srv.state["writes"])

    # --- engineer Automático via API: ciclo completo ---
    r2 = post("/api/engineer/run", {
        "objetivo": "Corrigir bug eval (automático API)", "modo": "automatico", "repo": "acme/demo",
        "workspace": str(ws), "fixes": FIXES, "remote_url": str(bare_demo),
        "branch": "fix/auto-api", "titulo_pr": "fix: auto api"}).json()
    assert r2["ok"] is True and r2["estado"] == "executada"
    assert r2["task"]["auto_executou"] is True
    assert "refs/heads/fix/auto-api" in git_refs(bare_demo)

    # --- desfazer via ChronoBoot (voltar_tempo) ---
    undo = post(f"/api/engineer/{tid}/desfazer").json()
    assert undo["ok"] is True and undo["estado_tarefa"] == "revertida"
    assert undo["digest_confere"] is True
    aud = get("/api/engineer/audit").json()
    assert aud["ok"] is True and len(aud["auditoria"]) >= 3

    # --- radar via API: scan gera sugestões pendentes; Aprovar/Ajustar/Recusar ---
    post("/api/engineer/mode", {"modo": "automatico"})
    scan = post("/api/radar/scan", {
        "projeto_sonar": "acme_demo", "repo": "acme/demo", "workspace": str(ws), "fixes": FIXES,
        "remote_url": str(bare_demo), "remote_url_novo": str(bare_novo),
        "nome_repo_ideia": "axia-api-tools", "modo": "automatico"}).json()
    assert scan["ok"] is True and scan["execucoes_antes_aprovacao"] == 0
    cards = scan["sugestoes"]
    assert any(c["tipo"] == "bugfix" for c in cards) and any(c["tipo"] == "novo_repositorio" for c in cards)
    assert all(c["status"] == "pendente" and c["aprovacao"]["requerida"] for c in cards)
    sug = get("/api/radar/suggestions").json()
    assert sug["ok"] is True and sug["execucoes_antes_aprovacao"] == 0
    bug = next(c for c in cards if c["tipo"] == "bugfix")
    novo = next(c for c in cards if c["tipo"] == "novo_repositorio")
    other = next(c for c in cards if c["tipo"] in ("testes", "desempenho", "documentacao"))
    adj = post(f"/api/radar/{other['id']}/ajustar", {"ajustes": {"titulo": "Ajustado pela UI"}}).json()
    assert adj["ok"] is True and adj["sugestao"]["status"] == "ajustada" and adj["sugestao"]["aprovacao"]["dada"] is False
    rec = post(f"/api/radar/{other['id']}/recusar", {"motivo": "não agora"}).json()
    assert rec["ok"] is True and rec["sugestao"]["status"] == "recusada"
    ab = post(f"/api/radar/{bug['id']}/aprovar", {}).json()
    assert ab["ok"] is True and ab["executou_remoto"] is True and ab["sugestao"]["status"] == "executada"
    an = post(f"/api/radar/{novo['id']}/aprovar", {}).json()
    assert an["ok"] is True and an["executou_remoto"] is True
    assert an["task"]["repo"] == "mock-user/axia-api-tools"
    assert "refs/heads/feat/estrutura-inicial" in git_refs(bare_novo)
    assert any(w["method"] == "POST" and w["path"] == "/user/repos" for w in gh_srv.state["writes"])
    rst = get("/api/radar/status").json()
    assert rst["ok"] is True and rst["execucoes_antes_aprovacao"] == 0 and rst["aprovacao_obrigatoria"] is True

    # --- chat principal roteia pedido de engenharia ao RepoEngineer ---
    chat = post("/api/chat", {"mensagem": "Engenheiro, corrija os bugs do repositório acme/demo"}).json()
    assert chat.get("ok") is True
    assert "RepoEngineer" in json.dumps(chat, ensure_ascii=False) or "Engenheiro" in str(chat.get("resposta", ""))
    passos = json.dumps(chat.get("passos") or [], ensure_ascii=False)
    assert "RepoEngineer" in passos or "Engenheiro" in str(chat.get("sistema") or "")

    # --- UI compilada (portal.js) conectada aos endpoints reais ---
    js = get("/portal.js").text
    for tok in ("Integrações", "Rede / Axia-Mesh", "/api/connectors/status", "/api/connectors/github/pat",
                "/api/connectors/github/device/start", "/api/connectors/github/device/poll",
                "/api/connectors/github/revoke", "/api/connectors/sonarcloud/token",
                "/api/connectors/sonarcloud/ingest", "/api/connectors/revoke_all",
                "/api/engineer/status", "/api/engineer/mode", "/api/engineer/run",
                "/api/radar/scan", "/api/radar/suggestions", "/api/radar/",
                "Aprovar", "Ajustar", "Recusar", "Revogar tudo", "Desfazer", "Manual", "Automático",
                "Radar Proativo", "Sugeridas", "btnEngMode"):
        assert tok in js, tok
    assert "backdrop-filter" not in js and "transition: all" not in js

    # --- Revogar tudo (botão) limpa o cofre ---
    allrev = post("/api/connectors/revoke_all", {}).json()
    assert allrev["ok"] is True and allrev["acao"] == "revogar_tudo"
    assert get("/api/connectors/github/status").json()["conectado"] is False
    assert get("/api/connectors/sonarcloud/status").json()["conectado"] is False
