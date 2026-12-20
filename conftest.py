"""Isolamento global de dados da Aria em testes automatizados (v0.5.0).

Nenhum teste pode gravar no banco real do usuário (`.aria/`, `aria_settings.json`).
A fixture autouse abaixo redireciona as variáveis oficiais ARIA_DATA_DIR /
ARIA_DB_PATH / ARIA_CONFIG_PATH para um diretório tmp_path exclusivo do teste.
"""

from __future__ import annotations

import pytest

ARIA_ISOLATION_VARS = ("ARIA_DATA_DIR", "ARIA_DB_PATH", "ARIA_CONFIG_PATH")


@pytest.fixture(autouse=True)
def _aria_isolate_real_user_data(tmp_path, monkeypatch):
    iso = tmp_path / ".aria_test_isolation"
    iso.mkdir(parents=True, exist_ok=True)
    data_dir = iso / ".aria"
    db_path = iso / "aria_core_db.json"
    config_path = iso / "aria_settings.json"
    monkeypatch.setenv("ARIA_DATA_DIR", str(data_dir))
    monkeypatch.setenv("ARIA_DB_PATH", str(db_path))
    monkeypatch.setenv("ARIA_CONFIG_PATH", str(config_path))
    monkeypatch.setenv("ARIA_TEST_ISOLATED", "1")
    return {"data_dir": data_dir, "db_path": db_path, "config_path": config_path}
