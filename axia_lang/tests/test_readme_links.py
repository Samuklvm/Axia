"""Valida os 4 READMEs oficiais (PT/EN/ZH/JA): links relativos + estrutura."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_readmes_multilingues_links_relativos_e_estrutura():
    script = REPO_ROOT / "scripts" / "check_readme_links.py"
    assert script.exists()
    r = subprocess.run(
        [sys.executable, str(script), "--verbose"],
        cwd=str(REPO_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60,
    )
    assert r.returncode == 0, r.stdout + "\n" + r.stderr
    assert "0 quebrados" in r.stdout
    assert "4 READMEs" in r.stdout
    for name in ("README.md", "README.en.md", "README.zh-CN.md", "README.ja.md"):
        assert (REPO_ROOT / name).exists()
