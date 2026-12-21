"""Conectores reais da Axia (v0.6.4): cofre Windows DPAPI, GitHub, SonarCloud.

- `secret_vault`: cofre DPAPI + `Segredo<T>` (prompt/WIT guard).
- `mandate`: contrato `Unico<MandatoUsuario>` e guardas de ações irreversíveis.
- `taint`: dados externos como `NaoConfiavel[Fonte]` via TaintGuard.
- `github_connector`: GitHub REST v3 + git local (gh CLI, Device Flow, PAT).
- `sonarcloud_connector`: SonarCloud → achados `OraculoSARIF 2.1.0` ancorados.
- `registry`: registro plugável de conectores.
"""
from .secret_vault import (  # noqa: F401
    Segredo, SegredoError, VazamentoSegredoError, SecretVault, default_vault_path,
    windows_dpapi_disponivel, redigir_segredos, validar_sem_segredo, montar_prompt_seguro,
)
from .mandate import (  # noqa: F401
    MandatoUsuario, Unico, SessaoLocalAutenticada, abrir_sessao_local,
    emitir_mandato_local, validar_unico_mandato,
)
from .taint import marcar_nao_confiavel, contem_injecao  # noqa: F401

__all__ = [
    "Segredo", "SegredoError", "VazamentoSegredoError", "SecretVault", "default_vault_path",
    "windows_dpapi_disponivel", "redigir_segredos", "validar_sem_segredo", "montar_prompt_seguro",
    "MandatoUsuario", "Unico", "SessaoLocalAutenticada", "abrir_sessao_local",
    "emitir_mandato_local", "validar_unico_mandato", "marcar_nao_confiavel", "contem_injecao",
]
