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


def test_ui_frameless_stage_topbar_controles_nativos_e_referencia_v05():
    src = ARIA_STUDIO.read_text(encoding="utf-8")
    prog = parse_file(ARIA_STUDIO)
    rep = check_program(prog)
    assert rep["ok"] is True
    compiled = compile_portal_program(prog, source=src, source_name=str(ARIA_STUDIO))
    html, css, js = (compiled["files"][k] for k in ("index.html", "portal.css", "portal.js"))

    # uma unica barra superior, que e a propria barra da janela frameless (stage-topbar 48px de referência)
    assert html.count("stage-topbar window-bar pywebview-drag-region") == 1
    assert "pywebview-drag-region" in html and "no-drag" in html
    assert 'id="win-min"' in html and 'id="win-max"' in html and 'id="win-close"' in html
    assert 'id="winControls"' in html
    for ch in ("—", "□", "×"):
        assert ch in html
    assert 'id="btnMachinePill"' in html and "PC Principal · Ryzen 5 5600GT" in html
    assert 'id="topBtnThreads"' in html and 'id="topBtnContext"' in html and 'id="topBtnArtifact"' in html
    assert "Aria Studio v0.5 — Axia Gen-6" in html

    # CSS: stage-topbar 48px + drag/no-drag + controles ocultos no browser (aparecem em body.pywebview-host)
    assert ".stage-topbar {" in css and "flex: 0 0 48px;" in css and "height: 48px;" in css
    assert "-webkit-app-region: drag" in css and "-webkit-app-region: no-drag" in css
    assert ".win-controls { display: none;" in css and "body.pywebview-host .win-controls { display: inline-flex; }" in css
    assert ".win-btn.win-close:hover" in css and "var(--rose)" in css
    assert "--bg-main: #141413;" in css and "--accent: #6CB8C6;" in css
    assert "--bg-sidebar: #0F0F0E;" in css and "--text-primary: #ECECE8;" in css

    # JS: controles nativos via bridge pywebview + compat window.janela + duplo clique + Ctrl+K
    for needle in (
        "window.janela", "window.janela.minimizar()",
        "window.janela.alternar_maximizar()", "window.janela.fechar()",
        "setupFramelessShell", "window.pywebview && window.pywebview.api",
        "pywebviewready", "btnToggleSidebar",
        "const bindWin = (id, fn) =>", "stageTopbar", "dblclick",
        "toLowerCase() === 'k'", "openCmd()",
    ):
        assert needle in js, needle

    # estado da sessao ativa exposto para a barra
    assert "sessao_titulo" in compiled["manifest"]["states"]
    assert compiled["manifest"]["default_theme"] == "Obsidiana"
    assert compiled["manifest"]["themes"] == ["Obsidiana", "CianoSuave"]
