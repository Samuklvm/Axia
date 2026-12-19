"""Testes dos CLIs `axia` e `aria` (disparando programas .ax) + pyproject."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _run(module: str, args, env=None, timeout=120):
    e = dict(os.environ)
    e["PYTHONIOENCODING"] = "utf-8"
    if env:
        e.update(env)
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, env=e,
    )


def test_pyproject_expoe_scripts_e_estrutura_organizada():
    import tomllib
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    scripts = data["project"]["scripts"]
    assert scripts["axia"] == "axia_lang.cli:main"
    assert scripts["aria"] == "aria.__main__:main"
    assert "desktop" in data["project"]["optional-dependencies"]
    assert any("pywebview" in d for d in data["project"]["optional-dependencies"]["desktop"])
    for rel in (
        "axia_lang", "aria/app", "aria/ui", "aria/core", "aria/plugins",
        "aria/assets", "aria/tests", "experimentos", "docs", "scripts",
    ):
        assert (REPO_ROOT / rel).is_dir(), rel
    for rel in (
        "aria/app/aria_desktop.ax", "aria/ui/aria_studio.ax",
        "aria/core/agente_aria.ax", "aria/core/registro.ax",
        "aria/core/atualizador.ax", "aria/plugins/plugin_diagnostico_ram.ax",
        "aria/assets/aria_icon.ico", "scripts/install_desktop_app.ps1",
    ):
        assert (REPO_ROOT / rel).exists(), rel
    assert (REPO_ROOT / "requirements.txt").exists()


def test_axia_cli_help_e_comandos():
    r = _run("axia_lang", ["--help"])
    assert r.returncode == 0, r.stderr
    for cmd in ("check", "run", "ast", "build-portal", "chat", "app", "ui"):
        assert cmd in r.stdout, cmd
    r2 = _run("axia_lang", ["app", "--help"])
    assert r2.returncode == 0 and "--headless" in r2.stdout


def test_aria_cli_help_e_modules_update_check_e_chat_help():
    r = _run("aria", ["--help"])
    assert r.returncode == 0, r.stderr
    for cmd in ("app", "modules", "update", "chat", "ui"):
        assert cmd in r.stdout, cmd

    # aria modules -> roda aria/core/registro.ax (carrega plugin .ax verificado)
    rm = _run("aria", ["modules"])
    assert rm.returncode == 0, rm.stderr
    assert "plugin_diagnostico_ram.ax -> ok" in rm.stdout
    assert "[cortex] axia_q16_v6" in rm.stdout
    assert "diagnostico_ram" in rm.stdout

    # aria update --check -> roda aria/core/atualizador.ax (offline deterministico)
    ru = _run("aria", ["update", "--check"], env={"ARIA_WEB_OFFLINE": "1"})
    assert ru.returncode == 0, ru.stderr
    assert "atual=0.2.1-alpha" in ru.stdout
    assert "SEM_CONEXAO" in ru.stdout

    # aria chat --help
    rc = _run("aria", ["chat", "--help"])
    assert rc.returncode == 0 and "--no-llm" in rc.stdout

    # aria app --help
    ra = _run("aria", ["app", "--help"])
    assert ra.returncode == 0 and "--headless" in ra.stdout


def test_install_desktop_app_ps1_cria_atalhos_em_dirs_temporarios(tmp_path):
    import shutil
    import pytest
    if sys.platform != "win32" or shutil.which("powershell") is None:
        pytest.skip("atalhos .lnk requerem Windows/PowerShell")
    desk = tmp_path / "Desktop"
    start = tmp_path / "StartMenu"
    r = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(REPO_ROOT / "scripts" / "install_desktop_app.ps1"),
         "-DesktopDir", str(desk), "-StartMenuDir", str(start)],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 0, r.stdout + "\n" + r.stderr
    assert (desk / "Aria Studio.lnk").exists()
    assert (start / "Aria Studio.lnk").exists()
