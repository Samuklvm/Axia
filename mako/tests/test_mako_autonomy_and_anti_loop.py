"""Autonomia total de pesquisa, anti-loop, dedup de fontes e bloqueio de código repo.

Cobre o Bloco 2:
- Web: Auto ativo por padrão e Decisor Autônomo de Pesquisa Web (sem `/` nem "pesquise");
- não pesquisa web para saudação, memória local ou código interno da Axia;
- dedup por URL canônica e título normalizado, máximo 4 fontes no contexto (<= 1200 chars)
  e resposta sem blocos crus "Fontes web consultadas" (fontes só nos cartões);
- pergunta sobre assunto externo (Claude Opus 5.5 / Nvidia) tem ZERO referências de código
  do repositório (nada de agente_mako.ax / README.md);
- detector anti-loop determinístico (n-gramas repetidos >= 4x) em runtime e `.ax`;
- parâmetros de amostragem anti-loop no payload do llama-server e perfil de reasoner.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import textwrap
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
    work = tmp_path_factory.mktemp("mako_autonomy_antiloop")
    proc, url, stop_file = _start(work, disable_llm=True)
    yield url
    _stop(proc, stop_file)


def _chat(base: str, msg: str, *, depth: str = "baixo", web=None, timeout: int = 60):
    payload = {"mensagem": msg, "depth": depth}
    if web is not None:
        payload["web"] = web
    r = requests.post(base + "/api/chat", json=payload, timeout=timeout)
    assert r.status_code == 200, r.text
    return r.json()


def _steps(d):
    return {p["nome"]: p for p in d["passos"]}


# ---------------------------------------------------------------------------
# 1) Web: Auto por padrão + decisor autônomo (sem comando / palavra "pesquise")
# ---------------------------------------------------------------------------
def test_web_auto_por_padrao_dispara_busca_sem_comando_ou_pesquise(app_offline):
    base = app_offline
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    # UI de referência v0.6: chat envia web: !cfg.offline (Auto ON por padrão; offline só se configurado)
    assert "web: !cfg.offline" in js and "const DEFAULT_CFG" in js
    assert 'id="composerTa"' in html and 'id="btnSend"' in html

    # pergunta externa sem "web" no payload (default API = Auto ON), sem / e sem "pesquise"
    m1 = "qual a diferenca do Claude Opus 5.5 pro 5?"
    assert "/" not in m1 and "pesquise" not in m1.lower()
    d1 = _chat(base, m1, depth="baixo", web=None)
    assert d1["rota"] == "web", d1.get("passos")
    s1 = _steps(d1)
    assert "Busca Web [untrusted] + TaintGuard" in s1
    det1 = s1["Busca Web [untrusted] + TaintGuard"]["detalhe"]
    assert "claude opus 5.5" in det1.lower()
    assert all("LLM Local" not in p["nome"] for p in d1["passos"] if "desligado" in p.get("detalhe", ""))
    # fontes só em cartões; corpo limpo (offline => abstenção honesta)
    assert "Fontes web consultadas" not in d1["resposta"]
    assert d1["fontes"] == []
    assert "Não encontrei resultados verificáveis" in d1["resposta"]

    m2 = "o que saiu de novo na Nvidia hoje?"
    d2 = _chat(base, m2, depth="baixo", web=None)
    assert d2["rota"] == "web"
    det2 = _steps(d2)["Busca Web [untrusted] + TaintGuard"]["detalhe"]
    assert "nvidia" in det2.lower()

    # NÃO pesquisa: saudação, memória local, código interno da Axia
    for msg in ("oi", "tudo bem?", "bom dia"):
        g = _chat(base, msg, depth="baixo", web=True)
        assert g["rota"] != "web", (msg, g.get("rota"))
        assert "Busca Web [untrusted] + TaintGuard" not in _steps(g)

    mem = _chat(base, "lembra que meu nome é Samuel", depth="baixo", web=True)
    assert mem["rota"] == "system1_memoria"
    assert "Busca Web [untrusted] + TaintGuard" not in _steps(mem)

    repo_q = "Como funciona o Portal DBSP no portal_compiler e na arquitetura da Axia?"
    rq = _chat(base, repo_q, depth="alto", web=True)
    assert rq["rota"] != "web", rq.get("rota")
    assert "Busca Web [untrusted] + TaintGuard" not in _steps(rq)
    # controle positivo: tópico interno continua recuperando código real no nível Alto
    assert "Recuperação (código + memória)" in _steps(rq)


# ---------------------------------------------------------------------------
# 2) Dedup de fontes + limite 4 / <=1200 chars + resposta sem bloco cru
# ---------------------------------------------------------------------------
def test_dedup_fontes_contexto_1200_e_resposta_sem_fontes_cruas(tmp_path, monkeypatch):
    from axia_lang.parser import parse_file
    from axia_lang.runtime import LLMBridgeRuntime, run_program
    import axia_lang.stdlib.rede as rede_stdlib

    web_fake = [
        {"titulo": "Claude Opus 5.5 — Anthropic",
         "url": "https://www.anthropic.com/news/claude-opus-55?utm_source=news",
         "snippet": "Claude Opus 5.5 é o modelo mais recente da Anthropic."},
        # duplicata canônica (http/www/query/fragmento)
        {"titulo": "Claude Opus 5.5 — Anthropic",
         "url": "http://anthropic.com/news/claude-opus-55#top",
         "snippet": "Duplicado do mesmo link (nao deve aparecer)."},
        # mesmo título normalizado, URL diferente
        {"titulo": "Claude Opus 5.5 — Anthropic!",
         "url": "https://outro.example/noticia",
         "snippet": "Mesmo titulo normalizado (nao deve aparecer)."},
        {"titulo": "Claude Opus 5.5 vs Claude Opus 5: diferenças",
         "url": "https://example.com/opus-55-vs-5",
         "snippet": "Comparação entre Claude Opus 5.5 e Claude Opus 5 em benchmarks."},
        {"titulo": "Anthropic anuncia Claude Opus 5.5",
         "url": "https://news.example/anthropic-opus",
         "snippet": "Anúncio oficial do Claude Opus 5.5."},
        {"titulo": "Benchmarks do Claude Opus 5.5",
         "url": "https://bench.example/opus",
         "snippet": "Resultados de benchmark do Claude Opus 5.5."},
        {"titulo": "Quinta fonte única (cortada pelo limite)",
         "url": "https://extra.example/quinta",
         "snippet": "Esta quinta fonte nao deve entrar no contexto nem nos cartoes."},
    ]
    calls = []

    def fake_buscar_web(consulta, limite=5, timeout=8.0):
        calls.append((consulta, limite))
        return list(web_fake)

    monkeypatch.setattr(rede_stdlib, "buscar_web", fake_buscar_web)
    captured = {}

    def fake_chat(self, system, user, **kwargs):
        captured["system"] = system
        captured["user"] = user
        captured["kwargs"] = kwargs
        return "Claude Opus 5.5 é mais novo que o Opus 5 [1][2]."

    monkeypatch.setattr(LLMBridgeRuntime, "chat", fake_chat)
    monkeypatch.delenv("MAKO_LLM_DISABLED", raising=False)

    out = tmp_path / "dedup_report.json"
    src = textwrap.dedent(f"""
        importar axia.nucleo;
        importar mako.core.registro;
        importar mako.core.agente_mako;
        fn principais() -> Unit @ cpu {{
            let parser = IntentDeltaParser.novo();
            let estado = fluxo_delta.abrir(bitemporal=true);
            let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true);
            let memoria = memoria_verbatim.abrir(bloco=256KiB, cache=4MiB, trilha=".mako/test_dedup.bin");
            let llm = ponte.llm_local(modelo="Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf", temperatura=0.45, max_tokens=420, timeout=30s);
            let caixa = portal.caixa();
            inicializar_registro();
            let r = responder_mensagem("qual a diferenca do Claude Opus 5.5 pro 5?", parser, estado, gate, memoria, llm, caixa, verdadeiro, "medio");
            relatorio("{out.as_posix()}", resultado=r);
        }}
    """)
    prog_path = tmp_path / "dedup_prog.ax"
    prog_path.write_text(src, encoding="utf-8")
    val, rt = run_program(parse_file(prog_path), workdir=tmp_path, entry="principais")
    rt.close()
    assert val is None or True
    rep = json.loads(out.read_text(encoding="utf-8"))
    res = json.loads(rep["resultado"])
    assert res["rota"] == "web"
    fontes = res["fontes"]
    assert 1 <= len(fontes) <= 4
    urls = [f["url"] for f in fontes]
    titulos = [f["titulo"] for f in fontes]
    assert len(urls) == len(set(urls)) and len(titulos) == len(set(titulos))
    assert all("extra.example" not in u for u in urls)
    assert all("outro.example" not in u for u in urls)
    assert "Fontes web consultadas" not in res["resposta"]
    assert "Resultados externos" not in res["resposta"]
    assert "Duplicado" not in res["resposta"] and "nao deve aparecer" not in res["resposta"]

    # prompt enviado ao LLM: <= 1200 chars de evidência, no maximo 4 fontes, sem bloco cru
    system = captured["system"]
    assert "Fontes web consultadas" not in system
    assert "extra.example" not in system and "outro.example" not in system
    linhas = [ln for ln in system.splitlines() if re.match(r"^\[\d\]\s", ln)]
    assert 1 <= len(linhas) <= 4
    assert sum(len(ln) for ln in linhas) <= 1200
    assert "[5]" not in system
    assert "NUNCA copie listas de fontes" in system
    assert "Resposta natural" not in res["resposta"]  # fake devolveu frase propria
    assert res["resposta"] == "Claude Opus 5.5 é mais novo que o Opus 5 [1][2]."
    assert res["resposta"] == json.loads(rep["resultado"])["ui"]["mensagens"][-1]["conteudo"]


# ---------------------------------------------------------------------------
# 3) Assunto externo => zero referências de código do repositório
# ---------------------------------------------------------------------------
def test_assunto_externo_zero_referencias_de_codigo_do_repo(app_offline):
    base = app_offline
    for msg in ("qual a diferenca do Claude Opus 5.5 pro 5?", "o que saiu de novo na Nvidia hoje?"):
        d = _chat(base, msg, depth="extremo", web=False)
        assert d["rota"] != "web" or "Busca Web [untrusted] + TaintGuard" in _steps(d)
        st = _steps(d)
        assert "Recuperação (código + memória)" not in st, (msg, st.keys())
        assert "Recuperação completa (Verbatim-Δ + código)" not in st
        assert "Referências de código (repositório)" not in d["resposta"]
        assert "agente_mako.ax" not in d["resposta"] and "README.md" not in d["resposta"]
        assert not any("mako/core/agente_mako.ax" in p.get("detalhe", "") or "README.md" in p.get("detalhe", "")
                       for p in d["passos"]), d["passos"]
    # mesmo com Web: Auto ligado (offline) e nível alto, não injeta código do repo
    d2 = _chat(base, "o que saiu de novo na Nvidia hoje?", depth="alto", web=True)
    assert d2["rota"] != "web" or "Busca Web [untrusted] + TaintGuard" in _steps(d2)
    assert "Recuperação (código + memória)" not in _steps(d2)
    assert "README.md" not in d2["resposta"] and "agente_mako.ax" not in d2["resposta"]


# ---------------------------------------------------------------------------
# 4) Anti-loop determinístico (runtime + `.ax`) e payload de amostragem
# ---------------------------------------------------------------------------
def test_anti_loop_detector_corta_repeticao_e_wrapper_ax(tmp_path):
    from axia_lang.stdlib.llm_driver import _cortar_loop_repeticao
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program

    assert _cortar_loop_repeticao("aprender, aprender, aprender, aprender...") == "aprender."
    assert _cortar_loop_repeticao("Eu vou aprender, aprender, aprender, aprender muito.") == "Eu vou aprender."
    assert _cortar_loop_repeticao(
        "Primeira frase completa. Agora vamos aprender, aprender, aprender, aprender..."
    ) == "Primeira frase completa."
    assert _cortar_loop_repeticao("Isso e muito bom, muito bom, muito bom, muito bom!") == "Isso e muito bom."
    normal = "Texto normal, sem nenhum loop de repeticao aqui."
    assert _cortar_loop_repeticao(normal) == normal

    out = tmp_path / "antiloop_report.json"
    src = textwrap.dedent(f"""
        importar axia.nucleo;
        importar mako.core.agente_mako;
        fn principais() -> Unit @ cpu {{
            let a: Texto = sistema.cortar_loop_repeticao("aprender, aprender, aprender, aprender...");
            let b: Texto = limpar_resposta_llm("Primeira frase completa. Agora vamos aprender, aprender, aprender, aprender...");
            relatorio("{out.as_posix()}", a=a, b=b);
        }}
    """)
    prog_path = tmp_path / "antiloop_prog.ax"
    prog_path.write_text(src, encoding="utf-8")
    val, rt = run_program(parse_file(prog_path), workdir=tmp_path, entry="principais")
    rt.close()
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["a"] == "aprender."
    assert rep["b"] == "Primeira frase completa."


def test_llm_driver_payload_anti_loop_e_aplica_guarda_pos_geracao(monkeypatch):
    from axia_lang.stdlib import llm_driver

    captured = {}

    class FakeResp:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [{"message": {"content": "aprender, aprender, aprender, aprender..."},
                             "finish_reason": "stop"}],
                "usage": {"completion_tokens": 7, "prompt_tokens": 9, "total_tokens": 16},
            }

    def fake_post(url, json=None, timeout=None):
        captured["url"] = url
        captured["payload"] = json
        return FakeResp()

    monkeypatch.setattr(llm_driver.requests, "post", fake_post)
    rt = llm_driver.MakoLLMRuntime(auto_start=False, idle_timeout_s=0)
    monkeypatch.setattr(rt, "wake", lambda: None)
    try:
        rec = rt.chat("sistema", "pergunta")
        assert rec["ok"] is True
        payload = captured["payload"]
        assert captured["url"].endswith("/v1/chat/completions")
        assert payload["repeat_penalty"] == pytest.approx(1.18)
        assert payload["repeat_last_n"] == 128
        assert payload["frequency_penalty"] == pytest.approx(0.25)
        assert payload["presence_penalty"] == pytest.approx(0.15)
        assert payload["temperature"] == pytest.approx(0.45)
        assert payload["top_p"] == pytest.approx(0.90)
        assert payload["max_tokens"] == 420
        assert rec["text"] == "aprender."
        assert rec["anti_loop_cut"] is True
    finally:
        rt.close()


# ---------------------------------------------------------------------------
# 5) Perfil de reasoner plugável (registro.ax + aba Módulos + /api/reasoner)
# ---------------------------------------------------------------------------
def test_reasoner_perfis_registro_modulos_e_endpoint(app_offline, tmp_path):
    from axia_lang.stdlib.llm_driver import find_intelligent_model

    fake = tmp_path / "Qwen2.5-3B-Instruct-Q4_K_M.gguf"
    fake.write_bytes(b"GGUF" + b"\x00" * 64)
    found = find_intelligent_model(tmp_path)
    assert found is not None and found.name == fake.name

    base = app_offline
    html = requests.get(base + "/", timeout=10).text
    js = requests.get(base + "/portal.js", timeout=10).text
    # UI de referência v0.6: página de Configurações com Motor, Hardware & Uso + seletor de modelo com flyout
    assert "Motor, Hardware & Uso" in js and "MX4-BitExact" in js
    assert 'id="btnModelPick"' in html and 'id="portalFly"' in html and 'id="view-settings"' in html
    assert "Mako Compacta · Llama.cpp CPU" in html and "function openEffortFlyout" in js

    info = requests.get(base + "/api/reasoner", timeout=10).json()
    assert info["ok"] is True and info["perfil"] == "compacto"
    assert info["threads"] == 6 and "Compacto" in info["rotulo"]
    assert info["download_cmd"].startswith("python -c ") and "Qwen/Qwen2.5-3B-Instruct-GGUF" in info["download_cmd"]
    assert "\n" not in info["download_cmd"]

    mods = requests.get(base + "/api/modules", timeout=10).json()
    reasoner = {m["slot"]: m for m in mods["modulos"]}["reasoner"]
    assert reasoner["provedor"] == "llama_server_lazy"
    assert "perfil=compacto" in reasoner["contrato"] and "threads=6" in reasoner["contrato"]

    # sem GGUF 3B/4B no cache real: selecionar Inteligente explica e devolve comando de 1 linha
    r = requests.post(base + "/api/reasoner", json={"perfil": "inteligente"}, timeout=10).json()
    assert r["perfil"] == "compacto"  # não troca silenciosamente para modelo ausente
    assert "nao encontrado" in r["msg"].lower() or "não encontrado" in r["msg"].lower()
    assert "Qwen/Qwen2.5-3B-Instruct-GGUF" in r["download_cmd"]

    # compacto continua ativo e funcional
    c = requests.post(base + "/api/reasoner", json={"perfil": "compacto"}, timeout=10).json()
    assert c["ok"] is True and c["perfil"] == "compacto"
    assert "Compacto" in c["msg"]
