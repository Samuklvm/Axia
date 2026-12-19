"""Servidor Portal da Axia: compila `.ax` (Portal) e roteia /api/* para .ax.

O manipulador é uma FUNÇÃO ESCRITA EM AXIA (`.ax`) no mesmo Runtime; o host
apenas faz o socket HTTP e a serialização JSON de fronteira.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from . import rede

_CONTENT_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "portal.css": "text/css; charset=utf-8",
    "portal.js": "application/javascript; charset=utf-8",
    "portal_delta.js": "application/javascript; charset=utf-8",
    "manifest.json": "application/json; charset=utf-8",
}
_ASSET_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".svg": "image/svg+xml", ".ico": "image/x-icon",
}
_ASSET_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


def _compile_portal_memory(ax_path: Path) -> Dict[str, Any]:
    from ..parser import parse_file
    from ..portal_compiler import compile_portal_program
    source = ax_path.read_text(encoding="utf-8")
    program = parse_file(ax_path)
    return compile_portal_program(program, source=source, source_name=str(ax_path))


class _PortalHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, portal: "ServidorPortalRuntime") -> None:
        self.portal = portal
        super().__init__(addr, _PortalHandler)


class _PortalHandler(BaseHTTPRequestHandler):
    server_version = "AxiaPortalStdlib/0.1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except Exception:
                pass

    def _send_json(self, status: int, obj: Any) -> None:
        raw = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self._send(status, raw, "application/json; charset=utf-8")

    def _serve_file(self, portal: "ServidorPortalRuntime", name: str) -> None:
        text = portal.files.get(name)
        if text is None:
            self._send_json(404, {"ok": False, "erro": f"arquivo ausente: {name}"})
            return
        self._send(200, text.encode("utf-8"), _CONTENT_TYPES.get(name, "text/plain; charset=utf-8"))

    def _serve_asset(self, portal: "ServidorPortalRuntime", name: str) -> None:
        if not _ASSET_NAME_RE.match(name or "") or ".." in name:
            self._send_json(404, {"ok": False, "erro": "asset invalido"})
            return
        candidates = []
        ax_path = getattr(portal, "ax_path", None)
        if ax_path is not None:
            try:
                candidates.append(Path(ax_path).resolve().parent.parent / "assets")
            except Exception:
                pass
        candidates.append(Path(__file__).resolve().parents[2] / "aria" / "assets")
        fp = None
        for base in candidates:
            cand = base / name
            if cand.exists() and cand.is_file():
                fp = cand
                break
        if fp is None:
            self._send_json(404, {"ok": False, "erro": f"asset ausente: {name}"})
            return
        raw = fp.read_bytes()
        ctype = _ASSET_TYPES.get(fp.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(raw)
            except Exception:
                pass

    def _handle_api(self, portal: "ServidorPortalRuntime", method: str) -> None:
        parsed = urlparse(self.path)
        rota = parsed.path + (("?" + parsed.query) if parsed.query else "")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except Exception:
            length = 0
        body = ""
        if length > 0:
            try:
                raw = self.rfile.read(min(length, 4 * 1024 * 1024))
                body = raw.decode("utf-8", errors="replace")
            except Exception:
                body = ""
        if not portal.handler_name:
            self._send_json(501, {"ok": False, "erro": "manipulador .ax nao configurado"})
            return
        try:
            out = portal.work.call_ax_handler(
                portal.handler_name, [method, rota, body], portal.context,
            )
            text = "" if out is None else str(out)
            if text.strip() == "":
                text = "{}"
            try:
                obj = json.loads(text)
                self._send_json(200, obj)
            except Exception:
                self._send(200, text.encode("utf-8"), "text/plain; charset=utf-8")
        except Exception as exc:
            self._send_json(500, {"ok": False, "erro": f"{type(exc).__name__}: {exc}"})

    def do_GET(self) -> None:  # noqa: N802
        portal: ServidorPortalRuntime = self.server.portal
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html"):
                self._serve_file(portal, "index.html")
            elif path == "/portal.css":
                self._serve_file(portal, "portal.css")
            elif path == "/portal.js":
                self._serve_file(portal, "portal.js")
            elif path == "/portal_delta.js":
                self._serve_file(portal, "portal_delta.js")
            elif path == "/manifest.json":
                self._serve_file(portal, "manifest.json")
            elif path == "/favicon.ico":
                self._send(204, b"", "image/x-icon")
            elif path.startswith("/assets/"):
                self._serve_asset(portal, path[len("/assets/"):])
            elif path == "/api/progress":
                prog = {}
                try:
                    if hasattr(portal.work, "get_progress"):
                        prog = portal.work.get_progress() or {}
                except Exception:
                    prog = {}
                payload = {"ok": True, "etapa": str(prog.get("etapa", "") or ""),
                           "detalhe": str(prog.get("detalhe", "") or ""),
                           "seq": int(prog.get("seq", 0) or 0)}
                self._send_json(200, payload)
            elif path.startswith("/api/"):
                self._handle_api(portal, "GET")
            else:
                self._send_json(404, {"ok": False, "erro": f"rota desconhecida: {path}"})
        except Exception as exc:
            self._send_json(500, {"ok": False, "erro": f"{type(exc).__name__}: {exc}"})

    def do_POST(self) -> None:  # noqa: N802
        portal: ServidorPortalRuntime = self.server.portal
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            self._handle_api(portal, "POST")
        else:
            self._send_json(404, {"ok": False, "erro": f"rota desconhecida: {path}"})

    def do_PUT(self) -> None:  # noqa: N802
        self.do_POST()

    def do_DELETE(self) -> None:  # noqa: N802
        self.do_POST()


class ServidorPortalRuntime:
    """Handle runtime retornado por `portal.servir(...)`."""

    def __init__(self, work: Any, ax_path: Path, porta: int = 0,
                 handler_name: str = "", context: Optional[Dict[str, Any]] = None) -> None:
        self.work = work
        self.ax_path = Path(ax_path)
        self.handler_name = str(handler_name or "")
        self.context = dict(context or {})
        compiled = _compile_portal_memory(self.ax_path)
        self.files: Dict[str, str] = dict(compiled["files"])
        self.manifest = compiled.get("manifest", {})
        self.stats = compiled.get("stats", {})
        self._httpd: Optional[_PortalHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._stopped = False
        self._port = int(porta or 0)

    def iniciar(self) -> "ServidorPortalRuntime":
        if self._httpd is not None:
            return self
        self._httpd = _PortalHTTPServer(("127.0.0.1", self._port), self)
        self._port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, kwargs={"poll_interval": 0.05},
            name="axia-portal-server", daemon=True,
        )
        self._thread.start()
        return self

    def porta(self) -> int:
        return int(self._port)

    def url(self) -> str:
        return f"http://127.0.0.1:{self._port}"

    def rodando(self) -> bool:
        return bool(self._httpd is not None and not self._stopped)

    def parar(self) -> bool:
        if self._stopped:
            return False
        self._stopped = True
        httpd, th = self._httpd, self._thread
        self._httpd = None
        self._thread = None
        if httpd is not None:
            try:
                httpd.shutdown()
            except Exception:
                pass
            try:
                httpd.server_close()
            except Exception:
                pass
        if th is not None and th.is_alive():
            try:
                th.join(timeout=3.0)
            except Exception:
                pass
        return True

    def estatisticas(self) -> Dict[str, Any]:
        return {
            "app": self.manifest.get("app", ""),
            "porta": self._port, "url": self.url(),
            "rodando": self.rodando(), "stats": self.stats,
        }


__all__ = ["ServidorPortalRuntime", "rede"]
