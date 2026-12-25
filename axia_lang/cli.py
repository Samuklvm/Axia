"""CLI da linguagem Axia v0.1: python -m axia_lang {check,run,ast,chat}."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .ast_nodes import canonical_ast
from .parser import AxiaParseError, parse_file, parse_file_with_sources
from .runtime import AxiaRuntimeError, run_program
from .typechecker import AxiaStaticError, check_program


def _print_static_error(exc: Exception) -> None:
    text = getattr(exc, "formatted", None) or str(exc)
    print(text, file=sys.stderr)


def _load_checked(path: str):
    program = parse_file(path)
    report = check_program(program)
    return program, report


def cmd_build(args: argparse.Namespace) -> int:
    """`axia build <arquivo.ax> [--release] [-o out.exe]`: IR SSA + @no_mul + nativo + estampa SHA-256."""
    import hashlib
    from .ir_ssa import AxiaIRError, optimize_and_verify_ssa
    from axia_native import selfhost as SH, stage0_py

    try:
        program, sources = parse_file_with_sources(args.file)
        check_program(program, source_name=args.file)
        ir_mod = optimize_and_verify_ssa(program)
    except (AxiaParseError, AxiaStaticError, AxiaIRError) as exc:
        _print_static_error(exc)
        return 1
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    out_path = Path(args.out).resolve() if args.out else Path(args.file).with_suffix(".exe").resolve()
    try:
        # A SSA ainda é uma análise auxiliar. O emissor recebe a mesma AST
        # que o verificador e não volta a abrir o arquivo principal.
        c_source = stage0_py.compile_program(program, sources, source_name=args.file)
        res = SH.compile_c_to_exe(c_source, out_path)
        res["stage"] = "py"
    except Exception as exc:
        print(f"AxiaBuildError: {exc}", file=sys.stderr)
        return 1

    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    stamp_path = out_path.with_suffix(out_path.suffix + ".sha256")
    stamp_path.write_text(sha + "\n", encoding="utf-8", newline="\n")

    manifest_info = None
    if getattr(args, "release", False):
        import subprocess
        repo_root = Path(__file__).resolve().parents[1]
        bscript = repo_root / "scripts" / "build_all_native_dlls.py"
        if bscript.exists():
            proc = subprocess.run([sys.executable, str(bscript)], capture_output=True, text=True)
            manifest_info = {"ok": proc.returncode == 0, "manifest": str(repo_root / "axia_native" / "native_dll_manifest.json")}

    print(json.dumps({
        "ok": True,
        "exe": str(out_path),
        "bytes": out_path.stat().st_size,
        "sha256": sha,
        "stamp": str(stamp_path),
        "codegen_input": "resolved_ast",
        "source_count": len(sources),
        "ir_role": "analysis_only",
        "ir_stats": ir_mod.stats,
        "release_dll_manifest": manifest_info,
        "compile_info": {k: v for k, v in (res.items() if isinstance(res, dict) else []) if isinstance(v, (str, int, float, bool))},
    }, ensure_ascii=False, indent=2))
    return 0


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
    print("Axia — execucao interpretada concluida")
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
    """`axia ui`: servidor REAL do Portal (mako_desktop.ax); legado só com --legacy."""
    if getattr(args, "legacy", False):
        try:
            from mako.web_ui import main as web_ui_main
        except Exception as exc:
            print(f"ui legado indisponivel: {exc}", file=sys.stderr)
            return 1
        argv: list = ["--port", str(args.port)]
        if args.no_browser:
            argv.append("--no-browser")
        if args.no_llm:
            argv.append("--no-llm")
        argv.append("--web" if args.web else "--no-web")
        return int(web_ui_main(argv) or 0)
    import os
    import subprocess
    repo_root = Path(__file__).resolve().parents[1]
    entry = repo_root / "mako" / "app" / "mako_desktop.ax"
    if not entry.exists():
        print(f"app .ax nao encontrado: {entry}", file=sys.stderr)
        return 2
    env = dict(os.environ)
    if getattr(args, "no_llm", False):
        env["MAKO_LLM_DISABLED"] = "1"
    if getattr(args, "no_browser", False):
        env["MAKO_HEADLESS"] = "1"
    cmd = [sys.executable, "-m", "axia_lang", "run", str(entry), "--workdir", str(repo_root)]
    return int(subprocess.call(cmd, cwd=str(repo_root), env=env))


def cmd_app(args: argparse.Namespace) -> int:
    """`axia app`: abre o App Desktop Mako Studio (mako/app/mako_desktop.ax)."""
    import os
    import subprocess
    repo_root = Path(__file__).resolve().parents[1]
    entry = repo_root / "mako" / "app" / "mako_desktop.ax"
    if not entry.exists():
        print(f"app .ax nao encontrado: {entry}", file=sys.stderr)
        return 2
    if getattr(args, "headless", False):
        os.environ["MAKO_HEADLESS"] = "1"
    if getattr(args, "no_llm", False):
        os.environ["MAKO_LLM_DISABLED"] = "1"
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


def cmd_up(args: argparse.Namespace) -> int:
    """`axia up`: prepara runtime nativo Stage2 + inicia Mako Studio em 1 passo."""
    import json
    import os
    import subprocess
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[1]
    workdir = Path(args.workdir).resolve() if getattr(args, "workdir", None) else Path.cwd()
    workdir.mkdir(parents=True, exist_ok=True)
    native_ok = False
    native_err = ""
    try:
        from axia_native.selfhost import (
            RUNTIME_DIR, ensure_native_entry, ensure_stage2_compiler, native_runtime_info, zig_executable,
        )
        s2 = ensure_stage2_compiler()
        entry = ensure_native_entry()
        info = native_runtime_info()
        info["stage2_exe"] = s2["exe"]
        info["entry_exe"] = entry["exe"]
        native_ok = bool(Path(s2["exe"]).exists() and Path(entry["exe"]).exists())
        print("[axia up] runtime nativo: " + info.get("modo", "Stage2 Axia Nativo") +
              " | Stage2=" + str(s2["sha256"])[:16] + "... | entry=" + str(entry["sha256"])[:16] + "...")
        if getattr(args, "check", False):
            print(json.dumps(info, ensure_ascii=False))
            return 0 if native_ok else 1
    except Exception as exc:
        native_err = f"{type(exc).__name__}: {exc}"
        if getattr(args, "check", False):
            print(json.dumps({"ok": False, "runtime": "Python Fallback", "erro": native_err}, ensure_ascii=False))
            return 1
        print("[axia up] aviso honesto: runtime nativo indisponivel (" + native_err + "); usando fallback Python")

    entry_ax = repo_root / "mako" / "app" / "mako_desktop.ax"
    if not entry_ax.exists():
        print(f"axia up: app .ax nao encontrado: {entry_ax}", file=sys.stderr)
        return 2
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["AXIA_NATIVE_ACTIVE"] = "1" if native_ok else "0"
    try:
        from axia_native.selfhost import RUNTIME_DIR, zig_executable
        env["AXIA_ZIG"] = zig_executable()
        env["AXIA_NATIVE_RUNTIME"] = str(RUNTIME_DIR)
    except Exception:
        pass
    if getattr(args, "headless", False):
        env["MAKO_HEADLESS"] = "1"
    if getattr(args, "no_llm", False):
        env["MAKO_LLM_DISABLED"] = "1"
    if getattr(args, "no_browser", False):
        env["MAKO_NO_BROWSER"] = "1"
    print("[axia up] iniciando Mako Studio (1 passo, sem configuracao manual) em " + str(workdir))
    cmd = [sys.executable, "-m", "axia_lang", "run", str(entry_ax), "--workdir", str(workdir)]
    return int(subprocess.call(cmd, cwd=str(repo_root), env=env))


def cmd_forge(args: argparse.Namespace) -> int:
    import json
    if getattr(args, "forge_cmd", "") == "k31":
        from axia_lang.studio_bridge import forge_status
        st = forge_status()
        st["perfil"] = getattr(args, "profile", "A") or "A"
        st["modo"] = "dry-run" if getattr(args, "dry_run", False) else "validacao-local"
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0 if st.get("ok") else 1
    if args.forge_cmd == "inspect":
        from axia_forge.axpkg import inspect_axpkg
        info = inspect_axpkg(args.file)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    if args.forge_cmd == "convert":
        from axia_forge.converter import (
            build_canonical_config_from_hf, convert_hf_to_axia_engine_axpkg,
            convert_safetensors_to_axpkg, resolve_codec,
        )
        from axia_forge.abliterate import abliterate_safetensors_file
        model = {}
        tokenizer = {}
        hf_cfg = None
        hf_cfg_path = None
        if args.model_json:
            model = json.loads(Path(args.model_json).read_text(encoding="utf-8"))
        if args.tokenizer_json:
            tokenizer = json.loads(Path(args.tokenizer_json).read_text(encoding="utf-8"))
        if getattr(args, "hf_config", None):
            hf_cfg_path = Path(args.hf_config)
            hf_cfg = json.loads(hf_cfg_path.read_text(encoding="utf-8"))
        shards = []
        for x in args.inputs:
            p = Path(x)
            if p.is_dir():
                shards.extend(sorted(p.glob("*.safetensors")))
                cfgp = p / "config.json"
                if hf_cfg is None and cfgp.is_file():
                    hf_cfg_path = cfgp
                    hf_cfg = json.loads(cfgp.read_text(encoding="utf-8"))
            elif p.suffix.lower() == ".json":
                if hf_cfg is None:
                    hf_cfg_path = p
                    hf_cfg = json.loads(p.read_text(encoding="utf-8"))
            else:
                shards.append(p)
        codec_name = getattr(args, "codec", None)
        if codec_name:
            resolve_codec(codec_name)  # valida cedo (q8|t3|ghp|q16)
        arch = getattr(args, "arch", "auto") or "auto"
        if hf_cfg is None and isinstance(model, dict) and ("architectures" in model or "model_type" in model):
            hf_cfg = model
        canonical = False
        if hf_cfg is not None and arch != "raw":
            try:
                build_canonical_config_from_hf(hf_cfg)
                canonical = True
            except Exception:
                if arch == "axia-engine":
                    raise
                canonical = False
        if args.abliterate_direction:
            import numpy as np
            direction = np.load(args.abliterate_direction)
            out_dir = Path(args.abliterated_dir or (Path(args.out).parent / "abliterated_shards"))
            out_dir.mkdir(parents=True, exist_ok=True)
            new_shards = []
            for s in shards:
                dst = out_dir / s.name
                abliterate_safetensors_file(s, direction, out_path=dst, lam=float(args.lam))
                new_shards.append(dst)
            shards = new_shards
        if canonical:
            res = convert_hf_to_axia_engine_axpkg(
                shards, args.out, hf_config=hf_cfg,
                hf_config_path=str(hf_cfg_path) if hf_cfg_path else None,
                tokenizer=tokenizer or None, codec=codec_name or "t3",
                page_size=getattr(args, "page_size", None),
            )
            summary = {k: res.get(k) for k in (
                "out_path", "total_size", "data_offset", "page_size", "tensors", "codecs",
                "source_bytes", "compression_ratio", "sha256", "lm_head_tied", "t3_params",
                "linear_params", "embed_shift", "codec_requested", "codec_dense", "config", "skipped",
            )}
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        res = convert_safetensors_to_axpkg(shards, args.out, model=model, tokenizer=tokenizer,
                                           codec=codec_name)
        summary = {k: res[k] for k in ("out_path", "total_size", "data_offset", "page_size",
                                       "tensors", "moe_tensors", "dense_tensors", "codecs", "sha256")}
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    raise SystemExit("subcomando forge invalido")


def cmd_install(args: argparse.Namespace) -> int:
    """axia install: configura livremente App/Hot/Cold/Temp e modo split|single (v0.6.5)."""
    from axia_engine import storage_layout as SL
    if getattr(args, "detect", False):
        drives = SL.detect_windows_drives()
        print(json.dumps({"ok": True, "drives": drives}, ensure_ascii=False, indent=2))
        return 0
    cur = SL.StorageLayout.load()
    data = cur.to_dict()
    for attr, key in (("install_dir", "app_dir"), ("hot_dir", "hot_dir"), ("cold_dir", "cold_dir"),
                      ("temp_dir", "temp_dir"), ("storage_mode", "storage_mode"), ("profile", "profile")):
        v = getattr(args, attr, None)
        if v:
            data[key] = v
    mode = str(data.get("storage_mode") or "split").lower()
    if mode not in ("split", "single"):
        print(json.dumps({"ok": False, "erro": "storage_mode inv?lido (use split|single)"}, ensure_ascii=False))
        return 2
    if getattr(args, "suggest", False):
        sug = SL.suggest_layout(SL.detect_windows_drives(), storage_mode=mode, profile=data.get("profile") or SL.PROFILE_DEFAULT)
        print(json.dumps(sug, ensure_ascii=False, indent=2))
        if not getattr(args, "save", False):
            return 0 if sug.get("ok") else 2
        if sug.get("ok"):
            data.update(sug["layout"])
    lay = SL.StorageLayout(app_dir=data.get("app_dir", ""), hot_dir=data.get("hot_dir", ""),
                           cold_dir=data.get("cold_dir", ""), temp_dir=data.get("temp_dir", ""),
                           storage_mode=data.get("storage_mode", "split"),
                           profile=data.get("profile") or SL.PROFILE_DEFAULT)
    cfg = None
    if getattr(args, "save", False) or any(getattr(args, a, None) for a in ("install_dir", "hot_dir", "cold_dir", "temp_dir", "storage_mode", "profile")):
        cfg = lay.save()
    if not getattr(args, "dry_run", False):
        lay.ensure_dirs()
    val = SL.validate_space(lay, profile=lay.profile)
    out = {"ok": True, "layout": lay.to_dict(), "config_path": str(cfg) if cfg else str(SL.default_storage_config_path()),
           "saved": bool(cfg), "espaco": val, "modo": lay.storage_mode, "perfil": lay.profile,
           "exemplo_forja": f"axia forge-local-k31 --profile {lay.profile} --storage-mode {lay.storage_mode}"}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_forge_local_k31(args: argparse.Namespace) -> int:
    """axia forge-local-k31: pipeline out-of-core 100% local (v0.6.5, EXP-035)."""
    from axia_forge.local_forge_k31 import cli_forge_local_k31
    return int(cli_forge_local_k31(args) or 0)


def cmd_engine(args: argparse.Namespace) -> int:
    import json
    from axia_engine.runtime import AxiaEngine
    with AxiaEngine(args.model, max_hot_mib=float(args.hot_mib)) as eng:
        if args.engine_cmd == "bench":
            res = eng.benchmark(new_tokens=int(args.tokens), repeats=int(args.repeats), seed=int(args.seed))
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if args.engine_cmd == "chat":
            if args.no_stream:
                res = eng.generate(args.prompt, max_new_tokens=int(args.max_new), seed=int(args.seed),
                                   top_k=int(args.top_k), stream=False)
                print(res.get("text", ""))
                print(json.dumps({k: res.get(k) for k in ("tokens", "elapsed_ms", "tokens_per_s", "cancelled", "anti_loop_events")}, ensure_ascii=False))
            else:
                for ev in eng.generate(args.prompt, max_new_tokens=int(args.max_new), seed=int(args.seed),
                                       top_k=int(args.top_k), stream=True):
                    if ev.get("type") == "token":
                        print(ev.get("piece", ""), end="", flush=True)
                    elif ev.get("type") == "done":
                        print()
                        print(json.dumps({k: ev.get(k) for k in ("tokens", "elapsed_ms", "tokens_per_s", "cancelled", "anti_loop_events")}, ensure_ascii=False))
            return 0
    raise SystemExit("subcomando engine invalido")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="axia", description="Axia v0.1 — compilador, verificador e runtime executavel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="parse + verificacao estatica completa")
    p.add_argument("file")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("ast", help="imprime a AST canonica")
    p.add_argument("file")
    p.set_defaults(func=cmd_ast)
    p = sub.add_parser("run", help="verifica e executa no interpretador de referencia")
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
    p = sub.add_parser("app", help="abre o App Desktop Mako Studio (mako/app/mako_desktop.ax, 100% .ax)")
    p.add_argument("--headless", action="store_true", help="modo headless (testes/CI)")
    p.add_argument("--no-llm", action="store_true", help="inicia explicitamente sem LLM local")
    p.set_defaults(func=cmd_app)
    p = sub.add_parser("up", help="axia up: inicia runtime nativo Stage2 + Mako Studio em 1 passo")
    p.add_argument("--workdir", default=None, help="diretorio de trabalho/dados isolado")
    p.add_argument("--headless", action="store_true", help="modo headless (testes/CI)")
    p.add_argument("--no-llm", action="store_true", help="inicia sem LLM local")
    p.add_argument("--no-browser", action="store_true", help="nao abrir navegador")
    p.add_argument("--check", action="store_true", help="apenas prepara/valida runtime nativo e sai")
    p.set_defaults(func=cmd_up)
    p = sub.add_parser("forge", help="Axia-Forge: converte .safetensors em .axpkg v1 e inspeciona")
    fs = p.add_subparsers(dest="forge_cmd", required=True)
    pc = fs.add_parser("convert", help="converte shards .safetensors em .axpkg v1 (streaming)")
    pc.add_argument("inputs", nargs="+")
    pc.add_argument("--out", required=True)
    pc.add_argument("--model-json", default=None)
    pc.add_argument("--tokenizer-json", default=None)
    pc.add_argument("--abliterate-direction", default=None)
    pc.add_argument("--abliterated-dir", default=None)
    pc.add_argument("--lam", type=float, default=1.0)
    pc.add_argument("--codec", default=None, help="codec denso: t3 (T3_DYADIC_LUT) | q8 | ghp | q16")
    pc.add_argument("--arch", default="auto", choices=["auto", "axia-engine", "raw"],
                    help="auto detecta config HF Llama/Qwen e gera .axpkg canônico axia_engine_v1")
    pc.add_argument("--hf-config", default=None, help="config.json HF (Llama/Qwen2/Qwen3) para conversão canônica")
    pc.add_argument("--page-size", type=int, default=None, help="tamanho de página do .axpkg (potência de dois; HF default 16384)")
    pc.set_defaults(func=cmd_forge)
    pi = fs.add_parser("inspect", help="inspeciona header, manifesto, codecs e páginas de um .axpkg")
    pi.add_argument("file")
    pi.set_defaults(func=cmd_forge)
    pk = fs.add_parser("k31", help="Axia-Forge-K3.1: status dos portoes G1..G5 (EXP-029d/EXP-029e)")
    pk.add_argument("--profile", default="A", choices=["A", "B", "C"])
    pk.add_argument("--dry-run", action="store_true")
    pk.set_defaults(func=cmd_forge)
    p = sub.add_parser("install", help="axia install: seletor livre App/Hot/Cold/Temp e modo split|single")
    p.add_argument("--install-dir", "--app-dir", dest="app_dir", default=None, help="AXIA_HOME (app/runtime)")
    p.add_argument("--hot-dir", default=None, help="AXIA_HOT_DIR (volume quente NVMe)")
    p.add_argument("--cold-dir", default=None, help="AXIA_COLD_DIR (volume frio SATA)")
    p.add_argument("--temp-dir", default=None, help="AXIA_TEMP_DIR (staging da forja)")
    p.add_argument("--storage-mode", default=None, choices=["split", "single"])
    p.add_argument("--profile", default=None, help="perfil de cartucho (padr?o 72gib)")
    p.add_argument("--detect", action="store_true", help="lista SSDs detectados (NVMe/SATA, GiB livres)")
    p.add_argument("--suggest", action="store_true", help="sugere a melhor combina??o split|single")
    p.add_argument("--save", action="store_true", help="salva em %%LOCALAPPDATA%%\\Axia\\storage_paths.json")
    p.add_argument("--dry-run", action="store_true", help="n?o cria diret?rios")
    p.set_defaults(func=cmd_install)
    p = sub.add_parser("forge-local-k31", help="Axia-LocalForge-K3.1: forja out-of-core Split NVMe+SATA (72gib/ultra214, EXP-035)")
    p.add_argument("--profile", default="72gib", help="perfil de cartucho (ultra214|ultra165|ultra-165|ultra-161|72gib|64gib|46.5gib)")
    p.add_argument("--storage-mode", default="split", choices=["split", "single"])
    p.add_argument("--source-index", "--index", dest="source_index", default=None,
                   help="model.safetensors.index.json local/URL ou .safetensors (alias: --index)")
    p.add_argument("--model", default=None, help="repo/modelo (ex.: OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED)")
    p.add_argument("--layers", default="all", help="all | 0..1 | 0..92 | 19-23 | 19,20,21")
    p.add_argument("--hot-dir", default=None, help="volume quente (NVMe)")
    p.add_argument("--cold-dir", default=None, help="volume frio (SATA)")
    p.add_argument("--temp-dir", default=None, help="staging (limite r?gido 48,0 GiB)")
    p.add_argument("--out-dir", default=None, help="diret?rio de sa?da (.axpkg.hot/.cold/manifest)")
    p.add_argument("--bw-limit-mbps", type=float, default=0.0, help="token-bucket de download (Mbps, 0=sem limite)")
    p.add_argument("--schedule", default="", help="janela hor?ria HH:MM-HH:MM (vazio=sempre)")
    p.add_argument("--resume", action="store_true", help="retoma do forge.state BLAKE3 ap?s interrup??o")
    p.add_argument("--force", action="store_true", help="ignora estado anterior e reforge do zero")
    p.add_argument("--ablate", default="off", choices=["on", "off"], help="Full-NullAblate-CoT (sint?tico legado) ou off_pretrained_checkpoint")
    p.add_argument("--threads", type=int, default=4, help="limite de threads na compressão (<=4)")
    p.add_argument("--max-ram-pct", type=float, default=None, help="teto de RAM global do SO em %% (watchdog padrão 75)")
    p.add_argument("--cpu-priority", default=None, choices=["idle", "below_normal", "normal"],
                   help="prioridade do processo no SO (idle permite jogar liso sem travamentos)")
    p.add_argument("--temp-cap-gb", type=float, default=48.0, help="trava de staging em GB (<=48)")
    p.add_argument("--mode", default="legacy", choices=["legacy", "selective-first", "full-zero-temp", "edge-worker"],
                   help="modo Hyper-Forge Zero-Temp: selective-first | full-zero-temp | edge-worker | legacy")
    p.add_argument("--cold-dirs", default=None,
                   help="diretorios SATA para striping Plane-2 (ex.: D:\\Axia\\cold,E:\\Axia\\cold,F:\\Axia\\cold)")
    p.add_argument("--allow-heavy-c", action="store_true",
                   help="permite gravar Plane-2 no C: NVMe (padrao C:-Light mantem >= 170 GiB livres no C:)")
    p.add_argument("--deterministic-seed", default="0x41584941",
                   help="semente deterministica para Merkle Root BLAKE3 identico local/edge-worker")
    p.add_argument("--progress-file", default=None,
                   help="caminho alternativo do JSON de telemetria (fora de D:\\Axia\\temp no modo Zero-Temp)")
    p.add_argument("--allow-synthetic", action="store_true", help="permite schema sint?tico expl?cito apenas em testes")
    p.add_argument("--plan", action="store_true", help="imprime plano/comandos sem executar")
    p.add_argument("--log-file", dest="log_file", default=None,
                   help="grava stdout/stderr também em arquivo UTF-8 (append; evita UTF-16LE do PowerShell)")
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(func=cmd_forge_local_k31)
    p = sub.add_parser("engine", help="Axia Engine nativo C/AVX2 0-MUL para modelos .axpkg")
    es = p.add_subparsers(dest="engine_cmd", required=True)
    pb = es.add_parser("bench", help="benchmark de inferência nativa")
    pb.add_argument("model")
    pb.add_argument("--tokens", type=int, default=16)
    pb.add_argument("--repeats", type=int, default=2)
    pb.add_argument("--seed", type=int, default=42)
    pb.add_argument("--hot-mib", type=float, default=4.0)
    pb.set_defaults(func=cmd_engine)
    pch = es.add_parser("chat", help="geração de texto streaming com cancelamento")
    pch.add_argument("model")
    pch.add_argument("--prompt", default="axia")
    pch.add_argument("--max-new", type=int, default=24)
    pch.add_argument("--seed", type=int, default=42)
    pch.add_argument("--top-k", type=int, default=8)
    pch.add_argument("--hot-mib", type=float, default=4.0)
    pch.add_argument("--no-stream", action="store_true")
    pch.set_defaults(func=cmd_engine)
    p = sub.add_parser("build", help="compila .ax via Axia-IR SSA + nativo C99 com estampa .sha256 (--release atualiza manifesto DLLs)")
    p.add_argument("file")
    p.add_argument("-o", "--out", default=None)
    p.add_argument("--release", action="store_true", help="gera estampa .sha256 e atualiza manifesto de DLLs nativas")
    p.set_defaults(func=cmd_build)
    p = sub.add_parser("ui", help="abre a Mako Studio (Portal-DBSP) no navegador")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--web", dest="web", action="store_true", default=True)
    p.add_argument("--no-web", dest="web", action="store_false")
    p.add_argument("--legacy", action="store_true", help="usa o servidor legado mako/web_ui.py (15 rotas)")
    p.set_defaults(func=cmd_ui)
    return ap


def main(argv: Optional[list] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args) or 0)
