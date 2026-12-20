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
    """v0.5: layout exato de aria_studio_reference.html — popovers fixed, rodapé fixo, ícones SVG, menu +."""
    import re

    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program

    src = STUDIO_AX.read_text(encoding="utf-8")
    ref = (ARIA_DIR / "ui" / "aria_studio_reference.html").read_text(encoding="utf-8")
    assert "ARIA STUDIO v0.5 — OBSIDIAN EDITORIAL + SOFT CYAN (#6CB8C6)" in ref
    assert "aria_studio_reference" in src
    prog = parse_file(STUDIO_AX)
    assert check_program(prog)["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # 1) barra frameless + controles nativos — □ × (ocultos no browser; visíveis em WebView2)
    assert html.count("stage-topbar window-bar pywebview-drag-region") == 1
    for wid, ch in (("win-min", "—"), ("win-max", "□"), ("win-close", "×")):
        assert f'id="{wid}"' in html and ch in html, wid
    assert "setupFramelessShell" in js and "window.janela" in js and "pywebview.api" in js

    # 2) popover ••• Mais flutuante à direita do botão (fixed, opaco, z-index 900, sem sobrepor a sidebar)
    assert 'id="navMais"' in html and 'id="maisPopover"' in html
    assert "Aria Duet" in html and "Editar barra lateral..." in html
    pop_rule = re.search(r"\.popover\s*\{([^}]*)\}", css, re.S)
    assert pop_rule and "position: fixed" in pop_rule.group(1) and "z-index: 900" in pop_rule.group(1)
    assert "background-color: #1A1A18" in pop_rule.group(1)
    assert "positionPopover($('maisPopover'), e.currentTarget, false, false, true)" in js
    assert "side-by-side" not in js  # sanity
    assert "radial-gradient" not in css and "linear-gradient" not in css

    # 3) rodapé da sidebar (Samuel) 100% visível: coluna flex com scroll só no miolo
    assert ".sidebar {" in css and "flex-direction: column;" in css and "min-height: 0;" in css
    assert ".sidebar-scroll {" in css and ".sidebar-scroll {" in css
    ini = css.index(".sidebar-scroll {")
    bloco_scroll = css[ini:css.index("}", ini)]
    assert "flex: 1;" in bloco_scroll and "min-height: 0;" in bloco_scroll and "overflow-y: auto;" in bloco_scroll
    ini = css.index(".sidebar-footer {")
    bloco_footer = css[ini:css.index("}", ini)]
    assert "flex: 0 0 auto;" in bloco_footer
    assert 'class="sidebar-footer"' in html and "Samuel · Soberano" in html and "200 MiB UMA · Local" in html

    # 4) menu + completo com ícone + título + descrição (referência ipsis litteris)
    for tok in ("Arquivo / PDF", "Código, documentos ou PDFs", "Imagem / Tela", "Print ou visão foveada",
                "Vídeo / YouTube", "Assistir de verdade via FluxoAV",
                "Música / Áudio", "Timbre, acordes e BPM via Mimi-T3",
                "Repositório GitHub", "PRs, Issues e SonarCloud/SARIF",
                "Pasta Local", "Abrir workspace na máquina alvo",
                "Nova Sub-Aria", "Delegar thread autônoma no projeto"):
        assert tok in html, tok
    assert 'id="btnPlusMenu"' in html and 'id="plusPopover"' in html
    assert html.count("<svg") + js.count("<svg") >= 77  # ícones SVG da referência (estáticos + gerados no script)
        # ícones novos continuam disponíveis no compilador
    comp_src = (REPO_ROOT / "axia_lang" / "portal_compiler.py").read_text(encoding="utf-8")
    for ic in ('"edit":', '"pin":', '"download":', '"more":', '"file":', '"image":', '"video":', '"music":', '"github":', '"folder":'):
        assert ic in comp_src, ic

    # 5) resposta editorial sem caixa escura + ações em ícones no rodapé (renderizadas pelo script)
    assert ".msg-aria {" in css and ".aria-prose {" in css and ".msg-user-bubble {" in css
    assert ".aria-actions {" in css and ".aria-act-btn" in css and "aria-act-btn" in js
    assert 'id="chatCol"' in html and 'id="chatFeed"' in html
    for needle in ("msg-user-bubble", "msg-aria", "aria-prose", "aria-actions"):
        assert needle in js, needle
    for fb in ('data-act="copy"', 'data-act="mem"'):
        assert fb in js, fb


def test_v050_design_system_obsidiana_ciano_suave_gpu_puro():
    """v0.5: tokens exatos do CSS de referência (Obsidiana #141413 + Ciano Suave #6CB8C6), zero gradiente/blur."""
    import re

    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program

    src = STUDIO_AX.read_text(encoding="utf-8")
    compiled = compile_portal_program(parse_file(STUDIO_AX), source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # 1) paleta e tipografia exatas do layout aprovado
    for token in (
        "--bg-main: #141413;", "--bg-sidebar: #0F0F0E;", "--bg-panel: #121211;",
        "--bg-composer: #1B1B19;", "--bg-elevated: #242421;", "--bg-user: #22221F;",
        "--border-hairline: #2C2C29;", "--border-strong: #3A3A36;",
        "--text-primary: #ECECE8;", "--text-secondary: #9E9E98;", "--text-muted: #6E6E68;",
        "--accent: #6CB8C6;", "--accent-tint: rgba(108, 184, 198, 0.14);",
        "--accent-border: rgba(108, 184, 198, 0.34);", "--amber: #D99B4E;",
        "--green-ok: #58B88A;", "--lavender: #A78BFA;", "--rose: #DF7A7A;",
        "--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;",
        "--font-serif: 'Newsreader', Georgia, serif;",
        "--font-mono: 'JetBrains Mono', ui-monospace, monospace;",
        "--ease-out: cubic-bezier(0.16, 1, 0.3, 1);", "--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);",
        "--ease-micro: cubic-bezier(0.2, 0, 0, 1);",
    ):
        assert token in css, token
    assert 'data-tema="Obsidiana"' in html
    assert "fonts.googleapis.com" in html and "Newsreader" in html

    # 2) fundo padrão é Preto Obsidiana sólido: ZERO gradientes quando wallpaper está desligado
    assert "linear-gradient" not in css and "radial-gradient" not in css and "conic-gradient" not in css
    assert "background-color: var(--bg-main)" in css
    assert ".wp-layer {" in css and ".wp-layer.is-active { display: block; }" in css
    assert 'id="wpLayer"' in html and 'id="wpImg"' in html

    # 3) zero blur/backdrop-filter e zero transition:all em regras CSS
    assert "backdrop-filter" not in css and "backdrop-filter" not in src
    assert "transition: all" not in css and "transition: all" not in src
    assert ".app-shell {" in css and "height: 100vh;" in css and "display: flex;" in css
    assert "html, body {" in css and "height: 100%;" in css and "overflow: hidden;" in css
    assert ".chat-feed {" in css and "min-height: 0;" in css and "overflow-y: auto;" in css

    # 4) tela inicial sem subtítulos/badges debaixo de "Boa noite, Samuel" e sem botão Profundidade fora do flyout
    ini = html.index("greeting-row")
    fim = html.index("homeComposerSlot", ini)
    trecho_home = html[ini:fim]
    assert "Boa noite, Samuel" in trecho_home and "greeting-text" in trecho_home
    assert "home-sub" not in html and "home-badge" not in html and "home-badges" not in html
    assert "Profundidade:" not in html and "depth-toggle" not in html and "depth-menu" not in html
    assert 'id="depthFlyout"' in html

    # 5) chat/streaming SSE no script adaptado: texto streaming só no nó ativo
    assert "/api/chat/stream" in js and "/api/chat" in js and "finalDone" in js
    assert "line.textContent = acc;" in js and "renderMarkdownHtml" in js

    # 6) artefatos recentes com mini-previews reais (não cards genéricos)
    for cls in (".art-thumb", ".mini-topbar", ".mini-dot", ".mini-ui-grid", ".mini-kpi", ".mini-bars", ".mini-bar"):
        assert cls in css, cls
    for title in ("Aria Studio — Design System", "Roofline Vega 7 — 20T UMA", "Monitor SonarCloud & PR #58"):
        assert title in js, title
    assert 'id="homeArtifactsGrid"' in html and 'id="homeArtifactsSec"' in html
