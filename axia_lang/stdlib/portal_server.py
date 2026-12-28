"""Servidor Portal da Axia: compila `.ax` (Portal) e roteia /api/* para .ax.

O manipulador é uma FUNÇÃO ESCRITA EM AXIA (`.ax`) no mesmo Runtime; o host
apenas faz o socket HTTP e a serialização JSON de fronteira.
"""

from __future__ import annotations

import json
import os
import re
import select
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from . import fragments_sandbox, rede

# v0.6.6: contexto de streaming real por thread de handler (emit token-a-token + cancelamento)
_STREAM_CTX = threading.local()
MAX_HTTP_WORKERS = 16


def set_stream_context(emit=None, cancel=None, progress=None) -> None:
    _STREAM_CTX.emit = emit
    _STREAM_CTX.cancel = cancel
    _STREAM_CTX.progress = progress


def clear_stream_context() -> None:
    try:
        del _STREAM_CTX.emit
        del _STREAM_CTX.cancel
        del _STREAM_CTX.progress
    except Exception:
        pass


def current_stream_context() -> Optional[Dict[str, Any]]:
    emit = getattr(_STREAM_CTX, "emit", None)
    cancel = getattr(_STREAM_CTX, "cancel", None)
    progress = getattr(_STREAM_CTX, "progress", None)
    if emit is None and progress is None:
        return None
    return {"emit": emit, "cancel": cancel, "progress": progress}


def emit_stream_progress(etapa: str, detalhe: str = "", kind: str = "stage") -> bool:
    """Emite evento SSE `stage` em tempo real a partir de qualquer modulo Python/Axia na thread de chat."""
    fn = getattr(_STREAM_CTX, "progress", None)
    if fn is None:
        return False
    try:
        return bool(fn(str(etapa or ""), str(detalhe or ""), str(kind or "stage")))
    except Exception:
        return False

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
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
    ".html": "text/html; charset=utf-8",
}
_ASSET_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
_WEB_ROOT_FILES = {
    "/mako-icon.png": "mako-icon.png",
    "/mako-icon-256.png": "mako-icon-256.png",
    "/favicon.ico": "favicon.ico",
    "/favicon.png": "favicon.png",
    "/apple-touch-icon.png": "apple-touch-icon.png",
}


def _studio_web_dist_dir(portal: "ServidorPortalRuntime") -> Optional[Path]:
    candidates: List[Path] = []
    ax_path = getattr(portal, "ax_path", None)
    if ax_path is not None:
        try:
            p = Path(ax_path).resolve()
            if p.is_dir():
                candidates.append(p)
            candidates.append(p.parent.parent / "studio_web" / "dist")
        except Exception:
            pass
    candidates.append(Path(__file__).resolve().parents[2] / "mako" / "studio_web" / "dist")
    for cand in candidates:
        if (cand / "index.html").is_file():
            return cand
    return None


def _use_merged_web_ui(portal: "ServidorPortalRuntime") -> bool:
    if portal.files.get("index.html") and getattr(portal, "_compiled_ax_portal", False):
        return False
    return _studio_web_dist_dir(portal) is not None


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
        self._worker_sem = threading.BoundedSemaphore(MAX_HTTP_WORKERS)
        super().__init__(addr, _PortalHandler)

    def process_request(self, request, client_address) -> None:
        self._worker_sem.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            try:
                self._worker_sem.release()
            except Exception:
                pass
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            try:
                self._worker_sem.release()
            except Exception:
                pass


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

    def _serve_disk_file(self, fp: Path, cache_control: str = "public, max-age=3600") -> None:
        raw = fp.read_bytes()
        ctype = _ASSET_TYPES.get(fp.suffix.lower(), "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(raw)
            except Exception:
                pass

    def _serve_asset(self, portal: "ServidorPortalRuntime", name: str) -> None:
        if not _ASSET_NAME_RE.match(name or "") or ".." in name:
            self._send_json(404, {"ok": False, "erro": "asset invalido"})
            return
        candidates = []
        dist_dir = _studio_web_dist_dir(portal)
        if dist_dir is not None:
            candidates.append(dist_dir / "assets")
            candidates.append(dist_dir)
        ax_path = getattr(portal, "ax_path", None)
        if ax_path is not None:
            try:
                candidates.append(Path(ax_path).resolve().parent.parent / "assets")
            except Exception:
                pass
        candidates.append(Path(__file__).resolve().parents[2] / "mako" / "assets")
        fp = None
        for base in candidates:
            cand = base / name
            if cand.exists() and cand.is_file():
                fp = cand
                break
        if fp is None:
            self._send_json(404, {"ok": False, "erro": f"asset ausente: {name}"})
            return
        self._serve_disk_file(fp)

    def _read_body(self) -> str:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except Exception:
            length = 0
        if length <= 0:
            return ""
        try:
            raw = self.rfile.read(min(length, 12 * 1024 * 1024))
            return raw.decode("utf-8", errors="replace")
        except Exception:
            return ""

    def _client_gone(self) -> bool:
        """Detecta fechamento do socket pelo cliente (AbortController) sem bloquear."""
        try:
            r, _, _ = select.select([self.connection], [], [], 0)
            if r:
                data = self.connection.recv(1, socket.MSG_PEEK)
                if not data:
                    return True
        except Exception:
            return True
        return False

    def _handle_chat_stream(self, portal: "ServidorPortalRuntime") -> None:
        """SSE real: stage, delta token-a-token (callback do LLM), artifact, sources, done."""
        body = self._read_body()
        if not portal.handler_name:
            self._send_json(501, {"ok": False, "erro": "manipulador .ax nao configurado"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        aborted = threading.Event()
        portal._active_cancel = aborted
        delta_count = {"n": 0}
        stage_seq = {"n": 0}
        write_lock = threading.Lock()
        last_emitted_stage = {"sig": None}

        def emit(event: str, data: Any) -> bool:
            if aborted.is_set():
                return False
            try:
                payload = "event: " + event + "\ndata: " + json.dumps(data, ensure_ascii=False, default=str) + "\n\n"
                with write_lock:
                    self.wfile.write(payload.encode("utf-8"))
                    self.wfile.flush()
                return True
            except Exception:
                aborted.set()
                return False

        def emit_stage(etapa: str, detalhe: str = "", kind: str = "stage") -> bool:
            if aborted.is_set() or self._client_gone():
                aborted.set()
                return False
            sig = (str(etapa or ""), str(detalhe or ""), str(kind or "stage"))
            if not (sig[0] or sig[1]) or sig == last_emitted_stage["sig"]:
                return True
            last_emitted_stage["sig"] = sig
            stage_seq["n"] += 1
            return emit("stage", {
                "etapa": sig[0], "detalhe": sig[1], "kind": sig[2],
                "seq": stage_seq["n"], "ts": round(time.time(), 3),
            })

        def emit_delta_piece(piece: str) -> bool:
            if aborted.is_set() or self._client_gone():
                aborted.set()
                return False
            ok = emit("delta", {"delta": str(piece), "indice": delta_count["n"]})
            if ok:
                delta_count["n"] += 1
            return ok

        result_box: Dict[str, Any] = {}

        def run_handler() -> None:
            set_stream_context(emit=emit_delta_piece, cancel=aborted, progress=emit_stage)
            try:
                out = portal.work.call_ax_handler(
                    portal.handler_name, ["POST", "/api/chat", body], portal.context,
                )
                result_box["text"] = "" if out is None else str(out)
            except Exception as exc:
                result_box["error"] = f"{type(exc).__name__}: {exc}"
            finally:
                clear_stream_context()

        th = threading.Thread(target=run_handler, name="mako-sse-chat", daemon=True)
        th.start()
        emit_stage("Entendendo contexto...", "preparando resposta", "stage")
        last_sig = None
        while th.is_alive() and not aborted.is_set():
            if self._client_gone():
                aborted.set()
                break
            try:
                prog = portal.work.get_progress() if hasattr(portal.work, "get_progress") else {}
            except Exception:
                prog = {}
            prog = prog or {}
            etapa = str(prog.get("etapa", "") or "")
            detalhe = str(prog.get("detalhe", "") or "")
            seq = int(prog.get("seq", 0) or 0)
            sig = (etapa, detalhe, seq)
            if (etapa or detalhe) and sig != last_sig:
                emit_stage(etapa, detalhe, "stage")
                last_sig = sig
            th.join(timeout=0.03)
        if aborted.is_set():
            try:
                portal.work.set_progress("Cancelado", "geracao interrompida pelo usuario")
            except Exception:
                pass
            portal._active_cancel = None
            return
        if "error" in result_box:
            emit("error", {"erro": result_box["error"]})
            emit("done", {"ok": False, "erro": result_box["error"]})
            return
        text = result_box.get("text", "{}")
        try:
            obj = json.loads(text)
        except Exception:
            emit("error", {"erro": "resposta invalida do manipulador"})
            emit("done", {"ok": False, "erro": "resposta invalida"})
            return
        # fontes deduplicadas (max 4)
        fontes = obj.get("fontes") if isinstance(obj, dict) else []
        seen_u, seen_t, clean_sources = set(), set(), []
        if isinstance(fontes, list):
            for f in fontes:
                if not isinstance(f, dict):
                    continue
                url = str(f.get("url", "") or "").strip()
                tit = str(f.get("titulo", "") or "").strip().lower()
                if not url or not tit or url in seen_u or tit in seen_t:
                    continue
                seen_u.add(url); seen_t.add(tit)
                clean_sources.append(f)
                if len(clean_sources) >= 4:
                    break
        if clean_sources:
            emit("sources", {"fontes": clean_sources})
        # artifacts: blocos de codigo substanciais na resposta
        resposta = str(obj.get("resposta", "") or "")
        for m in re.finditer(r"```([A-Za-z0-9_+.-]*)\n(.*?)```", resposta, re.S):
            lang = (m.group(1) or "texto").strip().lower() or "texto"
            code = m.group(2).strip("\n")
            if len(code) >= 40:
                titulo = lang.upper() + " · " + str(code.splitlines()[0].strip()[:48] if code else "artifact")
                emit("artifact", {"titulo": titulo, "linguagem": lang, "codigo": code})
        # v0.6.6: se o LLM já transmitiu tokens reais via callback, NÃO reemite chunks
        # pós-hoc. Sem LLM (System 1/offline), envia a resposta final em um único delta.
        if delta_count["n"] == 0 and resposta and not aborted.is_set():
            emit("delta", {"delta": resposta, "indice": 0})
            delta_count["n"] = 1
        emit("done", {"ok": True, "resposta": obj, "fontes": clean_sources})
        portal._active_cancel = None
        try:
            portal.work.set_progress("Concluído", "resposta finalizada")
        except Exception:
            pass

    def _handle_api(self, portal: "ServidorPortalRuntime", method: str) -> None:
        parsed = urlparse(self.path)
        rota = parsed.path + (("?" + parsed.query) if parsed.query else "")
        if parsed.path.rstrip("/") == "/api/chat/cancel" and method.upper() == "POST":
            ev = getattr(portal, "_active_cancel", None)
            if ev is not None:
                ev.set()
            try:
                self._read_body()
            except Exception:
                pass
            self._send_json(200, {"ok": True, "cancelado": bool(ev is not None),
                                  "mensagem": "cancelamento propagado ao backend" if ev is not None else "nenhuma geração ativa"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except Exception:
            length = 0
        body = ""
        if length > 0:
            try:
                raw = self.rfile.read(min(length, 12 * 1024 * 1024))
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
                status = 200
                if isinstance(obj, dict):
                    explicit_st = obj.pop("_http_status", None)
                    if isinstance(explicit_st, int) and 200 <= explicit_st <= 599:
                        status = explicit_st
                    elif obj.get("ok") is False:
                        err_low = str(obj.get("erro", "") or "").lower()
                        if err_low.startswith("rota desconhecida"):
                            status = 404
                        elif "metodo nao permitido" in err_low or "método não permitido" in err_low:
                            status = 405
                self._send_json(status, obj)
            except Exception:
                self._send(200, text.encode("utf-8"), "text/plain; charset=utf-8")
        except Exception as exc:
            # B03: sanitizar excecao (nunca expor stack/caminhos internos nem traceback cru)
            raw_msg = str(exc or "").strip()
            low_msg = raw_msg.lower()
            is_dep = any(k in low_msg for k in ("ziglang", "zig nao encontrado", "compilador nativo", "ffmpeg", "yt-dlp"))
            clean_msg = (
                "Recurso nativo temporariamente indisponivel neste ambiente (verifique as DLLs empacotadas)."
                if is_dep else f"Erro interno ao processar {parsed.path}"
            )
            try:
                sys.stderr.write(f"[portal_server] {method} {parsed.path} -> {type(exc).__name__}: {raw_msg[:300]}\n")
            except Exception:
                pass
            self._send_json(503 if is_dep else 500, {
                "ok": False,
                "erro": clean_msg,
                "codigo": "NATIVE_UNAVAILABLE" if is_dep else "INTERNAL_ERROR",
            })

    def do_GET(self) -> None:  # noqa: N802
        portal: ServidorPortalRuntime = self.server.portal
        path = urlparse(self.path).path
        try:
            if path in ("/", "/index.html") or path == "/settings" or path.startswith("/settings/"):
                if _use_merged_web_ui(portal):
                    dist_dir = _studio_web_dist_dir(portal)
                    if dist_dir is not None and (dist_dir / "index.html").is_file():
                        self._serve_disk_file(dist_dir / "index.html", cache_control="no-store")
                        return
                self._serve_file(portal, "index.html")
            elif path in _WEB_ROOT_FILES:
                fname = _WEB_ROOT_FILES[path]
                dist_dir = _studio_web_dist_dir(portal)
                if dist_dir is not None and (dist_dir / fname).is_file():
                    self._serve_disk_file(dist_dir / fname)
                elif path == "/favicon.ico":
                    self._send(204, b"", "image/x-icon")
                else:
                    self._send_json(404, {"ok": False, "erro": f"asset ausente: {fname}"})
            elif path == "/portal.css":
                self._serve_file(portal, "portal.css")
            elif path == "/portal.js":
                self._serve_file(portal, "portal.js")
            elif path == "/portal_delta.js":
                self._serve_file(portal, "portal_delta.js")
            elif path == "/manifest.json":
                self._serve_file(portal, "manifest.json")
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
        if path == "/api/chat/stream":
            try:
                self._handle_chat_stream(portal)
            except Exception as exc:
                try:
                    self._send_json(500, {"ok": False, "erro": f"{type(exc).__name__}: {exc}"})
                except Exception:
                    pass
            return
        if path == "/api/fragments/execute":
            try:
                body = self._read_body()
                res = fragments_sandbox.execute_fragment_request(body)
                self._send_json(200 if res.get("ok") or res.get("runtimeError") else 422, res)
            except Exception as exc:
                self._send_json(500, {"ok": False, "erro": f"{type(exc).__name__}: {exc}"})
            return
        if path.startswith("/api/"):
            self._handle_api(portal, "POST")
        else:
            self._send_json(404, {"ok": False, "erro": f"rota desconhecida: {path}"})

    def do_PUT(self) -> None:  # noqa: N802
        portal: ServidorPortalRuntime = self.server.portal
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            self._handle_api(portal, "PUT")
        else:
            self._send_json(405, {"ok": False, "erro": f"metodo nao permitido: PUT {path}"})

    def do_PATCH(self) -> None:  # noqa: N802
        portal: ServidorPortalRuntime = self.server.portal
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            self._handle_api(portal, "PATCH")
        else:
            self._send_json(404, {"ok": False, "erro": f"rota desconhecida: {path}"})

    def do_DELETE(self) -> None:  # noqa: N802
        portal: ServidorPortalRuntime = self.server.portal
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            self._handle_api(portal, "DELETE")
        else:
            self._send_json(404, {"ok": False, "erro": f"rota desconhecida: {path}"})


class ServidorPortalRuntime:
    """Handle runtime retornado por `portal.servir(...)`."""

    def __init__(self, work: Any, ax_path: Path, porta: int = 0,
                 handler_name: str = "", context: Optional[Dict[str, Any]] = None) -> None:
        self.work = work
        self.ax_path = Path(ax_path)
        self.handler_name = str(handler_name or "")
        self.context = dict(context or {})
        self._compiled_ax_portal = False
        if self.ax_path.is_file() and self.ax_path.suffix.lower() == ".ax":
            compiled = _compile_portal_memory(self.ax_path)
            self.files: Dict[str, str] = dict(compiled["files"])
            self.manifest = compiled.get("manifest", {})
            self.stats = compiled.get("stats", {})
            self._compiled_ax_portal = True
        else:
            self.files = {}
            self.manifest = {"app": "MakoStudio", "mode": "studio_web"}
            self.stats = {"mode": "studio_web"}
        self._httpd: Optional[_PortalHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._stopped = False
        self._port = int(porta or 0)
        self._active_cancel: Optional[threading.Event] = None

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
