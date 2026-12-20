"""v0.4.1 Bloco 2 — conversa limpa: roles estruturados, sanitização de legado e code_refs.

Valida:
- histórico ao LLM como array estruturado de roles (system/user/assistant), nunca bloco
  achatado "Operador:/Aria:";
- payload real do backend (`AriaLLMRuntime.chat`) com mensagens system/user/assistant/user;
- sanitização de histórico legado (últimos 6 turnos limpos; remove Referências de código,
  Auditoria Sheaf, Conclusão Sheaf, Crítica:, [1]..[6]);
- `code_refs == []` para saudação/conversa geral ("opa aria, eai? aprimorei ainda mais, testa ai")
  e retriever local só com pedido explícito de inspeção de código/arquivos do projeto;
- referências só no campo estruturado `code_refs` (Linha do Tempo), nunca no texto.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARIA_DIR = REPO_ROOT / "aria"
AGENTE_AX = ARIA_DIR / "core" / "agente_aria.ax"
STUDIO_AX = ARIA_DIR / "ui" / "aria_studio.ax"
SAUDACAO = "opa aria, eai? aprimorei ainda mais, testa ai"
PERGUNTA_INSPECAO = "Como funciona o Portal DBSP no portal_compiler e na arquitetura da Axia?"
LIMPO_UI = (
    "```html\n<!doctype html>\n<html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
    "<title>Cafeteria Aurora</title></head><body><main><h1>Cafeteria Aurora</h1>"
    "<p>Café especial torrado toda manhã.</p></main></body></html>\n```\n"
    "Landing page completa e responsiva."
)
SUJO_UI = "```html\n<div>TODO: montar</div>\n```\nLorem ipsum dolor sit amet. transition: all 200ms;"
LIMPO_COD = (
    "```python\nclass Agenda:\n    def __init__(self) -> None:\n        self.itens: list[str] = []\n\n"
    "    def adicionar(self, titulo: str) -> None:\n        if not titulo.strip():\n"
    "            raise ValueError('vazio')\n        self.itens.append(titulo.strip())\n```\n"
    "Agenda completa e tipada."
)
SUJO_COD = "```python\n# TODO: terminar\nprint('rascunho')\n"


def _fake_conversa(system, user, kwargs):
    if "agenda" in user.lower():
        if "Ajustes obrigatórios de acabamento" in user:
            return LIMPO_COD
        return SUJO_COD if "PADRÃO DE EXCELÊNCIA" in system else "Agenda organizada por ordem de chegada."
    if "dashboard" in user.lower():
        return "Texto com Lorem ipsum que nunca melhora."
    if "Ajustes obrigatórios de acabamento" in user:
        return LIMPO_UI
    if "PADRÃO DE EXCELÊNCIA — UI" in system and ("cafeteria" in user or "landing page" in user):
        return SUJO_UI
    if "Portal DBSP" in user:
        return "O Portal DBSP compila templates reativos com estado verificado."
    if "paleta de cores" in user:
        return "Use tons de verde-sálvia e creme."
    return "Tudo certo por aqui."


def _run_cenarios(work: Path, monkeypatch, cenarios, fake_chat):
    from axia_lang.parser import parse_file
    from axia_lang.runtime import LLMBridgeRuntime, run_program

    calls = []

    def wrapped(self, system, user, **kwargs):
        calls.append({"system": system, "user": user, "historico": kwargs.get("historico"),
                      "kwargs": dict(kwargs)})
        return fake_chat(system, user, kwargs)

    monkeypatch.setattr(LLMBridgeRuntime, "chat", wrapped)
    monkeypatch.setattr(LLMBridgeRuntime, "disponivel", lambda self: True)
    monkeypatch.setattr(LLMBridgeRuntime, "esta_dormindo", lambda self: False)
    monkeypatch.setattr(LLMBridgeRuntime, "ram_mb", lambda self: 0.0)
    monkeypatch.delenv("ARIA_LLM_DISABLED", raising=False)
    monkeypatch.setenv("ARIA_WEB_OFFLINE", "1")

    work.mkdir(parents=True, exist_ok=True)
    linhas = []
    out_map = []
    for si, turns in enumerate(cenarios):
        linhas.append(f"    let caixa_{si} = portal.caixa();\n")
        outs = []
        for ti, (msg, depth) in enumerate(turns):
            out_file = work / f"s{si}_t{ti}.json"
            outs.append(out_file)
            linhas.append(
                f"    let r_{si}_{ti} = responder_mensagem({json.dumps(msg, ensure_ascii=False)}, parser, estado, gate, memoria, llm, caixa_{si}, falso, {json.dumps(depth)});\n"
                f"    relatorio({json.dumps(out_file.as_posix())}, resultado=r_{si}_{ti});\n"
            )
        out_map.append(outs)
    mem_path = (work / "mem.bin").as_posix()
    src = (
        "importar axia.nucleo;\n"
        "importar aria.core.registro;\n"
        "importar aria.core.agente_aria;\n"
        "fn principais() -> Unit @ cpu {\n"
        "    let parser = IntentDeltaParser.novo();\n"
        "    let estado = fluxo_delta.abrir(bitemporal=true);\n"
        "    let gate = portao.configurar(anti_alucinacao=true, anti_falsa_recusa=true);\n"
        f'    let memoria = memoria_verbatim.abrir(bloco=256KiB, cache=4MiB, trilha="{mem_path}");\n'
        '    let llm = ponte.llm_local(modelo="Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf", temperatura=0.45, max_tokens=420, timeout=30s);\n'
        "    inicializar_registro();\n"
        + "".join(linhas)
        + "}\n"
    )
    prog_path = work / "prog.ax"
    prog_path.write_text(src, encoding="utf-8")
    val, rt = run_program(parse_file(prog_path), workdir=work, entry="principais")
    rt.close()
    results = []
    for outs in out_map:
        cen = []
        for f in outs:
            rep = json.loads(f.read_text(encoding="utf-8"))
            raw = rep["resultado"]
            cen.append(json.loads(raw) if isinstance(raw, str) else raw)
        results.append(cen)
    return results, calls


@pytest.fixture(scope="module")
def execucao_conversa(tmp_path_factory):
    # cenários: [0] saudação extremo (2 chamadas), [1] saudação padrão (1),
    # [2] 2 turnos: landing page médio (2) + paleta médio (1),
    # [3] inspeção explícita extremo (2), [4] conceitual extremo (2),
    # [5] código médio: briefing + 1 refino silencioso (2)
    work = tmp_path_factory.mktemp("conv_b2")
    cenarios = [
        [(SAUDACAO, "extremo")],
        [(SAUDACAO, "padrao")],
        [("crie uma landing page moderna para uma cafeteria", "medio"),
         ("e qual paleta de cores combina com ela?", "medio")],
        [(PERGUNTA_INSPECAO, "extremo")],
        [("me explica a arquitetura da Axia", "extremo")],
        [("implemente uma agenda de contatos em python", "medio")],
    ]
    with pytest.MonkeyPatch.context() as mp:
        results, calls = _run_cenarios(work, mp, cenarios, _fake_conversa)
    return {"results": results, "calls": calls}


# ---------------------------------------------------------------------------
# 1) Runtime Python: array estruturado de roles + sanitização de legado + payload real
# ---------------------------------------------------------------------------
def test_historico_roles_estruturados_sanitizacao_legada_e_limite_6_turnos():
    from axia_lang.runtime import _historico_para_mensagens

    # array JSON estruturado (como o .ax envia)
    estruturado = json.dumps([
        {"role": "user", "content": "oi aria"},
        {"role": "assistant", "content": "Aria: oi! tudo bem? [1]"},
        {"role": "user", "content": "me explica X"},
        {"role": "assistant", "content": "X é assim [1][2]."},
    ], ensure_ascii=False)
    msgs = _historico_para_mensagens(estruturado)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[0]["content"] == "oi aria"
    assert msgs[1]["content"] == "oi! tudo bem?"
    assert msgs[3]["content"] == "X é assim."

    # lista Python com vazamentos legados: Referências de código, Auditoria Sheaf,
    # Conclusão Sheaf, Crítica: e [1]..[6] somem fora de blocos de código
    sujo = [
        {"role": "user", "content": "pergunta [1]"},
        {"role": "assistant", "content": (
            "Resposta util [1][2].\n\n"
            "**Referências de código (repositório):** aria/core/agente_aria.ax:10, README.md:2\n"
            "Auditoria Sheaf-⊢/DBSP: ok\n"
            "Conclusão Sheaf: tudo certo\n"
            "Crítica:\n- ponto interno 1\n- ponto interno 2\n"
        )},
    ]
    limpo = _historico_para_mensagens(sujo)
    assert [m["role"] for m in limpo] == ["user", "assistant"]
    assert "[1]" not in limpo[0]["content"]
    assert limpo[1]["content"].startswith("Resposta util.")
    for proibido in ("Referências de código", "Auditoria Sheaf", "Conclusão Sheaf", "Crítica:",
                     "ponto interno", "agente_aria.ax", "[1]", "[2]", "[6]"):
        assert proibido not in limpo[1]["content"], proibido

    # bloco de código é preservado (inclusive "Crítica: [1]" literal dentro das cercas)
    com_codigo = _historico_para_mensagens([
        {"role": "user", "content": "me mostra um exemplo"},
        {"role": "assistant", "content": "```python\nprint('Crítica: [1] literal')\n```\nFim [6]."},
    ])
    assert [m["role"] for m in com_codigo] == ["user", "assistant"]
    assert "Crítica: [1] literal" in com_codigo[1]["content"]
    assert com_codigo[1]["content"].endswith("Fim.") and "[6]" not in com_codigo[1]["content"].split("```")[-1]

    # texto legado achatado "Operador:/Aria:" (compatibilidade + sanitização)
    hist = (
        "Operador: oi aria\n"
        "Aria: oi! tudo bem?\n"
        "Operador: me explica X\n"
        "Aria: Aria: X é assim.\n"
        "Operador: e o resto?\n"
    )
    msgs = _historico_para_mensagens(hist)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[3]["content"] == "X é assim."
    assert _historico_para_mensagens("") == []
    assert _historico_para_mensagens("Operador: sozinho") == []

    legado = "Operador: oi\nAria: resposta **Referências de código (repositório):** a:1\n"
    leg = _historico_para_mensagens(legado)
    assert [m["role"] for m in leg] == ["user", "assistant"]
    assert "Referências" not in leg[1]["content"] and "a:1" not in leg[1]["content"]

    # últimos 6 turnos (12 mensagens) no máximo
    dez_turnos = []
    for i in range(10):
        dez_turnos.append({"role": "user", "content": f"pergunta {i}"})
        dez_turnos.append({"role": "assistant", "content": f"resposta {i}"})
    cap = _historico_para_mensagens(dez_turnos)
    assert len(cap) == 12
    assert [m["role"] for m in cap] == ["user", "assistant"] * 6
    assert cap[0]["content"] == "pergunta 4" and cap[-1]["content"] == "resposta 9"


def test_llm_bridge_e_backend_recebem_roles_estruturados_no_payload(monkeypatch):
    from types import SimpleNamespace
    from axia_lang.runtime import LLMBridgeRuntime
    from axia_lang.stdlib import llm_driver

    # 1) LLMBridgeRuntime.chat converte o JSON do .ax em lista de mensagens e envia history ao backend
    bridge = LLMBridgeRuntime(SimpleNamespace(audit={}), temperatura=0.4)
    captured = {}

    class FakeBackend:
        def chat(self, system, user, **kwargs):
            captured.update({"system": system, "user": user, **kwargs})
            return {"ok": True, "text": "ok"}

    monkeypatch.setattr(bridge, "_ensure", lambda: FakeBackend())
    raw = json.dumps([
        {"role": "user", "content": "oi [1]"},
        {"role": "assistant", "content": "olá [2]\nAuditoria Sheaf: ok"},
    ], ensure_ascii=False)
    out = bridge.chat("SYS", "USER", historico=raw)
    assert out == "ok"
    assert captured["system"] == "SYS" and captured["user"] == "USER"
    hist = captured["history"]
    assert isinstance(hist, list)
    assert [m["role"] for m in hist] == ["user", "assistant"]
    assert "[1]" not in hist[0]["content"] and "[2]" not in hist[1]["content"]
    assert "Auditoria Sheaf" not in hist[1]["content"]

    # 2) payload real do AriaLLMRuntime.chat: messages = [system, user, assistant, ..., user]
    inst = object.__new__(llm_driver.AriaLLMRuntime)
    inst._closed = False
    inst.wake = lambda: None
    inst.base_url = "http://127.0.0.1:9"
    inst.seed = 42
    inst.request_timeout_s = 5.0
    inst.calls = []
    inst._last_activity = 0.0
    payload_cap = {}

    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [{"message": {"content": "resposta final"}, "finish_reason": "stop"}],
                "usage": {"completion_tokens": 2, "prompt_tokens": 8, "total_tokens": 10},
            }

    def fake_post(url, json=None, timeout=None):
        payload_cap["url"] = url
        payload_cap.update(json or {})
        return FakeResp()

    monkeypatch.setattr(llm_driver.requests, "post", fake_post)
    rec = inst.chat(
        "SYS", "USER",
        history=[{"role": "user", "content": "oi [1]"},
                 {"role": "assistant", "content": "olá\nConclusão Sheaf: ok"}],
    )
    assert rec["ok"] is True and rec["text"] == "resposta final"
    msgs = payload_cap["messages"]
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]
    assert msgs[0] == {"role": "system", "content": "SYS"}
    assert msgs[-1] == {"role": "user", "content": "USER"}
    assert "[1]" not in msgs[1]["content"]
    assert "Conclusão Sheaf" not in msgs[2]["content"]
    blob = json.dumps(msgs, ensure_ascii=False)
    assert "Aria:" not in blob and "Operador:" not in blob


# ---------------------------------------------------------------------------
# 2) .ax: montar_historico_n e sanitizar_historico_conteudo
# ---------------------------------------------------------------------------
def test_ax_montar_historico_n_array_de_roles_limpo_e_limitado():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import CaixaRuntime, Runtime

    prog = parse_file(AGENTE_AX)
    rt = Runtime(prog, workdir=REPO_ROOT)
    for c in prog.consts:
        rt.scopes[0][c.name] = rt.eval_expr(c.value)
    try:
        sujo = (
            "Resposta util [1][2].\n\n"
            "**Referências de código (repositório):** aria/core/agente_aria.ax:10\n"
            "Auditoria Sheaf-⊢: ok\nConclusão Sheaf: ok\nCrítica:\n- interno 1\n"
        )
        limpo = rt.call_ax_handler("sanitizar_historico_conteudo", [sujo], {})
        assert limpo.startswith("Resposta util.")
        for proibido in ("Referências de código", "Auditoria Sheaf", "Conclusão Sheaf", "Crítica:", "interno 1", "[1]", "[2]"):
            assert proibido not in limpo, proibido
        codigo = "Veja:\n```python\nprint('Crítica: [1] literal')\n```\nFim [1]."
        limpo_cod = rt.call_ax_handler("sanitizar_historico_conteudo", [codigo], {})
        assert "Crítica: [1] literal" in limpo_cod and limpo_cod.endswith("Fim.")

        caixa = CaixaRuntime()
        for i in range(8):
            caixa.anexar("mensagens", json.dumps({"id": "u", "papel": "usuario", "conteudo": f"pergunta {i} [1]"}, ensure_ascii=False))
            conteudo = f"resposta {i} [2]" + ("\nReferências de código: a:1\nAuditoria Sheaf: ok" if i == 7 else "")
            caixa.anexar("mensagens", json.dumps({"id": "a", "papel": "aria", "conteudo": conteudo}, ensure_ascii=False))
        hist_raw = rt.call_ax_handler("montar_historico_n", [caixa, 12], {})
        assert isinstance(hist_raw, str) and hist_raw.startswith("[")
        hist = json.loads(hist_raw)
        assert len(hist) == 12, "últimos 6 turnos = 12 mensagens"
        assert [m["role"] for m in hist] == ["user", "assistant"] * 6
        assert hist[0]["content"] == "pergunta 2"
        assert hist[-1]["content"] == "resposta 7"
        blob = json.dumps(hist, ensure_ascii=False)
        for proibido in ("Aria:", "Operador:", "Referências de código", "Auditoria Sheaf", "[1]", "[2]"):
            assert proibido not in blob, proibido
    finally:
        rt.close()


# ---------------------------------------------------------------------------
# 3) Pipeline completo (.ax) com LLM fake: saudação, conversa geral, inspeção explícita
# ---------------------------------------------------------------------------
def test_saudacao_conversa_geral_e_inspecao_explicita_com_code_refs_estruturado(execucao_conversa):
    results, calls = execucao_conversa["results"], execucao_conversa["calls"]
    # ordem: [0] saudação extremo (2 chamadas), [1] saudação padrão (1), [2] 2 turnos (3),
    # [3] inspeção explícita extremo (2), [4] conceitual extremo (2), [5] código médio (2)
    assert len(calls) == 12

    # (a) saudação no nível Extremamente Alto: nenhum recuperador, code_refs == []
    d = results[0][0]
    assert d["code_refs"] == []
    assert "Referências de código" not in d["resposta"]
    assert not any("Recuperação" in p["nome"] for p in d["passos"])
    assert not any("Refino de Excelência" in p["nome"] for p in d["passos"])
    assert d["ui"]["mensagens"][-1]["code_refs"] == []
    assert calls[0]["historico"] == "[]"

    # (b) saudação no modo Padrão/Auto: Baixo, sem briefing e sem refino
    db = results[1][0]
    assert db["profundidade_efetiva"] == "baixo"
    assert db["code_refs"] == []
    assert "PADRÃO DE EXCELÊNCIA" not in calls[2]["system"]

    # (c) dois turnos: construção no Médio (briefing + refino) e follow-up casual;
    # histórico do 2º turno chega ao LLM como array JSON de roles, nunca "Aria:/Operador:"
    c_dois = calls[3:6]
    assert "PADRÃO DE EXCELÊNCIA" in c_dois[0]["system"]
    assert "Ajustes obrigatórios de acabamento" in c_dois[1]["user"]
    assert "PADRÃO DE EXCELÊNCIA" not in c_dois[2]["system"]
    r0, r1 = results[2]
    assert r0["code_refs"] == []
    assert r0["resposta"] == LIMPO_UI
    assert any(p["nome"] == "Refino de Excelência · OK" for p in r0["passos"])
    assert not any(p["nome"] == "Refino de Excelência · OK" for p in r1["passos"])
    assert r1["resposta"] == "Use tons de verde-sálvia e creme."
    raw_hist = c_dois[2]["historico"]
    assert isinstance(raw_hist, str) and raw_hist.startswith("[")
    hist = json.loads(raw_hist)
    assert [m["role"] for m in hist] == ["user", "assistant"]
    assert hist[0]["content"] == "crie uma landing page moderna para uma cafeteria"
    assert hist[1]["content"] == LIMPO_UI
    assert "Aria:" not in raw_hist and "Operador:" not in raw_hist

    # (d) inspeção explícita de código do projeto no Extremo: refs só em code_refs
    dd = results[3][0]
    assert isinstance(dd["code_refs"], list) and len(dd["code_refs"]) > 0
    assert all(":" in ref for ref in dd["code_refs"])
    assert "Referências de código" not in dd["resposta"]
    assert "portal_compiler.py" not in dd["resposta"]
    assert "Recuperação (código + memória)" in {p["nome"] for p in dd["passos"]}
    assert dd["ui"]["mensagens"][-1]["code_refs"] == dd["code_refs"]
    final_step = {p["nome"]: p for p in dd["passos"]}["Citações e Sheaf-⊢ (final)"]["detalhe"]
    assert f"referências de código={len(dd['code_refs'])}" in final_step

    # (e) pergunta conceitual sobre a Axia (sem pedido explícito de inspeção): zero refs
    de = results[4][0]
    assert de["code_refs"] == []
    assert not any("Recuperação" in p["nome"] for p in de["passos"])


def test_construcao_codigo_medio_dispara_briefing_e_um_refino_silencioso(execucao_conversa):
    # Código/Sistemas/Apps no Médio: briefing + refino único e indentação do código preservada
    results, calls = execucao_conversa["results"], execucao_conversa["calls"]
    c5 = calls[10:12]
    r = results[5][0]
    assert len(c5) == 2
    assert "PADRÃO DE EXCELÊNCIA — Código/Sistemas/Apps" in c5[0]["system"]
    assert "Ajustes obrigatórios de acabamento" in c5[1]["user"]
    assert r["resposta"] == LIMPO_COD
    assert "TODO" not in r["resposta"]
    assert any(p["nome"] == "Refino de Excelência · OK" for p in r["passos"])
    assert r["code_refs"] == []


# ---------------------------------------------------------------------------
# 4) UI de referência v0.5: chat seguro + code_refs como campo estruturado no backend
# ---------------------------------------------------------------------------
def test_ui_chat_referencia_renderiza_conteudo_limpo_e_code_refs_estruturado():
    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program

    src = STUDIO_AX.read_text(encoding="utf-8")
    prog = parse_file(STUDIO_AX)
    assert check_program(prog)["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))
    # UI oficial é aria_studio_reference.html (sem Linha do Tempo/code_refs colados no corpo markdown)
    assert "aria_studio_reference.html" in src
    assert 'id="chatCol"' in html and 'id="chatScroll"' in html and 'id="composerTa"' in html
    assert ".aria-prose {" in css and ".user-bubble {" in css
    assert "function renderMarkdownHtml" in js and "function escapeHtml" in js
    assert "function applyStatusUi" in js and "function buildMsg" in js and "function renderChat" in js
    assert "Referências de código (repositório)" not in src
    # code_refs continua campo estruturado no backend (.ax), nunca concatenado no texto da resposta
    agente_src = AGENTE_AX.read_text(encoding="utf-8")
    assert "code_refs" in agente_src
    assert "Referências de código (repositório):** " + "refs" not in agente_src
