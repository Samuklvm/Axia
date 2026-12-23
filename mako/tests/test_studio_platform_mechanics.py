"""Mako Studio v0.3.0 — mecânicas de plataforma (Gemini + Claude + Antigravity) em .ax.

Cobre o Bloco 1:
- fix Win32 do maximizar em rcWork (respeita a barra de tarefas), restaurar e DWM corners;
- proibição de métricas de RAM/soneca/system em conversa natural + fallback limpo;
- tipografia editorial, vidro AAA, fontes compactas, topbar/sidebar/composer refinados;
- SSE /api/chat/stream (stage, delta, artifact, sources, done) + botão Parar/Esc/AbortController;
- ações por mensagem: copiar, editar & reenviar, regenerar, salvar memória trusted, Artifact;
- gestão completa de sessões (Hoje/Ontem/Anteriores, renomear, fixar, exportar .md/.json, excluir);
- anexos (+ / drag-drop / chips), Artifact panel (.ax check/run, preview sandbox, copiar/baixar);
- paleta Ctrl+K, autocomplete / e @, atalhos Ctrl+N/Ctrl+K/Ctrl+B/Esc.
"""

from __future__ import annotations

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


def _start(work: Path):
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
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "axia_lang", "run", str(MAKO_DIR / "app" / "mako_desktop.ax"),
         "--workdir", str(work)],
        cwd=str(REPO_ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    url = None
    deadline = time.time() + 45
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read() if proc.stdout else ""
            raise AssertionError(f"app encerrou cedo rc={proc.returncode}:\n{out[-2500:]}")
        if url_file.exists():
            u = url_file.read_text(encoding="utf-8").strip()
            if u:
                url = u
                break
        time.sleep(0.1)
    if not url:
        proc.kill()
        raise AssertionError("timeout aguardando URL")
    return proc, url, stop_file


def _stop(proc, stop_file: Path):
    try:
        stop_file.write_text("stop", encoding="utf-8")
    except Exception:
        pass
    try:
        proc.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()


@pytest.fixture(scope="module")
def app_offline(tmp_path_factory):
    work = tmp_path_factory.mktemp("mako_studio_v030")
    proc, url, stop_file = _start(work)
    yield {"url": url, "work": work}
    _stop(proc, stop_file)


def _chat(base, msg, *, depth="baixo", web=False, timeout=60):
    r = requests.post(base + "/api/chat", json={"mensagem": msg, "depth": depth, "web": web}, timeout=timeout)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------------------
# 1) axia check + tipografia/UI/atalhos estáticos
# ---------------------------------------------------------------------------
def test_mako_studio_ax_check_e_tipografia_editorial_completa():
    r = subprocess.run(
        [sys.executable, "-m", "axia_lang", "check", str(STUDIO_AX)],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    assert "status: OK" in r.stdout and "portal: app=MakoStudio" in r.stdout
    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program
    src = STUDIO_AX.read_text(encoding="utf-8")
    prog = parse_file(STUDIO_AX)
    rep = check_program(prog)
    assert rep["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(STUDIO_AX))
    man = compiled["manifest"]
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))
    # estados/acoes preservados no manifesto + layout de referência compilado pelo Portal
    assert len(man["states"]) >= 60 and len(man["actions"]) >= 45
    assert man["default_theme"] == "Obsidiana" and man["themes"] == ["Obsidiana", "CianoSuave"]
    assert "mako_studio_reference.html" in src and "documento" in src and "logica" in src
    # tipografia editorial da referência Claude Dec/2026 (Anthropic Serif/Sans + Source + Atkinson + JetBrains Mono)
    for font in ("Anthropic Serif", "Source Serif 4", "Georgia", "Anthropic Sans", "Source Sans 3",
                 "Atkinson Hyperlegible Next", "JetBrains Mono"):
        assert font in css, font
    assert ".mako-prose {" in css and "font-family: var(--font-response);" in css
    assert ".msg-user-bubble {" not in css or ".user-bubble {" in css
    assert ".hitl-card {" in css and ".chk-card {" in css
    assert "--bg-app: #191919;" in css and "--bg-sidebar: #1F1F1F;" in css and "--accent: #6CB8C6;" in css
    assert "--text-primary: rgba(255, 255, 255, 0.93);" in css and "--text-secondary: rgba(255, 255, 255, 0.57);" in css
    assert "backdrop-filter" not in css and "transition: all" not in css
    # rodapé + versão + topbar/composer de referência
    assert "Mako Studio — Axia Gen-6" in html and "Projeto Axia · Gen-6" in html
    assert "Enter envia" not in html
    assert 'id="btnPlus"' in html and 'id="btnSend"' in html and 'id="composerTa"' in html
    assert 'id="topbar"' in html and 'id="btnMeshMenu"' in html and 'id="meshNameLbl"' in html
    assert "Axia-Mesh" in js and "openPortal" in js
    # renderização segura de markdown no chat + streaming SSE real
    for token in ("renderMarkdownHtml", "escapeHtml", "/api/chat/stream"):
        assert token in js, token


# ---------------------------------------------------------------------------
# 2) fix Win32 rcWork + DWM corners + duplo clique
# ---------------------------------------------------------------------------
def test_maximizar_win32_respeita_rcwork_e_restaura_e_dwm_corners(monkeypatch):
    from axia_lang.stdlib import janela
    src = Path(janela.__file__).read_text(encoding="utf-8")
    for needle in ("MonitorFromWindow", "GetMonitorInfoW", "rcWork", "SetWindowPos",
                   "DwmSetWindowAttribute", "_DWMWA_WINDOW_CORNER_PREFERENCE", "_DWMWCP_ROUND",
                   "_DWMWCP_DONOTROUND", "GetWindowRect"):
        assert needle in src, needle
    calls = {"set_rect": [], "corners": []}
    prev = (100, 80, 1280, 820)
    work = (0, 0, 1920, 1040)  # monitor 1080 menos taskbar de 40px
    monkeypatch.setattr(janela, "_find_hwnd", lambda *a, **k: 0)
    monkeypatch.setattr(janela, "_get_window_rect", lambda hwnd: prev)
    monkeypatch.setattr(janela, "_get_work_area", lambda hwnd: work)
    def fake_set(hwnd, rect):
        calls["set_rect"].append(tuple(rect)); return True
    def fake_corners(hwnd, maximized=False):
        calls["corners"].append(bool(maximized)); return True
    monkeypatch.setattr(janela, "_set_window_rect", fake_set)
    monkeypatch.setattr(janela, "_set_rounded_corners", fake_corners)
    b = janela.JanelaBridge(title="Mako Studio — Teste")
    b._hwnd = 777
    monkeypatch.setattr(b, "_resolve_hwnd", lambda: 777)
    # simula plataforma Windows para o branch Win32
    monkeypatch.setattr(janela.sys, "platform", "win32")
    assert b.alternar_maximizar() == "maximizada"
    assert calls["set_rect"][0] == work  # ocupa exatamente rcWork, nunca fullscreen 1920x1080
    assert b._restore_rect == prev and b._maximized is True
    assert calls["corners"][-1] is True
    assert b.alternar_maximizar() == "restaurada"
    assert calls["set_rect"][-1] == prev
    assert b._maximized is False and calls["corners"][-1] is False
    assert b.alternar_maximizar() == "maximizada"
    assert calls["set_rect"][-1] == work


def test_duplo_clique_topbar_e_atalhos_no_js(app_offline):
    base = app_offline["url"]
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    assert "dblclick" in js and "alternar_maximizar" in js and "setupFramelessShell" in js
    for needle in ("event:", "delta", "stage", "done", "keydown", "toLowerCase() === 'k'", "openSearchModal",
                   "rightDrawer", "btnArtCopy", "art-thumb"):
        assert needle in js or needle in html, needle
    # layout de referência v0.6: atalhos Ctrl+K, Mako Duet, configurações em página inteira e artefatos
    for label in ("Procurar", "Mako Duet", "Configurações", "Prévia", "Código"):
        assert label in html or label in js, label
    assert 'id="rightDrawer"' in html and 'id="portalPop"' in html and "art-thumb" in js


# ---------------------------------------------------------------------------
# 3) Mako natural sem métricas de RAM/soneca
# ---------------------------------------------------------------------------
def test_conversa_natural_sem_ram_soneca_e_fontes_legadas_limpas(app_offline):
    base = app_offline["url"]
    banidos = ("ram ", " mb", " gb", "llm dormindo", "soneca", "system 1", "system 2", "dbsp", "taintguard", "0 mul")
    for msg in ("oi", "e ai mako, tudo bem?", "oie mako, deu uma atualizada aqui na interface, ve como ta agr pfvr kkkkk"):
        d = _chat(base, msg)
        assert d["rota"] == "auto_wake_system2"
        assert d["profundidade_efetiva"] == "baixo"
        r = d["resposta"].lower()
        assert r.strip() and "operador" not in r
        for b in banidos:
            assert b not in r, (msg, b, d["resposta"])
    assert "Fontes web consultadas" not in json.dumps(_chat(base, "me explica o que é fotossíntese"))
    # limpeza de resposta antiga salva com bloco duplicado de fontes
    st = requests.get(base + "/api/status", timeout=10).json()["ui"]
    sid = st.get("sessao_ativa")
    if sid:
        work = app_offline["work"]
        sf = work / ".mako" / "desktop" / "sessoes" / f"m_{sid}.jsonl"
        antigo = {"id": "a", "papel": "mako", "conteudo": "Resposta limpa.\n\n**Fontes web consultadas (untrusted @ io.web):**\n[1] [x](https://x.test)\n[1] [x](https://x.test)", "quando": "12:00:00"}
        sf.write_text(json.dumps(antigo, ensure_ascii=False), encoding="utf-8")
        sel = requests.post(base + "/api/session", json={"sessao_id": sid}, timeout=15).json()
        assert sel["ok"] is True
        cont = sel["ui"]["mensagens"][-1]["conteudo"]
        assert "Resposta limpa." in cont and "Fontes web consultadas" not in cont and "https://x.test" not in cont


# ---------------------------------------------------------------------------
# 4) SSE streaming + Stop
# ---------------------------------------------------------------------------
def test_sse_chat_stream_eventos_e_botao_parar(app_offline):
    base = app_offline["url"]
    events = []
    cur = None
    deltas = ""
    done_payload = None
    with requests.post(
        base + "/api/chat/stream",
        json={"mensagem": "o que é uma lista em python?", "web": False, "depth": "baixo"},
        stream=True, timeout=60,
    ) as r:
        assert r.status_code == 200
        assert "text/event-stream" in r.headers.get("Content-Type", "")
        for line in r.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith("event:"):
                cur = line.split(":", 1)[1].strip()
                events.append(cur)
            elif line.startswith("data:"):
                data = line.split(":", 1)[1].strip()
                if cur == "delta":
                    try:
                        deltas += json.loads(data).get("delta", "")
                    except Exception:
                        pass
                elif cur == "done":
                    done_payload = json.loads(data)
    assert events and events[0] == "stage" and events[-1] == "done"
    assert "delta" in events and "done" in events
    assert done_payload and done_payload.get("ok") is True
    assert deltas.strip() and deltas.strip() in json.dumps(done_payload["resposta"]["resposta"], ensure_ascii=False) or len(deltas) > 0
    # UI de referência consome o streaming SSE real (/api/chat/stream) com deltas no nó de texto ativo
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    assert 'id="composerTa"' in html and 'id="btnSend"' in html
    assert "/api/chat/stream" in js and "reader.read()" in js and "renderMarkdownHtml" in js and "TextDecoder" in js
    assert "AbortController" in js and "AbortError" in js and "updateSendIcon" in js


# ---------------------------------------------------------------------------
# 5) Editar & reenviar / regenerar / salvar memória / desfazer
# ---------------------------------------------------------------------------
def test_editar_reenviar_regenerar_salvar_memoria_e_desfazer(app_offline):
    base = app_offline["url"]
    requests.post(base + "/api/new_session", json={}, timeout=10)
    d1 = _chat(base, "oi mako")
    assert d1["ok"] is True
    msgs = d1["ui"]["mensagens"]
    uidx = next(i for i, m in enumerate(msgs) if m.get("papel") == "usuario")
    ed = requests.post(base + "/api/edit_resend", json={"indice": uidx, "mensagem": "olá, tudo bem?"}, timeout=30).json()
    assert ed["ok"] is True and ed["rota"] == "auto_wake_system2"
    ui = ed["ui"]["mensagens"]
    assert len([m for m in ui if m.get("papel") == "usuario"]) == 1
    assert ui[-1]["papel"] == "mako"
    reg = requests.post(base + "/api/regenerate", json={"indice": len(ui) - 1}, timeout=30).json()
    assert reg["ok"] is True and reg["resposta"]
    # salvar memória trusted + diff + desfazer
    sm = requests.post(base + "/api/save_memory", json={"texto": "A Mako Studio tem Artifacts .ax", "chave": "nota.artifacts_teste"}, timeout=20).json()
    assert sm["ok"] is True and sm["chave"] == "nota.artifacts_teste"
    assert sm["ui"]["diff_chave"] == "nota.artifacts_teste"
    assert "nota.artifacts_teste" in json.dumps(sm["ui"].get("dbsp_fatos", []), ensure_ascii=False)
    facts = requests.get(base + "/api/state", timeout=10).json()["current_facts"]
    assert facts.get("nota.artifacts_teste") == "A Mako Studio tem Artifacts .ax"
    un = requests.post(base + "/api/undo_last", json={}, timeout=20).json()
    assert un["ok"] is True
    facts2 = requests.get(base + "/api/state", timeout=10).json()["current_facts"]
    assert facts2.get("nota.artifacts_teste") in (None, "", "(removido)")
    # UI de referência renderiza mensagens com ações em ícones (copiar / salvar memória) e backend real
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    assert 'id="chatCol"' in html and 'id="chatScroll"' in html
    for needle in ('mako-prose', 'user-bubble', 'msg-foot', 'data-acopy', 'data-savemem',
                   "function renderMarkdownHtml", "function buildMsg", "function renderChat",
                   "/api/save_memory", "/api/regenerate", "/api/edit_resend"):
        assert needle in js, needle


# ---------------------------------------------------------------------------
# 6) Gestão completa de sessões
# ---------------------------------------------------------------------------
def test_gestao_sessoes_grupos_renomear_fixar_exportar_excluir(app_offline):
    base = app_offline["url"]
    ns = requests.post(base + "/api/new_session", json={}, timeout=10).json()
    assert ns["ok"] is True
    d = _chat(base, "conversa para gerenciar")
    sid = d["ui"]["sessao_ativa"]
    assert sid
    # grupos Hoje/Ontem/Anteriores expostos na UI e no estado
    st = requests.get(base + "/api/status", timeout=10).json()["ui"]
    for k in ("sessoes_hoje", "sessoes_ontem", "sessoes_anteriores"):
        assert k in st and isinstance(st[k], list)
    # Layout de referência lista sessões reais em #secRecentes; grupos/renomear/fixar/exportar/excluir via API acima
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    assert 'id="secRecentes"' in html
    for needle in ("function renderSidebarRecents", "function loadConversations", "secRecentes",
                   "/api/conversations", "/api/session", "/api/new_session", "/api/status", "sessao_id"):
        assert needle in js, needle
    # renomear
    rn = requests.post(base + "/api/session/rename", json={"sessao_id": sid, "titulo": "Conversa Nova"}, timeout=15).json()
    assert rn["ok"] is True and rn["titulo"] == "Conversa Nova"
    # fixar no topo
    pin = requests.post(base + "/api/session/pin", json={"sessao_id": sid}, timeout=15).json()
    assert pin["ok"] is True and pin["fixada"] is True
    st2 = requests.get(base + "/api/status", timeout=10).json()["ui"]
    hoje = st2.get("sessoes_hoje", [])
    assert hoje and hoje[0].get("id") == sid and hoje[0].get("fixada") is True
    # exportar .md e .json
    emd = requests.post(base + "/api/session/export", json={"sessao_id": sid, "formato": "md"}, timeout=15).json()
    assert emd["ok"] is True and emd["arquivo"].endswith(".md") and "**Usuário:**" in emd["conteudo"]
    ejson = requests.post(base + "/api/session/export", json={"sessao_id": sid, "formato": "json"}, timeout=15).json()
    assert ejson["ok"] is True and ejson["arquivo"].endswith(".json")
    parsed = json.loads(ejson["conteudo"])
    assert isinstance(parsed, list) and parsed
    # excluir
    de = requests.post(base + "/api/session/delete", json={"sessao_id": sid}, timeout=15).json()
    assert de["ok"] is True
    st3 = requests.get(base + "/api/status", timeout=10).json()["ui"]
    assert all(s.get("id") != sid for s in st3.get("sessoes", []))
    assert not (app_offline["work"] / ".mako" / "desktop" / "sessoes" / f"m_{sid}.jsonl").exists()


# ---------------------------------------------------------------------------
# 7) Anexos (chips + Verbatim + API)
# ---------------------------------------------------------------------------
def test_anexos_upload_chips_remover_e_aceite_tipos(app_offline):
    base = app_offline["url"]
    work = app_offline["work"]
    r1 = requests.post(base + "/api/attach", json={
        "nome": "demo.ax", "tipo": "text/plain", "tamanho": 42,
        "conteudo": "importar axia.nucleo;\nfn principais() -> Unit {}\n",
    }, timeout=15).json()
    assert r1["ok"] is True and r1["anexo_id"] and r1["nome"] == "demo.ax"
    r2 = requests.post(base + "/api/attach", json={
        "nome": "foto.png", "tipo": "image/png", "tamanho": 123,
        "conteudo": "data:image/png;base64,iVBORw0KGgo=",
    }, timeout=15).json()
    assert r2["ok"] is True
    ui = r2["ui"]
    assert len(ui["anexos"]) >= 2
    anexos = ui["anexos"]
    assert any("demo.ax" in json.dumps(a) for a in anexos) and any("foto.png" in json.dumps(a) for a in anexos)
    rem = requests.post(base + "/api/attach/remove", json={"anexo_id": r1["anexo_id"]}, timeout=15).json()
    assert rem["ok"] is True and len(rem["ui"]["anexos"]) == 1
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    # menu + da referência (anexos/mídia) + backend real de anexos coberto acima via /api/attach
    assert 'id="btnPlus"' in html and 'id="portalPop"' in html and 'id="composerChips"' in html
    for tok in ("Arquivo / PDF", "Imagem / Tela", "Vídeo / YouTube (FluxoAV)", "Análise de Áudio DSP 0-MUL (FluxoAV)", "Pasta Local"):
        assert tok in js, tok
    for needle in ("function pickFile", "function renderChips", "/api/files/ingest", "/api/attach", "/api/media/audio", "/api/media/fluxoav"):
        assert needle in js or needle in html, needle


# ---------------------------------------------------------------------------
# 8) Artifacts .ax (check/run) + painel + preview sandbox
# ---------------------------------------------------------------------------
def test_artifacts_ax_check_run_painel_e_paleta_ctrl_k(app_offline):
    base = app_offline["url"]
    code_ok = 'importar axia.nucleo;\nfn principais() -> Unit @ cpu {\n    imprimir("artifact ax ok");\n}\n'
    chk = requests.post(base + "/api/artifacts/run-ax", json={"codigo": code_ok, "acao": "check"}, timeout=30).json()
    assert chk["ok"] is True and chk["codigo"] == 0 and "OK" in (chk["saida"] + chk["erro"])
    run = requests.post(base + "/api/artifacts/run-ax", json={"codigo": code_ok, "acao": "run"}, timeout=30).json()
    assert run["ok"] is True and "artifact ax ok" in run["saida"]
    bad = requests.post(base + "/api/artifacts/run-ax", json={"codigo": "fn principais( -> {", "acao": "check"}, timeout=30).json()
    assert bad["ok"] is False and bad["codigo"] != 0
    assert not (app_offline["work"] / ".mako" / "artifacts" / "artifact_tmp.ax").exists()
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    for needle in ("rightDrawer", "rdHead", "rdBody", "btnArtPrev", "btnArtCode", "btnArtCopy",
                   "art-thumb"):
        assert needle in html or needle in js, needle
    assert "function renderDrawer" in js and "function openArtifact" in js
    assert "/api/excelencia/audit" in js and "/api/artifacts/save" in js and "iframe sandbox=" in js
    # Paleta Ctrl+K: endpoint busca conversas/fatos/módulos/arquivos/ações
    pal = requests.post(base + "/api/palette", json={"q": "profundidade"}, timeout=15).json()
    assert pal["ok"] is True and pal["total"] >= 6
    titles = [x["titulo"] for x in pal["resultados"]]
    assert any("Profundidade: Máximo" in t for t in titles)
    pal2 = requests.post(base + "/api/palette", json={"q": "mako_studio.ax"}, timeout=15).json()
    assert any("mako_studio.ax" in x["titulo"] for x in pal2["resultados"])
    # paleta de comandos Ctrl+K do layout de referência (busca real no backend coberta acima)
    assert 'id="modalBg"' in html and 'id="modalBox"' in html
    for needle in ("function openSearchModal", "cmdIn", "cmdList", "toLowerCase() === 'k'", "openSearchModal()",
                   "/api/palette"):
        assert needle in js, needle
