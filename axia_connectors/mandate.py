"""Contrato de mandato do usuário local (v0.6.4): `Unico<MandatoUsuario>`.

Regras:
- Um `MandatoUsuario` só pode ser emitido a partir de uma interação autenticada
  do usuário local (`origem="usuario_local_autenticado"`, `interacao_autenticada=True`).
- Dados externos (`NaoConfiavel[GitHub]`, `NaoConfiavel[SonarCloud]`,
  `NaoConfiavel[Web]`, `untrusted`, etc.) NUNCA podem emitir ou elevar mandato.
- `Unico[T]` é linear: pode ser consumido uma única vez (`consumir()`), não pode
  ser copiado nem serializado.
- Ações irreversíveis (`delete_repo`, `force_push` em `main`/`master`, alteração
  de `secrets`) exigem confirmação explícita com o nome exato do repositório.
"""
from __future__ import annotations

import secrets as _secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Generic, Iterable, Optional, Tuple, TypeVar

T = TypeVar("T")

ORIGEM_LOCAL_AUTENTICADA = "usuario_local_autenticado"
ORIGENS_PROIBIDAS = ("naoconfiavel", "untrusted", "github", "sonarcloud", "web", "externo", "api_externa")
ACOES_IRREVERSIVEIS = ("delete_repo", "force_push", "alterar_secrets", "delete_branch_protegida")
BRANCHES_PROTEGIDAS = ("main", "master")


class MandatoError(Exception):
    """Erro de contrato de mandato."""


class MandatoInvalidoError(MandatoError):
    """Tentativa de emitir/usar mandato sem interação autenticada local."""


class MandatoConsumidoError(MandatoError):
    """Tentativa de reutilizar um `Unico<T>` já consumido."""


class ConfirmacaoInsuficienteError(MandatoError):
    """Ação irreversível sem confirmação explícita com o nome exato do repositório."""


_SENTINELA_EMISSAO = object()


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _origem_proibida(origem: Any) -> bool:
    low = str(origem or "").strip().lower()
    if not low or low != ORIGEM_LOCAL_AUTENTICADA:
        return True
    for p in ORIGENS_PROIBIDAS:
        if p in low:
            return True
    return False


@dataclass(frozen=True)
class MandatoUsuario:
    """Mandato emitido exclusivamente por interação autenticada do usuário local."""

    id: str
    emissor: str
    origem: str
    interacao_autenticada: bool
    escopos: Tuple[str, ...]
    alvo: str = ""
    acao: str = ""
    task_id: str = ""
    descricao: str = ""
    criado_em: str = field(default_factory=_agora_iso)
    origem_dado: str = "local"

    def __post_init__(self) -> None:
        if self.origem != ORIGEM_LOCAL_AUTENTICADA or self.interacao_autenticada is not True:
            raise MandatoInvalidoError(
                "MandatoUsuario só pode ser emitido por interação autenticada do usuário local")
        if str(self.origem_dado or "").strip().lower() != "local":
            raise MandatoInvalidoError("Origem de dado externa não pode emitir MandatoUsuario")
        if not self.id or not self.escopos:
            raise MandatoInvalidoError("MandatoUsuario exige id e escopos explícitos")

    def para_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "emissor": self.emissor, "origem": self.origem,
                "interacao_autenticada": self.interacao_autenticada,
                "escopos": list(self.escopos), "alvo": self.alvo, "acao": self.acao,
                "task_id": self.task_id, "descricao": self.descricao,
                "criado_em": self.criado_em, "origem_dado": self.origem_dado}


class SessaoLocalAutenticada:
    """Sessão criada no servidor local quando o usuário clica/digita uma ação.

    Não pode ser construída a partir de dados externos (origem != local ou
    interação não autenticada levantam `MandatoInvalidoError`).
    """

    __slots__ = ("_token", "usuario", "origem", "interacao_autenticada", "criada_em", "task_seq")

    def __init__(self, usuario: str = "usuario_local", *, origem: str = ORIGEM_LOCAL_AUTENTICADA,
                 interacao_autenticada: bool = True, _sentinela: Any = None) -> None:
        if _sentinela is not _SENTINELA_EMISSAO:
            raise MandatoInvalidoError("SessaoLocalAutenticada só pode ser aberta pelo servidor local")
        if _origem_proibida(origem) or interacao_autenticada is not True:
            raise MandatoInvalidoError("interação autenticada local obrigatória")
        self._token = _secrets.token_hex(16)
        self.usuario = str(usuario or "usuario_local")
        self.origem = ORIGEM_LOCAL_AUTENTICADA
        self.interacao_autenticada = True
        self.criada_em = _agora_iso()
        self.task_seq = 0

    def __repr__(self) -> str:
        return f"SessaoLocalAutenticada(usuario={self.usuario!r}, origem='{self.origem}')"

    def __reduce_ex__(self, protocol: Any):
        raise TypeError("SessaoLocalAutenticada não é serializável")

    def __copy__(self):
        raise TypeError("SessaoLocalAutenticada não pode ser copiada")

    def __deepcopy__(self, memo: Any):
        raise TypeError("SessaoLocalAutenticada não pode ser copiada")


def abrir_sessao_local(usuario: str = "usuario_local", *, origem: str = ORIGEM_LOCAL_AUTENTICADA,
                       interacao_autenticada: bool = True) -> SessaoLocalAutenticada:
    if _origem_proibida(origem):
        raise MandatoInvalidoError(
            f"origem externa proibida para mandato: {origem!r}; apenas {ORIGEM_LOCAL_AUTENTICADA}")
    if interacao_autenticada is not True:
        raise MandatoInvalidoError("interação autenticada local obrigatória para abrir sessão")
    return SessaoLocalAutenticada(usuario, _sentinela=_SENTINELA_EMISSAO)


class Unico(Generic[T]):
    """Capacidade linear: consumível uma única vez, sem cópia/pickle."""

    __slots__ = ("__item", "__usado", "__chave", "__rotulo")

    def __init__(self, item: T, *, _chave: Any = None, rotulo: str = "") -> None:
        if _chave is not _SENTINELA_EMISSAO:
            raise MandatoInvalidoError("Unico<T> só pode ser criado via emissão autenticada")
        self.__item = item
        self.__usado = False
        self.__chave = _chave
        self.__rotulo = str(rotulo or "")

    @property
    def usado(self) -> bool:
        return self.__usado

    @property
    def rotulo(self) -> str:
        return self.__rotulo

    def consumir(self, motivo: str = "") -> T:
        if self.__usado:
            raise MandatoConsumidoError("Unico<T> já foi consumido (tipo linear)")
        self.__usado = True
        item = self.__item
        self.__item = None  # type: ignore[assignment]
        return item

    def espiar(self) -> T:
        if self.__usado:
            raise MandatoConsumidoError("Unico<T> já foi consumido")
        return self.__item

    def __repr__(self) -> str:
        estado = "consumido" if self.__usado else "ativo"
        return f"Unico<{type(self.__item).__name__ if self.__item is not None else 'T'}>({estado})"

    def __copy__(self):
        raise TypeError("Unico<T> é linear e não pode ser copiado")

    def __deepcopy__(self, memo: Any):
        raise TypeError("Unico<T> é linear e não pode ser copiado")

    def __reduce_ex__(self, protocol: Any):
        raise TypeError("Unico<T> é linear e não pode ser serializado")


def emitir_mandato_local(sessao: SessaoLocalAutenticada, escopos: Iterable[str], *,
                         alvo: str = "", acao: str = "", task_id: str = "",
                         descricao: str = "", usuario: str = "") -> Unico[MandatoUsuario]:
    """Emite `Unico<MandatoUsuario>` somente a partir de `SessaoLocalAutenticada`."""
    if not isinstance(sessao, SessaoLocalAutenticada):
        raise MandatoInvalidoError("sessão local autenticada obrigatória")
    if sessao.origem != ORIGEM_LOCAL_AUTENTICADA or sessao.interacao_autenticada is not True:
        raise MandatoInvalidoError("sessão não autenticada")
    esc = tuple(str(e).strip() for e in (escopos or ()) if str(e).strip())
    if not esc:
        raise MandatoInvalidoError("escopos explícitos obrigatórios")
    tid = str(task_id or "").strip()
    if not tid:
        sessao.task_seq += 1
        tid = f"task_{sessao.usuario}_{sessao.task_seq}_{_secrets.token_hex(3)}"
    mandato = MandatoUsuario(
        id=f"mand_{_secrets.token_hex(8)}", emissor=str(usuario or sessao.usuario),
        origem=ORIGEM_LOCAL_AUTENTICADA, interacao_autenticada=True, escopos=esc,
        alvo=str(alvo or ""), acao=str(acao or ""), task_id=tid, descricao=str(descricao or ""))
    return Unico(mandato, _chave=_SENTINELA_EMISSAO, rotulo="MandatoUsuario")


def validar_unico_mandato(mandato: Any, escopo: str = "", alvo: str = "") -> MandatoUsuario:
    """Valida e consome um `Unico<MandatoUsuario>` (lança erro se inválido/consumido)."""
    if not isinstance(mandato, Unico):
        raise MandatoInvalidoError("operação exige Unico<MandatoUsuario> emitido por interação local")
    item = mandato.consumir(motivo=escopo)
    if not isinstance(item, MandatoUsuario):
        raise MandatoInvalidoError("Unico não contém MandatoUsuario")
    if item.origem != ORIGEM_LOCAL_AUTENTICADA or item.interacao_autenticada is not True:
        raise MandatoInvalidoError("mandato sem interação autenticada local")
    if escopo and escopo not in item.escopos and "*" not in item.escopos:
        raise MandatoInvalidoError(f"escopo {escopo!r} não autorizado no mandato {item.id}")
    if alvo and item.alvo and item.alvo != str(alvo):
        raise MandatoInvalidoError(f"mandato {item.id} restrito ao alvo {item.alvo!r}")
    return item


def validar_confirmacao_irreversivel(acao: str, repo: str, confirmacao_nome: Any) -> None:
    """Ações destrutivas exigem confirmação explícita com o nome exato do repositório."""
    if str(acao) not in ACOES_IRREVERSIVEIS:
        return
    nome = str(repo or "").strip()
    conf = str(confirmacao_nome or "").strip()
    if not nome or conf != nome:
        raise ConfirmacaoInsuficienteError(
            f"ação irreversível {acao!r} exige confirmação explícita com o nome exato do repositório ({nome!r})")


def exigir_confirmacao_branch_protegida(branch: str, force: bool, confirmacao_nome: Any, repo: str) -> None:
    """force_push em branch padrão exige mandato + confirmação nominal exata do repositório."""
    if force and str(branch or "").strip().lower() in BRANCHES_PROTEGIDAS:
        validar_confirmacao_irreversivel("force_push", repo, confirmacao_nome)


__all__ = [
    "ORIGEM_LOCAL_AUTENTICADA", "ACOES_IRREVERSIVEIS", "BRANCHES_PROTEGIDAS",
    "MandatoError", "MandatoInvalidoError", "MandatoConsumidoError", "ConfirmacaoInsuficienteError",
    "MandatoUsuario", "SessaoLocalAutenticada", "Unico", "abrir_sessao_local",
    "emitir_mandato_local", "validar_unico_mandato", "validar_confirmacao_irreversivel",
    "exigir_confirmacao_branch_protegida",
]
