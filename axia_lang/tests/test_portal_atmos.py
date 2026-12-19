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
    assert ".atmos-root::after" in (REPO_ROOT / "aria" / "ui" / "aria_studio.ax").read_text(encoding="utf-8")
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


def test_aria_studio_ax_check_compila_editorial_e_atmosfera():
    assert ARIA_ASSET.exists() and ARIA_ASSET.stat().st_size > 10000
    assert ARIA_ASSET.read_bytes()[:2] == b"\xff\xd8"  # JPEG real
    src = ARIA_STUDIO.read_text(encoding="utf-8")
    prog = parse_file(ARIA_STUDIO)
    rep = check_program(prog)
    assert rep["ok"] is True
    assert rep["portal"]["temas"] == 2 and rep["portal"]["atmosferas"] == 1
    compiled = compile_portal_program(prog, source=src, source_name=str(ARIA_STUDIO))
    man, files = compiled["manifest"], compiled["files"]
    html, css, js = files["index.html"], files["portal.css"], files["portal.js"]

    # (iv) inspetor recolhido por padrao + estados de atmosfera
    assert man["states"]["inspetor_aberto"] is False
    assert man["states"]["atmosfera_modo"] == "viva" and man["states"]["atmosfera_ativa"] is True
    assert man["states"]["profundidade"] == "padrao"
    assert 'id="atmos-root"' in html and 'data-atmos="CampoNoturno"' in html
    assert "biome-flowers.jpg" == man["atmosfera"]["imagem"]
    assert man["atmosfera"]["particulas"] == 18 and man["atmosfera"]["estrelas"] == 28
    assert "new Int16Array(256)" in js and "Math.min(now - last, 33)" in js and "scale(1.02)" in js

    # (i) selecao de texto explicita no palco/mensagens/codigo/fontes/timeline (CSS + pywebview)
    assert re.search(r"\.ax-markdown\s*\{[^}]*user-select:\s*text", css, re.S)
    assert re.search(r"\.ax-markdown\s*\{[^}]*user-select:\s*text", css, re.S)
    for sel in (r"\.msg-row\s*\{[^}]*user-select:\s*text", r"\.aria-body\s*\{[^}]*user-select:\s*text",
                r"\.chat-scroll\s*\{[^}]*user-select:\s*text", r"\.user-bubble\s*\{[^}]*user-select:\s*text",
                r"\.timeline\s*\{[^}]*user-select:\s*text", r"\.ax-fonte\.source-card\s*\{[^}]*user-select:\s*text",
                r"\.md-code pre\s*\{[^}]*user-select:\s*text", r"\.hash-box\s*\{[^}]*user-select:\s*text"):
        assert re.search(sel, css, re.S), sel
    assert "-webkit-user-select: text" in css
    janela_src = (REPO_ROOT / "axia_lang" / "stdlib" / "janela.py").read_text(encoding="utf-8")
    assert "text_select=True" in janela_src

    # (ii) fluxo otimista + indicador ao vivo no chat + botao copiar
    assert ("\"otimista\":true" in js or "\"otimista\": true" in js) and "_bodyOpt" in js and "_msgOpt" in js
    assert "startProgressPolling" in js and '"/api/progress"' in js and "progresso_etapa" in js
    assert "/api/progress" in js and "Pensando..." in html and "thinking-etapa" in html
    assert "thinking-bubble" in html and "progresso_etapa" in html and "progresso_detalhe" in html
    assert "copy-answer" in html and "aria-resposta" in html and "fallbackCopy" in js
    assert "data-copy" in js and "md-copy" in js  # blocos de codigo tambem copiam

    # (iii) seletor de profundidade com os 6 niveis e subtitulos
    for lv, rotulo, sub in (
        ("padrao", "Padrão", "Auto-adaptativo"), ("baixo", "Baixo", "Resposta rápida"),
        ("medio", "Médio", "Equilibrado e seguro"), ("alto", "Alto", "Análise em etapas"),
        ("extremo", "Extremamente Alto", "Pesquisa em profundidade"),
        ("maximo", "Máximo", "Verificação completa total"),
    ):
        assert rotulo in html and sub in html and f"depth-option depth-{lv}" in html
        assert f".depth-{lv}" in css
    assert "Profundidade: Padrão ▾" in html and "/api/depth" in js

    # (v) Portal-Atmos MUL=0 + pausa visibilitychange/blur + rota de asset no CSS
    assert "--atmos-img: url('/assets/biome-flowers.jpg')" in css
    assert "backdrop-filter: blur(16px)" in css and "--surface-card: rgba(11, 16, 29, 0.84);" in css
    assert "rgba(125, 211, 252, 0.14)" in css
    body = _mul0_body(js)
    assert ">>" in body and "*" not in body
    for needle in ("visibilitychange", 'window.addEventListener("blur"', "getContext(\"2d\"", "window.__atmos"):
        assert needle in js
    assert "getContext(\"webgl" not in js.lower()
    assert "user-select: none" in css  # apenas camadas decorativas/botoes; mensagens acima sao text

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


def test_portal_server_serve_assets_biome_e_atmos_root():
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
        assert 'id="atmos-root"' in html and 'id="atmos-canvas"' in html
        js = requests.get(base + "/portal.js", timeout=10).text
        assert "mul0PhysicsStep" in js and "visibilitychange" in js
        css = requests.get(base + "/portal.css", timeout=10).text
        assert "--atmos-img: url('/assets/biome-flowers.jpg')" in css
        prog = requests.get(base + "/api/progress", timeout=10).json()
        assert prog["ok"] is True and "etapa" in prog and "detalhe" in prog
    finally:
        srv.parar()
