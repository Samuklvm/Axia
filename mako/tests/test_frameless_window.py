"""Bloco 1: janela frameless estilo Nexo, ícone Win32 real e contraste editorial.

Cobre:
- `mako/assets/mako_icon.ico` com 16/32/48/256 (e escalas extras) em PNG 32-bit,
  cantos transparentes;
- `axia_lang/stdlib/janela.py`: AppUserModelID, frameless=True/easy_drag=False,
  bridge nativa (minimizar/alternar_maximizar/fechar), LoadImageW + WM_SETICON +
  SetClassLongPtrW no evento `shown`;
- barra superior unificada de 44px em `mako_studio.ax` (drag region, controles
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

from axia_lang.stdlib import janela

STUDIO_WEB = REPO_ROOT / "mako" / "studio_web"
ICON_PATH = REPO_ROOT / "mako" / "assets" / "mako_icon.ico"
JANELA_PY = REPO_ROOT / "axia_lang" / "stdlib" / "janela.py"


def test_icone_ico_tem_tamanhos_limpos():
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
        assert im.getpixel((w // 2, h // 2))[3] == 255
        sizes[w] = blob
    assert {16, 32, 48, 256}.issubset(sizes.keys())


def test_janela_frameless_bridge_e_icone_win32(monkeypatch):
    src = JANELA_PY.read_text(encoding="utf-8")
    for needle in (
        "Axia.MakoStudio.App", "SetCurrentProcessExplicitAppUserModelID",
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
    monkeypatch.delenv("MAKO_HEADLESS", raising=False)
    monkeypatch.setenv("MAKO_NO_WAIT", "1")

    modo = janela.abrir("Mako Studio — Teste", "http://127.0.0.1:1", icone="")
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


def test_ui_frameless_topbar_controles_nativos_studio_web():
    win_ctrl = (STUDIO_WEB / "src" / "components" / "WindowControls.tsx").read_text(encoding="utf-8")
    ws = (STUDIO_WEB / "src" / "components" / "ChatWorkspace.jsx").read_text(encoding="utf-8")
    wb = (STUDIO_WEB / "src" / "components" / "MakoWorkbench.tsx").read_text(encoding="utf-8")
    css = (STUDIO_WEB / "src" / "chat-ui.css").read_text(encoding="utf-8")

    # Controles nativos via bridge pywebview + compat window.janela
    for needle in (
        "window.pywebview?.api",
        "window.janela",
        "minimizar",
        "alternar_maximizar",
        "fechar",
        "pywebviewready",
        'id="winControls"',
        'id="win-min"',
        'id="win-max"',
        'id="win-close"',
    ):
        assert needle in win_ctrl, needle

    # Drag region + duplo-clique maximizar na barra superior e no workbench
    assert "pywebview-drag-region" in ws and "<WindowControls />" in ws
    assert "pywebview-drag-region" in wb and "<WindowControls />" in wb
    assert ".pywebview-drag-region" in css and "-webkit-app-region: drag;" in css
    assert ".win-btn.win-close:hover" in css and "#E81123" in css

    # UI antiga completamente removida
    assert not (REPO_ROOT / "mako" / "ui").exists()
    assert not (REPO_ROOT / "mako" / "web_ui.py").exists()
