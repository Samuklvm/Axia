"""Conexão 1-clique do Mako Studio com o Google Chrome (v0.7.1).

Permite ao usuário conectar o Mako ao Google Chrome com 1 único clique na UI:
- Sobe automaticamente o servidor WebSocket local (`HudWebSocketServer`, 127.0.0.1);
- Atualiza `hud_config.json` na pasta runtime da extensão `Mako Chrome Companion & HUD`;
- Se o Chrome já estiver conectado (via extensão WS ou CDP 9222), reutiliza imediatamente;
- Caso contrário, abre o `chrome.exe` já com `--load-extension`, `--user-data-dir`
  persistente (mantém seus logins para sempre), `--remote-debugging-port=9222` e
  `--disable-gpu` — zero passos manuais em `chrome://extensions`!
- Também cria atalho `.lnk` "Mako Chrome" na Área de Trabalho com 1 clique.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.request import urlopen

from .browser_agent import build_mako_chrome_launch_command, find_chromium_binary
from .hud_ws_server import HudWebSocketServer

_LOCK = threading.Lock()
_HUD_SERVER: Optional[HudWebSocketServer] = None
_CHROME_PROC: Optional[subprocess.Popen[Any]] = None


def _resolve_data_dir(workdir: Optional[str] = None) -> Path:
    env = os.environ.get("ARIA_DATA_DIR", "").strip()
    if env:
        return Path(env)
    if workdir:
        return Path(workdir) / ".aria"
    return Path.cwd() / ".aria"


def _ensure_hud_server(preferred_port: int = 18765) -> HudWebSocketServer:
    global _HUD_SERVER
    with _LOCK:
        if _HUD_SERVER is not None and _HUD_SERVER.port > 0:
            return _HUD_SERVER
        srv = HudWebSocketServer(host="127.0.0.1", port=preferred_port)
        try:
            srv.start()
        except OSError:
            srv = HudWebSocketServer(host="127.0.0.1", port=0)
            srv.start()
        _HUD_SERVER = srv
        return srv


def _sync_runtime_extension(data_dir: Path, ws_url: str) -> Path:
    src_ext = Path(__file__).resolve().parent / "hud_extension"
    dst_ext = (data_dir / "chrome_profile_mako" / "hud_ext").resolve()
    dst_ext.mkdir(parents=True, exist_ok=True)
    for fn in ("manifest.json", "hud.css", "content.js", "background.js", "popup.html", "popup.js"):
        src = src_ext / fn
        if src.exists():
            shutil.copy2(src, dst_ext / fn)
    cfg = {"ws_url": ws_url, "version": "0.7.1", "brand": "Mako Studio"}
    (dst_ext / "hud_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return dst_ext


def _probe_cdp(port: int = 9222, timeout: float = 0.6) -> Optional[Dict[str, Any]]:
    try:
        with urlopen(f"http://127.0.0.1:{int(port)}/json/version", timeout=timeout) as r:
            if r.status == 200:
                return json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception:
        return None
    return None


def chrome_status(*, workdir: Optional[str] = None, debug_port: int = 9222) -> Dict[str, Any]:
    """Retorna estado ao vivo da conexão Mako <-> Google Chrome."""
    data_dir = _resolve_data_dir(workdir)
    chrome_bin = find_chromium_binary(prefer_chrome=True)
    cdp_info = _probe_cdp(debug_port, timeout=0.4)
    ws_running = _HUD_SERVER is not None and _HUD_SERVER.port > 0
    ext_connected = bool(_HUD_SERVER.extension_connected) if ws_running and _HUD_SERVER is not None else False
    paused = bool(_HUD_SERVER.get_state().get("paused_by_user", False)) if ws_running and _HUD_SERVER is not None else False
    connected = ext_connected or (cdp_info is not None)
    mode = "extension_ws" if ext_connected else ("cdp_9222" if cdp_info is not None else "desconectado")
    return {
        "ok": True,
        "connected": connected,
        "mode": mode,
        "extension_connected": ext_connected,
        "cdp_ready": cdp_info is not None,
        "cdp_browser": (cdp_info or {}).get("Browser", ""),
        "debug_port": int(debug_port),
        "ws_url": _HUD_SERVER.ws_url if ws_running and _HUD_SERVER is not None else "",
        "paused": paused,
        "chrome_found": chrome_bin is not None,
        "chrome_bin": str(chrome_bin) if chrome_bin else "",
        "profile_dir": str((data_dir / "chrome_profile_mako").resolve()),
        "extension_dir": str((data_dir / "chrome_profile_mako" / "hud_ext").resolve()),
    }


def chrome_connect_one_click(
    *,
    workdir: Optional[str] = None,
    debug_port: int = 9222,
    launch_if_needed: bool = True,
    start_url: str = "https://www.google.com",
) -> Dict[str, Any]:
    """Conecta o Mako Studio ao Google Chrome em 1 clique (sobe WS + extensão + abre Chrome)."""
    global _CHROME_PROC
    data_dir = _resolve_data_dir(workdir)
    srv = _ensure_hud_server()
    ext_dir = _sync_runtime_extension(data_dir, srv.ws_url)
    profile_dir = (data_dir / "chrome_profile_mako").resolve()
    profile_dir.mkdir(parents=True, exist_ok=True)
    srv.update(chrome_mode="chrome_persistent", mission_title="Mako Chrome · Conectado")

    # 1) Se já há extensão conectada ou CDP 9222 respondendo, reutiliza na hora!
    cdp_info = _probe_cdp(debug_port, timeout=0.5)
    if srv.extension_connected or cdp_info is not None:
        st = chrome_status(workdir=workdir, debug_port=debug_port)
        st["action"] = "reused_existing_chrome"
        st["mensagem"] = "Chrome já conectado ao Mako Studio!"
        return st

    chrome_bin = find_chromium_binary(prefer_chrome=True)
    if chrome_bin is None or not chrome_bin.exists():
        return {
            "ok": False,
            "connected": False,
            "erro": "Google Chrome / Edge não encontrado nesta máquina.",
        }

    cmd = [
        str(chrome_bin),
        f"--user-data-dir={profile_dir}",
        f"--load-extension={ext_dir}",
        f"--remote-debugging-port={int(debug_port)}",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        start_url,
    ]
    if not launch_if_needed:
        st = chrome_status(workdir=workdir, debug_port=debug_port)
        st["action"] = "prepared_dry_run"
        st["command"] = cmd
        st["mensagem"] = "Extensão e WebSocket preparados (dry-run)."
        return st

    with _LOCK:
        _CHROME_PROC = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    # Aguarda brevemente o CDP responder
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if _probe_cdp(debug_port, timeout=0.35) is not None or srv.extension_connected:
            break
        time.sleep(0.2)

    st = chrome_status(workdir=workdir, debug_port=debug_port)
    st["action"] = "launched_mako_chrome"
    st["pid"] = _CHROME_PROC.pid if _CHROME_PROC is not None else 0
    st["mensagem"] = (
        "Google Chrome aberto com a extensão Mako Companion & HUD já instalada! "
        "Faça login nas suas contas 1 vez (ou sincronize sua conta Google) que tudo fica salvo."
    )
    return st


def chrome_toggle_pause(*, workdir: Optional[str] = None, paused: Optional[bool] = None) -> Dict[str, Any]:
    """Pausa ou retoma instantaneamente qualquer ação da Mako no Chrome."""
    srv = _ensure_hud_server()
    cur = bool(srv.get_state().get("paused_by_user", False))
    target = (not cur) if paused is None else bool(paused)
    srv.update(
        paused_by_user=target,
        append_note="Mako pausada no Chrome pelo Mako Studio" if target else "Mako retomada no Chrome pelo Mako Studio",
    )
    st = chrome_status(workdir=workdir)
    st["mensagem"] = "Mako pausada no Chrome." if target else "Mako retomada no Chrome."
    return st


def chrome_create_desktop_shortcut(
    *,
    workdir: Optional[str] = None,
    desktop_dir: Optional[Path] = None,
    debug_port: int = 9222,
) -> Dict[str, Any]:
    """Cria o atalho pronto 'Mako Chrome.lnk' na Área de Trabalho (1 clique no Windows)."""
    data_dir = _resolve_data_dir(workdir)
    srv = _ensure_hud_server()
    ext_dir = _sync_runtime_extension(data_dir, srv.ws_url)
    profile_dir = (data_dir / "chrome_profile_mako").resolve()
    info = build_mako_chrome_launch_command(
        debug_port=debug_port,
        profile_dir=profile_dir,
        extension_dir=ext_dir,
    )
    if not info["ok"]:
        return {"ok": False, "erro": "Google Chrome não encontrado para criar atalho."}

    dest_dir = Path(desktop_dir) if desktop_dir is not None else (Path.home() / "Desktop")
    dest_dir.mkdir(parents=True, exist_ok=True)
    lnk_path = dest_dir / "Mako Chrome.lnk"
    args_str = " ".join(f'"{a}"' if " " in a else a for a in info["command"][1:])

    if sys.platform == "win32":
        ps = (
            "$ws = New-Object -ComObject WScript.Shell; "
            f"$sc = $ws.CreateShortcut('{str(lnk_path).replace(chr(39), chr(39)*2)}'); "
            f"$sc.TargetPath = '{str(info['chrome_bin']).replace(chr(39), chr(39)*2)}'; "
            f"$sc.Arguments = '{args_str.replace(chr(39), chr(39)*2)}'; "
            "$sc.Description = 'Google Chrome conectado à IA Mako (Extensão HUD + CDP 9222)'; "
            "$sc.Save();"
        )
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if r.returncode != 0 or not lnk_path.exists():
            return {"ok": False, "erro": (r.stderr or r.stdout or "falha ao criar .lnk").strip()}
    else:
        lnk_path.write_text(" ".join(info["command"]) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "shortcut_path": str(lnk_path),
        "chrome_bin": info["chrome_bin"],
        "extension_dir": str(ext_dir),
        "mensagem": f"Atalho criado em {lnk_path}",
    }
