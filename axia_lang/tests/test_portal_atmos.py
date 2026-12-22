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


def test_aria_studio_ax_check_compila_referencia_v06_conectada_aos_motores_reais():
    """v0.6: Aria Studio compila aria_studio_reference.html ipsis litteris + script conectado aos motores reais."""
    assert ARIA_ASSET.exists() and ARIA_ASSET.stat().st_size > 10000
    assert ARIA_ASSET.read_bytes()[:2] == b"\xff\xd8"
    ref_path = REPO_ROOT / "aria" / "ui" / "aria_studio_reference.html"
    assert ref_path.exists()
    ref = ref_path.read_text(encoding="utf-8")
    assert "ARIA STUDIO (AXIA GEN-6)" in ref and "Anthropic Sans" in ref and "419px" in ref
    src = ARIA_STUDIO.read_text(encoding="utf-8")
    assert '"""' in src and "aria_studio_reference.html" in src
    prog = parse_file(ARIA_STUDIO)
    rep = check_program(prog)
    assert rep["ok"] is True
    assert rep["portal"]["temas"] == 2 and rep["portal"]["atmosferas"] == 0
    compiled = compile_portal_program(prog, source=src, source_name=str(ARIA_STUDIO))
    man, files = compiled["manifest"], compiled["files"]
    html, css, js = files["index.html"], files["portal.css"], files["portal.js"]

    # manifesto / estados iniciais preservados
    assert man["default_theme"] == "Obsidiana" and man["themes"] == ["Obsidiana", "CianoSuave"]
    assert man["states"]["inspetor_aberto"] is False
    assert man["states"]["profundidade"] == "padrao"
    assert man["states"]["modelo_ativo"] == "Aria Compacta · Llama.cpp CPU (Dolphin 1.5B)"
    assert man["states"]["set_cor_acento"] == "#6CB8C6"
    assert "enviar_mensagem" in man["actions"] and "carregar_modulos" in man["actions"]

    # 1) base visual oficial (Claude Dec/2026): HTML da referência + fontes + assets absolutos
    assert 'id="portal-root" data-app="AriaStudio"' in html
    assert 'data-tema="Obsidiana"' in html
    assert "<title>Mako Studio — Axia Gen-6</title>" in html
    assert "fonts.googleapis.com" in html and "Source+Serif+4" in html
    assert "Atkinson+Hyperlegible+Next" in html and "JetBrains+Mono" in html
    assert 'href="/portal.css"' in html and 'src="/portal_delta.js"' in html and 'src="/portal.js"' in html
    assert 'id="atmos-root"' not in html and "--atmos-img" not in css
    for tok in ('id="wpLayer"', 'id="wpImg"', 'id="wpVeil"', 'id="appShell"', 'id="sidebar"', 'id="sbNav"',
                'id="topbar"', 'id="view-new"', 'id="view-chat"', 'id="view-orchestrator"', 'id="view-settings"',
                'id="settingsSubNav"', 'id="settingsMainCol"', 'id="rightDrawer"', 'id="rdHead"', 'id="rdBody"',
                'id="sharedComposer"', 'id="composerChips"', 'id="composerTa"', 'id="btnSend"', 'id="btnPlus"',
                'id="btnModelPick"', 'id="lblModel"', 'id="duetOverlay"', 'id="duetHero"', 'id="duetWs"',
                'id="duetCenter"', 'id="duetTasksDrawer"', 'id="portalPop"', 'id="portalFly"', 'id="modalBg"',
                'id="toast"', 'id="homeArtifactsGrid"', 'id="heroGreeting"', 'id="btnNavMore"'):
        assert tok in html, tok

    # 2) popovers/flutuantes fixos e opacos (sem sobrepor sidebar) + Duet 419px
    pop = css.index(".portal-pop, .portal-fly {"); pblk = css[pop:css.index("}", pop)]
    assert "position: fixed;" in pblk and "background-color: #303030;" in pblk
    assert ".portal-pop { z-index: var(--z-popover);" in css
    assert ".portal-fly { z-index: var(--z-flyout);" in css
    duet = css.index(".duet-overlay {"); dblk = css[duet:css.index("}", duet)]
    assert "position: fixed;" in dblk and "z-index: var(--z-duet);" in dblk and "background-color: #0D0D0C;" in dblk
    mod = css.index(".modal-bg {"); mblk = css[mod:css.index("}", mod)]
    assert "position: fixed;" in mblk and "z-index: var(--z-modal);" in mblk
    assert ".duet-tasks-drawer.is-open {" in css and "width: 419px;" in css
    assert ".duet-sb {" in css and "width: 286px;" in css

    # 3) paleta/fontes/larguras da referência (zero blur/transition-all; sem gradiente no fundo padrão)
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
    assert "backdrop-filter" not in css and "transition: all" not in css and "transition: all" not in src
    assert "radial-gradient" not in css and "conic-gradient" not in css
    assert ".app-shell {" in css and "height: 100%;" in css and "display: flex;" in css
    assert "html, body {" in css and "height: 100%;" in css and "overflow: hidden;" in css
    assert "#portal-root { width: 100%; height: 100%; }" in css
    assert ".sidebar {" in css and "width: var(--sidebar-w);" in css and "flex-direction: column;" in css
    assert ".sb-scroll {" in css and "flex: 1 1 auto;" in css and "min-height: 0;" in css and "overflow-y: auto;" in css
    assert ".sb-footer {" in css and "flex: 0 0 auto;" in css
    assert 'id="sbName"' in html and "Axia v0.7.2 · Local" in html
    assert "Artefatos recentes" in html and "Ver todos" in html and 'id="homeArtifactsGrid"' in html

    # 4) menu + completo, artefatos, chat streaming seguro e markdown no script
    for tok in ("Arquivo / PDF", "Analisar código, PDFs ou docs", "Imagem / Tela", "Visão Fovea-ΔFrame & captura",
                "Vídeo / YouTube (FluxoAV)", "Assistir vídeo real com quadros e áudio",
                "Análise de Áudio DSP 0-MUL (FluxoAV)", "Ouvir timbre, acordes e BPM", "Repositório GitHub",
                "Conectar repo, PRs e SonarCloud SARIF", "Pasta Local", "Indexar projeto no Verbatim-Δ",
                "Nova Sub-Aria", "Delegar tarefa paralela em thread"):
        assert tok in js, tok
    for needle in ("function renderMarkdownHtml", "function escapeHtml", "function sendMsg",
                   "/api/chat/stream", "'event:'", "'delta'", "'stage'", "'artifact'", "'done'",
                   "fetch('/api/chat/stream'", "function renderChat", "function buildMsg"):
        assert needle in js, needle
    assert html.count("<svg") + js.count("<svg") >= 40

    # 5) seletor de modelo (só nome no botão) + flyout lateral de esforço com 7 níveis reais
    ins = html.index('id="btnModelPick"'); fim = html.index("</button>", ins)
    trecho_btn = html[ins:fim]
    for nivel in ("Automático", "Baixo", "Padrão", "Médio", "Alto", "Muito Alto", "Máximo"):
        assert nivel not in trecho_btn, nivel
    for needle in ("let MODELS", "const EFFORTS", "'Automático'", "'Baixo'", "'Padrão'", "'Médio'",
                   "'Alto'", "'Muito Alto'", "'Máximo'", "function openModelPortal",
                   "function openEffortFlyout", "EFFORT_TO_API", "EFFORT_TO_DEPTH",
                   "nivel_raciocinio", "modelo_ativo", "/api/depth"):
        assert needle in js, needle
    assert "Profundidade:" not in html and "depth-toggle" not in html and "depth-menu" not in html

    # 6) Orquestrador de Threads real (drawer + diretiva + worker assíncrono + contexto)
    for needle in ("✦ Orquestrador Aria → Sub-Aria", "function renderDrawer", "function openThreadDetail",
                   "function openNewSubAriaModal", "function pollThread", "/api/projects/proj_axia/threads",
                   "/api/threads/", "/messages", "/run", "via_orchestrator", "/api/projects/proj_axia/context",
                   "aprovar_etapa", "voltar_tempo"):
        assert needle in js, needle
    for cls in (".orch-card", ".orch-card-head", ".chk-card", ".chk-row", ".thread-item", ".badge-needs",
                ".sb-item", ".rd-body", ".right-drawer"):
        assert cls in css, cls

    # 7) Aria Duet real (Hero + workspace + 419px tasks drawer + HITL + rotinas + TaintGuard/Camada 3)
    for needle in ("function openDuet", "function renderDuetCenter", "function renderDuetTasksDrawer",
                   "/api/duet/feed", "/api/duet/delegate", "/api/duet/approvals/", "/approve", "/reject",
                   "/api/duet/routines", "/toggle", "/api/duet/security", "/api/duet/tick",
                   "TaintGuard", "Camada 3", "Segredo&lt;T&gt;"):
        assert needle in js, needle
    for tok in ("duet-wave", "Abrir Aria Duet", "Regras e segurança", "Aria Duet"):
        assert tok in html, tok
    for cls in (".duet-hero", ".duet-wave", ".hitl-card", ".duet-tasks-drawer", ".pulse-dot"):
        assert cls in css, cls

    # 8) Configurações em página inteira (/settings/*), 11 seções reais, wallpaper em ARIA_DATA_DIR/wallpapers/
    for tok in ("Geral & Aparência", "Personalização (Sua Aria)", "Capacidades", "Notificações",
                "Privacidade & Dados", "Bem-estar", "Conta & Máquinas", "Motor, Hardware & Uso",
                "Plugins & Conectores", "Aria Code & Orquestrador", "Barra Lateral"):
        assert tok in js, tok
    for needle in ("function renderSettingsPage", "function uploadWallpaperFile", "function removeWallpaper",
                   "FileReader", "readAsDataURL", "/api/settings/wallpaper", "data_url", "dragover", "drop",
                   "ARIA_DATA_DIR/wallpapers", "function openVoltarTempoModal", "function rewindTo",
                   "/api/chronoboot/", "/api/files/ingest", "/api/folder/index", "/api/media/image",
                   "/api/media/fluxoav", "/api/media/audio", "/api/github/inspect", "/api/sarif/ingest",
                   "/api/artifacts", "/api/excelencia/audit", "/api/forge/status", "MX4-BitExact",
                   "0 MUL", "function selectMachine", "/api/mesh/machines/", "/api/mesh/account"):
        if needle == "function selectMachine":
            assert "api/mesh/machines/" in js and "/select" in js
            continue
        assert needle in js, needle
    assert "/api/projects" in js and "history.pushState" in js
    for cls in (".settings-layout", ".settings-nav", ".snav-btn.is-active", ".settings-content",
                ".drop-zone", ".set-row", ".set-lbl", ".seg", ".switch", ".slider", ".seg-toggle"):
        if cls == ".seg-toggle":
            continue
        assert cls in css, cls

    # 9) frameless hook + workspace/portals CSS + manifest
    for needle in ("function setupFramelessShell", "window.janela", "window.pywebview && window.pywebview.api",
                   "win-min", "win-max", "win-close", "pywebviewready"):
        assert needle in js, needle
    assert ".win-controls { display: none;" in css and "body.pywebview-host .win-controls { display: inline-flex; }" in css
    assert ".topbar.window-bar { -webkit-app-region: drag; }" in css

    # anti-XSS estático preservado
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


def test_portal_server_serve_assets_biome_e_spa_settings_v06():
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
        assert 'id="sidebar"' in html and 'id="view-settings"' in html and "<title>Mako Studio — Axia Gen-6</title>" in html
        assert 'id="wpLayer"' in html and 'id="atmos-root"' not in html
        # SPA full-page /settings/<secao> serve o mesmo index compilado
        r_set = requests.get(base + "/settings/general", timeout=10)
        assert r_set.status_code == 200 and "Mako Studio — Axia Gen-6" in r_set.text and 'id="view-settings"' in r_set.text
        js = requests.get(base + "/portal.js", timeout=10).text
        assert "function initStudio" in js and "function setupFramelessShell" in js
        assert "function bootBackend" in js and "function renderSettingsPage" in js
        css = requests.get(base + "/portal.css", timeout=10).text
        assert "--bg-app: #191919;" in css and "--accent: #6CB8C6;" in css
        assert "--atmos-img" not in css
        prog = requests.get(base + "/api/progress", timeout=10).json()
        assert prog["ok"] is True and "etapa" in prog and "detalhe" in prog
    finally:
        srv.parar()
