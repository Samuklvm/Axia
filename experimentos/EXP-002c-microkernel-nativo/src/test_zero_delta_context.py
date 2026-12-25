"""Regressões da API C Zero-Delta, compiladas da fonte sem usar DLLs antigas."""
import ctypes as ct
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

SRC = Path(__file__).resolve().parent
WEIGHTS = SRC.parent / "resultados" / "run_04" / "model_params_v4.npz"
DEFAULT = (9830, 3277, 8, 1)
KEYS = ("W_in", "k_in", "bias_in", "W_core", "bias_core", "k1", "k2", "sign",
        "active", "p_damp", "e1", "e2", "s2")


@pytest.fixture(scope="module", params=["", "_v4", "_v5", "_v6", "_v7_legacy"],
                ids=["v3", "v4", "v5", "v6", "legacy"])
def kernel(request, tmp_path_factory):
    suffix = request.param
    src = SRC / f"kernel_axia_q16{suffix}.c"
    lib = tmp_path_factory.mktemp("q16") / ("test.dll" if sys.platform == "win32" else "test.so")
    cc = shutil.which("cc")
    cmd = [cc] if cc else [sys.executable, "-m", "ziglang", "cc"]
    flags = ["-O2", "-std=c99", "-shared", "-march=native"]
    if sys.platform != "win32":
        flags.append("-fPIC")
    subprocess.run([*cmd, *flags, str(src), "-o", str(lib)], check=True)
    dll = ct.CDLL(str(lib))
    ptr, integer = ct.c_void_p, ct.c_int32
    with np.load(WEIGHTS) as weights:
        params = [np.ascontiguousarray(weights[key], np.int8 if key.startswith("W_") else np.int32)
                  for key in KEYS]
    # Os kernels antigos têm outra leitura. Usamos apenas os parâmetros em
    # comum e comparamos cada variante com seu próprio caminho sem cache.
    if suffix in ("", "_v7_legacy"):
        legacy = suffix == "_v7_legacy"
        params = params[:9 if legacy else 10]
        load = dll.axia_q16_load_params if legacy else dll.axia_q16_load_params_v3
        load.argtypes = [ptr] * len(params) + [integer]
        extra = [0]
    else:
        load = dll.axia_q16_load_params_v4
        load.argtypes = [ptr] * len(params)
        extra = []
    load.restype = None

    def reload_weights():
        load(*(a.ctypes.data for a in params), *extra)

    for name, tail in [("adaptive_cf_one", []), ("adaptive_batch", [integer]*5 + [ptr]*3),
                       ("zero_delta_one", []), ("zero_delta_batch", [integer]*5)]:
        fn = getattr(dll, "axia_q16_" + name)
        fn.argtypes = [ptr, ptr, *tail]
        fn.restype = integer
    return dll, reload_weights


def vectors(n):
    return np.random.default_rng(476).integers(-65536, 65537, (n, 32), dtype=np.int32)


def check_call(dll, x, options, expected, *, in_place=False):
    ref = np.empty_like(x)
    out = x.copy() if in_place else np.zeros_like(x)
    src = out if in_place else x
    if options is None:
        dll.axia_q16_adaptive_cf_one(x.ctypes.data, ref.ctypes.data)
        status = dll.axia_q16_zero_delta_one(src.ctypes.data, out.ctypes.data)
    else:
        args = (len(x), *options)
        dll.axia_q16_adaptive_batch(x.ctypes.data, ref.ctypes.data, *args, None, None, None)
        status = dll.axia_q16_zero_delta_batch(src.ctypes.data, out.ctypes.data, *args)
    np.testing.assert_array_equal(out, ref)
    assert status == expected


@pytest.mark.parametrize("n", [1, 7, 8, 9, 64])
@pytest.mark.parametrize("changed", [(0, 3277, 8, 1), (9830, 1000000, 8, 1),
                                     (9830, 3277, 1, 1), (9830, 3277, 8, 0)],
                         ids=["eps", "eta", "steps", "freeze"])
def test_change_one_parameter(kernel, n, changed):
    dll, reload_weights = kernel
    reload_weights()
    x = vectors(n)
    for opts, status in [(DEFAULT, 1), (DEFAULT, 0), (changed, 1), (changed, 0)]:
        check_call(dll, x, opts, status)
    reload_weights()
    check_call(dll, x, changed, 1)


@pytest.mark.parametrize("first,second", [(None, DEFAULT), (DEFAULT, None)])
def test_switch_operation(kernel, first, second):
    dll, reload_weights = kernel
    reload_weights()
    x = vectors(1)
    for opts, status in [(first, 1), (first, 0), (second, 1), (second, 0)]:
        check_call(dll, x, opts, status)


@pytest.mark.parametrize("opts,n", [(None, 1), (DEFAULT, 9)])
def test_in_place_preserves_original_key(kernel, opts, n):
    dll, reload_weights = kernel
    reload_weights()
    x = vectors(n)
    check_call(dll, x, opts, 1, in_place=True)
    check_call(dll, x, opts, 0)
    x[-1, -1] += 1
    check_call(dll, x, opts, 1)


def test_invalid_length_does_not_replace_cache(kernel):
    dll, reload_weights = kernel
    reload_weights()
    x = vectors(8)
    check_call(dll, x, DEFAULT, 1)
    for n in (0, 65, -1):
        assert dll.axia_q16_zero_delta_batch(None, None, n, *DEFAULT) == -1
    check_call(dll, x, DEFAULT, 0)
    check_call(dll, x[:7], DEFAULT, 1)


@pytest.mark.parametrize("version", ["v5", "v6"])
def test_rebuild_when_cache_source_changes(version, tmp_path, monkeypatch):
    import importlib
    import os

    monkeypatch.syspath_prepend(str(SRC))
    runtime = importlib.import_module(f"axia_{version}_runtime")
    monkeypatch.setattr(runtime, "SRC_DIR", tmp_path)
    monkeypatch.setattr(runtime, "EXP_DIR", tmp_path)
    monkeypatch.setattr(runtime, "BUILD", tmp_path)
    rebuild = {"built_now": True}
    monkeypatch.setattr(runtime, f"build_{version}", lambda: rebuild)
    ensure = getattr(runtime, f"ensure_{version}_built")
    assert ensure() is rebuild
    for filename in (f"axia_q16_{version}.dll", f"kernel_axia_q16_{version}.s"):
        path = tmp_path / filename
        path.touch()
        os.utime(path, (100, 100))
    # O gerador do v6 usa a fonte v5, mesmo que a cópia v6 seja antiga.
    source = tmp_path / "kernel_axia_q16_v5.c"
    source.touch()
    os.utime(source, (50, 50))
    assert not ensure()["built_now"]
    os.utime(source, (150, 150))
    assert ensure() is rebuild
