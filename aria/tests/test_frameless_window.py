"""Bloco 1: janela frameless estilo Nexo, ícone Win32 real e contraste editorial.

Cobre:
- `aria/assets/aria_icon.ico` com 16/32/48/256 (e escalas extras) em PNG 32-bit,
  cantos transparentes;
- `axia_lang/stdlib/janela.py`: AppUserModelID, frameless=True/easy_drag=False,
  bridge nativa (minimizar/alternar_maximizar/fechar), LoadImageW + WM_SETICON +
  SetClassLongPtrW no evento `shown`;
- barra superior unificada de 44px em `aria_studio.ax` (drag region, controles
  nativos, pílula de status viva, Ctrl K, inspetor) e véu/contraste AA.
"""

from __future__ import annotations

import io
import struct
import sys
import types
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from axia_lang.parser import parse_file
from axia_lang.portal_compiler import compile_portal_program
from axia_lang.typechecker import check_program

ARIA_STUDIO = REPO_ROOT / "aria" / "ui" / "aria_studio.ax"
ICON_PATH = REPO_ROOT / "aria" / "assets" / "aria_icon.ico"
JANELA_PY = REPO_ROOT / "axia_lang" / "stdlib" / "janela.py"


def test_icone_ico_tem_tamanhos_limpos_e_cantos_transparentes():
    raw = ICON_PATH.read_bytes()
    reserved, typ, count = struct.unpack_from("<HHH", raw, 0)
    assert reserved == 0 and typ == 1 and count >= 4
    sizes = {}
    for i in range(count):
        w, h, _colors, _res, planes, bpp, size, off = struct.unpack_from("<BBBBHHII", raw, 6 + i * 16)
        w = w or 256
        h = h or 256
        blob = raw[off:off + size]
        assert blob[:8] == b"\x89PNG\r\n\x1a\n", f"frame {w}x{h} nao e PNG"
        im = Image.open(io.BytesIO(blob)).convert("RGBA")
        assert im.size == (w, h) and bpp == 32 and planes == 1
        # fundo arredondado/transparente: os 4 cantos precisam ser 100% transparentes
        for xy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
            assert im.getpixel(xy)[3] == 0, (w, xy)
        # ha pixels opacos no centro (icone real, nao vazio)
        assert im.getpixel((w // 2, h // 2))[3] == 255
        sizes[w] = blob
    assert {16, 32, 48, 256}.issubset(sizes.keys())


def test_janela_frameless_bridge_e_icone_win32(monkeypatch):
    src = JANELA_PY.read_text(encoding="utf-8")
    for needle in (
        "Axia.AriaStudio.App", "SetCurrentProcessExplicitAppUserModelID",
        "frameless=True, easy_drag=False", "js_api=bridge", "text_select=True",
        "window.events.shown +=", "LoadImageW", "SendMessageW", "_WM_SETICON",
        "_ICON_SMALL", "_ICON_BIG", "SetClassLongPtrW", "_GCLP_HICON", "_GCLP_HICONSM",
        "def minimizar", "def alternar_maximizar", "def fechar",
    ):
        assert needle in src, needle

    from axia_lang.stdlib import janela

    captured = {}

    class FakeEvent:
        def __init__(self):
            self.handlers = []

        def __iadd__(self, fn):
            self.handlers.append(fn)
            return self

    class FakeWindow:
        def __init__(self):
            self.native = None
            self.events = SimpleNamespace(shown=FakeEvent(), loaded=FakeEvent())
            self.calls = []

        def minimize(self):
            self.calls.append("minimize")

        def maximize(self):
            self.calls.append("maximize")

        def restore(self):
            self.calls.append("restore")

        def destroy(self):
            self.calls.append("destroy")

    fake_win = FakeWindow()

    def fake_create_window(*args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return fake_win

    started = {}

    def fake_start(**kwargs):
        started.update(kwargs)
        return None

    fake_webview = types.ModuleType("webview")
    fake_webview.create_window = fake_create_window
    fake_webview.start = fake_start
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.delenv("ARIA_HEADLESS", raising=False)
    monkeypatch.setenv("ARIA_NO_WAIT", "1")

    modo = janela.abrir("Aria Studio — Teste", "http://127.0.0.1:1", icone="")
    assert modo == "webview"
    assert captured["kwargs"]["frameless"] is True
    assert captured["kwargs"]["easy_drag"] is False
    assert captured["kwargs"]["text_select"] is True
    bridge = captured["kwargs"]["js_api"]
    assert isinstance(bridge, janela.JanelaBridge)
    # bridge nativa: janela.minimizar / alternar_maximizar / fechar
    assert bridge.minimizar() == "minimizada"
    assert bridge.alternar_maximizar() == "maximizada"
    assert bridge.alternar_maximizar() == "restaurada"
    assert bridge.fechar() == "fechada"
    assert fake_win.calls == ["minimize", "maximize", "restore", "destroy"]


def test_ui_barra_unica_44px_controles_nativos_veu_e_contraste():
    src = ARIA_STUDIO.read_text(encoding="utf-8")
    prog = parse_file(ARIA_STUDIO)
    rep = check_program(prog)
    assert rep["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(ARIA_STUDIO))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # uma unica barra superior, que e a propria barra da janela frameless
    assert html.count('topbar window-bar pywebview-drag-region') == 1
    assert "pywebview-drag-region" in html and "no-drag" in html
    assert 'id="win-min"' in html and 'id="win-max"' in html and 'id="win-close"' in html
    assert 'id="btn-atalho-busca"' in html and "Ctrl K" in html
    assert 'id="btn-inspetor"' in html and "btn-inspetor" in html
    assert "tb-session-title" in html and "Core " in html and "LLM " in html
    assert "topbar-title" not in html  # topbar antiga removida
    assert "Axia v0.2.1-alpha · .ax" in html
    for ch in ("—", "□", "×"):
        assert ch in html

    # CSS: 44px, drag/no-drag, hover coral no fechar, veu cinematografico e vidro nas mensagens
    assert "height: 44px" in css
    assert "rgba(8, 12, 22, 0.70)" in css
    assert "rgba(148, 163, 184, 0.14)" in css
    assert "backdrop-filter: blur(16px)" in css
    assert ".win-btn.win-close:hover" in css and "#F43F5E" in css
    assert ".atmos-root::after" in css
    assert "-webkit-app-region: drag" in css and "-webkit-app-region: no-drag" in css
    assert "animation: livePulse" in css
    # leitura AA/AAA: superficies escuras com texto claro e borda neutra
    assert "background: rgba(10, 16, 28, 0.52)" in css

    # JS: controles nativos via bridge da stdlib + atalho Ctrl+K
    for needle in (
        "window.janela", "window.janela.minimizar()",
        "window.janela.alternar_maximizar()", "window.janela.fechar()",
        'bind("win-min"', 'bind("win-max"', 'bind("win-close"', 'getElementById(id)',
        "btn-atalho-busca", 'toLowerCase() === "k"',
    ):
        assert needle in js, needle

    # estado da sessao ativa exposto para a barra
    assert "sessao_titulo" in compiled["manifest"]["states"]
