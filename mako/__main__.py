"""CLI oficial do Mako Studio (`mako app`, `mako chrome-info`, `mako modules`, `mako update`, `mako chat`, `mako ui`).

Dispara diretamente os programas `.ax` (100% Axia):
    mako app              -> axia run mako/app/mako_desktop.ax (App Desktop 100% .ax)
    mako chrome-info      -> exibe comando pronto para conectar ao Google Chrome
    mako modules          -> axia run mako/core/registro.ax   (5 slots + plugins .ax)
    mako update --check   -> axia run mako/core/atualizador.ax (verificador/atualizador seguro)
    mako chat             -> axia chat (CLI interativo com memória persistente)
    mako ui               -> Portal real Mako Studio (mako_desktop.ax)
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_ax(rel_ax: str, extra: Optional[List[str]] = None) -> int:
    entry = REPO_ROOT / rel_ax
    if not entry.exists():
        print(f"programa .ax nao encontrado: {entry}", file=sys.stderr)
        return 2
    cmd = [sys.executable, "-m", "axia_lang", "run", str(entry), "--workdir", str(REPO_ROOT)]
    if extra:
        cmd += list(extra)
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return int(subprocess.call(cmd, cwd=str(REPO_ROOT), env=env))


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="mako",
        description="Mako Studio — aplicativo desktop escrito 100% em Axia (.ax)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("app", help="abre o App Desktop Mako Studio (mako/app/mako_desktop.ax)")
    p.add_argument("--no-browser", action="store_true", help="repassa fallback sem abrir navegador")
    p.add_argument("--headless", action="store_true", help="modo headless (testes/CI)")
    p.add_argument("--no-llm", action="store_true", help="inicia explicitamente sem LLM local (System 1 natural)")
    p.set_defaults(func=_cmd_app)

    p = sub.add_parser("chrome-info", aliases=["chrome-setup"], help="mostra comando para conectar o Google Chrome")
    p.set_defaults(func=_cmd_chrome_info)

    p = sub.add_parser("modules", help="lista os 5 slots e carrega plugins .ax (mako/core/registro.ax)")
    p.set_defaults(func=_cmd_modules)

    p = sub.add_parser("update", help="verificador seguro de updates (mako/core/atualizador.ax)")
    p.add_argument("--check", action="store_true", help="apenas verifica (somente leitura, nunca baixa)")
    p.set_defaults(func=_cmd_update)

    p = sub.add_parser("chat", help="CLI interativo Axia-LM v2 (memória persistente)")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--script", default=None)
    p.add_argument("--session-dir", default=None)
    p.set_defaults(func=_cmd_chat)

    p = sub.add_parser("ui", help="Portal real Mako Studio (mako_desktop.ax); legado só com --legacy")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--web", dest="web", action="store_true", default=True)
    p.add_argument("--no-web", dest="web", action="store_false")
    p.add_argument("--legacy", action="store_true", help="usa o servidor legado mako/web_ui.py (15 rotas)")
    p.set_defaults(func=_cmd_ui)
    return ap


def _cmd_app(args: argparse.Namespace) -> int:
    if getattr(args, "headless", False):
        os.environ["MAKO_HEADLESS"] = "1"
    if getattr(args, "no_llm", False):
        os.environ["MAKO_LLM_DISABLED"] = "1"
    return _run_ax("mako/app/mako_desktop.ax")


def _cmd_chrome_info(_args: argparse.Namespace) -> int:
    from axia_research.browser_agent import build_mako_chrome_launch_command
    print(json.dumps(build_mako_chrome_launch_command(), indent=2, ensure_ascii=False))
    return 0


def _cmd_modules(_args: argparse.Namespace) -> int:
    return _run_ax("mako/core/registro.ax")


def _cmd_update(_args: argparse.Namespace) -> int:
    return _run_ax("mako/core/atualizador.ax")


def _cmd_chat(args: argparse.Namespace) -> int:
    from axia_lang.chat_cli import main as chat_main
    argv: List[str] = []
    if args.session_dir:
        argv += ["--session-dir", args.session_dir]
    if args.script:
        argv += ["--script", args.script]
    if args.no_llm:
        argv += ["--no-llm"]
    return int(chat_main(argv) or 0)


def _cmd_ui(args: argparse.Namespace) -> int:
    if getattr(args, "legacy", False):
        from mako.web_ui import main as ui_main
        argv = ["--port", str(args.port), "--web" if args.web else "--no-web"]
        if args.no_browser:
            argv.append("--no-browser")
        if args.no_llm:
            argv.append("--no-llm")
        return int(ui_main(argv) or 0)
    if getattr(args, "no_browser", False):
        os.environ["MAKO_HEADLESS"] = "1"
    if getattr(args, "no_llm", False):
        os.environ["MAKO_LLM_DISABLED"] = "1"
    return _run_ax("mako/app/mako_desktop.ax")


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
