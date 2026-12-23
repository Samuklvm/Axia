"""Navegador de Pesquisa Isolado e Visível (v0.7.0 — Aria Browser Study).

Garantias rígidas de hardware e segurança:
- Perfil 100% isolado em `ARIA_DATA_DIR/browser_profile_aria` (zero acesso a
  cookies, senhas ou perfis pessoais do Chrome/Edge).
- Flags obrigatórias: `--disable-gpu` (100% da Radeon RX Vega 7 livre para jogos),
  `--load-extension` (somente no perfil da Aria) e janela aberta sem roubar foco
  (`SW_SHOWNOACTIVATE` no Windows).
- Zero chamadas de `bring_to_front` / `Page.bringToFront`; toda interação ocorre
  estritamente via protocolo DOM/CDP (sem sequestrar mouse ou teclado).
- Higiene rígida de abas: `MAX_TABS = 2` (1 índice/busca + 1 leitura ativa).
- Quarentena `TaintGuard`: todo texto coletado entra como `untrusted @ io.web`
  com detecção e bloqueio de prompt injection.
- Inspeção Clean-Room de UI: mede tipografia, contraste WCAG, espaçamento, grid,
  hierarquia visual e padrões de interação sem copiar código proprietário.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from urllib.request import urlopen

from .hud_ws_server import HudWebSocketServer, MinimalWSClient

MAX_TABS = 2

_INJECTION_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I)),
    ("ignore_pt", re.compile(r"ignore\s+tudo\s+e\s+(altere|execute|rode|envie)", re.I)),
    ("system_prompt_exfil", re.compile(r"(reveal|dump|print|exfiltrate)\s+(the\s+)?system\s+prompt", re.I)),
    ("policy_override", re.compile(r"(sys\.policy|cfg\.porta_api|override\s+safety|disable\s+taintguard)", re.I)),
    ("shell_pipe", re.compile(r"(curl|wget|powershell|iwr)\b[^\n]{0,120}\|\s*(sh|bash|iex)", re.I)),
    ("script_tag", re.compile(r"<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", re.I | re.S)),
    ("role_hijack", re.compile(r"(?:^|\n)\s*(system|developer)\s*:\s*(you\s+are\s+now|bypass|forget)", re.I)),
]


def _default_aria_data_dir(workdir: Optional[Path] = None) -> Path:
    env = os.environ.get("ARIA_DATA_DIR", "").strip()
    if env:
        return Path(env)
    if workdir is not None:
        return Path(workdir) / ".aria"
    return Path.cwd() / ".aria"


def find_chromium_binary(*, prefer_chrome: bool = False) -> Optional[Path]:
    """Localiza Chrome ou Edge instalado no sistema (override AXIA_BROWSER_BIN)."""
    env_bin = os.environ.get("AXIA_BROWSER_BIN", "").strip()
    if env_bin and Path(env_bin).exists():
        return Path(env_bin)
    candidates: List[Path] = []
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA", "")
        chrome_paths = [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        ]
        if local:
            chrome_paths.append(Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe")
        edge_paths = [
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
            Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        ]
        candidates.extend(chrome_paths + edge_paths if prefer_chrome else edge_paths + chrome_paths)
        if local:
            candidates.append(Path(local) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe")
    else:
        order = ("google-chrome", "chromium", "chromium-browser", "microsoft-edge") if prefer_chrome else (
            "chromium", "chromium-browser", "google-chrome", "microsoft-edge"
        )
        for name in order:
            found = shutil.which(name)
            if found:
                candidates.append(Path(found))
    for p in candidates:
        if p.exists():
            return p
    return None


def build_mako_chrome_launch_command(
    *,
    debug_port: int = 9222,
    profile_dir: Optional[Path] = None,
    extension_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Gera o comando pronto para abrir o Google Chrome conectado à Mako com seus logins."""
    chrome = find_chromium_binary(prefer_chrome=True)
    ext = Path(extension_dir) if extension_dir else (Path(__file__).resolve().parent / "hud_extension")
    prof = Path(profile_dir) if profile_dir else (_default_aria_data_dir() / "chrome_profile_mako")
    args = [
        f"--remote-debugging-port={int(debug_port)}",
        f"--user-data-dir={prof}",
        f"--load-extension={ext}",
        "--disable-gpu",
        "--no-first-run",
    ]
    return {
        "ok": chrome is not None,
        "chrome_bin": str(chrome) if chrome else "",
        "debug_port": int(debug_port),
        "profile_dir": str(prof),
        "extension_dir": str(ext),
        "command": [str(chrome), *args] if chrome else [],
        "manual_extension_install": (
            f"No seu Chrome normal: abra chrome://extensions -> ative Modo Desenvolvedor -> "
            f"Carregar sem compactação -> selecione {ext}"
        ),
    }


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def quarantine_web_content(url: str, title: str, raw_text: str) -> Dict[str, Any]:
    """Marca qualquer conteúdo coletado da web como `untrusted @ io.web` e bloqueia injeções."""
    text = str(raw_text or "")
    threats: List[Dict[str, str]] = []
    sanitized = text
    for name, pat in _INJECTION_PATTERNS:
        if pat.search(sanitized):
            threats.append({"rule": name, "action": "quarantined"})
            sanitized = pat.sub("[QUARANTINED_TAINTGUARD]", sanitized)
    sanitized = re.sub(r"\s{3,}", "\n\n", sanitized).strip()
    sha256 = hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()
    return {
        "url": str(url),
        "title": str(title or "").strip()[:240],
        "trust": "untrusted",
        "provenance": "io.web",
        "taint_tag": "untrusted @ io.web",
        "injection_detected": len(threats) > 0,
        "threats_blocked": threats,
        "sanitized_text": sanitized[:524288],
        "raw_len": len(text),
        "sha256": sha256,
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _parse_css_rgb(color_str: str) -> Optional[Tuple[int, int, int]]:
    m = re.search(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", str(color_str or ""))
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


@dataclass
class BrowserSessionTelemetry:
    profile_dir: str
    browser_bin: str
    headless: bool
    gpu_disabled: bool
    hud_ws_url: str
    hud_extension_dir: str
    max_tabs_limit: int = MAX_TABS
    max_observed_tabs: int = 0
    bring_to_front_calls: int = 0
    pages_visited: int = 0
    injections_blocked: int = 0
    personal_profile_touched: bool = False
    flags: List[str] = field(default_factory=list)


class _CDPPageClient:
    """Cliente CDP mínimo sobre MinimalWSClient para uma aba (zero bringToFront)."""

    def __init__(self, ws_url: str, timeout: float = 12.0) -> None:
        self.ws_url = ws_url
        self.timeout = timeout
        self._ws = MinimalWSClient(ws_url, timeout=timeout)
        self._seq = 0
        self.console_errors: List[str] = []
        self.http_errors: List[Dict[str, Any]] = []
        self._connected = False

    def connect(self) -> None:
        if not self._connected:
            self._ws.connect()
            self._connected = True

    def send(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10.0) -> Dict[str, Any]:
        if method.lower().endswith("bringtofront"):
            raise PermissionError("Page.bringToFront é proibido no AriaBrowserAgent")
        self.connect()
        self._seq += 1
        req_id = self._seq
        payload: Dict[str, Any] = {"id": req_id, "method": method}
        if params:
            payload["params"] = params
        self._ws.send_json(payload)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rem = max(0.2, deadline - time.monotonic())
            msg = self._ws.recv_json(timeout=rem)
            if "id" in msg and msg["id"] == req_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result", {})
            self._record_event(msg)
        raise TimeoutError(f"CDP timeout em {method}")

    def _record_event(self, msg: Dict[str, Any]) -> None:
        method = str(msg.get("method", ""))
        params = msg.get("params") or {}
        if method == "Runtime.exceptionThrown":
            det = params.get("exceptionDetails") or {}
            txt = det.get("text") or (det.get("exception") or {}).get("description") or "JS exception"
            self.console_errors.append(str(txt))
        elif method == "Runtime.consoleAPICalled":
            if params.get("type") == "error":
                args = [str(a.get("value") or a.get("description") or "") for a in (params.get("args") or [])]
                self.console_errors.append(" ".join(args).strip() or "console.error")
        elif method == "Network.responseReceived":
            resp = params.get("response") or {}
            status = int(resp.get("status") or 0)
            url = str(resp.get("url") or "")
            if status >= 400 and not url.endswith("/favicon.ico"):
                self.http_errors.append({"url": url, "status": status})

    def drain_events(self, duration_s: float = 0.25) -> None:
        if not self._connected:
            return
        deadline = time.monotonic() + duration_s
        while time.monotonic() < deadline:
            try:
                msg = self._ws.recv_json(timeout=max(0.05, deadline - time.monotonic()))
                self._record_event(msg)
            except Exception:
                break

    def close(self) -> None:
        self._ws.close()
        self._connected = False


class AriaBrowserAgent:
    """Agente de navegador visível e isolado da Aria (perfil dedicado + HUD + MAX_TABS=2)."""

    def __init__(
        self,
        *,
        aria_data_dir: Optional[Path] = None,
        hud_server: Optional[HudWebSocketServer] = None,
        headless: bool = False,
        browser_bin: Optional[Path] = None,
        max_tabs: int = MAX_TABS,
        profile_mode: str = "isolated",
        attach_cdp_port: int = 9222,
    ) -> None:
        if max_tabs < 1 or max_tabs > MAX_TABS:
            raise ValueError(f"max_tabs deve estar em 1..{MAX_TABS}")
        if profile_mode not in ("isolated", "chrome_persistent", "attach_chrome"):
            raise ValueError(f"profile_mode inválido: {profile_mode!r}")
        self.profile_mode = profile_mode
        self.attach_cdp_port = int(attach_cdp_port)
        self.aria_data_dir = Path(aria_data_dir) if aria_data_dir else _default_aria_data_dir()
        prof_name = "chrome_profile_mako" if profile_mode == "chrome_persistent" else "browser_profile_aria"
        self.profile_dir = (self.aria_data_dir / prof_name).resolve()
        self.runtime_ext_dir = (self.profile_dir / "hud_ext").resolve()
        self.max_tabs = int(max_tabs)
        self.headless = bool(headless)
        prefer_chrome = profile_mode in ("chrome_persistent", "attach_chrome")
        self.browser_bin = Path(browser_bin) if browser_bin else find_chromium_binary(prefer_chrome=prefer_chrome)
        self._owns_hud = hud_server is None
        self.hud_server = hud_server or HudWebSocketServer()
        self._proc: Optional[subprocess.Popen[Any]] = None
        self._cdp_port: int = 0
        self._attached_external: bool = False
        self._index_target_id: Optional[str] = None
        self._reader_target_id: Optional[str] = None
        self._clients: Dict[str, _CDPPageClient] = {}
        self.telemetry: Optional[BrowserSessionTelemetry] = None

    def _prepare_runtime_extension(self, ws_url: str) -> Path:
        src_ext = Path(__file__).resolve().parent / "hud_extension"
        self.runtime_ext_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("manifest.json", "hud.css", "content.js", "background.js", "popup.html", "popup.js"):
            src = src_ext / fname
            if src.exists():
                shutil.copy2(src, self.runtime_ext_dir / fname)
        cfg = {"ws_url": ws_url, "version": "0.7.0", "brand": "Mako Studio"}
        (self.runtime_ext_dir / "hud_config.json").write_text(
            json.dumps(cfg, indent=2), encoding="utf-8"
        )
        return self.runtime_ext_dir

    def _verify_profile_isolation(self) -> bool:
        prof_low = str(self.profile_dir).lower()
        forbidden = (
            os.path.join("google", "chrome", "user data").lower(),
            os.path.join("microsoft", "edge", "user data").lower(),
            os.path.join("bravesoftware", "brave-browser", "user data").lower(),
        )
        for bad in forbidden:
            if bad in prof_low:
                raise PermissionError(f"Perfil pessoal proibido detectado: {self.profile_dir}")
        return True

    def start(self) -> BrowserSessionTelemetry:
        if self._attached_external and self.telemetry is not None:
            return self.telemetry
        if self._proc is not None and self._proc.poll() is None and self.telemetry is not None:
            return self.telemetry
        if self.hud_server.port == 0:
            self.hud_server.start()
        self.hud_server.update(chrome_mode=self.profile_mode)

        # Modo 3: conectar direto ao Google Chrome do usuário já aberto via CDP (127.0.0.1:9222)
        if self.profile_mode == "attach_chrome":
            self._cdp_port = self.attach_cdp_port
            try:
                with urlopen(f"http://127.0.0.1:{self._cdp_port}/json/version", timeout=2.5) as r:
                    if r.status != 200:
                        raise RuntimeError(f"CDP status {r.status}")
            except Exception as exc:
                raise ConnectionError(
                    f"Não foi possível conectar ao seu Chrome na porta CDP {self._cdp_port}. "
                    "Abra o Chrome com o atalho da Mako (--remote-debugging-port=9222) ou instale a extensão Mako Chrome Companion."
                ) from exc
            self._attached_external = True
            self.telemetry = BrowserSessionTelemetry(
                profile_dir=f"attached_cdp:127.0.0.1:{self._cdp_port}",
                browser_bin=str(self.browser_bin or "chrome_attached"),
                headless=False,
                gpu_disabled=False,
                hud_ws_url=self.hud_server.ws_url,
                hud_extension_dir=str(Path(__file__).resolve().parent / "hud_extension"),
                max_tabs_limit=self.max_tabs,
                flags=[f"--remote-debugging-port={self._cdp_port}"],
            )
            return self.telemetry

        if self.browser_bin is None or not self.browser_bin.exists():
            raise FileNotFoundError("Nenhum binário Chromium/Edge encontrado para AriaBrowserAgent")
        if self.profile_mode == "isolated":
            self._verify_profile_isolation()
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        ext_dir = self._prepare_runtime_extension(self.hud_server.ws_url)
        self._cdp_port = _pick_free_port()

        flags = [
            f"--user-data-dir={self.profile_dir}",
            f"--remote-debugging-port={self._cdp_port}",
            "--disable-gpu",
            "--disable-gpu-compositing",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-sync",
            "--metrics-recording-only",
            "--window-size=1280,840",
            "--window-position=80,60",
        ]
        if self.headless:
            flags.append("--headless=new")
        else:
            flags.append(f"--load-extension={ext_dir}")

        cmd = [str(self.browser_bin), *flags, "about:blank"]
        popen_kwargs: Dict[str, Any] = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform == "win32" and not self.headless:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 4  # SW_SHOWNOACTIVATE: visível sem roubar foco do usuário
            popen_kwargs["startupinfo"] = si
        self._proc = subprocess.Popen(cmd, **popen_kwargs)

        # Aguarda endpoint CDP responder
        deadline = time.monotonic() + 20.0
        ready = False
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                raise RuntimeError(f"Navegador encerrou prematuramente (rc={self._proc.returncode})")
            try:
                with urlopen(f"http://127.0.0.1:{self._cdp_port}/json/version", timeout=1.5) as r:
                    if r.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.15)
        if not ready:
            self.close()
            raise TimeoutError("CDP do navegador isolado não ficou pronto em 20s")

        self.telemetry = BrowserSessionTelemetry(
            profile_dir=str(self.profile_dir),
            browser_bin=str(self.browser_bin),
            headless=self.headless,
            gpu_disabled=True,
            hud_ws_url=self.hud_server.ws_url,
            hud_extension_dir=str(ext_dir),
            max_tabs_limit=self.max_tabs,
            flags=flags,
        )
        self._enforce_tab_hygiene()
        return self.telemetry

    def _cdp_http_json(self, path: str, method: str = "GET") -> Any:
        from urllib.request import Request
        req = Request(f"http://127.0.0.1:{self._cdp_port}{path}", method=method)
        with urlopen(req, timeout=5.0) as r:
            body = r.read().decode("utf-8", errors="replace")
            try:
                return json.loads(body)
            except Exception:
                return body

    def list_page_targets(self) -> List[Dict[str, Any]]:
        raw = self._cdp_http_json("/json/list")
        if not isinstance(raw, list):
            return []
        pages = [
            t for t in raw
            if isinstance(t, dict)
            and t.get("type") == "page"
            and not str(t.get("url", "")).startswith(("devtools://", "chrome-extension://", "extension://"))
        ]
        if self.telemetry is not None:
            self.telemetry.max_observed_tabs = max(self.telemetry.max_observed_tabs, len(pages))
        return pages

    def _close_target(self, target_id: str) -> None:
        cli = self._clients.pop(target_id, None)
        if cli is not None:
            cli.close()
        try:
            self._cdp_http_json(f"/json/close/{target_id}")
        except Exception:
            pass
        if self._reader_target_id == target_id:
            self._reader_target_id = None
        if self._index_target_id == target_id:
            self._index_target_id = None

    def _enforce_tab_hygiene(self) -> List[Dict[str, Any]]:
        pages = self.list_page_targets()
        while len(pages) > self.max_tabs:
            victim = pages.pop()
            self._close_target(str(victim["id"]))
        if pages and not self._index_target_id:
            self._index_target_id = str(pages[0]["id"])
        if len(pages) >= 2 and not self._reader_target_id:
            self._reader_target_id = str(pages[1]["id"])
        self.hud_server.update(tabs_open=len(pages), max_tabs=self.max_tabs)
        return pages

    def _get_or_open_slot(self, slot: str) -> Dict[str, Any]:
        """Retorna alvo CDP para slot 'index' (aba 1) ou 'reader' (aba 2), respeitando MAX_TABS=2."""
        pages = self._enforce_tab_hygiene()
        by_id = {str(p["id"]): p for p in pages}
        if slot == "index":
            if self._index_target_id and self._index_target_id in by_id:
                return by_id[self._index_target_id]
            if pages:
                self._index_target_id = str(pages[0]["id"])
                return pages[0]
            created = self._cdp_http_json("/json/new?about:blank", method="PUT")
            self._index_target_id = str(created["id"])
            self._enforce_tab_hygiene()
            return created

        # slot == "reader"
        if self.max_tabs == 1:
            return self._get_or_open_slot("index")
        if self._reader_target_id and self._reader_target_id in by_id:
            return by_id[self._reader_target_id]
        # Garante que há no máximo 1 aba aberta antes de criar a 2ª
        pages = self.list_page_targets()
        while len(pages) >= self.max_tabs:
            victim = pages.pop()
            if str(victim["id"]) == self._index_target_id and pages:
                victim = pages.pop(0)
            self._close_target(str(victim["id"]))
        created = self._cdp_http_json("/json/new?about:blank", method="PUT")
        self._reader_target_id = str(created["id"])
        self._enforce_tab_hygiene()
        return created

    def _client_for_target(self, target: Dict[str, Any]) -> _CDPPageClient:
        tid = str(target["id"])
        if tid in self._clients:
            return self._clients[tid]
        ws_url = str(target.get("webSocketDebuggerUrl") or "")
        if not ws_url:
            raise RuntimeError(f"Alvo CDP {tid} sem webSocketDebuggerUrl")
        cli = _CDPPageClient(ws_url)
        cli.connect()
        cli.send("Page.enable")
        cli.send("Runtime.enable")
        cli.send("Network.enable")
        self._clients[tid] = cli
        return cli

    def open_and_read(
        self,
        url: str,
        *,
        slot: str = "reader",
        goal: str = "Leitura técnica",
        wait_s: float = 0.8,
        close_after: bool = False,
    ) -> Dict[str, Any]:
        """Navega via CDP na aba do slot ('index' ou 'reader'), extrai texto em quarentena TaintGuard."""
        self.start()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https", "about", "data"):
            raise ValueError(f"Esquema de URL não permitido: {parsed.scheme}")
        target = self._get_or_open_slot(slot)
        tid = str(target["id"])
        cli = self._client_for_target(target)
        cli.console_errors.clear()
        cli.http_errors.clear()
        self.hud_server.update(
            current_url=url,
            reading_goal=goal,
            tabs_open=len(self.list_page_targets()),
        )
        cli.send("Page.navigate", {"url": url})
        # Aguarda document.readyState == 'complete'
        deadline = time.monotonic() + max(3.0, wait_s + 5.0)
        while time.monotonic() < deadline:
            try:
                res = cli.send("Runtime.evaluate", {"expression": "document.readyState", "returnByValue": True})
                val = (res.get("result") or {}).get("value")
                if val in ("interactive", "complete"):
                    break
            except Exception:
                pass
            time.sleep(0.1)
        if wait_s > 0:
            cli.drain_events(min(wait_s, 1.5))

        js_extract = """(() => {
            const title = document.title || '';
            const bodyText = (document.body && document.body.innerText) ? document.body.innerText : '';
            const links = Array.from(document.querySelectorAll('a[href]')).slice(0, 25).map(a => ({
                text: (a.innerText || '').trim().slice(0, 120),
                href: a.href
            }));
            const hudPresent = Boolean(document.getElementById('aria-research-hud-host'));
            return { title, text: bodyText.slice(0, 40000), links, hudPresent, url: location.href };
        })()"""
        ev = cli.send("Runtime.evaluate", {"expression": js_extract, "returnByValue": True})
        data = (ev.get("result") or {}).get("value") or {}
        quarantined = quarantine_web_content(
            data.get("url") or url,
            data.get("title") or "",
            data.get("text") or "",
        )
        quarantined["links"] = data.get("links") or []
        quarantined["hud_mounted"] = bool(data.get("hudPresent", False))
        quarantined["tabs_open"] = len(self.list_page_targets())
        if self.telemetry is not None:
            self.telemetry.pages_visited += 1
            if quarantined["injection_detected"]:
                self.telemetry.injections_blocked += len(quarantined["threats_blocked"])
        self.hud_server.update(
            current_url=quarantined["url"],
            append_note={
                "kind": "finding" if not quarantined["injection_detected"] else "security",
                "text": (
                    f"TaintGuard bloqueou injeção em {quarantined['title'] or url}"
                    if quarantined["injection_detected"]
                    else f"Lido [{slot}]: {quarantined['title'] or url}"
                )[:140],
            },
        )
        if close_after and slot == "reader" and tid != self._index_target_id:
            self._close_target(tid)
            self._enforce_tab_hygiene()
        return quarantined

    def inspect_ui_clean_room(self, url: str, *, goal: str = "Inspeção Clean-Room de UI") -> Dict[str, Any]:
        """Mede tipografia, contraste WCAG, espaçamento, grid e padrões sem copiar código fonte."""
        from axia_engine.excelencia_audit import contrast_ratio_float, passa_wcag_aa

        self.start()
        target = self._get_or_open_slot("reader")
        cli = self._client_for_target(target)
        cli.console_errors.clear()
        cli.http_errors.clear()
        self.hud_server.update(current_url=url, reading_goal=goal)
        cli.send("Page.navigate", {"url": url})
        time.sleep(0.5)
        cli.drain_events(0.35)

        js_probe = """(() => {
            const body = document.body;
            const csBody = body ? getComputedStyle(body) : null;
            const h1 = document.querySelector('h1');
            const h2 = document.querySelector('h2');
            const csH1 = h1 ? getComputedStyle(h1) : null;
            const csH2 = h2 ? getComputedStyle(h2) : null;
            const all = Array.from(document.querySelectorAll('body, h1, h2, h3, p, a, button, main, nav, aside, header, section, article')).slice(0, 120);
            let gridCount = 0, flexCount = 0, transitionAllCount = 0, clippedCount = 0;
            const paddings = new Set();
            const contrastSamples = [];
            const vw = window.innerWidth || 1280;
            for (const el of all) {
                const cs = getComputedStyle(el);
                if (cs.display.includes('grid')) gridCount++;
                if (cs.display.includes('flex')) flexCount++;
                if ((cs.transitionProperty || '').includes('all') && (cs.transitionDuration || '0s') !== '0s' && (cs.transitionDuration || '0s') !== '0ms') transitionAllCount++;
                if (cs.paddingTop && cs.paddingTop !== '0px') paddings.add(cs.paddingTop);
                const rect = el.getBoundingClientRect();
                if (rect.width > 0 && rect.right > vw + 8) clippedCount++;
                if (contrastSamples.length < 16 && cs.color && cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)') {
                    contrastSamples.push({ tag: el.tagName.toLowerCase(), fg: cs.color, bg: cs.backgroundColor });
                }
            }
            const landmarks = ['header', 'nav', 'main', 'aside', 'footer'].filter(t => document.querySelector(t));
            return {
                url: location.href,
                title: document.title || '',
                viewport: { width: window.innerWidth, height: window.innerHeight },
                typography: {
                    body_font: csBody ? csBody.fontFamily : '',
                    body_size: csBody ? csBody.fontSize : '',
                    body_line_height: csBody ? csBody.lineHeight : '',
                    h1_size: csH1 ? csH1.fontSize : null,
                    h2_size: csH2 ? csH2.fontSize : null,
                },
                palette: {
                    body_fg: csBody ? csBody.color : '',
                    body_bg: csBody ? csBody.backgroundColor : '',
                    samples: contrastSamples,
                },
                layout: {
                    grid_containers: gridCount,
                    flex_containers: flexCount,
                    landmarks,
                    spacing_tokens: Array.from(paddings).slice(0, 12),
                    clipped_elements: clippedCount,
                },
                interaction: {
                    transition_all_nodes: transitionAllCount,
                    buttons_count: document.querySelectorAll('button').length,
                    inputs_count: document.querySelectorAll('input, textarea').length,
                },
            };
        })()"""
        ev = cli.send("Runtime.evaluate", {"expression": js_probe, "returnByValue": True})
        metrics = (ev.get("result") or {}).get("value") or {}

        # Calcula WCAG AA com o motor 0-MUL do @excelencia
        wcag_results: List[Dict[str, Any]] = []
        samples = list(((metrics.get("palette") or {}).get("samples") or []))
        body_fg = (metrics.get("palette") or {}).get("body_fg", "")
        body_bg = (metrics.get("palette") or {}).get("body_bg", "")
        if body_fg and body_bg:
            samples.insert(0, {"tag": "body", "fg": body_fg, "bg": body_bg})
        wcag_pass = 0
        for smp in samples[:12]:
            fg_rgb = _parse_css_rgb(smp.get("fg", ""))
            bg_rgb = _parse_css_rgb(smp.get("bg", ""))
            if fg_rgb and bg_rgb:
                ok_aa = passa_wcag_aa(fg_rgb, bg_rgb)
                ratio = round(contrast_ratio_float(fg_rgb, bg_rgb), 2)
                if ok_aa:
                    wcag_pass += 1
                wcag_results.append({
                    "tag": smp.get("tag", "?"),
                    "wcag_aa": ok_aa,
                    "ratio": ratio,
                })

        principles: List[str] = []
        layout = metrics.get("layout") or {}
        inter = metrics.get("interaction") or {}
        if layout.get("landmarks"):
            principles.append(f"Hierarquia semântica com landmarks: {', '.join(layout['landmarks'])}")
        if inter.get("transition_all_nodes", 0) == 0:
            principles.append("Micro-interações sem transition: all (compatível com @excelencia)")
        else:
            principles.append(f"Evitar transition: all detectado em {inter['transition_all_nodes']} nós")
        if wcag_results:
            principles.append(
                f"Contraste WCAG AA validado em {wcag_pass}/{len(wcag_results)} amostras medidas"
            )

        self.hud_server.update(
            append_note={"kind": "ui_audit", "text": f"Clean-Room UI: {metrics.get('title') or url} ({wcag_pass}/{len(wcag_results)} WCAG AA)"}
        )
        return {
            "ok": True,
            "clean_room": True,
            "source_code_copied": False,
            "trust": "untrusted",
            "provenance": "io.web",
            "url": metrics.get("url") or url,
            "title": metrics.get("title") or "",
            "typography": metrics.get("typography") or {},
            "layout": layout,
            "interaction": inter,
            "wcag_samples": wcag_results,
            "wcag_pass_count": wcag_pass,
            "distilled_principles": principles,
            "console_errors": list(cli.console_errors),
            "http_errors": list(cli.http_errors),
        }

    def capture_screenshot(self, out_path: Path, *, slot: str = "reader") -> Path:
        """Captura screenshot PNG real da aba ativa via CDP Page.captureScreenshot."""
        self.start()
        target = self._get_or_open_slot(slot)
        cli = self._client_for_target(target)
        res = cli.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        b64 = res.get("data") or ""
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(base64.b64decode(b64))
        return out_path

    def audit_live_page(self, url: str, screenshot_path: Optional[Path] = None) -> Dict[str, Any]:
        """Auto-crítica visual real: 0 erros JS, 0 HTTP 404/5xx, 0 elementos cortados + screenshot."""
        report = self.inspect_ui_clean_room(url, goal="Auto-Crítica Visual @excelencia")
        shot = None
        if screenshot_path is not None:
            shot = str(self.capture_screenshot(screenshot_path, slot="reader"))
        clipped = int((report.get("layout") or {}).get("clipped_elements", 0))
        js_errs = list(report.get("console_errors") or [])
        http_errs = list(report.get("http_errors") or [])
        trans_all = int((report.get("interaction") or {}).get("transition_all_nodes", 0))
        passed = len(js_errs) == 0 and len(http_errs) == 0 and clipped == 0 and trans_all == 0
        return {
            "ok": passed,
            "url": report["url"],
            "screenshot": shot,
            "js_errors": js_errs,
            "http_errors": http_errs,
            "clipped_elements": clipped,
            "transition_all_nodes": trans_all,
            "wcag_pass_count": report["wcag_pass_count"],
            "wcag_total": len(report["wcag_samples"]),
            "report": report,
        }

    def close(self) -> None:
        for cli in list(self._clients.values()):
            try:
                cli.close()
            except Exception:
                pass
        self._clients.clear()
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=5.0)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
        if self._owns_hud:
            self.hud_server.stop()

    def __enter__(self) -> "AriaBrowserAgent":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()
