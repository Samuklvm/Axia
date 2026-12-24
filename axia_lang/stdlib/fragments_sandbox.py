"""Hybrid E2B / Mako Local Sandbox executor for `POST /api/fragments/execute`.

Used by the merged E2B Fragments module (`mako/studio_web/src/fragments/`) inside Mako Studio:
- When `E2B_API_KEY` is configured and `e2b_code_interpreter` is installed, delegates execution to E2B.
- Otherwise executes safely in Mako's local sandbox (Python subprocess, Axia `.ax` runtime,
  or self-contained HTML/React `srcDoc` web preview) with zero external API keys required.
"""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List


_INTERPRETER_TEMPLATES = {"code-interpreter-v1", "axia-local"}


def _build_local_web_srcdoc(template: str, code: str) -> str:
    raw = (code or "").strip()
    if template == "html-sandbox" or raw.lower().startswith("<!doctype") or "<html" in raw.lower():
        if "<html" in raw.lower() or "<!doctype" in raw.lower():
            return raw
        return (
            "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'/>"
            "<style>body{margin:0;padding:16px;font-family:Inter,system-ui,sans-serif;"
            "background:#111214;color:#F3F4F8}</style></head><body>"
            f"{raw}</body></html>"
        )

    # React / Next.js / Vue fallback preview wrapper
    cleaned = raw
    for pat in (
        r"^\s*import\s+[\s\S]*?from\s+['\"][^'\"]+['\"];?\s*$",
    ):
        import re

        cleaned = re.sub(pat, "", cleaned, flags=re.MULTILINE)
    import re

    cleaned = re.sub(r"^\s*export\s+default\s+function\s+", "function AppComponent_", cleaned, count=1, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*export\s+default\s+", "const __DefaultExport = ", cleaned, count=1, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*export\s+(?=(const|let|var|function|class)\b)", "", cleaned, flags=re.MULTILINE)
    serialized = json.dumps(cleaned)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<script src="https://unpkg.com/react@18/umd/react.production.min.js" crossorigin></script>
<script src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js" crossorigin></script>
<script src="https://unpkg.com/@babel/standalone/babel.min.js" crossorigin></script>
<script src="https://cdn.tailwindcss.com"></script>
<style>
  html,body,#root{{margin:0;min-height:100%;background:#111214;color:#F3F4F8;font-family:Inter,system-ui,sans-serif;}}
  pre.err{{margin:16px;padding:14px;border-radius:10px;background:#2a1215;border:1px solid #ef4444;color:#fecaca;font-size:12px;white-space:pre-wrap;}}
</style>
</head>
<body>
<div id="root"></div>
<script>
  const src = {serialized};
  const root = document.getElementById('root');
  try {{
    if (typeof React === 'undefined' || typeof Babel === 'undefined') {{
      root.innerHTML = '<div style="padding:20px;color:#9CA3B8">Prévia local React requer acesso ao CDN React/Babel ou E2B_API_KEY.</div>';
    }} else {{
      const {{ useState, useEffect, useMemo, useCallback, useRef, Fragment }} = React;
      const wrapped = src + "\\n;const T = (typeof App!=='undefined'?App:(typeof Home!=='undefined'?Home:(typeof __DefaultExport!=='undefined'?__DefaultExport:(typeof AppComponent_!=='undefined'?AppComponent_:null)))); if(T) ReactDOM.createRoot(document.getElementById('root')).render(React.createElement(T));";
      const out = Babel.transform(wrapped, {{ presets: ['react', 'typescript'], filename: 'Fragment.tsx' }}).code;
      new Function('React','ReactDOM','useState','useEffect','useMemo','useCallback','useRef','Fragment', out)(React,ReactDOM,useState,useEffect,useMemo,useCallback,useRef,Fragment);
    }}
  }} catch (e) {{
    root.innerHTML = '<pre class="err">' + String(e && e.message ? e.message : e) + '</pre>';
  }}
</script>
</body>
</html>"""


def _run_local_python(code: str, sbx_id: str, template: str) -> Dict[str, Any]:
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="mako_frag_") as tmpdir:
        tmp_path = Path(tmpdir)
        chart_path = tmp_path / "_mako_chart.png"
        script_path = tmp_path / "script.py"
        # Optional non-interactive matplotlib hook so plt.show() captures PNG into cellResults
        prelude = (
            "import os as _m_os\n"
            "_m_os.environ.setdefault('MPLBACKEND', 'Agg')\n"
            "try:\n"
            "    import matplotlib.pyplot as _m_plt\n"
            f"    _m_plt.show = lambda *a, **kw: _m_plt.savefig({str(chart_path)!r}, bbox_inches='tight')\n"
            "except Exception:\n"
            "    pass\n"
        )
        script_path.write_text(prelude + "\n" + code, encoding="utf-8")
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        try:
            proc = subprocess.run(
                [sys.executable, str(script_path)],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=12,
                env=env,
            )
            dt_ms = int((time.perf_counter() - t0) * 1000)
            stdout = [line for line in (proc.stdout or "").splitlines()] if proc.stdout else []
            stderr = [line for line in (proc.stderr or "").splitlines()] if proc.stderr else []
            cell_results: List[Dict[str, Any]] = []
            if chart_path.exists():
                b64 = base64.b64encode(chart_path.read_bytes()).decode("ascii")
                cell_results.append({"png": b64})
            runtime_error = None
            if proc.returncode != 0:
                last_err = stderr[-1] if stderr else f"Exit code {proc.returncode}"
                runtime_error = {
                    "name": "PythonRuntimeError",
                    "value": last_err,
                    "traceback": "\n".join(stderr[-25:]) or last_err,
                }
            return {
                "ok": proc.returncode == 0,
                "mode": "local",
                "sbxId": sbx_id,
                "template": template,
                "stdout": stdout,
                "stderr": stderr,
                "cellResults": cell_results,
                "runtimeError": runtime_error,
                "durationMs": dt_ms,
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "mode": "local",
                "sbxId": sbx_id,
                "template": template,
                "stdout": [],
                "stderr": ["Tempo limite de 12s excedido no sandbox local."],
                "cellResults": [],
                "runtimeError": {
                    "name": "TimeoutError",
                    "value": "Execução excedeu 12 segundos",
                    "traceback": "Interrompido pelo watchdog de segurança do Mako Sandbox.",
                },
                "durationMs": 12000,
            }


def _run_local_axia(code: str, sbx_id: str, template: str) -> Dict[str, Any]:
    t0 = time.perf_counter()
    buf = io.StringIO()
    try:
        from ..parser import parse_source
        from ..runtime import Runtime

        prog = parse_source(code)
        rt = Runtime(prog)
        with redirect_stdout(buf):
            rt.run()
        dt_ms = int((time.perf_counter() - t0) * 1000)
        lines = buf.getvalue().splitlines()
        return {
            "ok": True,
            "mode": "local",
            "sbxId": sbx_id,
            "template": template,
            "stdout": lines or ["(Axia .ax executado com sucesso)"],
            "stderr": [],
            "cellResults": [],
            "runtimeError": None,
            "durationMs": dt_ms,
        }
    except Exception as exc:
        dt_ms = int((time.perf_counter() - t0) * 1000)
        return {
            "ok": False,
            "mode": "local",
            "sbxId": sbx_id,
            "template": template,
            "stdout": buf.getvalue().splitlines(),
            "stderr": [str(exc)],
            "cellResults": [],
            "runtimeError": {
                "name": type(exc).__name__,
                "value": str(exc),
                "traceback": str(exc),
            },
            "durationMs": dt_ms,
        }


def _try_e2b_execute(template: str, code: str, sbx_id: str) -> Dict[str, Any] | None:
    api_key = os.environ.get("E2B_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from e2b_code_interpreter import Sandbox  # type: ignore
    except Exception:
        return None
    t0 = time.perf_counter()
    try:
        with Sandbox(api_key=api_key, timeout=60) as sbx:
            exec_res = sbx.run_code(code)
            dt_ms = int((time.perf_counter() - t0) * 1000)
            stdout = list(getattr(exec_res.logs, "stdout", []) or [])
            stderr = list(getattr(exec_res.logs, "stderr", []) or [])
            cells = []
            for r in getattr(exec_res, "results", []) or []:
                if getattr(r, "png", None):
                    cells.append({"png": r.png})
                elif getattr(r, "text", None):
                    stdout.append(str(r.text))
            err = getattr(exec_res, "error", None)
            runtime_err = (
                {
                    "name": getattr(err, "name", "E2BError"),
                    "value": getattr(err, "value", str(err)),
                    "traceback": getattr(err, "traceback", ""),
                }
                if err
                else None
            )
            return {
                "ok": runtime_err is None,
                "mode": "e2b",
                "sbxId": getattr(sbx, "sandbox_id", sbx_id),
                "template": template,
                "stdout": stdout,
                "stderr": stderr,
                "cellResults": cells,
                "runtimeError": runtime_err,
                "durationMs": dt_ms,
            }
    except Exception:
        return None


def execute_fragment_request(raw_body: str) -> Dict[str, Any]:
    try:
        payload = json.loads(raw_body or "{}")
    except Exception:
        return {"ok": False, "erro": "JSON inválido em /api/fragments/execute"}

    template = str(payload.get("template") or "code-interpreter-v1").strip()
    code = str(payload.get("code") or "")
    if not code.strip():
        return {"ok": False, "erro": "Código vazio para execução no Fragments"}

    sbx_id = f"mako-sbx-{uuid.uuid4().hex[:10]}"

    if template in _INTERPRETER_TEMPLATES:
        if template == "code-interpreter-v1":
            e2b_res = _try_e2b_execute(template, code, sbx_id)
            if e2b_res is not None:
                return e2b_res
            return _run_local_python(code, sbx_id, template)
        return _run_local_axia(code, sbx_id, template)

    t0 = time.perf_counter()
    src_doc = _build_local_web_srcdoc(template, code)
    dt_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "ok": True,
        "mode": "local",
        "sbxId": sbx_id,
        "template": template,
        "url": f"mako://local-sandbox/{sbx_id}",
        "srcDoc": src_doc,
        "durationMs": dt_ms,
    }
