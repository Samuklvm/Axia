#!/usr/bin/env python3
"""Cross-check the shared console subset; report known legacy differences.

This is a regression gate, not a claim of complete language equivalence.
The Core contract is documented in axia/README.md. The legacy interpreter
and C99 toolchain are exercised separately; no Python is needed by Core.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from axia_native import selfhost  # noqa: E402

SHARED = r'''
fn fib(n: Inteiro) -> Inteiro {
    se n <= 1 { retorne n; }
    retorne fib(n - 1) + fib(n - 2);
}
fn principais() -> Unit {
    let xs: Lista[Inteiro] = [fib(0), fib(1), fib(10), fib(15)];
    mut total: Inteiro = 0;
    para v em xs { total = total + v; }
    imprimir("fib", total);
    imprimir("text", "ação" + "!", tamanho_texto("abc"));
    imprimir("list", lista_tamanho(xs), lista_obter(xs, 3));
    para a em intervalo(-32, 33) {
        para b em intervalo(-32, 33) {
            imprimir("grid", a, b, a + b, a - b, a * b, (a + 32) % (b + 33));
            se b != 0 { se (a * b) / b != a { imprimir("DIV-FAIL"); } }
        }
    }
    let grandes: Lista[Inteiro] = [-4294967296, -2147483649, -2147483648,
        2147483647, 2147483648, 4294967296, 9007199254740993];
    para n em grandes { imprimir("large", n, n + 1, n - 1, n * 3); }
}
'''
EXPECTED = ["fib 666", "text ação! 3", "list 4 610"] + [
    f"grid {a} {b} {a+b} {a-b} {a*b} {(a+32)%(b+33)}"
    for a in range(-32, 33) for b in range(-32, 33)
] + [
    f"large {n} {n+1} {n-1} {n*3}"
    for n in (-4294967296, -2147483649, -2147483648, 2147483647, 2147483648,
              4294967296, 9007199254740993)
]
BOUNDARIES = r'''
fn principais() -> Unit {
    imprimir("div", 7 / 2);
    imprimir("rem", -7 % 2);
    imprimir("utf8", tamanho_texto("ação"));
}
'''
BOUND_EXPECTED = ["div 3", "rem -1", "utf8 6"]
INTERPRETER_KNOWN = ["div 3.5", "rem 1", "utf8 4"]
ZERO = r'''
fn principais() -> Unit {
    let denominador: Inteiro = 0;
    let valor = 1 / denominador;
    imprimir("zero", valor);
}
'''
STAGES = ("py", "c99", "stage2")
# Ratchet: remove the corresponding allowance when the backend is fixed.
# A fixed gap must not silently become allowable again.
KNOWN_GAPS = {
    "interpreter:div", "interpreter:rem", "interpreter:utf8",
    "py:zero", "c99:zero", "stage2:zero",
}


def run(*args: object, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(arg) for arg in args], cwd=cwd, capture_output=True,
        text=True, encoding="utf-8", timeout=120, check=False,
    )


def require_success(result: subprocess.CompletedProcess[str], label: str) -> None:
    if result.returncode != 0:
        raise RuntimeError(f"{label}: exit={result.returncode}\n{result.stdout}\n{result.stderr}")


def output(result: subprocess.CompletedProcess[str], backend: str) -> list[str]:
    lines = result.stdout.splitlines()
    if backend == "interpreter" and result.returncode == 0:
        # The public CLI appends a report after the program stdout.
        marker = "Axia — execucao interpretada concluida"
        if lines.count(marker) != 1:
            raise RuntimeError(f"Missing or ambiguous interpreter report: {lines!r}")
        lines = lines[:lines.index(marker)]
    return lines


def check_lines(actual: list[str], expected: list[str], label: str) -> None:
    if actual != expected:
        for index, (a, b) in enumerate(zip(actual, expected)):
            if a != b:
                raise RuntimeError(f"{label}: line {index+1}: {a!r} != {b!r}")
        raise RuntimeError(f"{label}: line count {len(actual)} != {len(expected)}")


def check_boundary(actual: list[str], backend: str) -> set[str]:
    if backend != "interpreter":
        check_lines(actual, BOUND_EXPECTED, f"{backend}: boundaries")
        return set()
    if len(actual) != len(BOUND_EXPECTED):
        raise RuntimeError(f"{backend}: unexpected boundary output: {actual!r}")
    gaps: set[str] = set()
    for got, expected, known in zip(actual, BOUND_EXPECTED, INTERPRETER_KNOWN):
        if got == expected:
            continue
        if got != known:
            raise RuntimeError(f"{backend}: unknown divergence {got!r}, expected {expected!r}")
        print(f"KNOWN LEGACY GAP: {backend}: {got!r} vs Core {expected!r}")
        gaps.add(f"{backend}:{expected.split()[0]}")
    return gaps


def run_case(source: str, folder: Path, core: Path, name: str):
    path = folder / f"{name}.ax"
    path.write_text(source, encoding="utf-8", newline="\n")
    yield "interpreter", run(sys.executable, "-m", "axia_lang", "run", path,
                             "--workdir", folder, cwd=ROOT)
    suffix = ".exe" if os.name == "nt" else ""
    exe = folder / f"{name}-core{suffix}"
    require_success(run(core, "build", path, "-o", exe, cwd=ROOT), "Core build")
    yield "core", run(exe, cwd=folder)
    for stage in STAGES:
        exe = folder / f"{name}-{stage}{suffix}"
        selfhost.compile_source_to_exe(source, exe, stage=stage, build_dir=folder)
        yield stage, run(exe, cwd=folder)


def main() -> None:
    machine = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine)
    system = platform.system().lower()
    if system not in {"windows", "linux"} or arch is None:
        raise RuntimeError(f"Unsupported parity host: {system}/{machine}")
    suffix = ".exe" if system == "windows" else ""
    seed = ROOT / "axia" / "bin" / f"{system}-{arch}" / f"axia{suffix}"
    gaps: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="axia-parity-") as tmp:
        folder = Path(tmp)
        core = folder / f"core{suffix}"
        require_success(run(seed, "build", ROOT / "axia" / "axia.ax", "-o", core, cwd=ROOT),
                        "Core bootstrap")
        if seed.read_bytes() != core.read_bytes():
            raise RuntimeError("Core bootstrap is not reproducible")
        for backend, result in run_case(SHARED, folder, core, "shared"):
            require_success(result, backend)
            check_lines(output(result, backend), EXPECTED, backend)
            print(f"PASS {backend}: {len(EXPECTED)} oracle lines, exact integer division assertions")
        for backend, result in run_case(BOUNDARIES, folder, core, "boundaries"):
            require_success(result, backend)
            gaps.update(check_boundary(output(result, backend), backend))
        for backend, result in run_case(ZERO, folder, core, "zero"):
            # A real error must be exit 1, not a crash or an unrelated
            # failure. Old C99 backends currently return zero instead.
            diagnostic = "division by zero" if backend == "interpreter" else "divis"
            if (result.returncode == 1 and not result.stdout
                    and diagnostic in result.stderr.lower()
                    and "zero" in result.stderr.lower()):
                continue
            if backend in STAGES and result.returncode == 0 and output(result, backend) == ["zero 0"]:
                print(f"KNOWN LEGACY GAP: {backend}: division by zero returns 0")
                gaps.add(f"{backend}:zero")
                continue
            raise RuntimeError(f"{backend}: unexpected zero division: {result.returncode}, "
                               f"{result.stdout!r}, {result.stderr!r}")
    if gaps != KNOWN_GAPS:
        raise RuntimeError(f"Legacy gap ledger changed: new={sorted(gaps - KNOWN_GAPS)}, "
                           f"fixed={sorted(KNOWN_GAPS - gaps)}. "
                           "Remove allowances for fixed gaps in the same PR; never add new ones.")
    print(f"PASS: shared subset and boundary checks; {len(gaps)} known legacy gap(s).")


if __name__ == "__main__":
    main()
