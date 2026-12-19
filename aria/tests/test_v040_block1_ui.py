"""v0.4.0 Bloco 1 — higiene da fala da Aria e redesign anti-slop da Aria Studio."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARIA_DIR = REPO_ROOT / "aria"
STUDIO_AX = ARIA_DIR / "ui" / "aria_studio.ax"


@pytest.fixture(scope="module")
def runtime_agente():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime

    prog = parse_file(ARIA_DIR / "core" / "agente_aria.ax")
    rt = Runtime(prog, workdir=REPO_ROOT)
    yield rt
    rt.close()


def test_sanitizar_resposta_final_remove_auditoria_critica_e_preserva_codigo(runtime_agente):
    rt = runtime_agente
    sujo = (
        "Claro — aqui está a explicação que você pediu.\n\n"
        "Auditoria Sheaf-⊢/DBSP: ok\n"
        "Conclusão Sheaf: tudo certo\n"
        "Crítica:\n- ponto interno 1\n- ponto interno 2\n"
        "Erro omissão: nada relevante\n"
        "Afirmação nula: exemplo\n"
        "Fontes úteis:\n[1] exemplo\n"
        "Referências arquivos: [2]\n"
    )
    limpo = rt.call_ax_handler("sanitizar_resposta_final", [sujo], {})
    assert limpo.strip() == "Claro — aqui está a explicação que você pediu."
    for proibido in ("Auditoria Sheaf", "Conclusão Sheaf", "Crítica:", "Erro omissão", "Afirmação nula", "Fontes úteis", "Referências arquivos", "ponto interno"):
        assert proibido not in limpo, proibido

    # bloco legado de verificação anexado ao final do texto
    legado = "Resposta útil ao usuário.\n\n_Verificação completa (DBSP/Sheaf-⊢): ok._"
    assert rt.call_ax_handler("sanitizar_resposta_final", [legado], {}) == "Resposta útil ao usuário."

    # código dentro de cercas ``` nunca é mutilado
    codigo = "Veja o exemplo:\n```python\nprint('Crítica: literal dentro de código')\n```\nFim."
    assert rt.call_ax_handler("sanitizar_resposta_final", [codigo], {}) == codigo

    # texto saudável permanece intacto
    saudavel = "Uma lista em Python é uma sequência ordenada e mutável. Exemplo: `[1, 2, 3]`."
    assert rt.call_ax_handler("sanitizar_resposta_final", [saudavel], {}) == saudavel


def test_agente_nao_concatena_auditoria_no_texto_final():
    src = (ARIA_DIR / "core" / "agente_aria.ax").read_text(encoding="utf-8")
    assert "sanitizar_resposta_final(cortar_loop_repeticao(resposta))" in src
    for proibido in (
        'txt_m = txt_m + "\\n\\n_Verificação Sheaf',
        'txt_a = txt_a + "\\n\\n_Verificação determinística',
        'txt_e = txt_e + "\\n\\n_Auditoria Sheaf',
        'txt_x = txt_x + "\\n\\n_Verificação completa',
    ):
        assert proibido not in src, proibido
    assert "Notas internas de verificação (NUNCA" in src
    assert "nunca invente 'versões bitemporais' ou 'Google Cloud'" in src


def test_ui_anti_slop_icones_popover_rodape_e_acabamento_editorial():
    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program

    src = STUDIO_AX.read_text(encoding="utf-8")
    prog = parse_file(STUDIO_AX)
    assert check_program(prog)["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # 1) cabeçalho da Aria sem os 4 botões de texto; rodapé com barra de ícones SVG 15px
    ini = html.index("answer-meta")
    fim = html.index("timeline", ini)
    cabecalho = html[ini:fim]
    for texto_antigo in ("Copiar", "Regenerar", "Salvar na Memória", "Artifact"):
        assert texto_antigo not in cabecalho, texto_antigo
    assert "answer-autor" in cabecalho and "answer-hora" in cabecalho
    assert "msg-icon-bar" in html and "aria-actions" in html and "user-actions" in html
    for classe in ("copy-answer", "regenerate-btn", "save-memory-btn", "open-artifact-msg-btn", "copy-user-msg", "edit-msg-btn"):
        assert classe in html, classe
    assert ".msg-icon-bar { display: flex; align-items: center; gap: 2px; margin-top: 8px; opacity: 0.45;" in css
    assert ".msg-row:hover .msg-icon-bar, .msg-icon-bar:focus-within { opacity: 1; }" in css
    assert ".msg-icon-bar .msg-action .ax-icone, .msg-icon-bar .copy-answer .ax-icone, .msg-icon-btn .ax-icone { width: 15px !important; height: 15px !important;" in css
    assert "border: 0 !important" in css and "background: transparent !important" in css

    # 2) menu ••• como popover flutuante real (fixed, z-index 999, vidro, sombra, itens verticais)
    assert "session-popover" in html and "session-pop-menu-title" in html
    for item in ("session-pop-pin", "session-pop-item session-rename-btn", "session-export-md", "session-export-json", "session-pop-delete"):
        assert item in html, item
    for label in ("Fixar no topo", "Renomear", "Exportar .md", "Exportar .json", "Excluir"):
        assert label in html, label
    assert ".session-popover { position: fixed;" in css and "z-index: 999;" in css
    assert "border: 1px solid rgba(255, 255, 255, 0.12);" in css
    assert "box-shadow: 0 24px 64px rgba(0, 0, 0, 0.58)" in css
    assert ".session-tools { display: none !important; }" in css
    # ações usam o id do popover e não mais o laço removido
    assert "sessao_id: sessao_menu_id" in src
    assert 'class="session-tool"' not in src and 'class="session-tools"' not in src
    # popover abre via JS e fecha com clique fora/Esc
    assert "session-menu-btn" in js and "sessao_menu_aberta" in js and "getBoundingClientRect" in js
    assert 'if (store.get("sessao_menu_aberta")) { store.apply({ sessao_menu_aberta: false }); ev.preventDefault(); return; }' in js

    # 3) rodapé da sidebar sem corte
    assert ".sidebar { flex: 0 0 248px; height: 100%; max-height: 100%; min-height: 0; box-sizing: border-box;" in css
    assert ".side-footer { flex: 0 0 auto; margin-top: 0; padding: 12px 14px 16px;" in css
    assert "Axia v0.4.1-alpha · .ax" in html and ">Viva<" in html and ">Estático<" in html and ">Claro<" in html

    # 4) acabamento de estúdio editorial de luxo
    assert "background: rgba(9, 13, 24, 0.84) !important;" in css
    assert "--ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);" in css and "backdrop-filter: none !important;" in css
    assert "box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 8px 24px rgba(2, 6, 18, 0.28) !important;" in css
    assert "padding: 18px 22px !important;" in css
    assert "color: rgba(186, 230, 253, 0.85) !important;" in css
    assert ".composer { box-shadow: 0 20px 52px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.06) !important;" in css
    assert "backdrop-filter: blur(16px) saturate(1.2);" in css and "--border-accent: rgba(103, 232, 249, 0.32);" in css
    # funcionalidades preservadas
    assert 'id="btn-anexar"' in html and 'id="btn-parar"' in html and "palette-overlay" in html and "artifact-panel" in html
    # ícones SVG novos presentes no compilador
    for ic in ('"edit":', '"pin":', '"download":', '"more":'):
        assert ic in (REPO_ROOT / "axia_lang" / "portal_compiler.py").read_text(encoding="utf-8"), ic


def test_v041_design_system_gpu_puro_60_120fps():
    """v0.4.1 Bloco 1: zero blur no scroll, zero transition:all, canvas 30fps, streaming direcionado."""
    import re

    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program

    src = STUDIO_AX.read_text(encoding="utf-8")
    compiled = compile_portal_program(parse_file(STUDIO_AX), source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # 1) proibido transition: all; apenas transform/opacity/background-color/border-color
    assert "transition: all" not in src
    assert "transition: all" not in css
    permitidas = ("transform", "opacity", "background-color", "border-color", "none")
    for tr in re.findall(r"transition\s*:\s*([^;}]+)", css):
        for parte in tr.split(","):
            assert any(parte.strip().startswith(p) for p in permitidas), tr

    # 2) tokens exatos + keyframes msgEnter
    for token in (
        "--ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1);",
        "--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);",
        "--ease-micro: cubic-bezier(0.2, 0, 0, 1);",
        "--bg-veil: linear-gradient(180deg, rgba(6, 10, 20, 0.56) 0%, rgba(7, 11, 22, 0.72) 55%, rgba(6, 9, 18, 0.86) 100%);",
        "--surface-sidebar: rgba(8, 12, 22, 0.90);",
        "--surface-topbar: rgba(8, 12, 22, 0.82);",
        "--border-subtle: rgba(148, 163, 184, 0.13);",
        "--text-primary: #EDF2FA;",
        "--text-secondary: #98A6BD;",
        "--accent-sky: #67E8F9;",
        "@keyframes msgEnter",
        "240ms var(--ease-out-expo)",
    ):
        assert token in css, token

    # 3) superfícies de mensagem sem blur; blur(16px) só nos 4 overlays permitidos
    assert "contain: layout style paint;" in css
    assert ".aria-body { max-width: 760px; border-radius: 16px !important; padding: 18px 22px !important; }" in css
    regras_blur = re.findall(r"([^{}]+)\{([^{}]*backdrop-filter\s*:\s*blur\([^{}]*)\}", css)
    seletores_blur = [" ".join(sel.split()).split("*/")[-1].strip() for sel, _ in regras_blur]
    assert set(seletores_blur) == {".composer", ".session-popover", ".palette-modal", ".inspector"}, seletores_blur
    for sel_blob in re.findall(r"([^{}]*backdrop-filter\s*:\s*blur\([^{}]*)", css):
        assert "blur(16px)" in sel_blob, sel_blob
    for proibido in (".msg-row", ".aria-card", ".user-bubble", ".aria-body", ".thinking-bubble"):
        trecho = css[css.index(proibido): css.index(proibido) + 400]
        assert "backdrop-filter: blur" not in trecho

    # 4) will-change só em gavetas e modais
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*will-change[^{}]*)\}", css):
        alvo = " ".join(sel.split()).split("*/")[-1].strip()
        assert any(k in alvo for k in (".inspector", ".artifact-panel", ".palette-modal", ".update-modal")), alvo
        assert "will-change: transform" in body

    # 5) gavetas/Artifacts deslizam só por transform em 280ms var(--ease-drawer); nunca width/margin-right
    assert "transform: translate3d(100%, 0, 0);" in css
    assert "transform: translate3d(0, 0, 0);" in css
    assert "transition: transform 280ms var(--ease-drawer);" in css
    assert "body.artifact-open .workspace { margin-right: 0 !important; transition: none; }" in css
    assert "transition: margin-right" not in css and "transition: width" not in css
    assert 'data-class-when="aberto|artifact_aberto == true"' in html
    assert 'data-class-when="aberto|inspetor_aberto == true"' in html

    # 6) hover tátil 140ms + :active scale(.97)
    assert "transition: transform 140ms var(--ease-micro), background-color 140ms var(--ease-micro), border-color 140ms var(--ease-micro), opacity 140ms var(--ease-micro);" in css
    assert "button:active, .ax-botao:active { transform: scale(0.97); }" in css

    # 7) canvas 30fps + pausa por scroll (debounce 150ms) e por gaveta/modal
    assert "const FRAME_INTERVAL_MS = 33;" in js
    assert "pausedByScroll" in js and "pausedByOverlay" in js
    assert "}, 150);" in js
    assert 'querySelectorAll(".inspector.aberto, .artifact-panel.aberto' in js or 'querySelector(".inspector.aberto, .artifact-panel.aberto' in js
    assert '"inspetor_aberto", "artifact_aberto", "paleta_aberta", "update_modal_aberto"' in js
    assert "targetFps: 30, frameIntervalMs: FRAME_INTERVAL_MS" in js

    # 8) streaming SSE atualiza só o nó de texto (data-bind), nunca markdown/innerHTML do feed
    assert 'data-bind="resposta_stream"' in html
    assert 'data-bind-markdown="resposta_stream"' not in html
    assert 'if (_ev === "delta") { _acc += String(_d.delta || ""); store.apply({ resposta_stream: _acc }); }' in js

    # 9) topbar 28px, scrollbar 5px transparente em repouso, keyed list para msgEnter só em novas
    assert ".topbar .pill, .topbar .kbd-pill, .topbar .icon-btn, .topbar .win-btn { height: 28px; min-height: 28px;" in css
    assert "*::-webkit-scrollbar { width: 5px; height: 5px; }" in css
    assert "*::-webkit-scrollbar-thumb { background: transparent; border-radius: 999px; }" in css
    assert "const isNew = !prevKeys.has(key);" in js and 'node.classList.add("is-new");' in js
