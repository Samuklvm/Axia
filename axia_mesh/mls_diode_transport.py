"""Axia-Mesh MLS-Diode — transporte criptografado real anti-PromptEcho (EXP-033).

Primitivas: X25519 (handshake efêmero + identidade + rotação de época),
HKDF-BLAKE3 (derivação de chaves/segredos/epoch ratchet) e ChaCha20-Poly1305
(AEAD por frame). Todo datagrama transmitido tem exatamente 256 bytes:

  - frames de sessão: plaintext de 240 B (header 12 B + payload <= 228 B +
    padding) cifrado com ChaCha20-Poly1305 (tag 16 B) => 256 B, nonce implícito
    por contador sequencial por direção/época (replay rejeitado);
  - frames de handshake: nonce aleatório de 12 B + AEAD(228 B + tag 16 B) =>
    256 B, chave derivada do código efêmero de 6 dígitos;
  - modo Diode: cadência fixa (cadence_ms) emite 1 frame de 256 B por tick,
    usando pacotes chaff indistinguíveis quando não há dados (0 bits de
    vazamento de tamanho a observador passivo).

Também expõe `mesh_api` para os endpoints /api/mesh/* da Mako Studio.
"""
from __future__ import annotations

import atexit
import base64
import hmac as _hmac
import json
import os
import secrets
import socket
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Sequence, Tuple

import blake3
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

FRAME_SIZE = 256
NONCE_SIZE = 12
TAG_SIZE = 16
# v0.6.6 — rate-limit/lockout contra força bruta no código de 6 dígitos
HS_MAX_FAILURES = 5
HS_WINDOW_S = 60.0
HS_LOCKOUT_S = 60.0
PLAINTEXT_SIZE = 240
HEADER_SIZE = 12
MAX_PAYLOAD = PLAINTEXT_SIZE - HEADER_SIZE
HANDSHAKE_PLAINTEXT = 228
HANDSHAKE_PREFIX = 82
HANDSHAKE_VERSION = 1

TYPE_CHAFF = 0
TYPE_MSG = 1
TYPE_EPOCH_INIT = 2
TYPE_EPOCH_ACK = 3
TYPE_HS_HELLO = 10
TYPE_HS_ACK = 11
FLAG_REQUEST = 1
FLAG_RESPONSE = 2

HS_AAD = b"axia-mesh-hs-v1"
FRAME_AAD_PREFIX = b"axia-mesh-frame-v1"


# ---------------------------------------------------------------------------
# KDF/HMAC BLAKE3, AEAD e helpers
# ---------------------------------------------------------------------------
def _b3(data: bytes) -> bytes:
    return blake3.blake3(data).digest()


def b3_hex(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def hmac_blake3(key: bytes, msg: bytes) -> bytes:
    k = bytes(key or b"")
    if len(k) > 64:
        k = _b3(k)
    k = k.ljust(64, b"\x00")
    ipad = bytes(b ^ 0x36 for b in k)
    opad = bytes(b ^ 0x5C for b in k)
    return _b3(opad + _b3(ipad + msg))


def hkdf_extract_blake3(salt: bytes, ikm: bytes) -> bytes:
    return hmac_blake3(salt or b"\x00" * 32, ikm)


def hkdf_expand_blake3(prk: bytes, info: bytes, length: int = 32) -> bytes:
    out = b""
    t = b""
    i = 1
    while len(out) < length:
        t = hmac_blake3(prk, t + info + bytes([i & 0xFF]))
        out += t
        i += 1
    return out[:length]


def hkdf_blake3(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    return hkdf_expand_blake3(hkdf_extract_blake3(salt, ikm), info, length)


def _raw_pub(priv: X25519PrivateKey) -> bytes:
    return priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def fingerprint_of(pub: bytes) -> str:
    return b3_hex(b"axia-mesh-id-v1" + bytes(pub))


def _code_keys(code: str) -> Tuple[bytes, bytes, bytes]:
    prk = hkdf_extract_blake3(b"axia-mesh-pair-code-v1", str(code).encode("utf-8"))
    return (hkdf_expand_blake3(prk, b"hs-aead", 32),
            hkdf_expand_blake3(prk, b"hs-mac", 32),
            hkdf_expand_blake3(prk, b"pair-psk", 32))


def _session_keys(epoch_secret: bytes, epoch: int, role: str) -> Dict[str, Any]:
    base = f"axia-mesh-keys|epoch={int(epoch)}|".encode()
    k_c2s = hkdf_expand_blake3(epoch_secret, base + b"c2s", 32)
    k_s2c = hkdf_expand_blake3(epoch_secret, base + b"s2c", 32)
    p_c2s = hkdf_expand_blake3(epoch_secret, base + b"nonce-c2s", 4)
    p_s2c = hkdf_expand_blake3(epoch_secret, base + b"nonce-s2c", 4)
    if role == "server":
        send_key, recv_key, send_prefix, recv_prefix = k_s2c, k_c2s, p_s2c, p_c2s
        send_dir, recv_dir = "s2c", "c2s"
    else:
        send_key, recv_key, send_prefix, recv_prefix = k_c2s, k_s2c, p_c2s, p_s2c
        send_dir, recv_dir = "c2s", "s2c"
    return {"epoch": int(epoch), "epoch_secret": bytes(epoch_secret),
            "send_key": send_key, "recv_key": recv_key,
            "send_prefix": send_prefix, "recv_prefix": recv_prefix,
            "send_counter": 0, "recv_counter": 0,
            "send_dir": send_dir, "recv_dir": recv_dir}


def _derive_epoch0(role: str, my_eph: X25519PrivateKey, my_id: X25519PrivateKey,
                   peer_eph_pub: bytes, peer_id_pub: bytes, nonce_c: bytes, nonce_s: bytes,
                   k_psk: bytes, transcript: bytes) -> bytes:
    dh_ee = my_eph.exchange(X25519PublicKey.from_public_bytes(peer_eph_pub))
    dh_ii = my_id.exchange(X25519PublicKey.from_public_bytes(peer_id_pub))
    prk = hkdf_extract_blake3(nonce_c + nonce_s, dh_ee + dh_ii + k_psk)
    th = _b3(b"axia-mesh-transcript-v1" + transcript)
    return hkdf_expand_blake3(prk, b"axia-mesh-mls-v1|epoch=0|" + th, 32)


def _derive_next_secret(old_secret: bytes, epoch_next: int, shared: bytes,
                        pub_i: bytes, pub_r: bytes, nonce_i: bytes, nonce_r: bytes) -> bytes:
    ikm = shared + nonce_i + nonce_r + pub_i + pub_r + old_secret
    prk = hkdf_extract_blake3(old_secret, ikm)
    return hkdf_expand_blake3(prk, f"axia-mesh-epoch-ratchet|next={int(epoch_next)}".encode(), 32)


def _frame_aad(epoch: int, direction: str) -> bytes:
    return FRAME_AAD_PREFIX + b"|epoch=" + str(int(epoch)).encode() + b"|" + direction.encode()


def _nonce(prefix: bytes, counter: int) -> bytes:
    return bytes(prefix) + int(counter).to_bytes(8, "little")


def encrypt_session_frame(key: bytes, prefix: bytes, counter: int, plaintext: bytes,
                          aad: bytes) -> bytes:
    if len(plaintext) != PLAINTEXT_SIZE:
        raise ValueError(f"plaintext de sessao deve ter {PLAINTEXT_SIZE} B")
    ct = ChaCha20Poly1305(key).encrypt(_nonce(prefix, counter), plaintext, aad)
    if len(ct) != FRAME_SIZE:
        raise RuntimeError("frame cifrado com tamanho inesperado")
    return ct


def decrypt_session_frame(key: bytes, prefix: bytes, counter: int, frame: bytes,
                          aad: bytes) -> bytes:
    if len(frame) != FRAME_SIZE:
        raise InvalidTag("frame size invalido")
    return ChaCha20Poly1305(key).decrypt(_nonce(prefix, counter), frame, aad)


def _pack_plaintext(ftype: int, flags: int, msg_id: int, frag_idx: int,
                    frag_total: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload > MAX_PAYLOAD")
    p = bytearray(PLAINTEXT_SIZE)
    p[0] = int(ftype) & 0xFF
    p[1] = int(flags) & 0xFF
    p[2:6] = int(msg_id & 0xFFFFFFFF).to_bytes(4, "little")
    p[6:8] = int(frag_idx).to_bytes(2, "little")
    p[8:10] = int(frag_total).to_bytes(2, "little")
    p[10:12] = len(payload).to_bytes(2, "little")
    p[HEADER_SIZE:HEADER_SIZE + len(payload)] = payload
    return bytes(p)


def _fragment_message(payload: bytes, flags: int, msg_id: int) -> List[bytes]:
    if len(payload) == 0:
        chunks = [b""]
    else:
        chunks = [payload[i:i + MAX_PAYLOAD] for i in range(0, len(payload), MAX_PAYLOAD)]
    total = len(chunks)
    return [_pack_plaintext(TYPE_MSG, flags, msg_id, i, total, ch) for i, ch in enumerate(chunks)]


def _chaff_plaintext() -> bytes:
    return bytes(PLAINTEXT_SIZE)  # type=0; cifrado indistinguível de dados


class MeshNode:
    """Nó Axia-Mesh real sobre UDP com handshake MLS-Diode e frames fixos 256 B."""

    def __init__(self, name: str = "axia-node", host: str = "127.0.0.1", port: int = 0,
                 cadence_ms: float = 10.0, diode: bool = True, workdir: Optional[Any] = None,
                 on_message: Optional[Callable[[bytes, "MeshNode"], Any]] = None,
                 echo: bool = True) -> None:
        self.name = str(name)
        self.host = str(host)
        self.requested_port = int(port)
        self.cadence_ms = max(0.5, float(cadence_ms))
        self.diode = bool(diode)
        self.workdir = str(workdir) if workdir is not None else None
        self.on_message = on_message
        self.echo = bool(echo)
        self._id_priv, self.identidade_persistida = _carregar_ou_gerar_identidade(self.name, self.workdir)
        self.id_pub = _raw_pub(self._id_priv)
        self.fingerprint = fingerprint_of(self.id_pub)
        self._hs_failures: Dict[str, List[float]] = {}
        self._hs_locked_until: Dict[str, float] = {}
        self._lock = threading.RLock()
        self._qcond = threading.Condition(self._lock)
        self.sock: Optional[socket.socket] = None
        self.port: Optional[int] = None
        self.running = False
        self._rx_thread: Optional[threading.Thread] = None
        self._tx_thread: Optional[threading.Thread] = None
        self.role: Optional[str] = None
        self.peer_addr: Optional[Tuple[str, int]] = None
        self.peer_id_pub: Optional[bytes] = None
        self.peer_fingerprint: Optional[str] = None
        self.session: Optional[Dict[str, Any]] = None
        self.epoch = 0
        self.pairing_code: Optional[str] = None
        self.pairing_expires = 0.0
        self._pair_codes: "OrderedDict[str, float]" = OrderedDict()
        self._queue: Deque[bytes] = deque()
        self._tx_paused = False
        self._rx_assemblies: Dict[Tuple[int, int], Dict[str, Any]] = {}
        self._pending: Dict[int, Dict[str, Any]] = {}
        self._next_msg_id = secrets.randbelow(1 << 29) + 1
        self._seen: "OrderedDict[str, bool]" = OrderedDict()
        self._tx_raw: Deque[bytes] = deque(maxlen=512)
        self._connect_event = threading.Event()
        self._connect_state: Optional[Dict[str, Any]] = None
        self._connect_info: Optional[Dict[str, Any]] = None
        self._connect_error: Optional[str] = None
        self._rot_state: Optional[Dict[str, Any]] = None
        self._rot_event = threading.Event()
        self._tx_sizes: Dict[int, int] = {}
        self._rx_sizes: Dict[int, int] = {}
        self.stats: Dict[str, int] = {
            "tx_frames": 0, "tx_chaff": 0, "rx_frames": 0, "rx_chaff": 0,
            "rx_rejected_replay": 0, "rx_rejected_aead": 0, "rx_rejected_other": 0,
            "rx_malformed": 0, "handshakes_ok": 0, "handshakes_failed": 0,
            "epochs_rotated": 0, "requests_ok": 0, "responses_ok": 0,
            "rx_locked_out": 0, "handshake_lockouts": 0,
        }

    # -- rate-limit/lockout do handshake (v0.6.6) --
    def _hs_ip_locked(self, ip: str) -> bool:
        now = time.time()
        until = float(self._hs_locked_until.get(ip, 0.0) or 0.0)
        if until > now:
            return True
        if until and until <= now:
            self._hs_locked_until.pop(ip, None)
            self._hs_failures.pop(ip, [])
        return False

    def _hs_registrar_falha(self, ip: str) -> bool:
        now = time.time()
        hist = [t for t in self._hs_failures.get(ip, []) if (now - t) <= HS_WINDOW_S]
        hist.append(now)
        self._hs_failures[ip] = hist
        if len(hist) >= HS_MAX_FAILURES:
            self._hs_locked_until[ip] = now + HS_LOCKOUT_S
            self._hs_failures[ip] = []
            self._bump("handshake_lockouts")
            return True
        return False

    def _hs_sucesso(self, ip: str) -> None:
        self._hs_failures.pop(ip, None)
        self._hs_locked_until.pop(ip, None)

    # -- estado / utilidades --
    def _bump(self, key: str, n: int = 1) -> None:
        self.stats[key] = int(self.stats.get(key, 0)) + int(n)

    def status(self) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            code_ok = self.pairing_code if (self.pairing_code and now <= self.pairing_expires) else None
            return {
                "ok": True, "nome": self.name, "rodando": bool(self.running),
                "host": self.host, "porta": self.port, "fingerprint": self.fingerprint,
                "id_pub_b64": base64.b64encode(self.id_pub).decode("ascii"),
                "pairing_code": code_ok,
                "pairing_expira_em_s": max(0.0, round(self.pairing_expires - now, 1)) if code_ok else 0.0,
                "role": self.role, "peer": (f"{self.peer_addr[0]}:{self.peer_addr[1]}" if self.peer_addr else None),
                "peer_fingerprint": self.peer_fingerprint,
                "epoch": int(self.epoch), "diode": bool(self.diode),
                "cadence_ms": float(self.cadence_ms), "frame_size": FRAME_SIZE,
                "max_payload_por_frame": MAX_PAYLOAD,
                "crypto": {"handshake": "X25519 (eph+id) + HKDF-BLAKE3 + AEAD codigo 6 digitos",
                           "aead": "ChaCha20-Poly1305", "kdf": "HKDF-BLAKE3",
                           "ratchet": "epoch DH fresh X25519 + HKDF-BLAKE3"},
                "stats": dict(self.stats), "tx_sizes": {str(k): v for k, v in self._tx_sizes.items()},
                "rx_sizes": {str(k): v for k, v in self._rx_sizes.items()},
                "sessao_ativa": self.session is not None,
                "identidade_persistida": bool(getattr(self, "identidade_persistida", False)),
                "rate_limit": {"max_falhas": HS_MAX_FAILURES, "janela_s": HS_WINDOW_S,
                               "lockout_s": HS_LOCKOUT_S,
                               "ips_bloqueados": len([1 for u in self._hs_locked_until.values() if u > now])},
                "lan": str(self.host) in ("0.0.0.0", "::"),
            }

    def generate_pairing_code(self, ttl_s: float = 300.0) -> Optional[str]:
        with self._lock:
            if not self.running:
                return None
            code = f"{secrets.randbelow(1_000_000):06d}"
            now = time.time()
            self.pairing_code = code
            self.pairing_expires = now + float(ttl_s)
            self._pair_codes[code] = self.pairing_expires
            while len(self._pair_codes) > 8:
                self._pair_codes.popitem(last=False)
            return code

    def set_diode(self, enabled: bool, cadence_ms: Optional[float] = None) -> Dict[str, Any]:
        with self._lock:
            self.diode = bool(enabled)
            if cadence_ms is not None:
                self.cadence_ms = max(0.5, float(cadence_ms))
            self._qcond.notify_all()
            return self.status()

    # -- ciclo de vida --
    def start(self, generate_code: bool = True, ttl_s: float = 300.0) -> Dict[str, Any]:
        with self._lock:
            if self.running:
                return self.status()
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind((self.host, self.requested_port))
            s.settimeout(0.2)
            self.sock = s
            self.port = int(s.getsockname()[1])
            self.running = True
            self._rx_thread = threading.Thread(target=self._recv_loop, name=f"axia-mesh-rx-{self.port}", daemon=True)
            self._tx_thread = threading.Thread(target=self._tx_loop, name=f"axia-mesh-tx-{self.port}", daemon=True)
            self._rx_thread.start()
            self._tx_thread.start()
            if generate_code:
                self.generate_pairing_code(ttl_s=ttl_s)
            return self.status()

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            self.running = False
            self._tx_paused = False
            self._qcond.notify_all()
            for p in self._pending.values():
                p["event"].set()
            s = self.sock
        if s is not None:
            try:
                s.close()
            except Exception:
                pass
        for t in (self._rx_thread, self._tx_thread):
            if t is not None and t.is_alive() and t is not threading.current_thread():
                t.join(timeout=2.0)
        with self._lock:
            self.sock = None
            self._rx_thread = None
            self._tx_thread = None
            self.session = None
            self.role = None
            self.peer_addr = None
            self.peer_fingerprint = None
            self._queue.clear()
            return self.status()

    # -- envio seguro (lock único) --
    def _send_plain_with_session_locked(self, session: Dict[str, Any], plaintext: bytes) -> Optional[bytes]:
        if self.sock is None or self.peer_addr is None:
            return None
        sdir = session["send_dir"]
        aad = _frame_aad(session["epoch"], sdir)
        frame = encrypt_session_frame(session["send_key"], session["send_prefix"],
                                      int(session["send_counter"]), plaintext, aad)
        session["send_counter"] = int(session["send_counter"]) + 1
        try:
            self.sock.sendto(frame, self.peer_addr)
        except OSError:
            return None
        self._bump("tx_frames")
        if plaintext and plaintext[0] == TYPE_CHAFF:
            self._bump("tx_chaff")
        self._tx_sizes[FRAME_SIZE] = self._tx_sizes.get(FRAME_SIZE, 0) + 1
        self._tx_raw.append(frame)
        return frame

    def _send_raw_handshake(self, frame: bytes, addr: Tuple[str, int]) -> bool:
        if self.sock is None:
            return False
        try:
            self.sock.sendto(frame, addr)
        except OSError:
            return False
        self._bump("tx_frames")
        self._tx_sizes[FRAME_SIZE] = self._tx_sizes.get(FRAME_SIZE, 0) + 1
        self._tx_raw.append(frame)
        return True

    # -- loops --
    def _recv_loop(self) -> None:
        while True:
            sock = self.sock
            if sock is None:
                break
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                if not self.running:
                    break
                continue
            except OSError:
                break
            with self._lock:
                if not self.running:
                    break
                self._rx_sizes[len(data)] = self._rx_sizes.get(len(data), 0) + 1
                if len(data) != FRAME_SIZE:
                    self._bump("rx_rejected_other")
                    continue
                try:
                    if self.session is None:
                        self._handle_handshake_locked(data, addr)
                    else:
                        self._handle_session_locked(data, addr)
                except Exception:
                    self._bump("rx_rejected_other")

    def _tx_loop(self) -> None:
        next_tick = time.perf_counter()
        while True:
            with self._lock:
                if not self.running:
                    break
                diode = self.diode
                interval = max(self.cadence_ms, 0.5) / 1000.0
            if diode:
                now = time.perf_counter()
                if next_tick > now:
                    time.sleep(min(next_tick - now, 0.05))
                    continue
                self._tick_send(allow_chaff=True)
                next_tick += interval
                if next_tick < now - interval * 4:
                    next_tick = now + interval
            else:
                with self._lock:
                    if not self._queue and self.running:
                        self._qcond.wait(timeout=0.05)
                    has = bool(self._queue)
                if has:
                    self._tick_send(allow_chaff=False)

    def _tick_send(self, allow_chaff: bool) -> bool:
        with self._lock:
            if (not self.running) or self.session is None or self._tx_paused or self.peer_addr is None:
                return False
            if self._queue:
                plain = self._queue.popleft()
            elif allow_chaff:
                plain = _chaff_plaintext()
            else:
                return False
            self._send_plain_with_session_locked(self.session, plain)
            self._qcond.notify_all()
            return True

    # -- handshake --
    def connect(self, host: str, port: int, code: str, expected_fingerprint: Optional[str] = None,
                timeout: float = 5.0) -> Dict[str, Any]:
        with self._lock:
            if not self.running or self.sock is None:
                return {"ok": False, "erro": "no local nao iniciado"}
            if self.session is not None:
                return {"ok": False, "erro": "no ja conectado"}
            c_eph = X25519PrivateKey.generate()
            nonce_c = secrets.token_bytes(16)
            k_aead, k_mac, k_psk = _code_keys(str(code))
            hello_plain = (bytes([TYPE_HS_HELLO, HANDSHAKE_VERSION]) + _raw_pub(c_eph)
                           + self.id_pub + nonce_c + bytes(HANDSHAKE_PLAINTEXT - HANDSHAKE_PREFIX))
            nonce_hs = secrets.token_bytes(NONCE_SIZE)
            try:
                ct = ChaCha20Poly1305(k_aead).encrypt(nonce_hs, hello_plain, HS_AAD)
            except Exception as exc:
                return {"ok": False, "erro": f"falha ao cifrar hello: {exc}"}
            frame = nonce_hs + ct
            self.role = "client"
            self.peer_addr = (str(host), int(port))
            self._connect_event.clear()
            self._connect_info = None
            self._connect_error = None
            self._connect_state = {
                "code": str(code), "k_aead": k_aead, "k_mac": k_mac, "k_psk": k_psk,
                "eph_priv": c_eph, "nonce_c": nonce_c, "hello_prefix": hello_plain[:HANDSHAKE_PREFIX],
                "expected_fingerprint": expected_fingerprint,
            }
            self._send_raw_handshake(frame, self.peer_addr)
        if not self._connect_event.wait(timeout):
            with self._lock:
                self._connect_error = "timeout no handshake MLS-Diode"
                self._connect_state = None
                self.role = None
                self.peer_addr = None
                self._bump("handshakes_failed")
            return {"ok": False, "erro": "timeout no handshake MLS-Diode (codigo/fingerprint?)"}
        with self._lock:
            info = self._connect_info
            err = self._connect_error
            self._connect_state = None
        if err or not info:
            return {"ok": False, "erro": err or "handshake falhou"}
        return info

    def _handle_handshake_locked(self, data: bytes, addr: Tuple[str, int]) -> None:
        nonce = data[:NONCE_SIZE]
        ct = data[NONCE_SIZE:]
        if self.role == "client" and self._connect_state is not None:
            st = self._connect_state
            try:
                plain = ChaCha20Poly1305(st["k_aead"]).decrypt(nonce, ct, HS_AAD)
            except Exception:
                self._bump("rx_rejected_aead")
                return
            if len(plain) != HANDSHAKE_PLAINTEXT or plain[0] != TYPE_HS_ACK or plain[1] != HANDSHAKE_VERSION:
                self._bump("rx_malformed")
                return
            s_eph_pub = plain[2:34]
            s_id_pub = plain[34:66]
            nonce_s = plain[66:82]
            mac = plain[82:114]
            ack_prefix = plain[:HANDSHAKE_PREFIX]
            exp_mac = hmac_blake3(st["k_mac"], b"axia-mesh-hs-mac-v1" + st["hello_prefix"] + ack_prefix)
            if not _hmac.compare_digest(mac, exp_mac):
                self._bump("rx_rejected_aead")
                self._connect_error = "MAC de handshake invalido"
                self._connect_event.set()
                return
            sfp = fingerprint_of(s_id_pub)
            exp_fp = st.get("expected_fingerprint")
            if exp_fp and not (sfp == exp_fp or sfp.startswith(str(exp_fp))):
                self._bump("handshakes_failed")
                self._connect_error = f"fingerprint BLAKE3 divergente: esperado {exp_fp}, recebido {sfp}"
                self._connect_event.set()
                return
            transcript = st["hello_prefix"] + ack_prefix
            secret = _derive_epoch0("client", st["eph_priv"], self._id_priv, s_eph_pub, s_id_pub,
                                    st["nonce_c"], nonce_s, st["k_psk"], transcript)
            self.session = _session_keys(secret, 0, "client")
            self.epoch = 0
            self.peer_addr = addr
            self.peer_id_pub = s_id_pub
            self.peer_fingerprint = sfp
            self._bump("handshakes_ok")
            self._connect_info = {"ok": True, "epoch": 0, "peer": f"{addr[0]}:{addr[1]}",
                                  "peer_fingerprint": sfp, "fingerprint_local": self.fingerprint,
                                  "protocolo": "MLS-Diode-v1", "frame_size": FRAME_SIZE}
            self._connect_event.set()
            self._qcond.notify_all()
            return
        if self.role in (None, "server") and self.pairing_code:
            now = time.time()
            peer_ip = str(addr[0]) if addr else "?"
            if self._hs_ip_locked(peer_ip):
                self._bump("rx_locked_out")
                return
            candidates = [c for c, exp in self._pair_codes.items() if exp >= now]
            if self.pairing_code not in candidates and self.pairing_expires >= now:
                candidates.insert(0, self.pairing_code)
            if not candidates:
                self._bump("handshakes_failed")
                return
            plain = None
            k_aead_used = None
            k_mac_used = None
            k_psk_used = None
            for code in reversed(candidates):
                ka, km, kp = _code_keys(code)
                try:
                    plain = ChaCha20Poly1305(ka).decrypt(nonce, ct, HS_AAD)
                    k_aead_used, k_mac_used, k_psk_used = ka, km, kp
                    break
                except Exception:
                    continue
            if plain is None:
                self._bump("rx_rejected_aead")
                self._bump("handshakes_failed")
                self._hs_registrar_falha(peer_ip)
                return
            if len(plain) != HANDSHAKE_PLAINTEXT or plain[0] != TYPE_HS_HELLO or plain[1] != HANDSHAKE_VERSION:
                self._bump("rx_malformed")
                self._hs_registrar_falha(peer_ip)
                return
            k_mac, k_psk = k_mac_used, k_psk_used
            c_eph_pub = plain[2:34]
            c_id_pub = plain[34:66]
            nonce_c = plain[66:82]
            hello_prefix = plain[:HANDSHAKE_PREFIX]
            s_eph = X25519PrivateKey.generate()
            nonce_s = secrets.token_bytes(16)
            ack_prefix = (bytes([TYPE_HS_ACK, HANDSHAKE_VERSION]) + _raw_pub(s_eph)
                          + self.id_pub + nonce_s)
            mac = hmac_blake3(k_mac, b"axia-mesh-hs-mac-v1" + hello_prefix + ack_prefix)
            ack_plain = ack_prefix + mac + bytes(HANDSHAKE_PLAINTEXT - HANDSHAKE_PREFIX - 32)
            nonce_ack = secrets.token_bytes(NONCE_SIZE)
            try:
                ack_ct = ChaCha20Poly1305(k_aead_used).encrypt(nonce_ack, ack_plain, HS_AAD)
            except Exception:
                self._bump("handshakes_failed")
                return
            ack_frame = nonce_ack + ack_ct
            if not self._send_raw_handshake(ack_frame, addr):
                return
            transcript = hello_prefix + ack_prefix
            secret = _derive_epoch0("server", s_eph, self._id_priv, c_eph_pub, c_id_pub,
                                    nonce_c, nonce_s, k_psk, transcript)
            self.session = _session_keys(secret, 0, "server")
            self.epoch = 0
            self.role = "server"
            self.peer_addr = addr
            self.peer_id_pub = c_id_pub
            self.peer_fingerprint = fingerprint_of(c_id_pub)
            self._hs_sucesso(peer_ip)
            self._bump("handshakes_ok")
            self._qcond.notify_all()
            return
        self._bump("rx_rejected_other")

    # -- sessão --
    def _handle_session_locked(self, data: bytes, addr: Tuple[str, int]) -> None:
        if self.peer_addr is not None and addr != self.peer_addr:
            self._bump("rx_rejected_other")
            return
        h = b3_hex(data)
        if h in self._seen:
            self._bump("rx_rejected_replay")
            return
        sess = self.session
        if sess is None:
            self._bump("rx_rejected_other")
            return
        aad = _frame_aad(self.epoch, sess["recv_dir"])
        try:
            plain = decrypt_session_frame(sess["recv_key"], sess["recv_prefix"],
                                          int(sess["recv_counter"]), data, aad)
        except Exception:
            self._bump("rx_rejected_aead")
            return
        sess["recv_counter"] = int(sess["recv_counter"]) + 1
        self._seen[h] = True
        while len(self._seen) > 4096:
            self._seen.popitem(last=False)
        self._bump("rx_frames")
        ftype = plain[0]
        if ftype == TYPE_CHAFF:
            self._bump("rx_chaff")
            return
        payload_len = int.from_bytes(plain[10:12], "little")
        if payload_len > MAX_PAYLOAD:
            self._bump("rx_malformed")
            return
        payload = plain[HEADER_SIZE:HEADER_SIZE + payload_len]
        if ftype == TYPE_MSG:
            flags = int(plain[1])
            msg_id = int.from_bytes(plain[2:6], "little")
            frag_idx = int.from_bytes(plain[6:8], "little")
            frag_total = int.from_bytes(plain[8:10], "little")
            if frag_total <= 0 or frag_idx >= frag_total:
                self._bump("rx_malformed")
                return
            key = (flags, msg_id)
            rec = self._rx_assemblies.setdefault(key, {"total": frag_total, "parts": {}})
            if rec["total"] != frag_total:
                self._rx_assemblies.pop(key, None)
                self._bump("rx_malformed")
                return
            rec["parts"][frag_idx] = payload
            if len(rec["parts"]) == frag_total:
                self._rx_assemblies.pop(key, None)
                full = b"".join(rec["parts"].get(i, b"") for i in range(frag_total))
                if flags & FLAG_RESPONSE:
                    pend = self._pending.get(msg_id)
                    if pend is not None:
                        pend["result"] = full
                        self._bump("responses_ok")
                        pend["event"].set()
                elif flags & FLAG_REQUEST:
                    try:
                        resp = self._handle_app_message(full)
                    except Exception as exc:
                        resp = json.dumps({"ok": False, "erro": f"handler: {exc}"}).encode()
                    if isinstance(resp, str):
                        resp = resp.encode("utf-8")
                    resp = bytes(resp) if resp is not None else b""
                    self._bump("requests_ok")
                    for frag in _fragment_message(resp, FLAG_RESPONSE, msg_id):
                        self._queue.append(frag)
                    self._qcond.notify_all()
            return
        if ftype == TYPE_EPOCH_INIT:
            if len(payload) < 52:
                self._bump("rx_malformed")
                return
            epoch_next = int.from_bytes(payload[0:4], "little")
            pub_i = payload[4:36]
            nonce_i = payload[36:52]
            if epoch_next != int(sess["epoch"]) + 1:
                self._bump("rx_malformed")
                return
            fresh_r = X25519PrivateKey.generate()
            pub_r = _raw_pub(fresh_r)
            nonce_r = secrets.token_bytes(16)
            try:
                shared = fresh_r.exchange(X25519PublicKey.from_public_bytes(pub_i))
            except Exception:
                self._bump("rx_malformed")
                return
            new_secret = _derive_next_secret(sess["epoch_secret"], epoch_next, shared,
                                             pub_i, pub_r, nonce_i, nonce_r)
            mac = hmac_blake3(new_secret, b"axia-mesh-epoch-ack" + epoch_next.to_bytes(4, "little")
                              + pub_i + pub_r + nonce_i + nonce_r)
            ack_payload = epoch_next.to_bytes(4, "little") + pub_r + nonce_r + mac
            ack_plain = _pack_plaintext(TYPE_EPOCH_ACK, 0, 0, 0, 1, ack_payload)
            old_sess = self.session if self.session is not None else sess
            self._send_plain_with_session_locked(old_sess, ack_plain)
            self.session = _session_keys(new_secret, epoch_next, self.role or "server")
            self.epoch = epoch_next
            self._bump("epochs_rotated")
            self._qcond.notify_all()
            return
        if ftype == TYPE_EPOCH_ACK:
            if len(payload) < 84:
                self._bump("rx_malformed")
                return
            rs = self._rot_state
            if rs is None:
                self._bump("rx_malformed")
                return
            epoch_next = int.from_bytes(payload[0:4], "little")
            pub_r = payload[4:36]
            nonce_r = payload[36:52]
            mac = payload[52:84]
            if epoch_next != int(rs["next_epoch"]):
                rs["ok"] = False; rs["erro"] = "epoch ack inesperado"
                self._rot_state = None; self._tx_paused = False; self._rot_event.set()
                return
            try:
                shared = rs["fresh_priv"].exchange(X25519PublicKey.from_public_bytes(pub_r))
            except Exception:
                rs["ok"] = False; rs["erro"] = "chave publica de epoca invalida"
                self._rot_state = None; self._tx_paused = False; self._rot_event.set()
                return
            old_sess = rs["old_session"]
            new_secret = _derive_next_secret(old_sess["epoch_secret"], epoch_next, shared,
                                             rs["fresh_pub"], pub_r, rs["nonce_i"], nonce_r)
            exp_mac = hmac_blake3(new_secret, b"axia-mesh-epoch-ack" + epoch_next.to_bytes(4, "little")
                                  + rs["fresh_pub"] + pub_r + rs["nonce_i"] + nonce_r)
            if not _hmac.compare_digest(mac, exp_mac):
                rs["ok"] = False; rs["erro"] = "MAC de rotacao de epoca invalido"
                self._rot_state = None; self._tx_paused = False; self._rot_event.set()
                self._bump("rx_rejected_aead")
                return
            self.session = _session_keys(new_secret, epoch_next, self.role or "client")
            self.epoch = epoch_next
            self._bump("epochs_rotated")
            rs["ok"] = True
            rs["erro"] = None
            self._rot_state = None
            self._tx_paused = False
            self._rot_event.set()
            self._qcond.notify_all()
            return
        self._bump("rx_malformed")

    def _handle_app_message(self, payload: bytes) -> Any:
        if self.on_message is not None:
            return self.on_message(payload, self)
        if self.echo:
            return payload
        return b""

    # -- API de aplicação --
    def send_message(self, payload: Any, timeout: float = 10.0, flags: int = FLAG_REQUEST,
                     expect_response: bool = True) -> Any:
        b = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
        with self._lock:
            if self.session is None:
                raise RuntimeError("sem sessao MLS ativa")
            msg_id = int(self._next_msg_id) & 0xFFFFFFFF
            self._next_msg_id = (msg_id + 1) & 0xFFFFFFFF or 1
            ev = threading.Event()
            self._pending[msg_id] = {"event": ev, "result": None}
            for frag in _fragment_message(b, int(flags), msg_id):
                self._queue.append(frag)
            self._qcond.notify_all()
        if not expect_response:
            return {"ok": True, "msg_id": msg_id, "fragmentos": (len(b) + MAX_PAYLOAD - 1) // MAX_PAYLOAD or 1}
        if not ev.wait(timeout):
            with self._lock:
                pend = self._pending.pop(msg_id, None)
                # se a sessão caiu, pend pode ter sido acordado pelo stop()
                if pend and pend.get("result") is not None:
                    return pend["result"]
            raise TimeoutError(f"timeout aguardando resposta MLS-Diode ({timeout}s)")
        with self._lock:
            pend = self._pending.pop(msg_id, None)
            res = pend.get("result") if pend else None
        if res is None:
            raise TimeoutError("sessao encerrada aguardando resposta")
        return res

    def ping(self, payload: Any = b"ping", timeout: float = 10.0) -> Dict[str, Any]:
        b = payload.encode("utf-8") if isinstance(payload, str) else bytes(payload)
        t0 = time.perf_counter()
        resp = self.send_message(b, timeout=timeout, flags=FLAG_REQUEST, expect_response=True)
        dt = (time.perf_counter() - t0) * 1000.0
        return {"ok": True, "latencia_ms": round(dt, 3), "bytes": len(b),
                "echo_ok": resp == b, "resposta_b64": base64.b64encode(resp).decode("ascii"),
                "epoch": int(self.epoch), "proveniencia": "untrusted",
                "tipo_proveniencia": "NaoConfiavel[MeshMsg]"}

    def delegate(self, consulta: Optional[str] = None, delta: Optional[Any] = None,
                 timeout: float = 10.0) -> Dict[str, Any]:
        req = {"tipo": "delegate" if delta is None else "verbatim_delta",
               "consulta": consulta or "", "delta": delta}
        raw = json.dumps(req, ensure_ascii=False).encode("utf-8")
        t0 = time.perf_counter()
        resp = self.send_message(raw, timeout=timeout)
        dt = (time.perf_counter() - t0) * 1000.0
        txt = resp.decode("utf-8", errors="replace")
        parsed = None
        try:
            parsed = json.loads(txt)
        except Exception:
            parsed = None
        return {"ok": True, "latencia_ms": round(dt, 3),
                "resposta": txt, "resposta_json": parsed,
                "bytes_envio": len(raw), "bytes_resposta": len(resp),
                "epoch": int(self.epoch),
                "proveniencia": "untrusted", "tipo_proveniencia": "NaoConfiavel[MeshMsg]",
                "taintguard": {"quarentena": True, "papel": "untrusted",
                               "pode_gravar_dbsp_trusted": False}}

    def rotate_epoch(self, timeout: float = 5.0) -> Dict[str, Any]:
        with self._lock:
            if self.session is None:
                return {"ok": False, "erro": "sem sessao MLS ativa"}
            if self._rot_state is not None:
                return {"ok": False, "erro": "rotacao de epoca ja em andamento"}
            fresh = X25519PrivateKey.generate()
            fresh_pub = _raw_pub(fresh)
            nonce_i = secrets.token_bytes(16)
            old_sess = self.session
            next_epoch = int(old_sess["epoch"]) + 1
            rs = {"fresh_priv": fresh, "fresh_pub": fresh_pub, "nonce_i": nonce_i,
                  "old_session": old_sess, "next_epoch": next_epoch, "ok": None, "erro": None}
            self._rot_state = rs
            self._rot_event.clear()
            self._tx_paused = True
            payload = next_epoch.to_bytes(4, "little") + fresh_pub + nonce_i
            plain = _pack_plaintext(TYPE_EPOCH_INIT, 0, 0, 0, 1, payload)
            self._send_plain_with_session_locked(old_sess, plain)
        if not self._rot_event.wait(timeout):
            with self._lock:
                if self._rot_state is rs:
                    self._rot_state = None
                    self._tx_paused = False
                    self._qcond.notify_all()
            return {"ok": False, "erro": "timeout na rotacao de epoca"}
        with self._lock:
            ok = bool(rs.get("ok"))
            err = rs.get("erro")
            ep = int(self.epoch)
        if not ok:
            return {"ok": False, "erro": err or "falha na rotacao de epoca"}
        return {"ok": True, "epoch": ep, "epoch_anterior": int(next_epoch - 1),
                "forward_secrecy": "fresh X25519 DH + HKDF-BLAKE3 epoch ratchet",
                "post_compromise_security": True}

    # -- auxiliares de teste/auditoria --
    def last_tx_frames(self, n: int = 16) -> List[bytes]:
        with self._lock:
            return list(self._tx_raw)[-int(n):]

    def inject_raw(self, frame: bytes) -> None:
        """Envia bytes crus pelo socket do nó (usado para testar replay/adulteração)."""
        with self._lock:
            if self.sock is not None and self.peer_addr is not None:
                self.sock.sendto(bytes(frame), self.peer_addr)

    def forge_next_tampered_frame(self, flip_last: bool = True) -> Optional[bytes]:
        """Cifra um frame válido no próximo contador sem incrementá-lo e adultera 1 byte."""
        with self._lock:
            if self.session is None or self.sock is None or self.peer_addr is None:
                return None
            sess = self.session
            plain = _chaff_plaintext()
            aad = _frame_aad(sess["epoch"], sess["send_dir"])
            frame = bytearray(encrypt_session_frame(sess["send_key"], sess["send_prefix"],
                                                    int(sess["send_counter"]), plain, aad))
            if flip_last:
                frame[-1] ^= 0x01
            else:
                frame[0] ^= 0x01
            self.sock.sendto(bytes(frame), self.peer_addr)
            return bytes(frame)

    def wait_queue_empty(self, timeout: float = 2.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._lock:
                if not self._queue:
                    return True
            time.sleep(0.002)
        return False


# ---------------------------------------------------------------------------
# Registro por workdir + API REST /api/mesh/* (transporte real)
# ---------------------------------------------------------------------------
_NODES: Dict[str, MeshNode] = {}
_NODES_LOCK = threading.RLock()


def _wd_key(workdir: Optional[Any]) -> str:
    p = Path(str(workdir)) if workdir is not None else Path.cwd()
    try:
        return str(p.resolve())
    except Exception:
        return str(p)


def get_node(workdir: Optional[Any] = None) -> Optional[MeshNode]:
    with _NODES_LOCK:
        return _NODES.get(_wd_key(workdir))


def _set_node(workdir: Optional[Any], node: Optional[MeshNode]) -> None:
    with _NODES_LOCK:
        k = _wd_key(workdir)
        if node is None:
            _NODES.pop(k, None)
        else:
            _NODES[k] = node


def stop_all_nodes() -> None:
    with _NODES_LOCK:
        nodes = list(_NODES.values())
        _NODES.clear()
    for n in nodes:
        try:
            n.stop()
        except Exception:
            pass


atexit.register(stop_all_nodes)


def _json_out(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _vault_identity_name(name: str, workdir: Optional[str]) -> str:
    wd = ""
    try:
        wd = str(Path(str(workdir or os.getcwd())).resolve())
    except Exception:
        wd = str(workdir or "")
    slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(name))[:24] or "node"
    return f"mesh.identity.x25519.{slug}.{b3_hex(wd.encode('utf-8'))[:10]}"


def _carregar_ou_gerar_identidade(name: str, workdir: Optional[str]) -> Tuple[X25519PrivateKey, bool]:
    """Persiste a chave de identidade X25519 no SecretVault (DPAPI) para fingerprint estável."""
    key_name = _vault_identity_name(name, workdir)
    try:
        from axia_connectors.secret_vault import SecretVault
        vault = SecretVault()
        seg = vault.obter_ou_none(key_name)
        if seg is not None:
            raw = base64.b64decode(str(seg.revelar() if hasattr(seg, "revelar") else seg))
            if len(raw) == 32:
                return X25519PrivateKey.from_private_bytes(raw), True
        priv = X25519PrivateKey.generate()
        try:
            raw = priv.private_bytes_raw()
        except Exception:
            from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
            raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        vault.guardar(key_name, base64.b64encode(raw).decode("ascii"), escopo="mesh", auth_mode="x25519_identity")
        return priv, True
    except Exception:
        return X25519PrivateKey.generate(), False


def mesh_api(metodo: str, rota: str, corpo: str = "", workdir: Any = None) -> str:
    """Endpoints /api/mesh/* do transporte real MLS-Diode (retorna '' se rota não é do transporte)."""
    method = str(metodo or "GET").upper()
    path = str(rota or "").split("?", 1)[0].rstrip("/") or "/"
    known_prefixes = ("/api/mesh/transport", "/api/mesh/node/", "/api/mesh/pair/",
                      "/api/mesh/epoch/", "/api/mesh/diode", "/api/mesh/ping",
                      "/api/mesh/delegate", "/api/mesh/send")
    if not any(path == p or path.startswith(p) for p in known_prefixes):
        return ""
    try:
        body = json.loads(corpo) if isinstance(corpo, str) and corpo.strip().startswith("{") else (corpo if isinstance(corpo, dict) else {})
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    try:
        if path in ("/api/mesh/transport/status", "/api/mesh/transport"):
            node = get_node(workdir)
            if node is None:
                node = MeshNode(name="mako-studio", workdir=workdir)
                _set_node(workdir, node)
            st = node.status()
            st.update({"ok": True, "transporte": "MLS-Diode-v1",
                       "primitivas": ["X25519", "HKDF-BLAKE3", "ChaCha20-Poly1305"],
                       "zero_leak_tamanho": True})
            return _json_out(st)
        if path == "/api/mesh/node/start" and method == "POST":
            old = get_node(workdir)
            if old is not None and old.running:
                old.stop()
            lan = bool(body.get("lan") or body.get("bind_all") or body.get("exposto_lan"))
            host_val = str(body.get("host") or ("0.0.0.0" if lan else "127.0.0.1"))
            node = MeshNode(name=str(body.get("nome") or body.get("name") or "mako-studio"),
                            host=host_val,
                            port=int(body.get("port") or 0),
                            cadence_ms=float(body.get("cadence_ms") or 10.0),
                            diode=bool(body.get("diode", True)),
                            workdir=workdir)
            _set_node(workdir, node)
            st = node.start(generate_code=True)
            aviso = ("ATENÇÃO: nó escutando em 0.0.0.0 (LAN); use código efêmero, firewall e rate-limit "
                     "(5 falhas/60s) e prefira fingerprint esperado") if host_val == "0.0.0.0" else ""
            return _json_out({"ok": True, "acao": "node_start", "lan": host_val == "0.0.0.0",
                              "aviso_lan": aviso, **st})
        if path == "/api/mesh/node/stop" and method == "POST":
            node = get_node(workdir)
            if node is not None:
                st = node.stop()
                return _json_out({"ok": True, "acao": "node_stop", **st})
            return _json_out({"ok": True, "acao": "node_stop", "rodando": False})
        if path == "/api/mesh/pair/code":
            node = get_node(workdir)
            if node is None or not node.running:
                return _json_out({"ok": False, "erro": "no local nao iniciado"})
            code = node.generate_pairing_code()
            st = node.status()
            return _json_out({"ok": True, "acao": "pair_code", "pairing_code": code,
                              "pairing_code_6_digitos": code, "expira_em_s": st["pairing_expira_em_s"],
                              "fingerprint": node.fingerprint, "host": node.host, "porta": node.port,
                              "frame_size": FRAME_SIZE})
        if path == "/api/mesh/pair/connect" and method == "POST":
            node = get_node(workdir)
            if node is None or not node.running:
                return _json_out({"ok": False, "erro": "no local nao iniciado"})
            res = node.connect(str(body.get("host") or "127.0.0.1"), int(body.get("port") or body.get("porta") or 0),
                               str(body.get("code") or body.get("codigo") or ""),
                               expected_fingerprint=body.get("expected_fingerprint") or body.get("fingerprint"),
                               timeout=float(body.get("timeout") or 5.0))
            return _json_out({**res, "acao": "pair_connect", "status": node.status()})
        if path == "/api/mesh/epoch/rotate" and method == "POST":
            node = get_node(workdir)
            if node is None:
                return _json_out({"ok": False, "erro": "no local ausente"})
            res = node.rotate_epoch(timeout=float(body.get("timeout") or 5.0))
            return _json_out({**res, "acao": "epoch_rotate", "status": node.status()})
        if path == "/api/mesh/diode" and method in ("POST", "PATCH"):
            node = get_node(workdir)
            if node is None:
                return _json_out({"ok": False, "erro": "no local ausente"})
            enabled = body.get("enabled", body.get("ativo", body.get("diode", True)))
            cadence = body.get("cadence_ms")
            st = node.set_diode(bool(enabled), float(cadence) if cadence is not None else None)
            return _json_out({"ok": True, "acao": "diode", **st})
        if path == "/api/mesh/ping" and method == "POST":
            node = get_node(workdir)
            if node is None or node.session is None:
                return _json_out({"ok": False, "erro": "sem sessao MLS ativa"})
            if body.get("payload_b64"):
                payload = base64.b64decode(str(body["payload_b64"]))
            else:
                payload = str(body.get("payload") or body.get("texto") or "ping").encode("utf-8")
            res = node.ping(payload, timeout=float(body.get("timeout") or 10.0))
            res["taintguard"] = {"quarentena": True, "papel": "untrusted",
                                 "pode_gravar_dbsp_trusted": False}
            return _json_out(res)
        if path == "/api/mesh/delegate" and method == "POST":
            node = get_node(workdir)
            if node is None or node.session is None:
                return _json_out({"ok": False, "erro": "sem sessao MLS ativa"})
            res = node.delegate(consulta=body.get("consulta") or body.get("prompt") or body.get("texto"),
                                delta=body.get("delta"), timeout=float(body.get("timeout") or 10.0))
            return _json_out(res)
        if path == "/api/mesh/send" and method == "POST":
            node = get_node(workdir)
            if node is None or node.session is None:
                return _json_out({"ok": False, "erro": "sem sessao MLS ativa"})
            payload = base64.b64decode(str(body.get("payload_b64") or "")) if body.get("payload_b64") else str(body.get("payload") or "").encode("utf-8")
            resp = node.send_message(payload, timeout=float(body.get("timeout") or 10.0))
            return _json_out({"ok": True, "resposta_b64": base64.b64encode(resp).decode("ascii"),
                              "bytes": len(resp), "proveniencia": "untrusted",
                              "tipo_proveniencia": "NaoConfiavel[MeshMsg]"})
        return _json_out({"ok": False, "erro": f"rota de transporte desconhecida: {method} {path}"})
    except Exception as exc:
        return _json_out({"ok": False, "erro": f"{type(exc).__name__}: {exc}"})


__all__ = [
    "FRAME_SIZE", "NONCE_SIZE", "TAG_SIZE", "PLAINTEXT_SIZE", "MAX_PAYLOAD", "MeshNode",
    "mesh_api", "get_node", "stop_all_nodes", "b3_hex", "hmac_blake3", "hkdf_extract_blake3",
    "hkdf_expand_blake3", "hkdf_blake3", "fingerprint_of", "encrypt_session_frame",
    "decrypt_session_frame",
]
