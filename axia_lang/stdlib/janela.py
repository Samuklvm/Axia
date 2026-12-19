"""Janela nativa leve via WebView2 (pywebview) com fallback automático.

Em `ARIA_HEADLESS=1` não abre GUI: opcionalmente publica a URL em
`ARIA_STUDIO_URL_FILE` e aguarda `ARIA_STUDIO_STOP_FILE` (testes ponta a ponta).
"""

from __future__ import annotations

import os
import time
import webbrowser
from pathlib import Path
from typing import Any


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
    try:
        import webview  # type: ignore
        webview.create_window(
            str(titulo), str(url),
            width=int(largura), height=int(altura),
            min_size=(int(min_largura), int(min_altura)),
            text_select=True,
        )
        try:
            if icone and Path(str(icone)).exists():
                webview.start(icon=str(icone))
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


__all__ = ["abrir"]
