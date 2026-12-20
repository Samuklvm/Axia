"""Portal-Atmos ΔΦ: bloco `atmosfera` em .ax, compilação MUL=0, assets e UI editorial."""

from __future__ import annotations

import json
import re
import sys
import textwrap
from pathlib import Path

import pytest
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_lang.parser import parse_file, parse_source
from axia_lang.portal_compiler import compile_portal_program, compile_portal_source
from axia_lang.stdlib.portal_server import ServidorPortalRuntime
from axia_lang.typechecker import AxiaProvenanceError, AxiaTypeError, check_program

ARIA_STUDIO = REPO_ROOT / "aria" / "ui" / "aria_studio.ax"
ARIA_ASSET = REPO_ROOT / "aria" / "assets" / "biome-flowers.jpg"

MIN_PORTAL = """
portal AtmosDemo {
    tema_padrao = "Noite";
    tema Noite { modo: dark; cor.fundo: "#050914"; cor.texto: "#E2E8F0"; cor.acento: "#67E8F9"; }
    atmosfera Campo { imagem: "biome-flowers.jpg"; fisica: "mul0_ponto_fixo"; hibernar_zero_delta: verdadeiro; particulas: 24; estrelas: 40; parallax_px: 3; }
    estado_ui fundo: Texto = "viva";
    visao App() { coluna(classe="x") { texto(conteudo="ok"); } }
}
"""


def _mul0_body(js: str) -> str:
    i = js.index("function mul0PhysicsStep")
    j = js.index("\n  }", i) + 4
    body = js[i:j]
    # remove comentarios e strings para auditar operadores reais
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    body = re.sub(r'"[^"]*"', '""', body)
    return body


def test_atmosfera_parse_validate_compile_mul0_hibernacao():
    prog = parse_source(MIN_PORTAL)
    rep = check_program(prog)
    assert rep["ok"] is True and rep["portal"]["atmosferas"] == 1
    compiled = compile_portal_program(prog, source=MIN_PORTAL)
    man = compiled["manifest"]
    cfg = man["atmosfera"]
    assert cfg["nome"] == "Campo" and cfg["imagem"] == "biome-flowers.jpg"
    assert cfg["fisica"] == "mul0_ponto_fixo" and cfg["hibernar_zero_delta"] is True
    assert cfg["mul0"] is True and cfg["webgl"] is False and cfg["css_gpu"] is True
    html, css, js = compiled["files"]["index.html"], compiled["files"]["portal.css"], compiled["files"]["portal.js"]
    assert 'id="atmos-root"' in html and 'id="atmos-canvas"' in html
    assert "--atmos-img: url('/assets/biome-flowers.jpg')" in css
    assert ".atmos-canvas" in css and "FRAME_INTERVAL_MS = 33" in js
    assert "getContext(\"2d\"" in js
    assert "getContext(\"webgl" not in js.lower() and "experimental-webgl" not in js.lower()
    # fisica MUL=0: apenas inteiros/bit-shifts, sem operador de multiplicacao
    body = _mul0_body(js)
    assert ">>" in body and "*" not in body, body
    # hibernacao zero-delta (visibilitychange + blur/focus) e reatividade cognitiva
    for needle in ("visibilitychange", 'window.addEventListener("blur"', 'window.addEventListener("focus"',
                   "cancelAnimationFrame", "hiddenPauses", "setThinking", "setDepth", "pulseWeb",
                   "shieldRipple", "atmosfera_ativa", "__atmos"):
        assert needle in js, needle
    # Portal-Atmos v2: canvas sincronizado (ResizeObserver/dpr), dt clamp, LUT Q8.8,
    # clearRect por quadro, sprites offscreen 32x32 e anti-borda scale(1.02)
    for needle in ("SIN_LUT", "new Int16Array(256)", "& 255", ">> 8", "clearRect",
                   "ResizeObserver", "canvas.width = Math.floor(w * dpr)",
                   "canvas.height = Math.floor(h * dpr)",
                   "ctx.setTransform(dpr, 0, 0, dpr, 0, 0)",
                   "Math.min(now - last, 33)", "scale(1.02)", "c.width = 32",
                   "drawImage", "document.addEventListener(\"visibilitychange\""):
        assert needle in js, needle
    assert "atmosNebula" not in css  # CSS sem animacoes rodando na hibernacao
    assert ".atmos-root" in css and ".atmos-canvas" in css
    # fallback gradiente estelar sempre presente no CSS
    assert ".atmos-fundo" in css and "radial-gradient" in css

    # validacoes negativas do bloco atmosfera
    bad_fis = MIN_PORTAL.replace('"mul0_ponto_fixo"', '"float_mul"')
    with pytest.raises(AxiaTypeError):
        check_program(parse_source(bad_fis))
    bad_img = MIN_PORTAL.replace('"biome-flowers.jpg"', '"../segredo.jpg"')
    with pytest.raises(AxiaTypeError):
        check_program(parse_source(bad_img))
    bad_n = MIN_PORTAL.replace("particulas: 24", "particulas: 999")
    with pytest.raises(AxiaTypeError):
        check_program(parse_source(bad_n))
    bad_bool = MIN_PORTAL.replace("hibernar_zero_delta: verdadeiro", 'hibernar_zero_delta: "sim"')
    with pytest.raises(AxiaTypeError):
        check_program(parse_source(bad_bool))


def test_aria_studio_ax_check_compila_referencia_v05_conectada_ao_backend():
    """v0.5: Aria Studio compila aria_studio_reference.html ipsis litteris + script conectado ao backend real."""
    assert ARIA_ASSET.exists() and ARIA_ASSET.stat().st_size > 10000
    assert ARIA_ASSET.read_bytes()[:2] == b"\xff\xd8"
    ref_path = REPO_ROOT / "aria" / "ui" / "aria_studio_reference.html"
    assert ref_path.exists()
    ref = ref_path.read_text(encoding="utf-8")
    assert "ARIA STUDIO v0.5 — OBSIDIAN EDITORIAL + SOFT CYAN (#6CB8C6)" in ref
    src = ARIA_STUDIO.read_text(encoding="utf-8")
    assert '"""' in src and "aria_studio_reference.html" in src
    prog = parse_file(ARIA_STUDIO)
    rep = check_program(prog)
    assert rep["ok"] is True
    assert rep["portal"]["temas"] == 2 and rep["portal"]["atmosferas"] == 0
    compiled = compile_portal_program(prog, source=src, source_name=str(ARIA_STUDIO))
    man, files = compiled["manifest"], compiled["files"]
    html, css, js = files["index.html"], files["portal.css"], files["portal.js"]

    # estados iniciais preservados no manifesto
    assert man["default_theme"] == "Obsidiana" and man["themes"] == ["Obsidiana", "CianoSuave"]
    assert man["states"]["inspetor_aberto"] is False
    assert man["states"]["profundidade"] == "padrao"
    assert man["states"]["modelo_ativo"] == "Axia 20T"
    assert man["states"]["set_cor_acento"] == "#6CB8C6"
    assert "enviar_mensagem" in man["actions"] and "carregar_modulos" in man["actions"]

    # 1) base visual oficial: layout/corpo/CSS da referência (sem atmosfera improvisada)
    assert 'id="portal-root" data-app="AriaStudio"' in html
    assert 'data-tema="Obsidiana"' in html
    assert 'id="atmos-root"' not in html and "--atmos-img" not in css
    assert 'id="wpLayer"' in html and 'id="wpImg"' in html and "wp-veil" in html
    for tok in ('id="viewHome"', 'id="viewProject"', 'id="viewLibrary"', 'id="chatCol"', 'id="composerInput"',
                'id="sharedComposer"', 'id="orchPanel"', 'id="orchPinnedList"', 'id="orchResolvedList"',
                'id="orchThreadDetailView"', 'id="tdFeed"', 'id="orchTabContext"', 'id="ctxTextarea"',
                'id="duetOverlay"', 'id="duetHeroStage"', 'id="duetWorkspaceStage"', 'id="duetFeedList"',
                'id="duetRoutinesList"', 'id="duetDelegateInput"', 'id="duetTabFeed"', 'id="duetTabRoutines"',
                'id="duetTabSecurity"', 'id="settingsBackdrop"', 'id="settingsBody"', 'id="settingsNav"',
                'id="plusPopover"', 'id="maisPopover"', 'id="projectPopover"', 'id="modelPopover"',
                'id="depthFlyout"', 'id="machinePopover"', 'id="artDrawer"', 'id="cmdBackdrop"', 'id="toast"'):
        assert tok in html, tok
    # popovers flutuantes fixed/opacos com z-index alto (sem colisão com a sidebar)
    assert ".popover {" in css and "position: fixed;" in css and "z-index: 900;" in css
    assert "background-color: #1A1A18;" in css and ".popover.is-open { display: flex;" in css
    assert ".flyout-panel {" in css and "z-index: 910;" in css
    assert ".duet-overlay {" in css and "z-index: 960;" in css and "background-color: #0D0D0C;" in css
    assert ".modal-backdrop {" in css and "z-index: 980;" in css

    # 2) paleta/fontes/espaçamento da referência (zero gradiente no fundo padrão, zero blur)
    for token in ("--bg-main: #141413;", "--bg-sidebar: #0F0F0E;", "--bg-panel: #121211;",
                  "--bg-composer: #1B1B19;", "--bg-elevated: #242421;", "--bg-user: #22221F;",
                  "--border-hairline: #2C2C29;", "--border-strong: #3A3A36;",
                  "--text-primary: #ECECE8;", "--text-secondary: #9E9E98;", "--text-muted: #6E6E68;",
                  "--accent: #6CB8C6;", "--accent-tint: rgba(108, 184, 198, 0.14);",
                  "--accent-border: rgba(108, 184, 198, 0.34);", "--amber: #D99B4E;",
                  "--green-ok: #58B88A;", "--lavender: #A78BFA;", "--rose: #DF7A7A;",
                  "--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;",
                  "--font-serif: 'Newsreader', Georgia, serif;",
                  "--font-mono: 'JetBrains Mono', ui-monospace, monospace;",
                  "--ease-out: cubic-bezier(0.16, 1, 0.3, 1);",
                  "--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);",
                  "--ease-micro: cubic-bezier(0.2, 0, 0, 1);"):
        assert token in css, token
    assert "linear-gradient" not in css and "radial-gradient" not in css and "conic-gradient" not in css
    assert "backdrop-filter" not in css
    assert "transition: all" not in css and "transition: all" not in src
    assert ".app-shell {" in css and "height: 100vh;" in css and "display: flex;" in css
    assert "html, body {" in css and "height: 100%;" in css and "overflow: hidden;" in css
    assert ".sidebar {" in css and "flex-direction: column;" in css and "min-height: 0;" in css
    assert ".sidebar-scroll {" in css and ".sidebar-scroll {" in css
    ini = css.index(".sidebar-scroll {")
    bloco_scroll = css[ini:css.index("}", ini)]
    assert "flex: 1;" in bloco_scroll and "min-height: 0;" in bloco_scroll and "overflow-y: auto;" in bloco_scroll
    ini = css.index(".sidebar-footer {")
    bloco_footer = css[ini:css.index("}", ini)]
    assert "flex: 0 0 auto;" in bloco_footer
    assert 'class="sidebar-footer"' in html and "Samuel · Soberano ▾" in html and "200 MiB UMA · Local" in html
    assert "fonts.googleapis.com" in html and "Newsreader" in html

    # 3) tela inicial: saudação serifada limpa (sem subtítulo/badges) e sem botão Profundidade fora do flyout
    ini = html.index("greeting-row"); fim = html.index("homeComposerSlot", ini)
    trecho_home = html[ini:fim]
    assert "Boa noite, Samuel" in trecho_home and "greeting-text" in trecho_home
    assert "home-sub" not in html and "home-badge" not in html and "home-badges" not in html
    assert "Profundidade:" not in html and "depth-toggle" not in html and "depth-menu" not in html
    assert ".home-inner" in css and "max-width: 700px;" in css

    # 4) artefatos recentes com mini-previews reais da referência
    for cls in (".artifacts-grid", ".art-card", ".art-thumb", ".mini-topbar", ".mini-dot",
                ".mini-ui-grid", ".mini-kpi", ".mini-bars", ".mini-bar"):
        assert cls in css, cls
    for title in ("Aria Studio — Design System", "Roofline Vega 7 — 20T UMA", "Monitor SonarCloud & PR #58"):
        assert title in js, title
    assert "function buildThumbHtml" in js and "function renderArtifactsGrid" in js

    # 5) menu + completo (ícone SVG + título + descrição) e menu Mais limpo à direita
    for tok in ("Arquivo / PDF", "Código, documentos ou PDFs", "Imagem / Tela", "Print ou visão foveada",
                "Vídeo / YouTube", "Assistir de verdade via FluxoAV", "Música / Áudio",
                "Timbre, acordes e BPM via Mimi-T3", "Repositório GitHub", "PRs, Issues e SonarCloud/SARIF",
                "Pasta Local", "Abrir workspace na máquina alvo", "Nova Sub-Aria", "Delegar thread autônoma no projeto"):
        assert tok in html, tok
        assert 'id="maisPopover"' in html and "Editar barra lateral..." in html and "Aria Duet" in html
    assert html.count("<svg") + js.count("<svg") >= 77  # ícones SVG da referência (estáticos + gerados no script)
    assert "positionPopover($('maisPopover'), e.currentTarget, false, false, true)" in js

    # 6) seletor de modelo (só o nome) + flyout lateral de raciocínio com 7 níveis
    assert 'id="btnModelSelect"' in html and 'id="selectedModelLabel"' in html and ">Axia 20T<" in html
    ini = html.index('id="btnModelSelect"'); fim = html.index("</button>", ini)
    trecho_btn = html[ini:fim]
    for nivel in ("Automático", "Baixo", "Padrão", "Médio", "Alto", "Muito Alto", "Máximo"):
        assert nivel not in trecho_btn, nivel
    for needle in ("let MODELS", "const DEPTHS", "'Automático'", "'Baixo'", "'Padrão'", "'Médio'",
                   "'Alto'", "'Muito Alto'", "'Máximo'", "adapt.", "~9,0 s",
                   "function openModelPopover", "function openDepthFlyout", "flyout-head", "depth-opt"):
        assert needle in js, needle
    for cls in (".flyout-panel", ".flyout-head", ".depth-opt", ".depth-opt.is-selected", ".depth-lat"):
        assert cls in css, cls
    # modelos reais vêm de /api/settings (modelos) e a escolha persiste via PATCH /api/settings
    for needle in ("/api/settings", "modelo_ativo", "nivel_raciocinio", "saveSettings()", "applySettings()"):
        assert needle in js, needle

    # 7) Orquestrador de Threads real (diretivas ✦ Orquestrador Aria → Sub-Aria e ícones de status)
    for cls in (".orch-directive", ".orch-dir-head", ".orch-dir-body", ".checklist-card", ".chk-row", ".chk-row.is-done",
                ".thread-row", ".thread-title.is-bold", ".badge-amber", ".approval-inline", ".msg-user-bubble"):
        assert cls in css, cls
    for needle in ("✦ Orquestrador Aria → Sub-Aria", "threadIconSvg", "checklistIcon", "function loadProjectThreads",
                   "function openThreadDetail", "function sendThreadMessage", "/api/projects/", "/api/threads/",
                   "via_orchestrator: via", "threadSendAsOrch", "Aprovar merge do", "thread-branch-line"):
        assert needle in js, needle
    for tok in ('id="btnSpawnSubAria"', 'id="btnToggleThreadSender"', 'id="tdSendBtn"', 'id="orchSearchInput"',
                'id="btnBackToThreads"', 'id="ctxFixedList"', 'id="ctxFilesList"', 'id="ctxStorageLabel"'):
        assert tok in html, tok

    # 8) Aria Duet: Hero + workspace 3 abas conectados a /api/duet/*
    for tok in ("duet-wave-bg", "Abrir Aria Duet", "Feed Proativo", "Rotinas Agendadas", "Computador &amp; Segurança",
                "Camada 1 · Autônomo", "Camada 2 · Aprovação Explícita", "Camada 3 · Bloqueado em Hardware",
                'id="btnOpenDuetWorkspace"', 'id="btnDuetBackFromHero"', 'id="btnDuetBackFromWs"'):
        assert tok in html, tok
    assert ".duet-hero" in css and ".duet-h1" in css and ".duet-card.is-approval" in css
    assert ".tier-grid" in css and ".tier-box" in css and ".switch input:checked + .slider" in css
    for needle in ("function loadDuetFeed", "function loadDuetRoutines", "function buildDuetApprovalCard",
                   "function delegateToDuet", "data-duet-approve", "data-duet-reject", "function openAriaDuet",
                   "/api/duet/feed", "/api/duet/delegate", "/api/duet/approvals/", "/approve", "/reject",
                   "/api/duet/routines", "/toggle", "TaintGuard", "Segredo&lt;T&gt;"):
        assert needle in js, needle

    # 9) 7 abas de configurações persistentes + upload real de wallpaper + máquina alvo Axia-Mesh
    for aba in ("appearance", "machines", "hardware", "orchestrator", "integrations", "privacy", "sidebar"):
        assert f'data-set-tab="{aba}"' in html, aba
    for tok in ("Aparência &amp; Wallpaper", "Conta &amp; Máquinas", "Motor &amp; Hardware",
                "Orquestrador &amp; Duet", "Integrações &amp; Mídia", "Privacidade &amp; Segurança", "Barra Lateral"):
        assert tok in html, tok
    for cls in (".settings-modal", ".settings-nav", ".set-tab.is-active", ".set-card", ".set-row", ".upload-zone",
                ".swatch.is-selected", ".seg-toggle", ".switch", ".slider", ".cmd-box", ".toast"):
        assert cls in css, cls
    for needle in ("const TAB_TITLES", "function renderSettingsTab", "function resetSettings", "FileReader",
                   "readAsDataURL", "/api/settings/wallpaper", "uploadWallpaperData", "removeWallpaper", "data_url",
                   "dragover", "drop", "/api/settings", "function applyBackendSettings", "function loadSettingsFromBackend",
                   "function selectMachine", "/api/mesh/machines/", "/api/mesh/account", "function uiToBackendSettings",
                   "cor_acento", "wallpaper_veu", "wallpaper_saturacao", "sidebar_explorar", "flushSettingsSave"):
        assert needle in js, needle
    assert 'id="settingsBackdrop"' in html and 'id="btnCloseSettings"' in html and 'id="btnResetSettings"' in html

    # 10) chat real com streaming SSE + markdown seguro + sessões do backend
    for needle in ("function sendMainMessage", "function renderMainChat", "function buildMainMsg",
                   "/api/chat/stream", "/api/chat", "event:", "'delta'", "'stage'", "'done'", "finalDone",
                   "line.textContent = acc;", "function renderMarkdownHtml", "function escapeHtml",
                   "function loadStatus", "function newSession", "/api/status", "/api/session", "/api/new_session"):
        assert needle in js, needle
    assert "data-bind-markdown=\"resposta_stream\"" not in html

    # 11) janela frameless (WebView2): — □ × ocultos no browser e visíveis em body.pywebview-host
    for wid, ch in (("win-min", "—"), ("win-max", "□"), ("win-close", "×")):
        assert f'id="{wid}"' in html and ch in html, wid
    assert ".win-controls { display: none;" in css and "body.pywebview-host .win-controls { display: inline-flex; }" in css
    assert "stage-topbar window-bar pywebview-drag-region" in html
    for needle in ("function setupFramelessShell", "window.janela", "window.pywebview && window.pywebview.api",
                   "pywebviewready", "dblclick", "alternar_maximizar", "fechar"):
        assert needle in js, needle

    # anti-XSS estatico preservado: html_cru com dado untrusted continua bloqueado
    unsafe = textwrap.dedent("""
        importar axia.nucleo;
        fn baixar_update() -> Texto[Json][untrusted] {
            retorne rede.obter_json("https://api.github.com/repos/samuklvm/axia/releases/latest", timeout=5s);
        }
        portal AppX {
            tema T { modo: dark; cor.fundo: "#101114"; cor.texto: "#f2f2f2"; }
            estado_ui x: Texto = "ok";
            visao App() { coluna { html_cru(baixar_update()); } }
        }
    """)
    with pytest.raises(AxiaProvenanceError) as ei:
        check_program(parse_source(unsafe))
    assert "html_cru" in str(ei.value) and "untrusted" in str(ei.value)


def test_portal_server_serve_assets_biome_e_ui_v05():
    assert ARIA_ASSET.exists()
    srv = ServidorPortalRuntime(None, ARIA_STUDIO, 0, "", {}).iniciar()
    base = srv.url()
    try:
        r = requests.get(base + "/assets/biome-flowers.jpg", timeout=10)
        assert r.status_code == 200
        assert r.headers.get("Content-Type", "").startswith("image/jpeg")
        assert r.content[:2] == b"\xff\xd8" and len(r.content) == ARIA_ASSET.stat().st_size
        assert requests.get(base + "/assets/inexistente.jpg", timeout=10).status_code == 404
        assert requests.get(base + "/assets/..%2Faria_studio.ax", timeout=10).status_code == 404
        html = requests.get(base + "/", timeout=10).text
        assert 'id="portal-root"' in html and 'data-tema="Obsidiana"' in html
        assert "stage-topbar window-bar pywebview-drag-region" in html
        assert 'id="wpLayer"' in html and 'id="atmos-root"' not in html
        js = requests.get(base + "/portal.js", timeout=10).text
        assert "function bootBackend" in js and "function setupFramelessShell" in js
        css = requests.get(base + "/portal.css", timeout=10).text
        assert "--bg-main: #141413;" in css and "--accent: #6CB8C6;" in css
        assert "--atmos-img" not in css
        prog = requests.get(base + "/api/progress", timeout=10).json()
        assert prog["ok"] is True and "etapa" in prog and "detalhe" in prog
    finally:
        srv.parar()
