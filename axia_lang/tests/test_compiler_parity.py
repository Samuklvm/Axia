"""Contratos comuns ao interpretador, ao build nativo e ao compilador auto-hospedado."""
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from axia_lang import cli
from axia_lang.parser import parse_file_with_sources, parse_source
from axia_lang.runtime import run_program
from axia_lang.typechecker import check_program
from axia_native import selfhost, stage0_py


def interpreted(program, folder):
    check_program(program)
    result, runtime = run_program(program, workdir=folder)
    runtime.close()
    return result


@pytest.mark.parametrize("body,expected", [
    ("mut i = 0; enquanto i < 3 { let a = 1; i = i + a; } retorne i;", 3),
    ("mut i = 2; enquanto i < 1 { i = i + 1; } retorne i;", 2),
    ("mut x = 3; arena ciclo { let a = 4; x = x + a; } retorne x;", 7),
    ("enquanto verdadeiro { arena ciclo { retorne 5; } } retorne 9;", 5),
])
def test_loop_and_arena(tmp_path, body, expected):
    src = "fn principais() -> Inteiro { " + body + " }"
    assert interpreted(parse_source(src), tmp_path) == expected
    exe = tmp_path / "run.exe"
    selfhost.compile_source_to_exe(src, exe)
    assert subprocess.check_output([str(exe)], text=True, timeout=10).strip() == str(expected)


def test_build_uses_resolved_program_and_transitive_sources(tmp_path, capsys):
    root, mid, leaf = (tmp_path / name for name in ("raiz.ax", "meio.ax", "folha.ax"))
    root.write_text("importar meio; fn principais() -> Inteiro { retorne f(40); }", encoding="utf-8-sig")
    mid.write_text("importar folha; fn f(x: Inteiro) -> Inteiro { retorne g(x); }", encoding="utf-8")
    hashes = []
    for delta in (2, 3):
        leaf.write_text(f"fn g(x: Inteiro) -> Inteiro {{ retorne x + {delta}; }}", encoding="utf-8")
        program, sources = parse_file_with_sources(root)
        assert len(sources) == 3
        assert interpreted(program, tmp_path) == 40 + delta
        exe = tmp_path / f"build{delta}.exe"
        assert cli.main(["build", str(root), "-o", str(exe)]) == 0
        meta = json.loads(capsys.readouterr().out)
        assert meta["source_count"] == 3 and meta["codegen_input"] == "resolved_ast"
        assert meta["sha256"] == hashlib.sha256(exe.read_bytes()).hexdigest()
        generated = Path(meta["compile_info"]["c_path"]).read_text(encoding="utf-8")
        assert generated == stage0_py.compile_file(root)
        hashes.append(generated.splitlines()[1])
        assert subprocess.check_output([str(exe)], text=True, timeout=10).strip() == str(40 + delta)
    assert hashes[0] != hashes[1]


def test_emission_keeps_checked_snapshot(tmp_path):
    path = tmp_path / "raiz.ax"
    src = "fn principais() -> Inteiro { retorne 1; }"
    path.write_text(src, encoding="utf-8-sig")
    program, sources = parse_file_with_sources(path)
    path.write_text("fn principais() -> Inteiro { retorne 2; }", encoding="utf-8")
    assert stage0_py.compile_program(program, sources) == stage0_py.compile_source(src)
    assert stage0_py.compile_file(path) != stage0_py.compile_source(src)


@pytest.mark.parametrize("source,needed", [
    ("importar std.win32; fn principais() -> Unit { retorne; }", True),
    ("import std.win32; fn main() -> Unit { return; }", True),
    ("fn principais() -> Inteiro { retorne win32.cpu_nucleos(); }", True),
    ('// importar std.win32;\nfn principais() -> Texto { retorne "win32.pid_atual()"; }', False),
])
def test_stage2_detects_win32_tokens(source, needed):
    emitted = selfhost.compile_source_to_c(source, stage="stage2")
    assert ("#define AXIA_USE_WIN32 1" in emitted) == needed
    assert ("/* AXIA-LINK: -lkernel32 -lpsapi */" in emitted) == needed


def test_nexo_daemon_stage_parity():
    path = selfhost.REPO_ROOT / "examples" / "nexo_sensor_daemon.ax"
    source = path.read_text(encoding="utf-8")
    reference = stage0_py.compile_source(source)
    assert selfhost.compile_source_to_c(source, stage="c99") == reference
    assert selfhost.compile_source_to_c(source, stage="stage2") == reference
