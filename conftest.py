"""Isolamento global de dados da Mako em testes automatizados (v0.5.0).

Nenhum teste pode gravar no banco real do usuário (`.mako/`, `mako_settings.json`).
A fixture autouse abaixo redireciona as variáveis oficiais MAKO_DATA_DIR /
MAKO_DB_PATH / MAKO_CONFIG_PATH para um diretório tmp_path exclusivo do teste.
"""

from __future__ import annotations

import pytest

MAKO_ISOLATION_VARS = ("MAKO_DATA_DIR", "MAKO_DB_PATH", "MAKO_CONFIG_PATH")


@pytest.fixture(autouse=True)
def _mako_isolate_real_user_data(tmp_path, monkeypatch):
    iso = tmp_path / ".mako_test_isolation"
    iso.mkdir(parents=True, exist_ok=True)
    data_dir = iso / ".mako"
    db_path = iso / "mako_core_db.json"
    config_path = iso / "mako_settings.json"
    monkeypatch.setenv("MAKO_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MAKO_DB_PATH", str(db_path))
    monkeypatch.setenv("MAKO_CONFIG_PATH", str(config_path))
    monkeypatch.setenv("MAKO_TEST_ISOLATED", "1")
    # v0.6.6: isola também storage_paths.json e cofre DPAPI (nunca tocam o usuário real)
    monkeypatch.setenv("AXIA_STORAGE_CONFIG", str(iso / "storage_paths.json"))
    monkeypatch.setenv("AXIA_VAULT_PATH", str(iso / "vault.dpapi"))
    return {"data_dir": data_dir, "db_path": db_path, "config_path": config_path,
            "storage_config": iso / "storage_paths.json", "vault_path": iso / "vault.dpapi"}
