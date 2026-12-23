"""v0.4.0 Bloco 1 — higiene da fala da Mako e redesign anti-slop da Mako Studio."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
MAKO_DIR = REPO_ROOT / "mako"
STUDIO_AX = MAKO_DIR / "ui" / "mako_studio.ax"


@pytest.fixture(scope="module")
def runtime_agente():
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime

    prog = parse_file(MAKO_DIR / "core" / "agente_mako.ax")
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
    src = (MAKO_DIR / "core" / "agente_mako.ax").read_text(encoding="utf-8")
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


def test_ui_referencia_v06_layout_exato_e_motores_reais():
    """v0.6: Mako Studio compila mako_studio_reference.html (Claude/Gen-6) ipsis litteris + backend real."""
    import re

    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program
    from axia_lang.typechecker import check_program

    ref_path = MAKO_DIR / "ui" / "mako_studio_reference.html"
    ref = ref_path.read_text(encoding="utf-8")
    assert "MAKO STUDIO (AXIA GEN-6)" in ref and "Anthropic Serif" in ref
    src = STUDIO_AX.read_text(encoding="utf-8")
    assert "mako_studio_reference.html" in src and 'documento """' in src and 'logica """' in src
    prog = parse_file(STUDIO_AX)
    assert check_program(prog)["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # 1) documento de referência oficial (Claude Dec/2026) + fontes + assets absolutos p/ /settings/*
    assert 'id="portal-root" data-app="MakoStudio"' in html
    assert 'data-tema="Obsidiana"' in html
    assert "<title>Mako Studio — Axia Gen-6</title>" in html
    assert "fonts.googleapis.com" in html and "Source+Serif+4" in html and "Atkinson+Hyperlegible+Next" in html
    assert 'href="/portal.css"' in html and 'src="/portal.js"' in html and 'src="/portal_delta.js"' in html
    for tok in ('id="sidebar"', 'id="topbar"', 'id="view-new"', 'id="view-chat"', 'id="view-orchestrator"',
                'id="view-settings"', 'id="settingsSubNav"', 'id="settingsMainCol"', 'id="duetOverlay"',
                'id="duetHero"', 'id="duetWs"', 'id="duetCenter"', 'id="duetTasksDrawer"', 'id="rightDrawer"',
                'id="sharedComposer"', 'id="composerTa"', 'id="btnSend"', 'id="btnPlus"', 'id="btnModelPick"',
                'id="portalPop"', 'id="portalFly"', 'id="modalBg"', 'id="toast"', 'id="homeArtifactsGrid"',
                'id="heroGreeting"', 'id="btnNavMore"', 'id="btnProfileMenu"', 'id="btnMeshMenu"'):
        assert tok in html, tok
    assert 'id="atmos-root"' not in html and "--atmos-img" not in css

    # 2) CSS de referência: tokens exatos, sidebar 286px, rail 56px, Duet 419px, zero blur/transition-all
    assert "transition: all" not in src and "transition: all" not in css
    assert "backdrop-filter" not in src and "backdrop-filter" not in css
    assert "radial-gradient" not in css and "conic-gradient" not in css
    thr = css.index(".think-shimmer {")
    assert "linear-gradient" not in css[:thr]
    blk = css.index(".think-shimmer {")
    assert "linear-gradient" in css[blk:css.index("}", blk)]
    for token in ("--bg-app: #191919;", "--bg-sidebar: #1F1F1F;", "--bg-surface: #262626;",
                  "--accent: #6CB8C6;", "--accent-soft: rgba(108, 184, 198, 0.14);",
                  "--text-primary: rgba(255, 255, 255, 0.93);", "--text-secondary: rgba(255, 255, 255, 0.57);", "--text-muted: rgba(255, 255, 255, 0.45);",
                  "--sidebar-w: 288px;", "--sidebar-rail: 56px;", "--topbar-h: 45px;",
                  '--font-anthropic-serif: "Anthropic Serif", "Source Serif 4", Georgia, serif;',
                  '--font-anthropic-sans: "Anthropic Sans", "Source Sans 3", -apple-system, BlinkMacSystemFont, sans-serif;',
                  '--font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;'):
        assert token in css, token
    assert "#portal-root { width: 100%; height: 100%; }" in css
    assert ".app-shell {" in css and "height: 100%;" in css and "display: flex;" in css
    assert ".sidebar {" in css and "width: var(--sidebar-w);" in css and "flex-direction: column;" in css
    assert ".sb-scroll {" in css and "flex: 1 1 auto;" in css and "min-height: 0;" in css and "overflow-y: auto;" in css
    assert ".sb-footer {" in css and "flex: 0 0 auto;" in css
    assert 'id="sbName"' in html and "Axia v0.7.4 · Local" in html
    assert ".duet-sb {" in css and "width: 286px;" in css
    assert ".duet-tasks-drawer.is-open {" in css and "width: 419px;" in css
    pop = css.index(".portal-pop, .portal-fly {"); pblk = css[pop:css.index("}", pop)]
    assert "position: fixed;" in pblk and "background-color: #303030;" in pblk
    assert ".portal-pop { z-index: var(--z-popover);" in css
    assert ".portal-fly { z-index: var(--z-flyout);" in css
    assert ".duet-overlay {" in css and "z-index: var(--z-duet);" in css and "background-color: #0D0D0C;" in css
    assert ".modal-bg {" in css and "z-index: var(--z-modal);" in css

    # 3) frameless invisível no browser e ativo em pywebview (WebView2)
    assert ".win-controls { display: none;" in css and "body.pywebview-host .win-controls { display: inline-flex; }" in css
    assert ".topbar.window-bar { -webkit-app-region: drag; }" in css
    for needle in ("function setupFramelessShell", "window.janela", "window.pywebview && window.pywebview.api",
                   "pywebviewready", "win-min", "win-max", "win-close", "alternar_maximizar"):
        assert needle in js, needle

    # 4) JS conectado aos motores reais: chat SSE, threads, duet, settings/wallpaper, fluxoav, sarif, chronoboot
    for needle in ("function initStudio", "function bootBackend", "function renderMarkdownHtml", "function escapeHtml",
                   "/api/chat/stream", "/api/chat", "/api/conversations", "/api/status", "/api/session",
                   "/api/projects/proj_axia/threads", "/api/threads/", "/api/projects/proj_axia/context",
                   "/api/threads/' + encodeURIComponent(t.id) + '/run", "/api/duet/feed", "/api/duet/delegate",
                   "/api/duet/approvals/", "/api/duet/routines", "/api/settings", "/api/settings/wallpaper",
                   "/api/mesh/machines/", "/api/mesh/account", "/api/artifacts", "/api/files/ingest",
                   "/api/folder/index", "/api/media/image", "/api/media/fluxoav", "/api/media/audio",
                   "/api/github/inspect", "/api/sarif/ingest", "/api/chronoboot/", "/api/excelencia/audit",
                   "/api/forge/status", "function uploadWallpaperFile", "function openVoltarTempoModal"):
        if needle == "/api/threads/' + encodeURIComponent(t.id) + '/run":
            assert "/run" in js and "/api/threads/" in js
            continue
        assert needle in js, needle
    for tok in ("Arquivo / PDF", "Analisar código, PDFs ou docs", "Imagem / Tela", "Visão Fovea-ΔFrame & captura",
                "Vídeo / YouTube (FluxoAV)", "Assistir vídeo real com quadros e áudio",
                "Análise de Áudio DSP 0-MUL (FluxoAV)", "Ouvir timbre, acordes e BPM", "Repositório GitHub",
                "Conectar repo, PRs e SonarCloud SARIF", "Pasta Local", "Indexar projeto no Verbatim-Δ",
                "Nova Sub-Mako", "Delegar tarefa paralela em thread"):
        assert tok in js, tok
    for tok in ("Automático", "Baixo", "Padrão", "Médio", "Alto", "Muito Alto", "Máximo"):
        assert f"'{tok}'" in js, tok
    for aba in ("Geral & Aparência", "Personalização (Sua Mako)", "Capacidades", "Notificações",
                "Privacidade & Dados", "Bem-estar", "Conta & Máquinas", "Motor, Hardware & Uso",
                "Plugins & Conectores", "Mako Code & Orquestrador", "Barra Lateral"):
        assert aba in js, aba
    for tok in ("Mako Duet", "Abrir Mako Duet", "Regras e segurança", "Camada 1", "Camada 2", "Camada 3"):
        assert tok in html or tok in js, tok
    # menu + e portal de modelo/flyout de esforço (sem botão Profundidade solto)
    assert "function openModelPortal" in js and "function openEffortFlyout" in js
    assert "EFFORTS" in js and "Patched" not in js
    assert "Profundidade:" not in html and "depth-toggle" not in html and "depth-menu" not in html
    assert 'id="lblModel"' in html and "selectedModelLabel" not in html
    # artefatos reais / mini-previews
    for cls in (".art-thumb", ".art-grid-3", ".recent-arts-wrap", ".hitl-card", ".chk-card", ".thread-item"):
        assert cls in css, cls
    assert "function thumbPreview" in js and "function renderHomeArtifacts" in js and "function openArtifact" in js
    assert "Artifacts curados" not in html


def test_v060_referencia_tokens_fontes_sidebar_e_duet_sem_regressao():
    import re
    from axia_lang.parser import parse_file
    from axia_lang.portal_compiler import compile_portal_program

    src = STUDIO_AX.read_text(encoding="utf-8")
    compiled = compile_portal_program(parse_file(STUDIO_AX), source=src, source_name=str(STUDIO_AX))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))
    # paleta/fontes do Claude Dec/2026 (referência) preservadas
    for tok in ("--bg-app: #191919;", "--bg-sidebar: #1F1F1F;", "--accent: #6CB8C6;",
                "Anthropic Serif", "Source Serif 4", "Anthropic Sans", "Source Sans 3",
                "Atkinson Hyperlegible Next", "JetBrains Mono"):
        assert tok in css, tok
    # layout estrito 100%: shell e sidebar sem corte de rodapé
    assert ".app-shell {" in css and "height: 100%;" in css
    assert "html, body {" in css and "height: 100%;" in css and "overflow: hidden;" in css
    # nenhum gradiente sobre #141413 no fundo padrão
    html_rule = re.search(r"html, body \{([^}]*)\}", css, re.S)
    assert html_rule and "background-color: var(--bg-app);" in html_rule.group(1)
    assert "gradient" not in html_rule.group(1)
    assert "backdrop-filter" not in css and "transition: all" not in css
    # flyouts/popovers fixed com z-index próprio (sem colidir com sidebar)
    assert "position: fixed;" in css and "--z-popover: 50;" in css and "--z-flyout: 55;" in css
    # botões do menu + / portal de modelo presentes no script compilado
    assert "btnModelPick" in html and "openModelPortal" in js and "openEffortFlyout" in js
    assert "portalPop" in html and "portalFly" in html
