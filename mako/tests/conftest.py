"""Configuração de pytest dos testes da Mako (Blocos A-D).

Opção opcional para testes de rede reais:
    pytest mako/tests/test_web_search.py --live-web -k live
ou variável de ambiente MAKO_LIVE_WEB=1. Offline por padrão.
"""

from __future__ import annotations

import os
import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--live-web",
        action="store_true",
        default=False,
        help="habilita testes live de rede (DuckDuckGo/Wikipedia reais)",
    )


@pytest.fixture(scope="session")
def live_web(request) -> bool:
    return bool(request.config.getoption("--live-web")) or os.environ.get("MAKO_LIVE_WEB", "") == "1"


@pytest.fixture(autouse=True)
def mako_isolate_real_db(tmp_path, monkeypatch):
    """Garante que todo teste da Mako use banco/config isolados em tmp_path.

    Redireciona MAKO_DATA_DIR / MAKO_DB_PATH / MAKO_CONFIG_PATH; nenhum teste
    pode sujar `.mako/` nem `mako_settings.json` do usuário real.
    """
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
    # v0.6.7: testes genéricos não bloqueiam por pressão de RAM global do host;
    # os testes dedicados do watchdog injetam `enabled=True` / `mem_percent_fn` explicitamente.
    monkeypatch.setenv("AXIA_FORGE_RAM_WATCHDOG_DISABLE", "1")
    return {"data_dir": data_dir, "db_path": db_path, "config_path": config_path,
            "storage_config": iso / "storage_paths.json", "vault_path": iso / "vault.dpapi"}
