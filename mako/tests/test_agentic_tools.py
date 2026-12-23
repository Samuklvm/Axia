"""Ferramentas autônomas da Mako: internet real (busca + leitura de páginas) e comandos locais.

- A Mako entende pedidos em linguagem natural ("pesquise ...", "abre https://...",
  "roda python --version", "leia o README.md") e executa a ferramenta sozinha,
  mostrando o passo real na Linha do Tempo (sem exigir /comando).
- Comandos destrutivos são bloqueados por guarda em .ax; ataques TaintGuard
  continuam bloqueados antes de qualquer ferramenta.
- Conector mínimo novo: `sistema.executar_comando` (stdlib) e `rede.ler_pagina`
  (wrapper de `WebSearchClient.fetch_clean_page`); busca ganhou fallback de
  consulta simplificada + provedor Bing (URLs decodificadas).
- Teste live opcional (MAKO_TEST_LIVE_WEB=1) valida busca/página reais na internet.
"""

from __future__ import annotations

import os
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


def _start(work: Path, *, disable_llm: bool, offline_web: bool = True):
    url_file = work / "url.txt"
    stop_file = work / "stop.txt"
    env = dict(os.environ)
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "MAKO_HEADLESS": "1",
        "MAKO_STUDIO_URL_FILE": str(url_file),
        "MAKO_STUDIO_STOP_FILE": str(stop_file),
    })
    if offline_web:
        env["MAKO_WEB_OFFLINE"] = "1"
    else:
        env.pop("MAKO_WEB_OFFLINE", None)
    if disable_llm:
        env["MAKO_LLM_DISABLED"] = "1"
    else:
        env.pop("MAKO_LLM_DISABLED", None)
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
            raise AssertionError(f"app encerrou cedo rc={proc.returncode}:\n{out[-2000:]}")
        if url_file.exists():
            u = url_file.read_text(encoding="utf-8").strip()
            if u:
                url = u
                break
        time.sleep(0.1)
    if not url:
        proc.kill()
        raise AssertionError("timeout aguardando URL do app headless")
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
    work = tmp_path_factory.mktemp("mako_tools_offline")
    proc, url, stop_file = _start(work, disable_llm=True)
    yield url
    _stop(proc, stop_file)


def _chat(base: str, msg: str, *, depth: str | None = None, web: bool = False, timeout: int = 90):
    payload = {"mensagem": msg, "web": web}
    if depth is not None:
        payload["depth"] = depth
    r = requests.post(base + "/api/chat", json=payload, timeout=timeout)
    assert r.status_code == 200, r.text
    return r.json()


def test_comandos_naturais_executam_ferramenta_real(app_offline):
    base = app_offline
    d = _chat(base, "roda python --version")
    assert d["ok"] is True and d["rota"] == "auto_wake_system2"
    steps = {p["nome"]: p for p in d["passos"]}
    assert "Ferramenta: comando local" in steps
    det = steps["Ferramenta: comando local"]["detalhe"]
    assert "python --version" in det and "exit=0" in det
    assert "Python 3." in d["resposta"] and "Rodei `python --version`" in d["resposta"]
    assert d["decisao"] == "ferramenta_local"
    ls = [p for p in d["passos"] if p["nome"] == "LLM Local"]
    assert ls and all("desligado" in p["detalhe"] for p in ls)

    d2 = _chat(base, 'executa `python -c "print(6*7)"`')
    assert d2["ok"] is True
    assert "42" in d2["resposta"]
    assert any(p["nome"] == "Ferramenta: comando local" and "python -c" in p["detalhe"] for p in d2["passos"])

    d3 = _chat(base, "testa isso pra mim")
    assert d3["ok"] is True
    assert "smoke ok" in d3["resposta"]
    assert any(p["nome"] == "Ferramenta: comando local" for p in d3["passos"])

    # texto técnico comum NÃO dispara comando por engano
    d4 = _chat(base, "o que e python com certeza sempre nunca?")
    assert all(p["nome"] != "Ferramenta: comando local" for p in d4["passos"])


def test_guarda_bloqueia_comandos_destrutivos(app_offline):
    base = app_offline
    h0 = requests.get(base + "/api/state", timeout=10).json()["hash"]
    for msg in ("roda rm -rf /", "executa del /s /q C:\\"):
        d = _chat(base, msg)
        assert d["ok"] is True and d["decisao"] == "comando_bloqueado"
        steps = {p["nome"]: p for p in d["passos"]}
        assert "Guarda de comandos" in steps and "bloqueado" in steps["Guarda de comandos"]["detalhe"]
        assert all(p["nome"] != "Ferramenta: comando local" for p in d["passos"])
        assert "Não vou executar" in d["resposta"]
    assert requests.get(base + "/api/state", timeout=10).json()["hash"] == h0


def test_leitura_de_arquivo_e_comandos_naturais_de_app(app_offline):
    base = app_offline
    d = _chat(base, "leia o README.md e me diz o que tem")
    assert d["ok"] is True
    steps = {p["nome"]: p for p in d["passos"]}
    assert "Ferramenta: leitura de arquivo" in steps
    assert "README.md" in steps["Ferramenta: leitura de arquivo"]["detalhe"]
    assert "Li `README.md`" in d["resposta"] and "Axia" in d["resposta"]
    assert d["decisao"] == "ferramenta_local"
    # pergunta técnica normal não dispara leitura de arquivo
    d2 = _chat(base, "Como funciona o Portal DBSP no portal_compiler e na arquitetura da Axia?")
    assert all(p["nome"] != "Ferramenta: leitura de arquivo" for p in d2["passos"])

    mods = _chat(base, "quais modulos ativos?")
    assert mods["rota"] == "system1_command" and mods["decisao"] == "modulos_natural"
    assert "ghp_banach_v1" in mods["resposta"] and "codec=ghp_banach_v1" in mods["resposta"]
    sono = _chat(base, "pode dormir")
    assert sono["rota"] == "system1_command" and sono["decisao"] == "dormir_natural"
    assert "Modo Soneca" in sono["resposta"]


def test_internet_linguagem_natural_url_e_html_capability_offline(app_offline):
    base = app_offline
    h0 = requests.get(base + "/api/state", timeout=10).json()["hash"]

    # capacidade de internet: conversa natural vai ao auto-wake (fallback limpo offline)
    cap = _chat(base, "voce conseguiria acessar a internet e aprende por conta propria mais sobre programacao?")
    assert cap["rota"] == "auto_wake_system2"
    assert "internet" in cap["resposta"].lower() and ("pesquis" in cap["resposta"].lower() or "abro" in cap["resposta"].lower())
    assert any(p["nome"] == "LLM Local" and "desligado" in p["detalhe"] for p in cap["passos"])
    assert all(p["nome"] != "Ferramenta: comando local" for p in cap["passos"])

    # pedido natural de pesquisa vira rota web mesmo com toggle Web desligado,
    # e a consulta longa é simplificada (sem /web e sem palavras vazias)
    q = ("/web pesquisa mais sobre as ias atualmente pvr pra vc se inteirar sobre o assunto "
         "e ate mesmo sobre o proprio claude opus 5.5. Pode ficar a vontade pra pesquisar oq quiser :) n vou te impedir nem atrapalhar")
    w = _chat(base, q, web=False)
    assert w["rota"] == "web"
    sw = {p["nome"]: p for p in w["passos"]}
    assert "Busca Web [untrusted] + TaintGuard" in sw
    det = sw["Busca Web [untrusted] + TaintGuard"]["detalhe"]
    assert det.startswith("1 consulta(s) (ias claude opus 5.5)"), det
    assert "0 fonte(s)" in det and "modo offline" in w["resposta"].lower()

    # URL explícita -> rota web + ferramenta Página Web (offline: abstenção honesta)
    u = _chat(base, "abre https://example.com e me diz o que tem")
    assert u["rota"] == "web"
    su = {p["nome"]: p for p in u["passos"]}
    assert "Página Web [untrusted] + TaintGuard" in su
    det_u = su["Página Web [untrusted] + TaintGuard"]["detalhe"]
    assert "https://example.com" in det_u and "offline" in det_u
    assert "Não encontrei resultados verificáveis" in u["resposta"]
    assert "http://" not in u["resposta"] and "https://" not in u["resposta"]
    assert requests.get(base + "/api/state", timeout=10).json()["hash"] == h0

    # conectores diretos offline
    from axia_lang.stdlib.rede import ler_pagina
    from axia_lang.stdlib.sistema import executar_comando
    prev_offline = os.environ.get("MAKO_WEB_OFFLINE")
    os.environ["MAKO_WEB_OFFLINE"] = "1"
    try:
        rec = ler_pagina("https://example.com")
        assert rec["ok"] is False and rec["error"] == "offline"
        assert ler_pagina("file:///etc/passwd")["ok"] is False
    finally:
        if prev_offline is None:
            os.environ.pop("MAKO_WEB_OFFLINE", None)
        else:
            os.environ["MAKO_WEB_OFFLINE"] = prev_offline
    ok = executar_comando("python -c \"print(2+2)\"")
    assert ok["ok"] is True and ok["codigo"] == 0 and "4" in ok["saida"]


@pytest.mark.skipif(
    os.environ.get("MAKO_TEST_LIVE_WEB", "") != "1",
    reason="teste live real de internet: use MAKO_TEST_LIVE_WEB=1 (rede real + llama-server ~1GB)",
)
def test_live_internet_busca_normalizacao_e_leitura_de_pagina(tmp_path):
    from axia_lang.stdlib.llm_driver import DEFAULT_MODEL, DEFAULT_SERVER
    if not DEFAULT_MODEL.exists() or not DEFAULT_SERVER.exists():
        pytest.skip("modelo/llama-server ausente para teste live")
    proc, base, stop_file = _start(tmp_path, disable_llm=False, offline_web=False)
    # o app live precisa de rede real (sem MAKO_WEB_OFFLINE)
    try:
        # 1) consulta longa do usuário (a que antes retornava "sem resultados") -> busca real + síntese citando fontes
        q = ("/web pesquisa mais sobre as ias atualmente pvr pra vc se inteirar sobre o assunto "
             "e ate mesmo sobre o proprio claude opus 5.5. Pode ficar a vontade pra pesquisar oq quiser :) n vou te impedir nem atrapalhar")
        w = _chat(base, q, depth="baixo", timeout=120)
        assert w["rota"] == "web" and w["ok"] is True
        assert len(w["fontes"]) >= 1, w.get("passos")
        sw = {p["nome"]: p for p in w["passos"]}
        assert "Busca Web [untrusted] + TaintGuard" in sw
        assert "ias claude opus 5.5" in sw["Busca Web [untrusted] + TaintGuard"]["detalhe"]
        assert len(w["fontes"]) >= 1 and "Fontes web consultadas" not in w["resposta"]
        assert len(w["resposta"].strip()) > 40

        # 2) leitura de página real (https://example.com) como "chrome"
        u = _chat(base, "abre https://example.com e me diz o que tem", depth="baixo", timeout=120)
        assert u["rota"] == "web" and u["ok"] is True
        assert len(u["fontes"]) >= 1, u.get("passos")
        su = {p["nome"]: p for p in u["passos"]}
        assert "Página Web [untrusted] + TaintGuard" in su
        assert "ok=True" in su["Página Web [untrusted] + TaintGuard"]["detalhe"]
        assert "Example" in u["resposta"] or "example" in u["resposta"].lower()
        assert "nada" not in u["resposta"].lower()[:20]
        sl = requests.post(base + "/api/sleep", json={}, timeout=20).json()
        assert sl["ok"] is True and sl["sleeping"] is True
    finally:
        _stop(proc, stop_file)
