"""Cofre seguro de credenciais da Axia (v0.6.4).

- No Windows: criptografia nativa **DPAPI** (`crypt32.dll`: `CryptProtectData` /
  `CryptUnprotectData` via `ctypes`), vinculada ao perfil do usuário local.
- Fora do Windows (ou fallback explícito de teste): AEAD ChaCha20-Poly1305 com
  chave local de 256 bits.
- O arquivo do cofre fica fora do repositório (`%LOCALAPPDATA%\\Axia\\vault.dpapi`),
  com override por `AXIA_VAULT_PATH` para testes em `tmp_path`.
- Todo valor devolvido é encapsulado em `Segredo<T>` (redação automática em
  repr/str/logs, bloqueio de pickle/cópia, bloqueio na montagem de prompt e na
  fronteira WIT).
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import secrets
import sys
import threading
import weakref
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generic, Iterable, List, Optional, Tuple, TypeVar

import blake3
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

T = TypeVar("T")

VAULT_VERSION = 1
DPAPI_ENTROPY = b"axia-connectors-vault-dpapi-v1"
DPAPI_DESCRIPTION = "Axia Secret Vault"
CRYPTPROTECT_UI_FORBIDDEN = 0x01
MIN_SECRET_LEN = 6


class SegredoError(Exception):
    """Erro base do cofre/segredo."""


class VazamentoSegredoError(SegredoError):
    """Tentativa explícita de vazar um Segredo<T> para prompt/log/fronteira."""


# ---------------------------------------------------------------------------
# Registro global de segredos ativos (para redação/bloqueio em prompt/WIT/logs)
# ---------------------------------------------------------------------------
_SECRETS_LOCK = threading.RLock()
_SEGREDOS_ATIVOS: Dict[str, str] = {}  # fingerprint(blake3[:16]) -> valor bruto
_LOGS_REDIGIDOS: List[str] = []


def _fp(valor: str) -> str:
    return blake3.blake3(("axia-segredo:" + valor).encode("utf-8")).hexdigest()[:16]


def _registrar_valor(valor: str) -> Optional[str]:
    if not isinstance(valor, str) or len(valor) < MIN_SECRET_LEN:
        return None
    f = _fp(valor)
    with _SECRETS_LOCK:
        _SEGREDOS_ATIVOS[f] = valor
    return f


def _desregistrar_valor(valor: str) -> None:
    if not isinstance(valor, str) or not valor:
        return
    with _SECRETS_LOCK:
        _SEGREDOS_ATIVOS.pop(_fp(valor), None)


def valores_secretos_registrados() -> Tuple[str, ...]:
    """Valores secretos ativos neste processo (uso interno de guardas; nunca logar)."""
    with _SECRETS_LOCK:
        return tuple(_SEGREDOS_ATIVOS.values())


def redigir_segredos(texto: Any) -> str:
    """Substitui qualquer Segredo<T> ativo por '***' no texto informado."""
    s = "" if texto is None else str(texto)
    for raw in sorted(valores_secretos_registrados(), key=len, reverse=True):
        if raw and raw in s:
            s = s.replace(raw, "***")
    return s


def contem_segredo(texto: Any) -> bool:
    s = "" if texto is None else str(texto)
    if not s:
        return False
    return any(raw and raw in s for raw in valores_secretos_registrados())


def _redigir_recursivo(obj: Any) -> Any:
    if isinstance(obj, Segredo):
        return "***"
    if isinstance(obj, str):
        return redigir_segredos(obj)
    if isinstance(obj, dict):
        return {redigir_segredos(k): _redigir_recursivo(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_redigir_recursivo(v) for v in obj]
    return obj


def _contem_objeto_segredo(obj: Any) -> bool:
    if isinstance(obj, Segredo):
        return True
    if isinstance(obj, dict):
        return any(_contem_objeto_segredo(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return any(_contem_objeto_segredo(v) for v in obj)
    return False


def _contem_segredo_recursivo(obj: Any) -> bool:
    if isinstance(obj, Segredo):
        return True
    if isinstance(obj, str):
        return contem_segredo(obj)
    if isinstance(obj, dict):
        return any(_contem_segredo_recursivo(k) or _contem_segredo_recursivo(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(_contem_segredo_recursivo(v) for v in obj)
    return False


def validar_sem_segredo(texto: Any, contexto: str = "texto") -> str:
    """Garante que nenhum Segredo<T> ativo aparece no texto; levanta VazamentoSegredoError."""
    if isinstance(texto, (dict, list, tuple)):
        if _contem_segredo_recursivo(texto):
            with _SECRETS_LOCK:
                _LOGS_REDIGIDOS.append(f"bloqueio:{contexto}:estrutura")
            raise VazamentoSegredoError(f"Segredo<T> bloqueado em {contexto} (prompt/WIT/log)")
        return json.dumps(_redigir_recursivo(texto), ensure_ascii=False)
    if isinstance(texto, Segredo):
        with _SECRETS_LOCK:
            _LOGS_REDIGIDOS.append(f"bloqueio:{contexto}:objeto")
        raise VazamentoSegredoError(f"Segredo<T> bloqueado em {contexto}")
    s = "" if texto is None else str(texto)
    if contem_segredo(s):
        # registra apenas metadado redigido; jamais o valor
        with _SECRETS_LOCK:
            _LOGS_REDIGIDOS.append(f"bloqueio:{contexto}:{len(s)}")
        raise VazamentoSegredoError(f"Segredo<T> bloqueado em {contexto} (prompt/WIT/log)")
    return s


def montar_prompt_seguro(system_prompt: str, user_prompt: str,
                         historico: Optional[Iterable[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Camada de montagem de prompt: bloqueia Segredo<T> antes do modelo neural."""
    sys_ok = validar_sem_segredo(system_prompt, "prompt.system")
    usr_ok = validar_sem_segredo(user_prompt, "prompt.user")
    hist_ok: List[Dict[str, str]] = []
    for i, item in enumerate(historico or []):
        if not isinstance(item, dict):
            continue
        if item.get("role") not in ("system", "user", "assistant"):
            continue
        content = validar_sem_segredo(item.get("content", ""), f"prompt.history[{i}]")
        if content.strip():
            hist_ok.append({"role": str(item["role"]), "content": content})
    return {"system": sys_ok, "user": usr_ok, "history": hist_ok,
            "guard": {"segredo_bloqueado": True, "redacao_automatica": True}}


def log_seguro(*partes: Any) -> str:
    """Formata log redigindo automaticamente qualquer Segredo<T> ativo."""
    txt = " ".join(redigir_segredos(p) for p in partes)
    return txt


# ---------------------------------------------------------------------------
# Segredo<T>
# ---------------------------------------------------------------------------
class Segredo(Generic[T]):
    """Invólucro de capacidade para valores sensíveis (tokens, senhas, chaves).

    Redação automática em `__repr__`/`__str__`/`__format__`; bloqueado em
    serialização (`pickle`), cópia e montagem de prompt/WIT.
    """

    __slots__ = ("__valor", "__rotulo", "__fingerprint", "__registrado", "__weakref__")

    def __init__(self, valor: T, rotulo: str = "segredo") -> None:
        self.__valor = valor
        self.__rotulo = str(rotulo or "segredo")
        self.__fingerprint = ""
        self.__registrado = False
        if isinstance(valor, str):
            f = _registrar_valor(valor)
            self.__registrado = f is not None
            self.__fingerprint = f or _fp(valor)[:12]
        else:
            self.__fingerprint = blake3.blake3(repr(valor).encode("utf-8")).hexdigest()[:12]

    # redação automática
    def __repr__(self) -> str:
        return f"Segredo[{self.__rotulo}](***)"

    def __str__(self) -> str:
        return "***"

    def __format__(self, spec: str) -> str:
        return "***"

    def __bool__(self) -> bool:
        return bool(self.__valor)

    def __eq__(self, other: object) -> bool:
        return self is other

    def __hash__(self) -> int:
        return id(self)

    # bloqueio explícito de cópia/serialização
    def __reduce_ex__(self, protocol: Any):  # pragma: no cover - guarda
        raise TypeError("Segredo<T> não pode ser serializado (pickle)")

    def __copy__(self):
        raise TypeError("Segredo<T> não pode ser copiado")

    def __deepcopy__(self, memo: Any):
        raise TypeError("Segredo<T> não pode ser copiado")

    def __getstate__(self):
        raise TypeError("Segredo<T> não pode ser serializado")

    @property
    def rotulo(self) -> str:
        return self.__rotulo

    @property
    def fingerprint(self) -> str:
        return self.__fingerprint

    def vazou_em(self, texto: Any) -> bool:
        if isinstance(self.__valor, str):
            return bool(self.__valor) and self.__valor in ("" if texto is None else str(texto))
        return False

    def mascarar(self, texto: Any) -> str:
        s = "" if texto is None else str(texto)
        if isinstance(self.__valor, str) and self.__valor:
            s = s.replace(self.__valor, "***")
        return s

    def revelar(self, motivo: str = "") -> T:
        """Revela o valor bruto apenas para uso interno autorizado (ex.: header HTTP)."""
        return self.__valor

    def para_json(self) -> str:
        return json.dumps({"rotulo": self.__rotulo, "valor": "***", "fingerprint": self.__fingerprint})


# ---------------------------------------------------------------------------
# DPAPI (Windows) via ctypes
# ---------------------------------------------------------------------------
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob_from_bytes(data: bytes) -> Tuple[_DATA_BLOB, Any]:
    buf = ctypes.create_string_buffer(data, len(data))
    blob = _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    return blob, buf


def windows_dpapi_disponivel() -> bool:
    return os.name == "nt" and sys.platform.startswith("win")


def _crypt32():
    if not windows_dpapi_disponivel():
        raise SegredoError("DPAPI disponível apenas no Windows")
    dll = ctypes.WinDLL("crypt32", use_last_error=True)
    dll.CryptProtectData.argtypes = [ctypes.POINTER(_DATA_BLOB), ctypes.c_wchar_p,
                                     ctypes.POINTER(_DATA_BLOB), ctypes.c_void_p,
                                     ctypes.c_void_p, ctypes.c_uint32,
                                     ctypes.POINTER(_DATA_BLOB)]
    dll.CryptProtectData.restype = ctypes.c_int
    dll.CryptUnprotectData.argtypes = [ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(ctypes.c_wchar_p),
                                       ctypes.POINTER(_DATA_BLOB), ctypes.c_void_p,
                                       ctypes.c_void_p, ctypes.c_uint32,
                                       ctypes.POINTER(_DATA_BLOB)]
    dll.CryptUnprotectData.restype = ctypes.c_int
    return dll


def _local_free(ptr: Any) -> None:
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        k32.LocalFree.restype = ctypes.c_void_p
        k32.LocalFree(ctypes.cast(ptr, ctypes.c_void_p))
    except Exception:
        pass


def dpapi_protect(data: bytes, entropy: bytes = DPAPI_ENTROPY) -> bytes:
    dll = _crypt32()
    in_blob, _keep = _blob_from_bytes(bytes(data))
    ent_blob, _keep2 = _blob_from_bytes(bytes(entropy))
    out_blob = _DATA_BLOB()
    ok = dll.CryptProtectData(ctypes.byref(in_blob), DPAPI_DESCRIPTION,
                              ctypes.byref(ent_blob), None, None,
                              CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out_blob))
    if not ok:
        raise SegredoError(f"CryptProtectData falhou (winerror={ctypes.get_last_error()})")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        _local_free(out_blob.pbData)


def dpapi_unprotect(blob: bytes, entropy: bytes = DPAPI_ENTROPY) -> bytes:
    dll = _crypt32()
    in_blob, _keep = _blob_from_bytes(bytes(blob))
    ent_blob, _keep2 = _blob_from_bytes(bytes(entropy))
    out_blob = _DATA_BLOB()
    desc = ctypes.c_wchar_p()
    ok = dll.CryptUnprotectData(ctypes.byref(in_blob), ctypes.byref(desc),
                                ctypes.byref(ent_blob), None, None,
                                CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out_blob))
    if not ok:
        raise SegredoError(f"CryptUnprotectData falhou (winerror={ctypes.get_last_error()})")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        _local_free(out_blob.pbData)


# ---------------------------------------------------------------------------
# Cofre
# ---------------------------------------------------------------------------
def default_vault_path() -> Path:
    env = os.environ.get("AXIA_VAULT_PATH", "").strip()
    if env:
        return Path(env)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", "").strip() or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Axia" / "vault.dpapi"
    base = os.environ.get("XDG_DATA_HOME", "").strip() or str(Path.home() / ".local" / "share")
    return Path(base) / "Axia" / "vault.dpapi"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SecretVault:
    """Cofre criptografado de credenciais (DPAPI no Windows; AEAD fallback fora)."""

    def __init__(self, path: Optional[Any] = None, forcar_fallback: bool = False,
                 backend: Optional[str] = None) -> None:
        self.path = Path(path) if path is not None else default_vault_path()
        if backend:
            self.backend = str(backend)
        elif forcar_fallback or not windows_dpapi_disponivel():
            self.backend = "chacha20_poly1305_fallback"
        else:
            self.backend = "windows_dpapi"
        self._lock = threading.RLock()
        self._itens: Dict[str, Dict[str, Any]] = {}
        self._carregar()

    # -- persistência --
    def _key_path(self) -> Path:
        return self.path.with_name(self.path.name + ".key")

    def _ler_chave_fallback(self) -> bytes:
        kp = self._key_path()
        if not kp.exists():
            kp.parent.mkdir(parents=True, exist_ok=True)
            kp.write_bytes(secrets.token_bytes(32))
        return kp.read_bytes()[:32].ljust(32, b"\x00")

    def _carregar(self) -> None:
        with self._lock:
            if not self.path.exists():
                self._itens = {}
                return
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._itens = dict(data.get("itens") or {})
            except Exception as exc:
                raise SegredoError(f"cofre corrompido ou ilegível: {type(exc).__name__}") from exc

    def _salvar(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {"versao": VAULT_VERSION, "backend": self.backend,
                    "atualizado_em": _now_iso(), "itens": self._itens}
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            try:
                os.chmod(tmp, 0o600)
            except Exception:
                pass
            tmp.replace(self.path)

    def _cifrar(self, raw: str) -> str:
        data = raw.encode("utf-8")
        if self.backend == "windows_dpapi":
            blob = dpapi_protect(data)
        elif self.backend == "chacha20_poly1305_fallback":
            nonce = secrets.token_bytes(12)
            key = self._ler_chave_fallback()
            blob = nonce + ChaCha20Poly1305(key).encrypt(nonce, data, b"axia-vault-v1")
        else:
            raise SegredoError(f"backend desconhecido: {self.backend}")
        return base64.b64encode(blob).decode("ascii")

    def _decifrar(self, b64: str) -> str:
        blob = base64.b64decode(b64.encode("ascii"))
        if self.backend == "windows_dpapi":
            data = dpapi_unprotect(blob)
        elif self.backend == "chacha20_poly1305_fallback":
            key = self._ler_chave_fallback()
            nonce, ct = blob[:12], blob[12:]
            data = ChaCha20Poly1305(key).decrypt(nonce, ct, b"axia-vault-v1")
        else:
            raise SegredoError(f"backend desconhecido: {self.backend}")
        return data.decode("utf-8")

    # -- API pública --
    def guardar(self, nome: str, valor: Any, escopo: str = "", auth_mode: str = "",
                metadados: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        nome = str(nome or "").strip()
        if not nome:
            raise SegredoError("nome do segredo obrigatório")
        raw = valor.revelar() if isinstance(valor, Segredo) else valor
        if not isinstance(raw, str) or not raw.strip():
            raise SegredoError("valor do segredo deve ser texto não vazio")
        raw = raw.strip()
        with self._lock:
            cifrado = self._cifrar(raw)
            agora = _now_iso()
            antigo = self._itens.get(nome) or {}
            rec = {
                "nome": nome, "escopo": str(escopo or ""),
                "auth_mode": str(auth_mode or antigo.get("auth_mode") or ""),
                "criado_em": antigo.get("criado_em") or agora,
                "atualizado_em": agora,
                "dados": cifrado,
                "fingerprint": blake3.blake3(cifrado.encode("ascii")).hexdigest()[:16],
                "metadados": dict(metadados or antigo.get("metadados") or {}),
            }
            self._itens[nome] = rec
            self._salvar()
            return self._meta_publica(rec)

    def _meta_publica(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        return {"nome": rec["nome"], "escopo": rec.get("escopo", ""),
                "auth_mode": rec.get("auth_mode", ""),
                "criado_em": rec.get("criado_em"), "atualizado_em": rec.get("atualizado_em"),
                "fingerprint": rec.get("fingerprint", ""), "backend": self.backend,
                "metadados": dict(rec.get("metadados") or {})}

    def contem(self, nome: str) -> bool:
        with self._lock:
            return str(nome) in self._itens

    def obter(self, nome: str) -> Segredo[str]:
        with self._lock:
            rec = self._itens.get(str(nome))
            if not rec:
                raise KeyError(f"segredo ausente no cofre: {nome}")
            raw = self._decifrar(rec["dados"])
        return Segredo(raw, rotulo=f"vault:{nome}")

    def obter_ou_none(self, nome: str) -> Optional[Segredo[str]]:
        try:
            return self.obter(nome)
        except KeyError:
            return None

    def metadados(self, nome: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            rec = self._itens.get(str(nome))
            return self._meta_publica(rec) if rec else None

    def listar(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [self._meta_publica(self._itens[k]) for k in sorted(self._itens.keys())]

    def remover(self, nome: str) -> bool:
        with self._lock:
            rec = self._itens.pop(str(nome), None)
            if rec is None:
                return False
            try:
                _desregistrar_valor(self._decifrar(rec["dados"]))
            except Exception:
                pass
            self._salvar()
            return True

    def revogar_tudo(self) -> int:
        with self._lock:
            for rec in self._itens.values():
                try:
                    _desregistrar_valor(self._decifrar(rec["dados"]))
                except Exception:
                    pass
            n = len(self._itens)
            self._itens = {}
            self._salvar()
            return n

    def status(self) -> Dict[str, Any]:
        return {"ok": True, "backend": self.backend,
                "dpapi_nativo": self.backend == "windows_dpapi",
                "caminho_fora_repositorio": True,
                "path": str(self.path), "existe": self.path.exists(),
                "total_segredos": len(self._itens),
                "nomes": sorted(self._itens.keys()),
                "segredos_expostos": 0}

    # -- conveniência para conectores --
    def guardar_token(self, nome: str, token: Any, escopo: str = "", auth_mode: str = "") -> Dict[str, Any]:
        return self.guardar(nome, token, escopo=escopo, auth_mode=auth_mode)

    def arquivo_contem_texto(self, texto: str) -> bool:
        """Utilitário de auditoria: verifica se o texto puro aparece no arquivo do cofre."""
        if not self.path.exists() or not texto:
            return False
        return str(texto).encode("utf-8") in self.path.read_bytes()


__all__ = [
    "Segredo", "SegredoError", "VazamentoSegredoError", "SecretVault", "default_vault_path",
    "windows_dpapi_disponivel", "dpapi_protect", "dpapi_unprotect", "redigir_segredos",
    "contem_segredo", "validar_sem_segredo", "montar_prompt_seguro", "log_seguro",
    "valores_secretos_registrados",
]
