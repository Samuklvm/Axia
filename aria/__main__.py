"""CLI da Aria: python -m aria ui [--port 8765] [--no-browser] [--no-llm] [--web|--no-web]."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="aria", description="Aria — interface e runtime sobre Axia v0.1")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ui", help="abre a Aria Studio (interface .ax + Portal-DBSP) no navegador")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--web", dest="web", action="store_true", default=True)
    p.add_argument("--no-web", dest="web", action="store_false")
    p.add_argument("--offline-web", action="store_true")
    p.add_argument("--session-dir", default=None)
    p.add_argument("--idle-timeout", type=float, default=180.0)
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.cmd == "ui":
        from .web_ui import main as ui_main
        ui_argv: List[str] = [
            "--port", str(args.port),
            "--idle-timeout", str(args.idle_timeout),
        ]
        if args.no_browser:
            ui_argv.append("--no-browser")
        if args.no_llm:
            ui_argv.append("--no-llm")
        ui_argv.append("--web" if args.web else "--no-web")
        if args.offline_web:
            ui_argv.append("--offline-web")
        if args.session_dir:
            ui_argv += ["--session-dir", args.session_dir]
        return int(ui_main(ui_argv) or 0)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
