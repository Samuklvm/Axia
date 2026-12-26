"""Compila os dois perfis Q16 para Windows x64 e testa o pacote com Python embutido."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys


def compile_windows(exp: Path):
    build = exp / "build"
    build.mkdir(exist_ok=True)
    common = [sys.executable, "-m", "ziglang", "cc", "-target", "x86_64-windows-gnu",
              "-mcpu=baseline", "-O3", "-shared", "-s"]
    for version in ("v5", "v6"):
        src = exp / "src" / f"kernel_axia_q16_{version}.c"
        for suffix, flag in [("", "-mno-avx2"), ("_avx2", "-mavx2")]:
            out = build / f"axia_q16_{version}{suffix}.dll"
            subprocess.run([*common, flag, "-o", str(out), str(src)], check=True)
            print(f"[OK] {out.name} ({out.stat().st_size} bytes)")
    subprocess.run([*common, "-mno-avx2", "-o", str(build / "euc_fp32.dll"),
                    str(exp / "src/kernel_euc_fp32.c")], check=True)
    for name in ("kernel_axia_q16_v5.lib", "kernel_axia_q16_v6.lib", "kernel_euc_fp32.lib"):
        (build / name).unlink(missing_ok=True)


def verify_windows(exp: Path):
    import numpy as np
    sys.path.insert(0, str(exp / "src"))
    from axia_v5_runtime import AxiaQ16V5
    from axia_v6_runtime import AxiaQ16V6
    from axia_topk import _avx2_supported

    rng = np.random.default_rng(7516)
    base = rng.integers(-100000, 100001, (257, 32), dtype=np.int32)
    base[3::4] = base[0]
    queries = base[::7]
    d = np.abs(queries[:, None, :].astype(np.int64) - base).sum(axis=2)
    ids = np.argsort(d, kind="stable")[:, :10]
    for version, cls in (("v5", AxiaQ16V5), ("v6", AxiaQ16V6)):
        default = cls()
        if default.dll_path.parent.resolve() != (exp / "build").resolve():
            raise RuntimeError("A DLL carregada não veio do pacote")
        profiles = [("", 8), ("_avx2", 16)] if _avx2_supported() else [("", 8)]
        if default.dll_path.name != f"axia_q16_{version}{profiles[-1][0]}.dll":
            raise RuntimeError("Seleção incorreta de DLL Q16")
        for suffix, width in profiles:
            path = exp / "build" / f"axia_q16_{version}{suffix}.dll"
            runtime = cls(dll_path=path, auto_build=False)
            if runtime.dll.axia_q16_index_width() != width:
                raise RuntimeError(f"Perfil de instruções incorreto em {path}")
            values, distances = runtime.prepare_topk(base).search(queries)
            np.testing.assert_array_equal(ids, values)
            np.testing.assert_array_equal(np.take_along_axis(d, ids, axis=1), distances)
            print(f"[OK] Q16 {path.name} / {len(queries)} consultas")

    # Exercitar o interpretador e o exemplo realmente distribuídos com o instalador.
    import tempfile
    from axia_lang.parser import parse_file
    from axia_lang.runtime import Runtime
    from axia_lang.typechecker import check_program

    example = exp.parents[1] / "axia_lang/examples/cortex_indice_l1.ax"
    program = parse_file(example)
    check_program(program)
    with tempfile.TemporaryDirectory() as folder, Runtime(program, Path(folder)) as vm:
        vm.run()
        if vm.audit.get("topk_preparado") != 64:
            raise RuntimeError("O exemplo Axia não usou o índice em todas as consultas")
    print("[OK] cortex_indice_l1.ax / 64 consultas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exp", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    (verify_windows if args.verify else compile_windows)(args.exp.resolve())
