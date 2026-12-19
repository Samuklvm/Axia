"""Janela nativa leve via WebView2 (pywebview) com fallback automático.

- Janela frameless (barra superior unificada em `.ax`) com fallback seguro para
  backends antigos que não aceitam `frameless`/`easy_drag`.
- No Windows: AppUserModelID próprio + ícone real na barra de tarefas/Alt+Tab
  via Win32 (`LoadImageW`, `WM_SETICON`, `SetClassLongPtrW`).
- Bridge JS `window.pywebview.api.{minimizar,alternar_maximizar,fechar}`, exposta
  pelo template Portal como `window.janela.*`.
- Em `ARIA_HEADLESS=1` não abre GUI: opcionalmente publica a URL em
  `ARIA_STUDIO_URL_FILE` e aguarda `ARIA_STUDIO_STOP_FILE` (testes ponta a ponta).
"""

from __future__ import annotations

import ctypes
import os
import sys
import time
import webbrowser
from pathlib import Path
from typing import Any, List

APP_USER_MODEL_ID = "Axia.AriaStudio.App"

# Win32 constants (usados apenas no Windows; import seguro em qualquer SO)
_WM_SETICON = 0x0080
_WM_CLOSE = 0x0010
_ICON_SMALL = 0
_ICON_BIG = 1
_IMAGE_ICON = 1
_LR_LOADFROMFILE = 0x0010
_GCLP_HICON = -14
_GCLP_HICONSM = -34
_SW_MINIMIZE = 6
_SW_MAXIMIZE = 3
_SW_RESTORE = 9
_SM_CXICON = 11
_SM_CYICON = 12
_SM_CXSMICON = 49
_SM_CYSMICON = 50

_HICONS_KEEPALIVE: List[int] = []


def _headless_wait(url: str) -> str:
    url_file = os.environ.get("ARIA_STUDIO_URL_FILE", "")
    if url_file:
        try:
            p = Path(url_file)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text(str(url), encoding="utf-8")
            tmp.replace(p)
        except Exception:
            pass
    stop_file = os.environ.get("ARIA_STUDIO_STOP_FILE", "")
    if stop_file:
        try:
            timeout = float(os.environ.get("ARIA_HEADLESS_TIMEOUT", "60"))
        except Exception:
            timeout = 60.0
        t0 = time.time()
        p = Path(stop_file)
        while time.time() - t0 < timeout:
            if p.exists():
                break
            time.sleep(0.1)
    return "headless"


def _set_app_user_model_id() -> None:
    """Windows 11: identidade própria para agrupar taskbar/Alt+Tab com o ícone da Aria."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            ctypes.c_wchar_p(APP_USER_MODEL_ID)
        )
    except Exception:
        pass


def _find_hwnd(window: Any, title: str = "") -> int:
    """Localiza o HWND real da janela (nativo pythonnet ou EnumWindows por PID/título)."""
    native = getattr(window, "native", None)
    if native is not None:
        try:
            handle = getattr(native, "Handle", None)
            if handle is not None:
                hwnd = int(handle.ToInt64() if hasattr(handle, "ToInt64") else handle)
                if hwnd:
                    return hwnd
        except Exception:
            pass
    if sys.platform != "win32":
        return 0
    try:
        user32 = ctypes.windll.user32
        found: List[int] = []
        pid = os.getpid()
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
        user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
        user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]

        def _callback(hwnd: Any, _lparam: Any) -> bool:
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                wpid = ctypes.c_ulong(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
                if int(wpid.value) != pid:
                    return True
                length = int(user32.GetWindowTextLengthW(hwnd))
                buf = ctypes.create_unicode_buffer(max(1, length + 1))
                user32.GetWindowTextW(hwnd, buf, len(buf))
                if title and str(buf.value) == str(title):
                    found.insert(0, int(hwnd))
                    return False
                found.append(int(hwnd))
            except Exception:
                pass
            return True

        user32.EnumWindows(enum_proc(_callback), 0)
        if found:
            return int(found[0])
        if title:
            user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
            user32.FindWindowW.restype = ctypes.c_void_p
            h = user32.FindWindowW(None, str(title))
            if h:
                return int(h)
    except Exception:
        pass
    return 0


def _apply_window_icon(hwnd: int, icon_path: str) -> bool:
    """Aplica `aria_icon.ico` via LoadImageW + WM_SETICON + SetClassLongPtrW."""
    if sys.platform != "win32" or not hwnd:
        return False
    p = Path(str(icon_path or ""))
    if not p.exists():
        return False
    try:
        user32 = ctypes.windll.user32
        user32.LoadImageW.argtypes = [
            ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
            ctypes.c_int, ctypes.c_int, ctypes.c_uint,
        ]
        user32.LoadImageW.restype = ctypes.c_void_p
        user32.SendMessageW.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t,
        ]
        user32.SendMessageW.restype = ctypes.c_ssize_t
        try:
            user32.SetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            user32.SetClassLongPtrW.restype = ctypes.c_void_p
            set_class_long: Any = user32.SetClassLongPtrW
            is_ptr = True
        except Exception:
            user32.SetClassLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32]
            user32.SetClassLongW.restype = ctypes.c_uint32
            set_class_long = user32.SetClassLongW
            is_ptr = False
        cx_small = int(user32.GetSystemMetrics(_SM_CXSMICON)) or 16
        cy_small = int(user32.GetSystemMetrics(_SM_CYSMICON)) or 16
        cx_big = int(user32.GetSystemMetrics(_SM_CXICON)) or 32
        cy_big = int(user32.GetSystemMetrics(_SM_CYICON)) or 32
        icon_w = str(p.resolve())
        h_small = user32.LoadImageW(None, icon_w, _IMAGE_ICON, cx_small, cy_small, _LR_LOADFROMFILE)
        h_big = user32.LoadImageW(None, icon_w, _IMAGE_ICON, cx_big, cy_big, _LR_LOADFROMFILE)
        if not h_small and not h_big:
            return False
        if h_small:
            h_small_i = int(h_small)
            _HICONS_KEEPALIVE.append(h_small_i)
            user32.SendMessageW(hwnd, _WM_SETICON, _ICON_SMALL, h_small_i)
            set_class_long(hwnd, _GCLP_HICONSM, ctypes.c_void_p(h_small_i) if is_ptr else h_small_i)
        if h_big:
            h_big_i = int(h_big)
            _HICONS_KEEPALIVE.append(h_big_i)
            user32.SendMessageW(hwnd, _WM_SETICON, _ICON_BIG, h_big_i)
            set_class_long(hwnd, _GCLP_HICON, ctypes.c_void_p(h_big_i) if is_ptr else h_big_i)
        return True
    except Exception:
        return False


class JanelaBridge:
    """API nativa exposta ao JS como `window.pywebview.api` / `window.janela`."""

    def __init__(self, window: Any = None, title: str = "", icon: str = "") -> None:
        self._window = window
        self._title = str(title or "")
        self._icon = str(icon or "")
        self._maximized = False
        self._hwnd = 0

    def attach(self, window: Any) -> None:
        self._window = window

    def _resolve_hwnd(self) -> int:
        if not self._hwnd:
            self._hwnd = _find_hwnd(self._window, self._title)
        return self._hwnd

    def minimizar(self) -> str:
        hwnd = self._resolve_hwnd()
        if sys.platform == "win32" and hwnd:
            try:
                ctypes.windll.user32.ShowWindow(ctypes.c_void_p(hwnd), _SW_MINIMIZE)
                return "minimizada"
            except Exception:
                pass
        w = self._window
        if w is not None and hasattr(w, "minimize"):
            try:
                w.minimize()
                return "minimizada"
            except Exception:
                pass
        return "indisponivel"

    def alternar_maximizar(self) -> str:
        hwnd = self._resolve_hwnd()
        if sys.platform == "win32" and hwnd:
            try:
                user32 = ctypes.windll.user32
                user32.IsZoomed.argtypes = [ctypes.c_void_p]
                zoomed = bool(user32.IsZoomed(ctypes.c_void_p(hwnd)))
                user32.ShowWindow(ctypes.c_void_p(hwnd), _SW_RESTORE if zoomed else _SW_MAXIMIZE)
                self._maximized = not zoomed
                return "restaurada" if zoomed else "maximizada"
            except Exception:
                pass
        w = self._window
        if w is not None:
            try:
                if self._maximized:
                    w.restore()
                    self._maximized = False
                    return "restaurada"
                w.maximize()
                self._maximized = True
                return "maximizada"
            except Exception:
                pass
        return "indisponivel"

    def fechar(self) -> str:
        w = self._window
        if w is not None and hasattr(w, "destroy"):
            try:
                w.destroy()
                return "fechada"
            except Exception:
                pass
        hwnd = self._resolve_hwnd()
        if sys.platform == "win32" and hwnd:
            try:
                ctypes.windll.user32.PostMessageW(
                    ctypes.c_void_p(hwnd), _WM_CLOSE, 0, 0
                )
                return "fechada"
            except Exception:
                pass
        return "indisponivel"


def abrir(
    titulo: str,
    url: str,
    largura: int = 1280,
    altura: int = 820,
    min_largura: int = 960,
    min_altura: int = 640,
    icone: str = "",
    **kwargs: Any,
) -> str:
    if os.environ.get("ARIA_HEADLESS", "") == "1":
        return _headless_wait(str(url))
    _set_app_user_model_id()
    try:
        import webview  # type: ignore

        icon_path = str(icone) if icone and Path(str(icone)).exists() else ""
        bridge = JanelaBridge(title=str(titulo), icon=icon_path)
        common = dict(
            width=int(largura), height=int(altura),
            min_size=(int(min_largura), int(min_altura)),
            text_select=True,
        )
        window = None
        try:
            window = webview.create_window(
                str(titulo), str(url),
                frameless=True, easy_drag=False, js_api=bridge, **common,
            )
        except TypeError:
            try:
                window = webview.create_window(
                    str(titulo), str(url), js_api=bridge, **common,
                )
            except TypeError:
                window = webview.create_window(str(titulo), str(url), **common)
        bridge.attach(window)
        if window is not None and icon_path and sys.platform == "win32":
            def _on_shown() -> None:
                try:
                    hwnd = _find_hwnd(window, str(titulo))
                    if hwnd:
                        bridge._hwnd = hwnd
                        _apply_window_icon(hwnd, icon_path)
                except Exception:
                    pass

            try:
                window.events.shown += _on_shown
            except Exception:
                pass
        try:
            if icon_path:
                webview.start(icon=icon_path)
            else:
                webview.start()
        except TypeError:
            webview.start()
        return "webview"
    except Exception:
        # fallback automático: navegador padrão (servidor local permanece ativo)
        try:
            webbrowser.open(str(url))
        except Exception:
            pass
        print(f"[Aria Studio] janela nativa indisponível; aberto no navegador: {url}")
        print("[Aria Studio] pressione Ctrl+C para encerrar.")
        try:
            if os.environ.get("ARIA_NO_WAIT", "") == "1":
                return "fallback_navegador"
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            return "fallback_navegador"


__all__ = ["abrir", "JanelaBridge", "APP_USER_MODEL_ID"]
