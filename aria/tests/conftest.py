"""Configuração de pytest dos testes da Aria (Blocos A-D).

Opção opcional para testes de rede reais:
    pytest aria/tests/test_web_search.py --live-web -k live
ou variável de ambiente ARIA_LIVE_WEB=1. Offline por padrão.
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
    return bool(request.config.getoption("--live-web")) or os.environ.get("ARIA_LIVE_WEB", "") == "1"
