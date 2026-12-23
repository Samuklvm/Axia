"""v0.4.1 Bloco 2 — módulo permanente `mako/core/padrao_excelencia.ax` (anti-slop).

Valida:
- detecção de pedido de construção por domínio (UI, Código/Sistemas/Apps,
  Arquitetura/Planos/Pesquisa) e inatividade em conversa casual;
- briefings silenciosos com todos os requisitos obrigatórios;
- auditoria determinística (TODO, FIXME, Lorem ipsum, ...resto, implemente aqui,
  transition: all, código truncado) com níveis Médio..Máximo;
- 1 refinamento silencioso no máximo (Médio..Máximo) com etapa discreta
  `Refino de Excelência · OK` e zero vazamento de `Auditoria:`/`Crítica:`;
- registro em `registro.ax` e documentação em `docs/mako/padrao_excelencia_anti_slop.md`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
MAKO_DIR = REPO_ROOT / "mako"
PE_AX = MAKO_DIR / "core" / "padrao_excelencia.ax"
REGISTRO_AX = MAKO_DIR / "core" / "registro.ax"
DOC_PE = REPO_ROOT / "docs" / "mako" / "padrao_excelencia_anti_slop.md"

LIMPO_UI = (
    "```html\n<!doctype html>\n<html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
    "<title>Cafeteria Aurora</title></head><body><main><h1>Cafeteria Aurora</h1>"
    "<p>Café especial torrado toda manhã no centro da cidade.</p>"
    "<button type=\"button\">Ver cardápio</button></main></body></html>\n```\n"
    "Landing page completa, responsiva e com estados de hover/focus/loading."
)
LIMPO_COD = (
    "```python\nfrom dataclasses import dataclass, field\n\n"
    "@dataclass\nclass Tarefa:\n    titulo: str\n    feita: bool = False\n\n"
    "class ListaTarefas:\n    def __init__(self) -> None:\n        self.itens: list[Tarefa] = []\n\n"
    "    def adicionar(self, titulo: str) -> Tarefa:\n        if not titulo.strip():\n"
    "            raise ValueError('titulo vazio')\n        t = Tarefa(titulo.strip())\n"
    "        self.itens.append(t)\n        return t\n\n"
    "    def concluir(self, indice: int) -> None:\n        if not 0 <= indice < len(self.itens):\n"
    "            raise IndexError('indice fora do intervalo')\n        self.itens[indice].feita = True\n```\n"
    "Sistema de tarefas completo, tipado e testável."
)
SUJO_UI = (
    "```html\n<div>TODO: montar o resto</div>\n```\n"
    "Lorem ipsum dolor sit amet. body { transition: all 200ms; }"
)
SUJO_COD = "```python\n# TODO: terminar\nprint('rascunho')\n"
CASUAL = "opa mako, eai? aprimorei ainda mais, testa ai"


@pytest.fixture(scope="module")
def pe_rt():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime

    prog = parse_file(PE_AX)
    rt = Runtime(prog, workdir=REPO_ROOT)
    for c in prog.consts:
        rt.scopes[0][c.name] = rt.eval_expr(c.value)
    yield rt
    rt.close()


def _fake_excelencia(system, user, kwargs):
    if "dashboard" in user:
        return "Texto com Lorem ipsum que nunca melhora."
    if "Ajustes obrigatórios de acabamento" in user:
        if "tarefas" in user or "Código/Sistemas/Apps" in system:
            return LIMPO_COD
        return LIMPO_UI
    if "cafeteria" in user or ("landing page" in user and "PADRÃO DE EXCELÊNCIA — UI" in system):
        return SUJO_UI
    if "tarefas" in user and "PADRÃO DE EXCELÊNCIA — Código" in system:
        return SUJO_COD
    if "PADRÃO DE EXCELÊNCIA" in system:
        return "Resposta limpa e objetiva."
    return "Tô bem sim, e você?"


def _run_cenarios(work: Path, monkeypatch, cenarios, fake_chat):
    """Executa cenários completos de responder_mensagem com LLM fake num único programa."""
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
    monkeypatch.delenv("MAKO_LLM_DISABLED", raising=False)
    monkeypatch.setenv("MAKO_WEB_OFFLINE", "1")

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
        "importar mako.core.registro;\n"
        "importar mako.core.agente_mako;\n"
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
def execucao_excelencia(tmp_path_factory):
    work = tmp_path_factory.mktemp("pe_b2")
    cenarios = [
        [("crie uma landing page moderna para uma cafeteria", "medio")],
        [("implemente um sistema de tarefas em python", "alto")],
        [("crie um dashboard de vendas em html", "medio")],
        [(CASUAL, "medio")],
    ]
    with pytest.MonkeyPatch.context() as mp:
        results, calls = _run_cenarios(work, mp, cenarios, _fake_excelencia)
    return {"results": results, "calls": calls}


def test_modulo_compila_e_detecta_pedido_de_construcao_por_dominio(pe_rt):
    from axia_lang.parser import parse_file
    from axia_lang.typechecker import check_program

    prog = parse_file(PE_AX)
    assert check_program(prog)["ok"] is True

    ui_msgs = [
        "crie uma landing page moderna para uma cafeteria",
        "faça um dashboard de vendas em html e css",
        "crie um componente de botão em html e css com hover",
        "quero um site responsivo para meu portfólio",
        "redesenhe a interface do painel de controle",
    ]
    codigo_msgs = [
        "implemente um sistema de tarefas em python com testes",
        "crie um script para renomear arquivos",
        "refatore o módulo de autenticação do meu sistema",
        "quero um app de notas com banco de dados",
        "corrige o bug da função de pagamento em javascript",
    ]
    arquitetura_msgs = [
        "crie um plano de arquitetura para um app de entregas",
        "faça uma pesquisa sobre banco de dados vetoriais com benchmark",
        "elabore um roadmap de migração com métricas",
        "quero um documento de arquitetura para o sistema",
    ]
    for msg in ui_msgs:
        assert pe_rt.call_ax_handler("detectar_pedido_construcao", [msg], {}) == "ui", msg
    for msg in codigo_msgs:
        assert pe_rt.call_ax_handler("detectar_pedido_construcao", [msg], {}) == "codigo", msg
    for msg in arquitetura_msgs:
        assert pe_rt.call_ax_handler("detectar_pedido_construcao", [msg], {}) == "arquitetura", msg

    casuais = [
        CASUAL,
        "oi, tudo bem?",
        "qual a sua opinião sobre café?",
        "me conta uma piada",
        "obrigado!",
        "me explica como funciona uma lista em python",
        "como criar uma landing page?",
        "escreva um poema sobre o mar",
        "quem é você?",
    ]
    for msg in casuais:
        assert pe_rt.call_ax_handler("detectar_pedido_construcao", [msg], {}) == "", msg
        assert pe_rt.call_ax_handler("eh_pedido_construcao", [msg], {}) is False, msg
    assert pe_rt.call_ax_handler("eh_pedido_construcao", ["crie uma landing page"], {}) is True


def test_briefings_silenciosos_por_dominio_com_requisitos_exigidos(pe_rt):
    ui = pe_rt.call_ax_handler("expandir_briefing_excelencia", ["crie uma landing page para uma cafeteria"], {})
    for token in ("PADRÃO DE EXCELÊNCIA", "identidade visual", "contraste", "hierarquia tipográfica",
                  "grid 4/8px", "conteúdo realista", "responsivo", "micro-interações GPU-puras",
                  "transition: all", "hover", "focus", "empty", "loading", "prefers-reduced-motion",
                  "Artifacts"):
        assert token in ui, token
    assert ui == pe_rt.call_ax_handler("expandir_briefing_dominio", ["ui"], {})

    cod = pe_rt.call_ax_handler("expandir_briefing_excelencia", ["implemente um sistema de tarefas em python"], {})
    for token in ("PADRÃO DE EXCELÊNCIA", "completo, executável", "TODO", "FIXME", "pass", "esqueleto",
                  "implemente aqui", "Lorem ipsum", "...resto", "truncado", "modular", "edge cases",
                  "tipagem", "Artifacts"):
        assert token in cod, token
    assert cod == pe_rt.call_ax_handler("expandir_briefing_dominio", ["codigo"], {})

    arq = pe_rt.call_ax_handler("expandir_briefing_excelencia", ["crie um plano de arquitetura para um app"], {})
    for token in ("PADRÃO DE EXCELÊNCIA", "concreto", "métricas", "trade-offs", "critérios de aceite",
                  "riscos", "fases", "alternativas"):
        assert token in arq, token
    assert arq == pe_rt.call_ax_handler("expandir_briefing_dominio", ["arquitetura"], {})

    assert pe_rt.call_ax_handler("expandir_briefing_excelencia", ["opa mako, eai? tudo certo?"], {}) == ""
    assert pe_rt.call_ax_handler("expandir_briefing_dominio", [""], {}) == ""


def test_auditoria_detecta_todos_os_marcadores_e_classifica_niveis(pe_rt):
    def audit(txt):
        return json.loads(pe_rt.call_ax_handler("auditar_qualidade_saida", [txt], {}))

    ok = audit("Resposta completa, executável e polida. Todo mundo gosta de café.")
    assert ok["nivel"] == "ok" and ok["problemas"] == 0 and ok["precisa_refino"] is False
    assert ok["score"] == 100 and ok["lista"] == ""

    casos = [
        ("TODO: terminar", "TODO"),
        ("FIXME: ajustar depois", "FIXME"),
        ("Lorem ipsum dolor sit amet", "Lorem ipsum"),
        ("Veja ...resto da lista", "...resto"),
        ("implemente aqui a lógica restante", "implemente aqui"),
        ("body { transition: all 200ms ease; }", "transition: all"),
        ("```python\nprint(1)\n", "código truncado"),
        ("Aqui está o texto completo...", "código truncado"),
    ]
    for txt, marcador in casos:
        r = audit(txt)
        assert marcador in r["lista"], (txt, r)
        assert r["precisa_refino"] is True and r["nivel"] != "ok", (txt, r)
        assert r["score"] < 100

    # níveis Médio..Máximo pela quantidade de problemas
    assert audit("TODO: x")["nivel"] == "medio"
    assert audit("TODO: x\nFIXME: y")["nivel"] == "alto"
    assert audit("TODO: x\nFIXME: y\nLorem ipsum")["nivel"] == "extremo"
    tudo = audit("TODO FIXME Lorem ipsum ...resto implemente aqui transition: all ```py\nx")
    assert tudo["nivel"] == "maximo" and tudo["problemas"] >= 6 and tudo["truncado"] is True


def test_refinamento_silencioso_unico_e_etapa_discreta(execucao_excelencia):
    results, calls = execucao_excelencia["results"], execucao_excelencia["calls"]
    # ordem dos cenários: [0] cafeteria/UI Médio (2), [1] tarefas/Código Alto (3),
    # [2] dashboard teimoso Médio (2), [3] casual Médio (1)
    assert len(calls) == 8

    # --- cenário 0: UI Médio: briefing no system + 1 refinamento silencioso ---
    c0 = calls[0:2]
    r0 = results[0][0]
    assert "PADRÃO DE EXCELÊNCIA" in c0[0]["system"]
    assert "identidade visual" in c0[0]["system"] and "transition: all" in c0[0]["system"]
    assert "Ajustes obrigatórios de acabamento" in c0[1]["user"]
    assert "TODO" in c0[1]["user"] and "Lorem ipsum" in c0[1]["user"] and "transition: all" in c0[1]["user"]
    assert "Auditoria:" not in c0[1]["system"] and "Crítica:" not in c0[1]["system"]
    assert "Auditoria:" not in c0[1]["user"] and "Crítica:" not in c0[1]["user"]
    assert r0["resposta"] == LIMPO_UI
    for proibido in ("TODO", "Lorem ipsum", "transition: all", "Auditoria:", "Crítica:"):
        assert proibido not in r0["resposta"], proibido
    ref0 = [p for p in r0["passos"] if p["nome"] == "Refino de Excelência · OK"]
    assert len(ref0) == 1
    assert "1 refinamento silencioso" in ref0[0]["detalhe"] and "domínio=ui" in ref0[0]["detalhe"]
    assert "Auditoria:" not in ref0[0]["detalhe"] and "Crítica:" not in ref0[0]["detalhe"]
    assert r0["ui"]["mensagens"][-1]["passos"] == r0["passos"]
    assert r0["code_refs"] == []

    # --- cenário 1: Código Alto: plano + final + exatamente 1 refinamento ---
    c1 = calls[2:5]
    r1 = results[1][0]
    assert "Código/Sistemas/Apps" in c1[0]["system"] and "PADRÃO DE EXCELÊNCIA" in c1[0]["system"]
    assert "Ajustes obrigatórios de acabamento" in c1[-1]["user"]
    assert r1["resposta"] == LIMPO_COD
    assert "TODO" not in r1["resposta"]
    assert any(p["nome"] == "Refino de Excelência · OK" for p in r1["passos"])

    # --- cenário 2: nunca 2 refinamentos (mesmo se o refino continuar ruim) ---
    c2 = calls[5:7]
    r2 = results[2][0]
    assert len(c2) == 2 and "Ajustes obrigatórios de acabamento" in c2[1]["user"]
    ref2 = [p for p in r2["passos"] if p["nome"] == "Refino de Excelência · OK"]
    assert len(ref2) == 1 and "1 refinamento silencioso" in ref2[0]["detalhe"]
    assert "Lorem ipsum" in r2["resposta"]  # sem loop infinito de refino


def test_conversa_casual_nao_ativa_briefing_nem_refino(execucao_excelencia):
    results, calls = execucao_excelencia["results"], execucao_excelencia["calls"]
    c3 = calls[7]
    r3 = results[3][0]
    assert len(calls) == 8 and len(c3) > 0
    assert "PADRÃO DE EXCELÊNCIA" not in c3["system"]
    assert not any("Refino de Excelência" in p["nome"] for p in r3["passos"])
    assert r3["code_refs"] == []
    assert r3["resposta"] == "Tô bem sim, e você?"


def test_registro_e_documentacao_padrao_excelencia():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import run_program

    prog = parse_file(REGISTRO_AX)
    val, rt = run_program(prog, workdir=REPO_ROOT, entry="verificar_integracao_excelencia")
    rt.close()
    out = str(val)
    assert out.startswith("INTEGRACAO_EXCELENCIA=OK")
    assert "anti_slop=padrao_excelencia_v1" in out
    assert "[excelencia] padrao_excelencia.ax" in out
    # 5 slots preservados
    for slot in ("[cortex] axia_q16_v6", "[reasoner] llama_server_lazy", "[memoria] verbatim_delta_dbsp",
                 "[codec] ghp_banach_v1", "[ferramentas] busca_web_untrusted"):
        assert slot in out, slot

    val4, rt4 = run_program(prog, workdir=REPO_ROOT, entry="verificar_integracao_gen4")
    rt4.close()
    out4 = str(val4)
    assert "INTEGRACAO_GEN4=OK" in out4 and "anti_slop=padrao_excelencia_v1" in out4
    src = REGISTRO_AX.read_text(encoding="utf-8")
    assert "padrao_excelencia" in src and "catalogo_excelencia" in src

    assert DOC_PE.is_file()
    doc = DOC_PE.read_text(encoding="utf-8")
    for token in ("padrao_excelencia.ax", "detectar_pedido_construcao", "expandir_briefing_excelencia",
                  "auditar_qualidade_saida", "Refino de Excelência · OK", "transition: all",
                  "Lorem ipsum", "code_refs", "montar_historico_n", "últimos 6 turnos"):
        assert token in doc, token
