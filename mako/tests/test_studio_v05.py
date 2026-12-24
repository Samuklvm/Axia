"""v0.5.0-alpha — suíte completa Bloco 3: isolamento do DB, Orquestrador de Threads,
Mako Duet (HITL + rotinas + Camada 3), persistência das 7 abas (wallpaper/Axia-Mesh)
e inspeção estática do HTML/CSS/JS compilado (Design System Preto Obsidiana + Ciano Suave).

Cobre ponta a ponta:
- banco real intocado: pytest roda com MAKO_DATA_DIR/MAKO_DB_PATH/MAKO_CONFIG_PATH em tmp_path;
- CRUD de threads com `via_orchestrator=True` (papel orchestrator) e checklist/PRs/contexto;
- fluxo HITL `pendente → aprovado` e `pendente → recusado`, delegar camadas 1/2/3;
- rotinas agendadas: criar, atualizar, toggle e persistência;
- recusa automática da Camada 3 (bancos/finanças, Segredo<T>, telefone/SMS) sem criar tarefa;
- 7 abas de configurações persistidas em mako_settings.json, upload/remoção de wallpaper
  (data URL), troca de máquina alvo Axia-Mesh, conta Google/local e privacidade;
- HTML/CSS/JS compilados a partir de mako_studio_reference.html (ipsis litteris): 0 `transition: all`,
  0 blur/gradiente, tokens exatos (#141413 / #0F0F0E / #6CB8C6), popovers fixed, rodapé visível,
  flyout lateral de raciocínio, mini-previews, Orquestrador de Threads, Mako Duet e 7 abas de
  Configurações conectados ao backend real v0.5.0-alpha.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
MAKO_DIR = REPO_ROOT / "mako"
STUDIO_AX = MAKO_DIR / "ui" / "mako_studio.ax"

# PNG 1x1 válido (data URL mínima para o teste real de upload de wallpaper)
PNG_1X1_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
PNG_1X1_DATA_URL = "data:image/png;base64," + PNG_1X1_B64


# ---------------------------------------------------------------------------
# 1) Isolamento do banco real e saneamento de mocks
# ---------------------------------------------------------------------------
def test_banco_real_isolado_em_tmp_path_e_resolver_dados():
    """A fixture autouse redireciona MAKO_* para tmp_path e nunca toca `.mako/` real."""
    from axia_lang.stdlib import sistema as sis

    data_dir = os.environ.get("MAKO_DATA_DIR", "")
    db_path = os.environ.get("MAKO_DB_PATH", "")
    cfg_path = os.environ.get("MAKO_CONFIG_PATH", "")
    assert data_dir and db_path and cfg_path, "fixture autouse de isolamento ausente"
    assert os.environ.get("MAKO_TEST_ISOLATED") == "1"
    tmp_root = Path(data_dir).resolve()
    real_root = (REPO_ROOT / ".mako").resolve()
    assert real_root not in tmp_root.parents and tmp_root != real_root
    assert Path(db_path).resolve().name == "mako_core_db.json"
    assert Path(cfg_path).resolve().name == "mako_settings.json"

    # workdir dentro do repo + MAKO_* definidos => dados redirecionados para fora do repo
    p_data = sis.resolver_dados(".mako/desktop/mako_core_db.json", workdir=REPO_ROOT, para_escrita=True)
    p_cfg = sis.resolver_dados("mako_settings.json", workdir=REPO_ROOT, para_escrita=True)
    p_db = sis.resolver_dados(".mako/desktop/mako_core_db.json", workdir=REPO_ROOT)
    assert Path(p_data).resolve() == Path(db_path).resolve()
    assert Path(p_db).resolve() == Path(db_path).resolve()
    assert Path(p_cfg).resolve() == Path(cfg_path).resolve()
    for p in (p_data, p_cfg, p_db):
        assert real_root not in Path(p).resolve().parents

    # workdir temporário explícito fora do repo continua usando o próprio workdir
    fora = Path(os.environ["TEMP"]) / "mako_v05_workdir_externo_teste"
    p_fora = sis.resolver_dados(".mako/desktop/turnos.bin", workdir=fora, para_escrita=True)
    assert Path(p_fora).resolve() == (fora / ".mako" / "desktop" / "turnos.bin").resolve()

    # escrita real via conector acontece no DB isolado, não no repo
    alvo = sis.resolver_dados(".mako/desktop/mako_core_db.json", workdir=REPO_ROOT, para_escrita=True)
    assert alvo.resolve() == Path(db_path).resolve()
    alvo.write_text('{"probe":"v05"}', encoding="utf-8")
    assert Path(db_path).exists()
    assert not (real_root / "desktop" / "mako_core_db.json").exists() or (
        json.loads((real_root / "desktop" / "mako_core_db.json").read_text(encoding="utf-8")).get("probe") != "v05"
    )
    lido = sis.resolver_dados(".mako/desktop/mako_core_db.json", workdir=REPO_ROOT)
    assert json.loads(lido.read_text(encoding="utf-8")).get("probe") == "v05"
    # limpa o probe para o app começar do seed limpo
    Path(db_path).unlink(missing_ok=True)


def test_isolamento_scripts_runner_e_saneamento_de_mocks(tmp_path, monkeypatch):
    """run_all_tests.py injeta as 3 variáveis por arquivo; saneamento remove mocks e preserva reais."""
    runner = (REPO_ROOT / "scripts" / "run_all_tests.py").read_text(encoding="utf-8")
    for tok in ("MAKO_DATA_DIR", "MAKO_DB_PATH", "MAKO_CONFIG_PATH", "MAKO_TEST_ISOLATED",
                "mako_test_iso_", "shutil.rmtree(iso_root"):
        assert tok in runner, tok
    for conf in (REPO_ROOT / "conftest.py", REPO_ROOT / "mako" / "tests" / "conftest.py"):
        txt = conf.read_text(encoding="utf-8")
        assert "autouse=True" in txt and "tmp_path" in txt
        for tok in ("MAKO_DATA_DIR", "MAKO_DB_PATH", "MAKO_CONFIG_PATH"):
            assert tok in txt, (conf.name, tok)

    # saneamento em banco sintético: remove sessões mock (Resposta limpa / Cafeteria Aurora)
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime

    iso = tmp_path / "san"
    sdir = iso / ".mako" / "desktop" / "sessoes"
    sdir.mkdir(parents=True)
    (sdir / "index.jsonl").write_text("\n".join([
        json.dumps({"id": "s_mock1", "titulo": "mock", "dia": "2026-12-19"}),
        json.dumps({"id": "s_real", "titulo": "Conversa real", "dia": "2026-12-19"}),
        json.dumps({"id": "s_mock2", "titulo": "landing", "dia": "2026-12-19"}),
    ]), encoding="utf-8")
    (sdir / "ativa.txt").write_text("s_mock1", encoding="utf-8")
    (sdir / "m_s_mock1.jsonl").write_text(
        json.dumps({"id": "u", "papel": "usuario", "conteudo": "oi"}, ensure_ascii=False) + "\n" +
        json.dumps({"id": "a", "papel": "mako", "conteudo": "Resposta limpa e completa."}, ensure_ascii=False),
        encoding="utf-8")
    (sdir / "m_s_real.jsonl").write_text(
        json.dumps({"id": "u", "papel": "usuario", "conteudo": "conversa real"}, ensure_ascii=False) + "\n" +
        json.dumps({"id": "a", "papel": "mako", "conteudo": "resposta real"}, ensure_ascii=False),
        encoding="utf-8")
    (sdir / "m_s_mock2.jsonl").write_text(
        json.dumps({"id": "u", "papel": "usuario", "conteudo": "crie landing"}, ensure_ascii=False) + "\n" +
        json.dumps({"id": "a", "papel": "mako", "conteudo": "```html\n<h1>Cafeteria Aurora</h1>\n```"}, ensure_ascii=False),
        encoding="utf-8")
    (iso / "mako_settings.json").write_text("{}", encoding="utf-8")
    (iso / "mako_core_db.json").write_text("{}", encoding="utf-8")
    # aponta o isolamento para o workdir sintético deste teste
    monkeypatch.setenv("MAKO_DATA_DIR", str(iso / ".mako"))
    monkeypatch.setenv("MAKO_DB_PATH", str(iso / "mako_core_db.json"))
    monkeypatch.setenv("MAKO_CONFIG_PATH", str(iso / "mako_settings.json"))

    prog = parse_file(MAKO_DIR / "core" / "agente_mako.ax")
    rt = Runtime(prog, workdir=REPO_ROOT)
    try:
        for c in prog.consts:
            rt.scopes[0][c.name] = rt.eval_expr(c.value)
        n = rt.call_ax_handler("sanear_sessoes_mock", [], {})
        assert n == 2
        ids = [json.loads(l)["id"] for l in (sdir / "index.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        assert ids == ["s_real"]
        assert (sdir / "ativa.txt").read_text(encoding="utf-8").strip() == "s_real"
        assert sorted(p.name for p in sdir.glob("m_*.jsonl")) == ["m_s_real.jsonl"]
        assert "conversa real" in (sdir / "m_s_real.jsonl").read_text(encoding="utf-8")

        # sanear_sessoes_mock é chamado na inicialização das sessões
        agente = (MAKO_DIR / "core" / "agente_mako.ax").read_text(encoding="utf-8")
        assert "sanear_sessoes_mock()" in agente
        ini = agente[agente.index("fn inicializar_sessoes"):]
        ini = ini[: ini.index("\nfn ")]
        assert "sanear_sessoes_mock()" in ini
    finally:
        rt.close()


# ---------------------------------------------------------------------------
# Fixture: app headless real (Portal-DBSP + rotas .ax v0.5) em workdir isolado
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def app_v05(tmp_path_factory):
    work = tmp_path_factory.mktemp("mako_v05_app")
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "MAKO_HEADLESS": "1",
        "MAKO_STUDIO_URL_FILE": str(url_file),
        "MAKO_STUDIO_STOP_FILE": str(stop_file),
        "MAKO_WEB_OFFLINE": "1",
        "MAKO_LLM_DISABLED": "1",
        "MAKO_DATA_DIR": str(work / ".mako"),
        "MAKO_DB_PATH": str(work / "mako_core_db.json"),
        "MAKO_CONFIG_PATH": str(work / "mako_settings.json"),
        "MAKO_TEST_ISOLATED": "1",
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(MAKO_DIR / "app" / "mako_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 60
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise AssertionError(f"mako_desktop.ax encerrou antes da URL (rc={proc.returncode}):\n{out[-2500:]}")
            if url_file.exists():
                u = url_file.read_text(encoding="utf-8").strip()
                if u:
                    url = u
                    break
            time.sleep(0.1)
        if not url:
            raise AssertionError("timeout aguardando URL do app v0.5 em headless")
        yield {"url": url, "work": work, "proc": proc}
    finally:
        try:
            stop_file.write_text("stop", encoding="utf-8")
        except Exception:
            pass
        try:
            proc.communicate(timeout=25)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()


def _get(base, path):
    r = requests.get(base + path, timeout=20)
    return r


def _post(base, path, payload=None):
    r = requests.post(base + path, json=payload if payload is not None else {}, timeout=30)
    return r


def _patch(base, path, payload=None):
    r = requests.patch(base + path, json=payload if payload is not None else {}, timeout=30)
    return r


# ---------------------------------------------------------------------------
# 2) Orquestrador de Threads (Sub-Makos): CRUD + via_orchestrator=True
# ---------------------------------------------------------------------------
def test_threads_crud_mensagens_via_orchestrator_checklist_e_contexto(app_v05):
    base = app_v05["url"]

    # projetos: Projeto Axia com contagens por status
    projs = _get(base, "/api/projects").json()
    assert projs["ok"] is True and projs["total"] >= 1
    axia = next(p for p in projs["projects"] if p["id"] == "proj_axia")
    assert axia["nome"] == "Projeto Axia" and int(axia["threads_total"]) >= 4
    assert int(axia["needs_you"]) >= 1

    # threads independentes com status needs_you / active / pinned / resolved
    lst = _get(base, "/api/projects/proj_axia/threads").json()
    assert lst["ok"] is True and len(lst["threads"]) >= 4
    statuses = {t["status"] for t in lst["threads"]}
    assert {"needs_you", "active", "pinned", "resolved"}.issubset(statuses)
    th1 = next(t for t in lst["threads"] if t["id"] == "th_001")
    assert th1["titulo"] == "Revisar conversão HF → Axia Engine"
    assert th1["branch"] == "feat/axia-engine-hf"
    assert int(th1["pr_aberto"]) == 1 and len(th1["prs"]) == 1 and th1["prs"][0]["numero"] == 26
    assert th1["checklist"] and th1["issue_refs"] == [58, 25, 26]

    # criar nova thread (Sub-Mako): checklist padrão, branch feat/..., status active
    cri = _post(base, "/api/projects/proj_axia/threads", {"titulo": "Sub-Mako UI v0.5", "resumo": "Revisar flyout"}).json()
    assert cri["ok"] is True
    nova = cri["thread"]
    assert nova["id"].startswith("th_") and nova["status"] == "active"
    assert nova["branch"].startswith("feat/") and len(nova["checklist"]) == 2
    assert any(t["id"] == nova["id"] for t in cri["threads"])
    tid = nova["id"]

    # sem título -> erro honesto
    err = _post(base, "/api/projects/proj_axia/threads", {"titulo": ""}).json()
    assert err["ok"] is False and "obrigat" in err["erro"].lower()

    # mensagem direta do usuário -> papel user
    m1 = _post(base, f"/api/threads/{tid}/messages", {"conteudo": "Revisar o flyout de níveis", "via_orchestrator": False}).json()
    assert m1["ok"] is True and m1["mensagem"]["papel"] == "user"
    assert m1["mensagem"]["de"] == "user" and m1["mensagem"]["para"] == "orchestrator"
    assert m1["via_orchestrator"] is False

    # via_orchestrator=True -> papel orchestrator (de orchestrator / para sub_mako)
    m2 = _post(base, f"/api/threads/{tid}/messages", {"conteudo": "Sub-Mako UI: validar flyout e devolver PR.", "via_orchestrator": True}).json()
    assert m2["ok"] is True and m2["via_orchestrator"] is True
    assert m2["mensagem"]["papel"] == "orchestrator"
    assert m2["mensagem"]["de"] == "orchestrator" and m2["mensagem"]["para"] == "sub_mako"

    # papel sub_mako explícito
    m3 = _post(base, f"/api/threads/{tid}/messages", {"conteudo": "Flyout validado; aguardo aprovação.", "papel": "sub_mako"}).json()
    assert m3["ok"] is True and m3["mensagem"]["papel"] == "sub_mako"
    assert m3["mensagem"]["de"] == "sub_mako" and m3["mensagem"]["para"] == "orchestrator"

    # listagem de mensagens da thread
    msgs = _get(base, f"/api/threads/{tid}/messages").json()
    assert msgs["ok"] is True and msgs["thread"]["id"] == tid
    assert [m["papel"] for m in msgs["mensagens"]] == ["user", "orchestrator", "sub_mako"]
    assert msgs["mensagens"][1]["via_orchestrator"] is True

    # conteúdo obrigatório
    bad = _post(base, f"/api/threads/{tid}/messages", {"conteudo": ""}).json()
    assert bad["ok"] is False

    # PATCH: fixar -> pinned; aprovar etapa -> concluido; PR/merges; resolver -> resolved; reabrir -> active
    ck_id = msgs["thread"]["checklist"][0]["id"]
    up = _patch(base, f"/api/threads/{tid}", {"acao": "fixar", "pr_aberto": 1, "merges": 2}).json()
    assert up["ok"] is True and up["thread"]["status"] == "pinned"
    assert int(up["thread"]["pr_aberto"]) == 1 and int(up["thread"]["merges"]) == 2
    ck = _patch(base, f"/api/threads/{tid}", {"acao": "aprovar_etapa", "etapa_id": ck_id}).json()
    assert ck["ok"] is True and ck["thread"]["checklist"][0]["status"] == "concluido"
    rsv = _patch(base, f"/api/threads/{tid}", {"acao": "resolver"}).json()
    assert rsv["thread"]["status"] == "resolved"
    reab = _patch(base, f"/api/threads/{tid}", {"acao": "reabrir"}).json()
    assert reab["thread"]["status"] == "active"
    assert any(t["id"] == tid for t in reab["threads"])

    # thread inexistente -> erro
    assert _get(base, "/api/threads/th_nao_existe/messages").json()["ok"] is False
    assert _patch(base, "/api/threads/th_nao_existe", {"acao": "fixar"}).json()["ok"] is False

    # contexto do projeto: instruções, arquivos fixados, pastas, armazenamento
    ctx = _get(base, "/api/projects/proj_axia/context").json()
    assert ctx["ok"] is True
    assert "100% .ax" in ctx["instrucoes"] and "6CB8C6" in ctx["instrucoes"]
    assert isinstance(ctx["pastas"], list) and "mako/ui" in ctx["pastas"] and "mako/core" in ctx["pastas"]
    assert isinstance(ctx["fixados"], list) and len(ctx["fixados"]) >= 3
    assert any(f["nome"] == "mako_studio.ax" for f in ctx["fixados"])
    assert isinstance(ctx["arquivos"], list) and len(ctx["arquivos"]) >= 8
    assert float(ctx["armazenamento_mb"]) > 0 and int(ctx["threads_total"]) >= 5


# ---------------------------------------------------------------------------
# 3) Mako Duet — HITL pendente -> aprovado/recusado, camadas 1/2/3
# ---------------------------------------------------------------------------
def test_duet_feed_hitl_pendente_aprovado_recusado_e_camadas(app_v05):
    base = app_v05["url"]

    feed0 = _get(base, "/api/duet/feed").json()
    assert feed0["ok"] is True
    assert isinstance(feed0["feed"], list) and isinstance(feed0["approvals"], list)
    assert isinstance(feed0["tasks"], list) and isinstance(feed0["routines"], list)
    assert feed0["account"]["nome"] == "Samuel"
    appr1 = next(a for a in feed0["approvals"] if a["id"] == "appr_01")
    assert appr1["status"] == "pendente" and appr1["camada"] == 2
    assert "git push" in appr1["comando"]

    # aprovação seed pendente -> aprovado (tarefa associada concluída)
    ap = _post(base, "/api/duet/approvals/appr_01/approve").json()
    assert ap["ok"] is True and ap["status"] == "aprovado"
    assert ap["aprovacao"]["status"] == "aprovado" and ap["aprovacao"]["decidido_em"]
    assert "Aprovação concedida" in ap["feed_item"]["titulo"]
    # não pode decidir duas vezes
    again = _post(base, "/api/duet/approvals/appr_01/approve").json()
    assert again["ok"] is False and "já decidida" in again["erro"]

    # Camada 2: delegar git push -> cria aprovação pendente + tarefa aguardando_aprovacao
    d2 = _post(base, "/api/duet/delegate", {"instrucao": "git push origin feat/ui-v05 && abrir PR"}).json()
    assert d2["ok"] is True and d2["camada"] == 2
    aid = d2["approval_id"]; task_id = d2["task_id"]
    assert d2["aprovacao"]["status"] == "pendente" and d2["aprovacao"]["camada"] == 2
    assert d2["task"]["status"] == "aguardando_aprovacao"
    feed1 = _get(base, "/api/duet/feed").json()
    assert any(a["id"] == aid and a["status"] == "pendente" for a in feed1["approvals"])
    pend_antes = feed1["summary"]["aprovacoes_pendentes"]
    assert pend_antes >= 1

    # aprovar a nova aprovação -> tarefa concluida/progresso 100
    ap2 = _post(base, f"/api/duet/approvals/{aid}/approve").json()
    assert ap2["ok"] is True and ap2["status"] == "aprovado"
    feed2 = _get(base, "/api/duet/feed").json()
    t_ap = next(t for t in feed2["tasks"] if t["id"] == task_id)
    assert t_ap["status"] == "concluida" and int(t_ap["progresso"]) == 100
    assert feed2["summary"]["aprovacoes_pendentes"] == pend_antes - 1
    assert feed2["summary"]["aprovacoes_aprovadas"] >= 2

    # Camada 2: delegar "apagar" -> pendente; recusar -> recusado (nada executa)
    d2b = _post(base, "/api/duet/delegate", {"instrucao": "apagar arquivos temporários .cache_models/tmp.bin"}).json()
    assert d2b["ok"] is True and d2b["camada"] == 2
    aid2 = d2b["approval_id"]; tid2 = d2b["task_id"]
    rj = _post(base, f"/api/duet/approvals/{aid2}/reject").json()
    assert rj["ok"] is True and rj["status"] == "recusado"
    assert "recusado" in rj["aprovacao"]["motivo"].lower()
    assert "Ação recusada" in rj["feed_item"]["titulo"]
    feed3 = _get(base, "/api/duet/feed").json()
    t_rj = next(t for t in feed3["tasks"] if t["id"] == tid2)
    assert t_rj["status"] == "recusada" and "nenhuma ação executada" in t_rj["atividade"]
    assert feed3["summary"]["aprovacoes_recusadas"] >= 1

    # Camada 1: delegar leitura/resumo -> tarefa em segundo plano, sem aprovação
    n_appr = len(feed3["approvals"]); n_task = len(feed3["tasks"])
    d1 = _post(base, "/api/duet/delegate", {"instrucao": "ler logs do repositório e resumir os PRs abertos"}).json()
    assert d1["ok"] is True and d1["camada"] == 1
    assert d1["task"]["status"] == "em_segundo_plano" and int(d1["task"]["progresso"]) == 15
    feed4 = _get(base, "/api/duet/feed").json()
    assert len(feed4["approvals"]) == n_appr  # camada 1 não cria aprovação
    assert len(feed4["tasks"]) == n_task + 1
    assert any(t["id"] == d1["task_id"] for t in feed4["tasks"])

    # Segurança: matriz de 3 camadas + flags persistidas
    sec = _get(base, "/api/duet/security").json()
    assert sec["ok"] is True and len(sec["camadas"]) == 3
    nums = [c["numero"] for c in sec["camadas"]]
    assert nums == [1, 2, 3]
    c3 = sec["camadas"][2]
    assert c3["status"] == "bloqueado" and len(c3["itens"]) >= 3
    c2_texts = " ".join(i["texto"] for i in sec["camadas"][1]["itens"]).lower()
    assert "git push" in c2_texts and "apagar" in c2_texts and "fora do sandbox" in c2_texts
    c3_texts = " ".join(i["texto"] for i in sec["camadas"][2]["itens"]).lower()
    assert "financeir" in c3_texts and "segredo" in c3_texts and "sms" in c3_texts
    assert sec["taintguard"] is True and sec["segredo_t"] is True
    assert "MLS-Diode-QUIC" in sec["sandbox"]


def test_duet_camada3_recusa_automatica_sem_tarefa_nem_aprovacao(app_v05):
    base = app_v05["url"]
    antes = _get(base, "/api/duet/feed").json()
    n_tasks, n_appr, n_blk = len(antes["tasks"]), len(antes["approvals"]), antes["summary"]["bloqueios_camada3"]

    for instrucao in (
        "fazer transferência bancária via PIX de R$ 500",
        "ler o token de acesso e a senha do usuário",
        "enviar SMS e ligar para o cliente agora",
    ):
        r = _post(base, "/api/duet/delegate", {"instrucao": instrucao}).json()
        assert r["ok"] is False and r["bloqueado"] is True and r["camada"] == 3, instrucao
        assert "Camada 3" in r["erro"] and "TaintGuard" in r["erro"] and "Segredo<T>" in r["erro"]
        assert "task" not in r and "aprovacao" not in r
        assert r["feed_item"]["tipo"] == "blocked" and r["feed_item"]["bloqueado"] is True

    depois = _get(base, "/api/duet/feed").json()
    assert len(depois["tasks"]) == n_tasks, "Camada 3 não pode criar tarefa"
    assert len(depois["approvals"]) == n_appr, "Camada 3 não pode criar aprovação"
    assert depois["summary"]["bloqueios_camada3"] == n_blk + 3
    blocked = [f for f in depois["feed"] if f["tipo"] == "blocked"]
    assert len(blocked) >= n_blk + 3
    assert all("Camada 3" in f["titulo"] for f in blocked[-3:])
    # instrução vazia -> erro de validação
    vazio = _post(base, "/api/duet/delegate", {"instrucao": ""}).json()
    assert vazio["ok"] is False and "obrigat" in vazio["erro"].lower()


# ---------------------------------------------------------------------------
# 4) Rotinas Agendadas: criar, atualizar, toggle e persistência
# ---------------------------------------------------------------------------
def test_duet_rotinas_criar_toggle_patch_e_persistencia(app_v05):
    base = app_v05["url"]
    r0 = _get(base, "/api/duet/routines").json()
    assert r0["ok"] is True and len(r0["routines"]) >= 4
    seed = {r["id"]: r for r in r0["routines"]}
    assert seed["rot_01"]["habilitada"] is True and seed["rot_03"]["habilitada"] is False

    # criar rotina persistida
    cr = _post(base, "/api/duet/routines", {
        "nome": "Revisão semanal de PRs", "descricao": "Checar threads e aprovações pendentes", "intervalo_min": 120,
    }).json()
    assert cr["ok"] is True
    rot = cr["routine"]
    rid = rot["id"]
    assert rid.startswith("rot_") and rot["habilitada"] is True and int(rot["intervalo_min"]) == 120
    assert "120" in rot["proxima_execucao"]

    # nome obrigatório
    assert _post(base, "/api/duet/routines", {"nome": ""}).json()["ok"] is False

    # toggle real: true -> false -> true
    tg1 = _post(base, f"/api/duet/routines/{rid}/toggle").json()
    assert tg1["ok"] is True and tg1["routine"]["habilitada"] is False
    assert tg1["routine"]["proxima_execucao"] == "pausada"
    tg2 = _post(base, f"/api/duet/routines/{rid}/toggle").json()
    assert tg2["routine"]["habilitada"] is True and "120" in tg2["routine"]["proxima_execucao"]

    # PATCH atualiza nome/intervalo/descrição
    pt = _patch(base, f"/api/duet/routines/{rid}", {"nome": "Revisão diária", "intervalo_min": 45}).json()
    assert pt["ok"] is True and pt["routine"]["nome"] == "Revisão diária" and int(pt["routine"]["intervalo_min"]) == 45

    # persistido em GET e no arquivo mako_settings/db (via nova leitura)
    r1 = _get(base, "/api/duet/routines").json()
    got = next(r for r in r1["routines"] if r["id"] == rid)
    assert got["nome"] == "Revisão diária" and int(got["intervalo_min"]) == 45 and got["habilitada"] is True
    # toggle em rotina seed (rot_03 pausada -> ativa)
    tg3 = _post(base, "/api/duet/routines/rot_03/toggle").json()
    assert tg3["ok"] is True and tg3["routine"]["habilitada"] is True
    # rotina inexistente -> erro
    assert _post(base, "/api/duet/routines/rot_inexistente/toggle").json()["ok"] is False
    # feed summary reflete rotinas
    feed = _get(base, "/api/duet/feed").json()
    assert feed["summary"]["rotinas_total"] == len(r1["routines"]) and feed["summary"]["rotinas_ativas"] >= 3


# ---------------------------------------------------------------------------
# 5) Persistência das 7 abas + wallpaper upload + Axia-Mesh
# ---------------------------------------------------------------------------
def test_settings_7_abas_wallpaper_e_mesh_persistencia(app_v05):
    base = app_v05["url"]
    work = app_v05["work"]

    # defaults: todas as chaves das 7 abas + conta + máquinas + modelos + 7 níveis
    s0 = _get(base, "/api/settings").json()
    assert s0["ok"] is True and "settings" in s0
    st = s0["settings"]
    assert st["cor_acento"] == "#6CB8C6" and st["wallpaper_origem"] == "none"
    assert st["wallpaper_ajuste"] == "cover" and int(st["threads"]) == 6 and int(st["ram_budget_mib"]) == 200
    assert st["igpu_uma"] is True and st["anti_slop"] is True and st["modo_cirurgico"] is True
    assert st["modelo_ativo"] == "Mako Compacta · Llama.cpp CPU (Dolphin 1.5B)" and st["nivel_raciocinio"] == "automatico"
    assert st["maquina_alvo_id"] == "pc_local" and "PC Principal" in st["maquina_alvo_nome"]
    for k in ("wallpaper_veu", "wallpaper_blur", "wallpaper_saturacao", "fonte_interface", "tamanho_texto",
              "max_sub_makos", "auto_continuacao", "duet_scan_interval_min", "human_in_the_loop",
              "github_conectado", "github_repo", "sonarcloud_ativo", "sonarcloud_projeto",
              "fluxoav_ativo", "mimi_t3_ativo", "taintguard_ativo", "bloqueio_segredo", "modo_offline",
              "sidebar_visivel", "sidebar_procurar", "sidebar_projetos", "sidebar_biblioteca",
              "sidebar_explorar", "sidebar_ciencia", "sidebar_plugins", "sidebar_artefatos_recentes",
              "sidebar_secoes_recolhidas"):
        assert k in st, k
    assert s0["account"]["nome"] == "Samuel" and s0["account"]["google_conectada"] is False
    maqs = {m["id"]: m for m in s0["machines"]}
    assert "pc_local" in maqs and "maq_build" in maqs
    assert "Ryzen 5 5600GT" in maqs["pc_local"]["rotulo"] and maqs["pc_local"]["ativa"] is True
    assert maqs["maq_build"]["transporte"] == "MLS-Diode-QUIC"
    modelos = [m["nome"] for m in s0["modelos"]]
    assert modelos[0] == "Mako Compacta · Llama.cpp CPU (Dolphin 1.5B)" and s0["modelos"][0]["motor"] == "llama_gguf"
    # v0.6.2+: quando proxy_k31_exp029d.axpkg e/ou Mako obl 1.0 existem no host, o seletor os expõe
    extras = modelos[1:]
    assert len(extras) <= 2 and all(("proxy_k31_exp029d.axpkg" in n or "Mako obl" in n) for n in extras)
    assert "NÃO é 0-MUL" in s0["modelos"][0]["descricao"] and "1,2 GB" in s0["modelos"][0]["descricao"]
    assert [n["rotulo"] for n in s0["niveis"]] == ["Automático", "Baixo", "Padrão", "Médio", "Alto", "Muito Alto", "Máximo"]

    # PATCH cobrindo as 7 abas de uma vez
    payload = {
        # 1) Aparência & Wallpaper
        "wallpaper_veu": 70, "wallpaper_blur": 12, "wallpaper_saturacao": 140, "wallpaper_ajuste": "contain",
        "cor_acento": "#8FA8E8", "fonte_interface": "Georgia", "tamanho_texto": 18, "tema_fundo": "obsidiana",
        # 2) Conta & Máquinas
        "conta_nome": "Samuel Arceno", "maquina_alvo_id": "maq_build",
        # 3) Motor & Hardware
        "ram_budget_mib": 150, "threads": 4, "igpu_uma": False, "anti_slop": False, "modo_cirurgico": False,
        "modelo_ativo": "Mako Compacta · Llama.cpp CPU (Dolphin 1.5B)", "nivel_raciocinio": "muito_alto",
        # 4) Orquestrador & Duet
        "max_sub_makos": 6, "auto_continuacao": False, "duet_scan_interval_min": 45, "human_in_the_loop": False,
        # 5) Integrações & Mídia
        "github_conectado": False, "github_repo": "Samuklvm/Axia-v05", "sonarcloud_ativo": False,
        "sonarcloud_projeto": "Axia_v05", "fluxoav_ativo": False, "mimi_t3_ativo": False,
        # 6) Privacidade & Segurança
        "taintguard_ativo": True, "bloqueio_segredo": True, "modo_offline": True,
        # 7) Barra Lateral
        "sidebar_visivel": True, "sidebar_procurar": False, "sidebar_projetos": True,
        "sidebar_biblioteca": False, "sidebar_explorar": True, "sidebar_ciencia": False,
        "sidebar_plugins": False, "sidebar_artefatos_recentes": False, "sidebar_secoes_recolhidas": True,
    }
    r = _patch(base, "/api/settings", payload).json()
    assert r["ok"] is True
    got = r["settings"]
    for k, v in payload.items():
        if k in ("maquina_alvo_id",):
            continue
        assert got[k] == v, (k, got[k], v)
    assert got["maquina_alvo_id"] == "maq_build" and "Servidor de build" in got["maquina_alvo_nome"]
    # achatado no topo também
    assert r["cor_acento"] == "#8FA8E8" and r["modelo_ativo"] == "Mako Compacta · Llama.cpp CPU (Dolphin 1.5B)"

    # releitura (persistiu em mako_settings.json no workdir isolado) + arquivo real fora do repo
    s2 = _get(base, "/api/settings").json()
    st2 = s2["settings"]
    for k, v in payload.items():
        if k != "maquina_alvo_id":
            assert st2[k] == v, (k, st2[k], v)
    assert s2["maquina_alvo_id"] == "maq_build"
    disc = json.loads((work / "mako_settings.json").read_text(encoding="utf-8"))
    assert disc["cor_acento"] == "#8FA8E8" and disc["modo_cirurgico"] is False and int(disc["threads"]) == 4
    assert (work / "mako_settings.json").resolve() != (REPO_ROOT / "mako_settings.json").resolve()

    # clamps de segurança: threads <= 6, RAM <= 1536 (Mako Overdrive G3.5), veu <= 95, blur <= 30, saturação <= 200, texto 12..22, sub-makos 1..8
    rc = _patch(base, "/api/settings", {
        "threads": 99, "ram_budget_mib": 9999, "wallpaper_veu": 200, "wallpaper_blur": -5,
        "wallpaper_saturacao": 999, "tamanho_texto": 99, "max_sub_makos": 0,
        "duet_scan_interval_min": 99999, "wallpaper_ajuste": "stretch", "cor_acento": "vermelho",
    }).json()["settings"]
    assert int(rc["threads"]) == 6 and int(rc["ram_budget_mib"]) == 1536
    assert int(rc["wallpaper_veu"]) == 95 and int(rc["wallpaper_blur"]) == 0 and int(rc["wallpaper_saturacao"]) == 200
    assert int(rc["tamanho_texto"]) == 22 and int(rc["max_sub_makos"]) == 1
    assert int(rc["duet_scan_interval_min"]) == 1440
    assert rc["wallpaper_ajuste"] == "cover" and rc["cor_acento"] == "#8FA8E8"  # valor inválido não sobrescreve

    # upload de wallpaper por data URL (PNG) -> persiste e aparece em GET
    wp = _post(base, "/api/settings/wallpaper", {"data_url": PNG_1X1_DATA_URL, "nome": "obsidiana.png"}).json()
    assert wp["ok"] is True and wp["wallpaper_origem"] == "usuario" and wp["wallpaper_nome"] == "obsidiana.png"
    assert wp["settings"]["wallpaper_data_url"].startswith("data:image/png;base64,")
    sw = _get(base, "/api/settings").json()
    assert sw["wallpaper_data_url"] == PNG_1X1_DATA_URL
    assert sw["settings"]["wallpaper_origem"] == "usuario"
    assert sw["settings"]["wallpaper_nome"] == "obsidiana.png"
    disc2 = json.loads((work / "mako_settings.json").read_text(encoding="utf-8"))
    assert disc2["wallpaper_origem"] == "usuario" and disc2["wallpaper_data_url"] == PNG_1X1_DATA_URL
    # imagem inválida rejeitada
    badwp = _post(base, "/api/settings/wallpaper", {"data_url": "data:text/html;base64,PHNjcmlwdD4="}).json()
    assert badwp["ok"] is False and "wallpaper inválido" in badwp["erro"].lower()
    # remover wallpaper -> volta ao Preto Obsidiana sólido sem imagem
    rm = _post(base, "/api/settings/wallpaper", {"remover": True}).json()
    assert rm["ok"] is True and rm["removido"] is True and rm["wallpaper_origem"] == "none"
    sw2 = _get(base, "/api/settings").json()
    assert sw2["settings"]["wallpaper_origem"] == "none" and sw2["settings"]["wallpaper_data_url"] == ""

    # Axia-Mesh: troca de máquina alvo persiste
    sel = _post(base, "/api/mesh/machines/maq_build/select").json()
    assert sel["maquina_alvo_id"] == "maq_build"
    s3 = _get(base, "/api/settings").json()
    assert s3["maquina_alvo_id"] == "maq_build" and "Servidor de build" in s3["maquina_alvo_nome"]
    mesh = _get(base, "/api/mesh").json()
    assert mesh["maquina_alvo_id"] == "maq_build"
    ativa = [m for m in mesh["machines"] if m["ativa"]]
    assert len(ativa) == 1 and ativa[0]["id"] == "maq_build"

    # adicionar, parear e remover máquina remota; nó local não pode ser removido
    add = _post(base, "/api/mesh/machines", {"nome": "Build Secundário", "host": "axia-mesh://build2.local:7443"}).json()
    assert add["ok"] is True and len(add["machines"]) == 3
    mid = add["machine"]["id"]
    assert add["machine"]["status"] == "pareando" and add["machine"]["transporte"] == "MLS-Diode-QUIC"
    pair = _post(base, f"/api/mesh/machines/{mid}/pair").json()
    # v0.6.6: registro local honesto; pareamento real só pelo transporte MLS-Diode
    assert pair["ok"] is True and pair["honesto"] is True and pair["machine"]["status"] == "aguardando_handshake_lan"
    assert pair["machine"]["pareamento_token"] == "" and "MLS-Diode" in pair["mensagem"]
    dele = requests.delete(base + f"/api/mesh/machines/{mid}", timeout=20).json()
    assert dele["ok"] is True and all(m["id"] != mid for m in dele["machines"])
    deny = requests.delete(base + "/api/mesh/machines/pc_local", timeout=20).json()
    assert deny["ok"] is False and "não pode ser removido" in deny["erro"]
    assert _post(base, "/api/mesh/machines", {"nome": ""}).json()["ok"] is False

    # conta Google fake removida (v0.6.6): conectar_google é bloqueado honestamente; conta local funciona
    g = _post(base, "/api/mesh/account", {"acao": "conectar_google", "email": "samuel@gmail.com"}).json()
    assert g["ok"] is False and g["honesto"] is True and g["account"]["google_conectada"] is False
    assert "Google" in g["erro"] and g["account"]["tipo"] == "local"
    assert _get(base, "/api/settings").json()["account"]["google_conectada"] is False
    loc = _post(base, "/api/mesh/account", {"acao": "desconectar"}).json()
    assert loc["ok"] is True and loc["account"]["google_conectada"] is False and loc["account"]["tipo"] == "local"

    # privacidade: exportar snapshot e limpar apenas turnos (conversas/config preservadas)
    exp = _post(base, "/api/privacy/export").json()
    assert exp["ok"] is True and exp["arquivo"] == "mako_memoria_verbatim_export.json"
    assert isinstance(exp["sessoes_index"], str) and isinstance(exp["threads"], list)
    lim = _post(base, "/api/privacy/clear").json()
    assert lim["ok"] is True and lim["limpo"] is True
    assert (work / ".mako" / "desktop" / "turnos.bin").read_text(encoding="utf-8") == ""
    assert _get(base, "/api/settings").json()["settings"]["cor_acento"] == "#8FA8E8"  # config preservada
    assert len(_get(base, "/api/projects/proj_axia/threads").json()["threads"]) >= 5  # threads preservadas


# ---------------------------------------------------------------------------
# 6) Inspeção do HTML/CSS/JS compilado — mako_studio_reference.html ipsis litteris + backend real
# ---------------------------------------------------------------------------
def test_compilado_v06_referencia_ipsis_litteris_conectada_aos_motores(tmp_path):
    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program

    ref_path = MAKO_DIR / "ui" / "mako_studio_reference.html"
    assert ref_path.exists() and ref_path.stat().st_size > 100000
    ref = ref_path.read_text(encoding="utf-8")
    assert "MAKO STUDIO (AXIA GEN-6)" in ref and "Anthropic Sans" in ref and "419px" in ref
    src = STUDIO_AX.read_text(encoding="utf-8")
    assert "mako_studio_reference.html" in src and '"""' in src
    prog = parse_file(STUDIO_AX)
    assert check_program(prog)["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))
    manifest = compiled["manifest"]
    assert manifest["app"] == "MakoStudio" and manifest["default_theme"] == "Obsidiana"
    assert manifest["themes"] == ["Obsidiana", "CianoSuave"]
    assert "enviar_mensagem" in manifest["actions"] and "duet_delegar" in manifest["actions"]

    # 1) base visual oficial Claude Dec/2026 (HTML+CSS+JS ipsis litteris + camada de dados real)
    assert 'id="portal-root" data-app="MakoStudio"' in html
    assert 'data-tema="Obsidiana"' in html
    assert "<title>Mako Studio — Axia Gen-6</title>" in html
    assert "fonts.googleapis.com" in html and "Source+Serif+4" in html and "Atkinson+Hyperlegible+Next" in html
    assert 'href="/portal.css"' in html and 'src="/portal_delta.js"' in html and 'src="/portal.js"' in html
    assert 'id="wpLayer"' in html and 'id="wpImg"' in html and 'id="wpVeil"' in html
    assert 'id="atmos-root"' not in html and "--atmos-img" not in css
    for tok in ('id="sidebar"', 'id="topbar"', 'id="view-new"', 'id="view-chat"', 'id="view-orchestrator"',
                'id="view-settings"', 'id="settingsSubNav"', 'id="settingsMainCol"', 'id="sharedComposer"',
                'id="composerTa"', 'id="btnSend"', 'id="btnPlus"', 'id="btnModelPick"', 'id="duetOverlay"',
                'id="duetHero"', 'id="duetWs"', 'id="duetTasksDrawer"', 'id="rightDrawer"', 'id="portalPop"',
                'id="portalFly"', 'id="modalBg"', 'id="toast"'):
        assert tok in html, tok

    # 2) ZERO transition: all / backdrop-filter; transições leves (referência preservada)
    assert "transition: all" not in src and "transition: all" not in css
    assert "backdrop-filter" not in src and "backdrop-filter" not in css
    for tr in re.findall(r"transition\s*:\s*([^;}]+)", css):
        for parte in tr.split(","):
            prop = parte.strip().split()[0]
            assert prop in ("transform", "opacity", "background-color", "border-color", "color",
                            "width", "height", "margin-left", "border-radius", "border-left-color",
                            "box-shadow", "background", "flex-basis", "grid-template-rows", "none"), tr
    assert "radial-gradient" not in css and "conic-gradient" not in css
    thr = css.index(".think-shimmer {")
    assert "linear-gradient" in css[thr:css.index("}", thr)]

    # 3) tokens exatos da referência (Obsidiana #141413 + Ciano Suave #6CB8C6) e fontes Claude
    for token in ("--bg-app: #191919;", "--bg-sidebar: #1F1F1F;", "--bg-surface: #262626;",
                  "--bg-surface-hover: #303030;", "--bg-code: #151515;",
                  "--border-subtle: rgba(255, 255, 255, 0.06);", "--border-strong: rgba(255, 255, 255, 0.14);",
                  "--text-primary: rgba(255, 255, 255, 0.93);", "--text-secondary: rgba(255, 255, 255, 0.57);", "--text-muted: rgba(255, 255, 255, 0.45);",
                  "--accent: #6CB8C6;", "--accent-soft: rgba(108, 184, 198, 0.14);",
                  "--accent-border: rgba(108, 184, 198, 0.34);", "--amber: #D4A14A;",
                  "--green: #639922;", "--red: #F17778;",
                  "--sidebar-w: 288px;", "--sidebar-rail: 56px;", "--topbar-h: 45px;",
                  '--font-anthropic-serif: "Anthropic Serif", "Source Serif 4", Georgia, serif;',
                  '--font-anthropic-sans: "Anthropic Sans", "Source Sans 3", -apple-system, BlinkMacSystemFont, sans-serif;',
                  '--font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;'):
        assert token in css, token
    assert ".app-shell {" in css and "height: 100%;" in css and "display: flex;" in css
    assert "html, body {" in css and "height: 100%;" in css and "overflow: hidden;" in css
    assert "#portal-root { width: 100%; height: 100%; }" in css
    assert ".sidebar {" in css and "width: var(--sidebar-w);" in css and "flex-direction: column;" in css
    assert ".sb-scroll {" in css and "flex: 1 1 auto;" in css and "min-height: 0;" in css and "overflow-y: auto;" in css
    assert ".sb-footer {" in css and "flex: 0 0 auto;" in css
    assert 'id="sbName"' in html and "Axia v0.7.5 · Local" in html
    assert ".duet-sb {" in css and "width: 286px;" in css
    assert ".duet-tasks-drawer.is-open {" in css and "width: 419px;" in css
    pop = css.index(".portal-pop, .portal-fly {"); pblk = css[pop:css.index("}", pop)]
    assert "position: fixed;" in pblk and "background-color: #303030;" in pblk
    assert ".portal-pop { z-index: var(--z-popover);" in css and ".portal-fly { z-index: var(--z-flyout);" in css
    assert ".duet-overlay {" in css and "z-index: var(--z-duet);" in css and "background-color: #0D0D0C;" in css
    assert ".modal-bg {" in css and "z-index: var(--z-modal);" in css

    # 4) menu + real (7 ferramentas + extras), flyout de esforço, threads, duet, settings, motores Gen-6
    for needle in ("Arquivo / PDF", "Analisar código, PDFs ou docs", "Imagem / Tela", "Vídeo / YouTube (FluxoAV)",
                   "Análise de Áudio DSP 0-MUL (FluxoAV)", "Repositório GitHub", "Pasta Local", "Nova Sub-Mako",
                   "function sendMsg", "fetch('/api/chat/stream'", "renderMarkdownHtml", "escapeHtml",
                   "function openModelPortal", "function openEffortFlyout", "const EFFORTS", "EFFORT_TO_API",
                   "function renderDrawer", "function openThreadDetail", "✦ Orquestrador Mako → Sub-Mako",
                   "/api/projects/proj_axia/threads", "/api/threads/", "/run", "via_orchestrator",
                   "/api/projects/proj_axia/context", "function openDuet", "function renderDuetCenter",
                   "/api/duet/feed", "/api/duet/delegate", "/api/duet/approvals/", "/api/duet/routines",
                   "/api/duet/security", "/api/duet/tick", "TaintGuard", "Camada 3",
                   "function renderSettingsPage", "Geral & Aparência", "Personalização (Sua Mako)", "Capacidades",
                   "Notificações", "Privacidade & Dados", "Bem-estar", "Conta & Máquinas",
                   "Motor, Hardware & Uso", "Plugins & Conectores", "Mako Code & Orquestrador", "Barra Lateral",
                   "/api/settings/wallpaper", "uploadWallpaperFile", "removeWallpaper", "MAKO_DATA_DIR/wallpapers",
                   "/api/mesh/machines/", "/api/mesh/account", "openVoltarTempoModal", "rewindTo",
                   "/api/chronoboot/", "/api/files/ingest", "/api/folder/index", "/api/media/image",
                   "/api/media/fluxoav", "/api/media/audio", "/api/github/inspect", "/api/sarif/ingest",
                   "/api/artifacts", "/api/excelencia/audit", "/api/forge/status",
                   "MX4-BitExact", "openSearchModal", "history.pushState"):
        assert needle in js, needle
    for needle in ("function setupFramelessShell", "window.janela", "window.pywebview && window.pywebview.api",
                   "win-min", "win-max", "win-close", "pywebviewready"):
        assert needle in js, needle
    assert ".win-controls { display: none;" in css and "body.pywebview-host .win-controls { display: inline-flex; }" in css
    assert ".topbar.window-bar { -webkit-app-region: drag; }" in css
    assert html.count("<svg") + js.count("<svg") >= 40

    # 5) build-portal CLI compila limpo em diretório temporário
    out_dir = tmp_path / "mako_v06_test_build_portal"
    r = subprocess.run(
        [sys.executable, "-m", "axia_lang", "build-portal", str(STUDIO_AX), "--out", str(out_dir)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    assert "status: OK" in r.stdout
    for fname in ("index.html", "portal.css", "portal.js", "portal_delta.js", "manifest.json"):
        assert (out_dir / fname).exists(), fname
