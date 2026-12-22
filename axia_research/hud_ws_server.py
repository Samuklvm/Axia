"""Servidor e cliente WebSocket RFC 6455 em stdlib pura (127.0.0.1) para o
Mako Chrome Companion & HUD e para comunicação CDP (Chrome DevTools Protocol).

- Zero dependências externas, latência < 250 ms;
- Suporta broadcast de estado do HUD (`hud_state`) + RPC bidirecional
  anti-travamento (`extension_cmd` -> `extension_result`) com timeout rígido
  para ler/interagir direto no Google Chrome real do usuário.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import select
import socket
import struct
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

_WS_MAGIC = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _ws_accept_key(client_key: str) -> str:
    raw = (client_key.strip() + _WS_MAGIC).encode("ascii")
    return base64.b64encode(hashlib.sha1(raw).digest()).decode("ascii")


def encode_ws_frame(payload: bytes, opcode: int = 0x1, mask: bool = False) -> bytes:
    """Codifica um frame RFC 6455 (texto=0x1, close=0x8, ping=0x9, pong=0xA)."""
    header = bytearray()
    header.append(0x80 | (opcode & 0x0F))
    length = len(payload)
    mask_bit = 0x80 if mask else 0x00
    if length < 126:
        header.append(mask_bit | length)
    elif length < 65536:
        header.append(mask_bit | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(mask_bit | 127)
        header.extend(struct.pack("!Q", length))
    if mask:
        key = os.urandom(4)
        header.extend(key)
        masked = bytes(b ^ key[i & 3] for i, b in enumerate(payload))
        return bytes(header) + masked
    return bytes(header) + payload


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("socket closed during WebSocket frame read")
        buf.extend(chunk)
    return bytes(buf)


def decode_ws_frame(sock: socket.socket) -> Tuple[int, bytes]:
    """Lê e decodifica um frame RFC 6455 completo (retorna opcode, payload)."""
    b1, b2 = _recv_exact(sock, 2)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack("!H", _recv_exact(sock, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", _recv_exact(sock, 8))[0]
    mask_key = _recv_exact(sock, 4) if masked else b""
    payload = _recv_exact(sock, length) if length else b""
    if masked and payload:
        payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))
    return opcode, payload


@dataclass
class HudState:
    mission_title: str = "Mako Research · Aguardando missão"
    phase: str = "idle"
    elapsed_s: float = 0.0
    total_s: float = 0.0
    current_url: str = ""
    reading_goal: str = ""
    notes: List[Dict[str, Any]] = field(default_factory=list)
    sandbox_status: str = "idle"
    sandbox_detail: str = ""
    gamesense_gear: str = "Moderado"
    tabs_open: int = 0
    max_tabs: int = 2
    paused_by_user: bool = False
    chrome_mode: str = "isolated"
    updated_at_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["updated_at_ms"] = int(time.time() * 1000)
        return d


class HudWebSocketServer:
    """Servidor WebSocket local (127.0.0.1) para o Mako Chrome Companion & HUD."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        if host not in ("127.0.0.1", "localhost"):
            raise ValueError("HudWebSocketServer só pode escutar em 127.0.0.1/localhost")
        self.host = "127.0.0.1"
        self._requested_port = int(port)
        self.port: int = 0
        self._sock: Optional[socket.socket] = None
        self._stop = threading.Event()
        self._accept_thread: Optional[threading.Thread] = None
        self._clients_lock = threading.Lock()
        self._clients: List[socket.socket] = []
        self._extension_workers: List[socket.socket] = []
        self._state_lock = threading.Lock()
        self._state = HudState()
        self._rpc_lock = threading.Lock()
        self._pending_rpc: Dict[str, Tuple[threading.Event, Dict[str, Any]]] = {}
        self.broadcast_count: int = 0
        self.last_broadcast_ms: float = 0.0

    @property
    def ws_url(self) -> str:
        return f"ws://{self.host}:{self.port}/hud"

    def start(self) -> int:
        if self._sock is not None:
            return self.port
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self._requested_port))
        srv.listen(16)
        srv.settimeout(0.25)
        self._sock = srv
        self.port = int(srv.getsockname()[1])
        self._stop.clear()
        self._accept_thread = threading.Thread(
            target=self._accept_loop, name=f"mako-hud-ws-{self.port}", daemon=True
        )
        self._accept_thread.start()
        return self.port

    def _accept_loop(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, _addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            t = threading.Thread(target=self._handle_client, args=(conn,), daemon=True)
            t.start()

    def _handle_client(self, conn: socket.socket) -> None:
        try:
            conn.settimeout(2.0)
            req = b""
            while b"\r\n\r\n" not in req and len(req) < 16384:
                chunk = conn.recv(4096)
                if not chunk:
                    conn.close()
                    return
                req += chunk
            headers: Dict[str, str] = {}
            for line in req.decode("iso-8859-1", errors="replace").split("\r\n")[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            ws_key = headers.get("sec-websocket-key", "")
            if not ws_key:
                body = json.dumps(self.get_state(), ensure_ascii=False).encode("utf-8")
                resp = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json; charset=utf-8\r\n"
                    "Access-Control-Allow-Origin: *\r\n"
                    f"Content-Length: {len(body)}\r\n"
                    "Connection: close\r\n\r\n"
                ).encode("ascii") + body
                conn.sendall(resp)
                conn.close()
                return
            accept = _ws_accept_key(ws_key)
            handshake = (
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
            ).encode("ascii")
            conn.sendall(handshake)
            conn.settimeout(0.5)
            with self._clients_lock:
                self._clients.append(conn)
            init_payload = json.dumps({"type": "hud_state", "state": self.get_state()}, ensure_ascii=False).encode("utf-8")
            conn.sendall(encode_ws_frame(init_payload, opcode=0x1, mask=False))
            while not self._stop.is_set():
                try:
                    r, _, _ = select.select([conn], [], [], 0.25)
                except Exception:
                    break
                if not r:
                    continue
                try:
                    opcode, payload = decode_ws_frame(conn)
                except Exception:
                    break
                if opcode == 0x8:
                    try:
                        conn.sendall(encode_ws_frame(b"", opcode=0x8, mask=False))
                    except Exception:
                        pass
                    break
                elif opcode == 0x9:
                    try:
                        conn.sendall(encode_ws_frame(payload, opcode=0xA, mask=False))
                    except Exception:
                        pass
                elif opcode == 0x1:
                    self._handle_incoming_message(conn, payload.decode("utf-8", errors="replace"))
        except Exception:
            pass
        finally:
            with self._clients_lock:
                if conn in self._clients:
                    self._clients.remove(conn)
                if conn in self._extension_workers:
                    self._extension_workers.remove(conn)
            try:
                conn.close()
            except Exception:
                pass

    def _handle_incoming_message(self, conn: socket.socket, text: str) -> None:
        try:
            msg = json.loads(text)
        except Exception:
            return
        if not isinstance(msg, dict):
            return
        mtype = str(msg.get("type") or "")
        if mtype == "ping":
            pong = json.dumps({"type": "pong", "ts_ms": int(time.time() * 1000)}).encode("utf-8")
            try:
                conn.sendall(encode_ws_frame(pong, opcode=0x1, mask=False))
            except Exception:
                pass
        elif mtype == "extension_hello":
            with self._clients_lock:
                if conn not in self._extension_workers:
                    self._extension_workers.append(conn)
            ack = json.dumps({"type": "extension_ack", "ok": True, "brand": "Mako Studio"}).encode("utf-8")
            try:
                conn.sendall(encode_ws_frame(ack, opcode=0x1, mask=False))
            except Exception:
                pass
        elif mtype == "user_pause_toggle":
            paused = bool(msg.get("paused", True))
            self.update(paused_by_user=paused, append_note="Usuário pausou a Mako no Chrome" if paused else "Usuário retomou a Mako no Chrome")
        elif mtype == "extension_result":
            req_id = str(msg.get("req_id") or "")
            with self._rpc_lock:
                slot = self._pending_rpc.get(req_id)
                if slot is not None:
                    ev, box = slot
                    box["result"] = msg
                    ev.set()

    def send_extension_command(
        self,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        *,
        timeout_s: float = 4.0,
    ) -> Dict[str, Any]:
        """Envia comando anti-travamento (read_page, click, type, scroll, list_tabs, inspect_ui) à extensão Chrome."""
        with self._state_lock:
            if self._state.paused_by_user:
                return {"ok": False, "erro": "Mako pausada pelo usuário no HUD do Chrome"}
        with self._clients_lock:
            worker = self._extension_workers[-1] if self._extension_workers else None
        if worker is None:
            return {"ok": False, "erro": "Extensão Mako Chrome Companion não conectada"}
        req_id = uuid.uuid4().hex[:12]
        ev = threading.Event()
        box: Dict[str, Any] = {}
        with self._rpc_lock:
            self._pending_rpc[req_id] = (ev, box)
        frame = encode_ws_frame(
            json.dumps({
                "type": "extension_cmd",
                "req_id": req_id,
                "action": str(action),
                "params": dict(params or {}),
                "timeout_ms": int(max(500, min(timeout_s * 1000.0, 10000.0))),
            }, ensure_ascii=False).encode("utf-8"),
            opcode=0x1,
            mask=False,
        )
        try:
            worker.sendall(frame)
            if not ev.wait(timeout=max(0.5, float(timeout_s))):
                return {"ok": False, "erro": f"timeout anti-travamento ({timeout_s}s) na ação {action}"}
            return dict(box.get("result") or {"ok": False, "erro": "resposta vazia"})
        finally:
            with self._rpc_lock:
                self._pending_rpc.pop(req_id, None)

    @property
    def extension_connected(self) -> bool:
        with self._clients_lock:
            return len(self._extension_workers) > 0

    def get_state(self) -> Dict[str, Any]:
        with self._state_lock:
            return self._state.to_dict()

    def update(self, **kwargs: Any) -> Dict[str, Any]:
        """Atualiza o estado do HUD e transmite imediatamente a todos os clientes WS."""
        t0 = time.perf_counter()
        with self._state_lock:
            for k, v in kwargs.items():
                if k == "append_note" and v is not None:
                    entry = v if isinstance(v, dict) else {"text": str(v), "kind": "note"}
                    entry.setdefault("ts", time.strftime("%H:%M:%S"))
                    self._state.notes.append(entry)
                    if len(self._state.notes) > 40:
                        self._state.notes = self._state.notes[-40:]
                elif hasattr(self._state, k):
                    setattr(self._state, k, v)
            snapshot = self._state.to_dict()
        frame = encode_ws_frame(
            json.dumps({"type": "hud_state", "state": snapshot}, ensure_ascii=False).encode("utf-8"),
            opcode=0x1,
            mask=False,
        )
        dead: List[socket.socket] = []
        with self._clients_lock:
            clients = list(self._clients)
        for c in clients:
            try:
                c.sendall(frame)
            except Exception:
                dead.append(c)
        if dead:
            with self._clients_lock:
                for d in dead:
                    if d in self._clients:
                        self._clients.remove(d)
                    if d in self._extension_workers:
                        self._extension_workers.remove(d)
                    try:
                        d.close()
                    except Exception:
                        pass
        self.broadcast_count += 1
        self.last_broadcast_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return snapshot

    @property
    def client_count(self) -> int:
        with self._clients_lock:
            return len(self._clients)

    def stop(self) -> None:
        self._stop.set()
        with self._clients_lock:
            clients = list(self._clients)
            self._clients.clear()
            self._extension_workers.clear()
        for c in clients:
            try:
                c.sendall(encode_ws_frame(b"", opcode=0x8, mask=False))
            except Exception:
                pass
            try:
                c.close()
            except Exception:
                pass
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
        if self._accept_thread is not None and self._accept_thread.is_alive():
            self._accept_thread.join(timeout=1.5)
        self._accept_thread = None


class MinimalWSClient:
    """Cliente WebSocket RFC 6455 leve (stdlib pura) para CDP e testes do HUD."""

    def __init__(self, url: str, timeout: float = 10.0) -> None:
        self.url = url
        self.timeout = float(timeout)
        self._sock: Optional[socket.socket] = None
        self._rx_buf = bytearray()

    def _read_exact(self, n: int) -> bytes:
        assert self._sock is not None
        while len(self._rx_buf) < n:
            chunk = self._sock.recv(max(4096, n - len(self._rx_buf)))
            if not chunk:
                raise ConnectionError("socket closed during WebSocket frame read")
            self._rx_buf.extend(chunk)
        out = bytes(self._rx_buf[:n])
        del self._rx_buf[:n]
        return out

    def _decode_frame(self) -> Tuple[int, bytes]:
        b1, b2 = self._read_exact(2)
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._read_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._read_exact(8))[0]
        mask_key = self._read_exact(4) if masked else b""
        payload = self._read_exact(length) if length else b""
        if masked and payload:
            payload = bytes(b ^ mask_key[i & 3] for i, b in enumerate(payload))
        return opcode, payload

    def connect(self) -> None:
        parsed = urlparse(self.url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "wss" else 80)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        s = socket.create_connection((host, port), timeout=self.timeout)
        s.settimeout(self.timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        ).encode("ascii")
        s.sendall(req)
        resp = b""
        while b"\r\n\r\n" not in resp and len(resp) < 16384:
            chunk = s.recv(4096)
            if not chunk:
                s.close()
                raise ConnectionError("WebSocket handshake failed: EOF")
            resp += chunk
        sep_idx = resp.index(b"\r\n\r\n")
        head_bytes = resp[:sep_idx]
        leftover = resp[sep_idx + 4:]
        status_line = head_bytes.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
        if "101" not in status_line:
            s.close()
            raise ConnectionError(f"WebSocket handshake rejected: {status_line}")
        self._sock = s
        self._rx_buf = bytearray(leftover)

    def send_text(self, text: str) -> None:
        if self._sock is None:
            raise RuntimeError("WebSocket not connected")
        self._sock.sendall(encode_ws_frame(text.encode("utf-8"), opcode=0x1, mask=True))

    def send_json(self, obj: Dict[str, Any]) -> None:
        self.send_text(json.dumps(obj, ensure_ascii=False))

    def recv_text(self, timeout: Optional[float] = None) -> str:
        if self._sock is None:
            raise RuntimeError("WebSocket not connected")
        prev = self._sock.gettimeout()
        if timeout is not None:
            self._sock.settimeout(timeout)
        try:
            while True:
                opcode, payload = self._decode_frame()
                if opcode == 0x1:
                    return payload.decode("utf-8", errors="replace")
                if opcode == 0x9:
                    self._sock.sendall(encode_ws_frame(payload, opcode=0xA, mask=True))
                elif opcode == 0x8:
                    raise ConnectionError("WebSocket closed by peer")
        finally:
            self._sock.settimeout(prev)

    def recv_json(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        return json.loads(self.recv_text(timeout=timeout))

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.sendall(encode_ws_frame(b"", opcode=0x8, mask=True))
            except Exception:
                pass
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None
