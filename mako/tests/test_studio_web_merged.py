"""E2E & integration tests for the merged Mako Studio Web UI
(Open-claude + LibreChat + Open Artifacts + E2B Fragments) wired to Mako's real backend.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
STUDIO_WEB = REPO_ROOT / "mako" / "studio_web"
DIST_DIR = STUDIO_WEB / "dist"


def _http_get(url: str):
    with urllib.request.urlopen(url, timeout=10) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read()


def _http_post_json(url: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_merged_build_and_provenance_files_exist():
    assert (DIST_DIR / "index.html").is_file(), "dist/index.html ausente (rode npm run build)"
    for asset in ("mako-icon.png", "favicon.ico", "favicon.png", "apple-touch-icon.png"):
        assert (DIST_DIR / asset).is_file(), f"Asset do novo ícone ausente em dist/: {asset}"
    assert (REPO_ROOT / "docs" / "PROVENANCE_MERGE_MAP.md").is_file()
    assert (REPO_ROOT / "THIRD_PARTY_LICENSES.md").is_file()
    assert not (REPO_ROOT / "_upstream_sources").exists(), "_upstream_sources deve ser limpo"

    # Provenance check: transplanted modules from all 4 upstreams must exist in studio_web/src
    for rel in (
        "src/components/ChatWorkspace.jsx",       # Open-claude
        "src/librechat/branch.ts",                # LibreChat
        "src/librechat/presets.ts",               # LibreChat
        "src/librechat/artifacts.ts",             # LibreChat
        "src/open-artifacts/lib/parseArtifactMessage.ts",  # Open Artifacts
        "src/open-artifacts/components/ArtifactPanel.tsx", # Open Artifacts
        "src/fragments/components/Preview.tsx",   # E2B Fragments
        "src/fragments/components/FragmentInterpreter.tsx",# E2B Fragments
        "src/fragments/components/FragmentWeb.tsx",        # E2B Fragments
        "src/components/MakoWorkbench.tsx",       # Unified split-view
        "src/services/makoAdapter/chat.ts",       # Mako Adapter
    ):
        assert (STUDIO_WEB / rel).is_file(), f"Módulo fundido ausente: {rel}"


def test_fragments_sandbox_python_axia_and_html():
    from axia_lang.stdlib.fragments_sandbox import execute_fragment_request

    # 1. Python interpreter local fallback
    py_res = execute_fragment_request(
        json.dumps(
            {
                "template": "code-interpreter-v1",
                "code": "print('MAKO_PY_OK', sum(range(1, 6)))",
            }
        )
    )
    assert py_res["ok"] is True
    assert py_res["mode"] in ("local", "e2b")
    assert any("MAKO_PY_OK 15" in line for line in py_res["stdout"])

    # 2. Axia .ax local runtime
    ax_res = execute_fragment_request(
        json.dumps(
            {
                "template": "axia-local",
                "code": 'fn main() -> Unit { imprimir("MAKO_AX_OK"); }',
            }
        )
    )
    assert ax_res["ok"] is True
    assert ax_res["mode"] == "local"

    # 3. HTML web sandbox srcDoc
    web_res = execute_fragment_request(
        json.dumps(
            {
                "template": "html-sandbox",
                "code": "<h1>Mako Live</h1><script>document.title='OK'</script>",
            }
        )
    )
    assert web_res["ok"] is True
    assert "Mako Live" in web_res["srcDoc"]


def test_portal_server_serves_merged_ui_and_executes_fragments(monkeypatch, tmp_path):
    """Starts real Mako Portal backend in isolated dir with MAKO_WEB_UI=1 and tests HTTP + Fragments."""
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime

    monkeypatch.setenv("MAKO_TEST_ISOLATED", "1")
    monkeypatch.setenv("MAKO_WEB_UI", "1")
    monkeypatch.setenv("MAKO_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MAKO_DISABLE_LLM", "1")

    prog = parse_file(REPO_ROOT / "mako" / "core" / "agente_mako.ax")
    rt = Runtime(prog, workdir=REPO_ROOT)
    # Start portal server directly
    from axia_lang.stdlib.portal_server import ServidorPortalRuntime

    srv = ServidorPortalRuntime(
        rt,
        REPO_ROOT / "mako" / "studio_web" / "dist",
        porta=0,
        handler_name="",
        context={},
    ).iniciar()
    try:
        base = srv.url()
        st, ctype, html = _http_get(base + "/")
        assert st == 200
        assert "text/html" in ctype
        assert b"Mako Studio" in html and (b"/mako-icon.png" in html or b"/favicon.ico" in html)

        st_icon, ct_icon, icon_bytes = _http_get(base + "/mako-icon.png")
        assert st_icon == 200 and "image/png" in ct_icon and len(icon_bytes) > 5000

        assert not (REPO_ROOT / "mako" / "ui").exists()
        assert not (REPO_ROOT / "mako" / "web_ui.py").exists()

        st_frag, frag_json = _http_post_json(
            base + "/api/fragments/execute",
            {"template": "code-interpreter-v1", "code": "print('HTTP_FRAG_OK', 6 * 7)"},
        )
        assert st_frag == 200
        assert frag_json["ok"] is True
        assert any("HTTP_FRAG_OK 42" in ln for ln in frag_json["stdout"])
    finally:
        srv.parar()
