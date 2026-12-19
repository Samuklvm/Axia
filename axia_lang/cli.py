"""CLI da linguagem Axia v0.1: python -m axia_lang {check,run,ast,chat}."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .ast_nodes import canonical_ast
from .parser import AxiaParseError, parse_file
from .runtime import AxiaRuntimeError, run_program
from .typechecker import AxiaStaticError, check_program


def _print_static_error(exc: Exception) -> None:
    text = getattr(exc, "formatted", None) or str(exc)
    print(text, file=sys.stderr)


def _load_checked(path: str):
    program = parse_file(path)
    report = check_program(program)
    return program, report


def cmd_check(args: argparse.Namespace) -> int:
    try:
        program, report = _load_checked(args.file)
    except (AxiaParseError, AxiaStaticError) as exc:
        _print_static_error(exc)
        return 1
    except Exception as exc:  # lexer ou IO
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print("Axia v0.1 — verificacao estatica completa")
    print(f"arquivo: {args.file}")
    print(f"status: OK — {report['functions_checked']} funcao(oes) verificada(s)")
    print(f"funcoes: {', '.join(report.get('functions', []))}")
    print(f"tipos/aliases: {', '.join(report.get('types', [])) or '(nenhum)'}")
    print(f"proveniencia: {report['provenance_checked']} checagens (untrusted !=> trusted)")
    print(f"capacidade linear ProvaPortao: {report['linear_capabilities_checked']} checagens")
    print(f"@no_mul/@cpu.q16(mul=0): {report['no_mul_functions']} funcao(oes) sem multiplicacao")
    print(f"geometria: {report['geometry_checked']} checagens (d=32 / espaco compativel)")
    portal_rep = report.get("portal")
    portals = portal_rep if isinstance(portal_rep, list) else ([portal_rep] if portal_rep else [])
    for pr in portals:
        print(
            f"portal: app={pr['nome']} temas={pr['temas']} estados={pr['estados']} "
            f"acoes={pr['acoes']} visoes={pr['visoes']} nos={pr['nos']} "
            f"tokens_design={pr['tokens_design']} "
            f"anti_xss_proveniencia={pr['checks_proveniencia']} portao_ui={pr['checks_portao']}"
        )
    print("auditoria: OK")
    return 0


def cmd_ast(args: argparse.Namespace) -> int:
    try:
        program = parse_file(args.file)
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(canonical_ast(program), ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        program, report = _load_checked(args.file)
    except (AxiaParseError, AxiaStaticError) as exc:
        _print_static_error(exc)
        return 1
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    workdir = Path(args.workdir).resolve() if args.workdir else Path.cwd()
    try:
        value, rt = run_program(program, workdir=workdir, entry=args.entry)
    except Exception as exc:
        print(f"AxiaRuntimeError: {exc}", file=sys.stderr)
        return 1
    try:
        rt.close()
    except Exception:
        pass
    print("Axia v0.1 — execucao nativa concluida")
    print(f"arquivo: {args.file} | entry: {rt.audit.get('entry')} | status: OK")
    print(f"verificacao: funcoes={report['functions_checked']} proveniencia={report['provenance_checked']} "
          f"linear={report['linear_capabilities_checked']} no_mul={report['no_mul_functions']} geometria={report['geometry_checked']}")
    for rep in rt.reports:
        print(f"relatorio: {rep['path']}")
    if rt.audit.get("cortex_calls"):
        print(f"cortex: calls={rt.audit.get('cortex_calls')} topk_calls={rt.audit.get('topk_calls', 0)} dll={rt.audit.get('atrator', {}).get('dll_real')}")
    if rt.audit.get("memoria_stats"):
        st = rt.audit["memoria_stats"][-1]
        print(f"memoria_verbatim: turns={st['n_turns']} blocks={st['n_blocks']} disk_bytes={st['disk_bytes']} path={st['path']}")
    if rt.audit.get("proofs_issued"):
        print(f"prova_portao: emitidas={rt.audit['proofs_issued']}")
    return 0


def cmd_build_portal(args: argparse.Namespace) -> int:
    from .portal_compiler import build_portal
    try:
        res = build_portal(args.file, args.out)
    except (AxiaParseError, AxiaStaticError) as exc:
        _print_static_error(exc)
        return 1
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    st = res.get("stats", {})
    print("Axia Portal — compilacao DBSP -> Web Incremental")
    print(f"arquivo: {args.file}")
    print(f"portal: {res['portal']} | tema_padrao: {res['default_theme']}")
    print(
        f"resumo: temas={st.get('temas', 0)} estados={st.get('estados', 0)} "
        f"acoes={st.get('acoes', 0)} visoes={st.get('visoes', 0)} nos={st.get('nos', 0)} "
        f"tokens_design={st.get('tokens_design', 0)}"
    )
    print(f"saida: {res['out_dir']}")
    for fname in ("index.html", "portal.css", "portal.js", "portal_delta.js", "manifest.json"):
        fp = res["paths"].get(fname)
        size = res["files"][fname].encode("utf-8")
        print(f"  {fname:<16} {len(size):>8} bytes")
    print("status: OK — Portal-DBSP pronto para servir")
    return 0


def cmd_ui(args: argparse.Namespace) -> int:
    try:
        from aria.web_ui import main as web_ui_main
    except Exception as exc:
        print(f"ui indisponivel: {exc}", file=sys.stderr)
        return 1
    argv: list = ["--port", str(args.port)]
    if args.no_browser:
        argv.append("--no-browser")
    if args.no_llm:
        argv.append("--no-llm")
    argv.append("--web" if args.web else "--no-web")
    return int(web_ui_main(argv) or 0)


def cmd_app(args: argparse.Namespace) -> int:
    """`axia app`: abre o App Desktop Aria Studio (aria/app/aria_desktop.ax)."""
    import os
    import subprocess
    repo_root = Path(__file__).resolve().parents[1]
    entry = repo_root / "aria" / "app" / "aria_desktop.ax"
    if not entry.exists():
        print(f"app .ax nao encontrado: {entry}", file=sys.stderr)
        return 2
    if getattr(args, "headless", False):
        os.environ["ARIA_HEADLESS"] = "1"
    if getattr(args, "no_llm", False):
        os.environ["ARIA_LLM_DISABLED"] = "1"
    cmd = [sys.executable, "-m", "axia_lang", "run", str(entry), "--workdir", str(repo_root)]
    return int(subprocess.call(cmd, cwd=str(repo_root)))


def cmd_chat(args: argparse.Namespace) -> int:
    try:
        from .chat_cli import main as chat_main
    except Exception as exc:
        print(f"chat indisponivel: {exc}", file=sys.stderr)
        return 1
    argv = []
    if getattr(args, "session_dir", None):
        argv += ["--session-dir", args.session_dir]
    if getattr(args, "script", None):
        argv += ["--script", args.script]
    if getattr(args, "no_llm", False):
        argv += ["--no-llm"]
    return int(chat_main(argv) or 0)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="axia", description="Axia v0.1 — compilador, verificador e runtime executavel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="parse + verificacao estatica completa")
    p.add_argument("file")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("ast", help="imprime a AST canonica")
    p.add_argument("file")
    p.set_defaults(func=cmd_ast)
    p = sub.add_parser("run", help="verifica e executa no runtime nativo")
    p.add_argument("file")
    p.add_argument("--workdir", default=None)
    p.add_argument("--entry", default=None)
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("chat", help="CLI interativo Axia-LM v2 (memoria persistente)")
    p.add_argument("--session-dir", default=None)
    p.add_argument("--script", default=None)
    p.add_argument("--no-llm", action="store_true")
    p.set_defaults(func=cmd_chat)
    p = sub.add_parser(
        "build-portal", aliases=["construir-portal"],
        help="compila dialeto Portal (.ax) em HTML+CSS+JS+Portal-DBSP",
    )
    p.add_argument("file")
    p.add_argument("--out", default=str(Path.cwd() / "axia_lang_out" / "portal"))
    p.set_defaults(func=cmd_build_portal)
    p = sub.add_parser("app", help="abre o App Desktop Aria Studio (aria/app/aria_desktop.ax, 100% .ax)")
    p.add_argument("--headless", action="store_true", help="modo headless (testes/CI)")
    p.add_argument("--no-llm", action="store_true", help="inicia explicitamente sem LLM local")
    p.set_defaults(func=cmd_app)
    p = sub.add_parser("ui", help="abre a Aria Studio (Portal-DBSP) no navegador")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--web", dest="web", action="store_true", default=True)
    p.add_argument("--no-web", dest="web", action="store_false")
    p.set_defaults(func=cmd_ui)
    return ap


def main(argv: Optional[list] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args) or 0)
