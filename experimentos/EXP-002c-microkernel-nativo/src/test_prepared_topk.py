"""Paridade dos três caminhos de busca sem PyTorch nem dados externos."""
import ctypes as ct
import gc
import os
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np
import pytest

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
from axia_topk import PreparedTopK


@pytest.fixture(scope="module", params=["v5", "v6", "baseline", "scalar"])
def kernel(request, tmp_path_factory):
    kind = request.param
    src = SRC / ("kernel_axia_q16_v6.c" if kind == "v6" else "kernel_axia_q16_v5.c")
    target = tmp_path_factory.mktemp("index") / ("q.dll" if os.name == "nt" else "q.so")
    flags = ["-O3", "-std=c99", "-shared"]
    if os.name != "nt":
        flags.append("-fPIC")
    if kind == "scalar":
        flags.append("-DAX_INDEX_SCALAR=1")
    if kind in {"v5", "v6"}:
        flags.append("-march=native")
    elif platform.machine().lower() in {"amd64", "x86_64"}:
        flags.extend(["-mcpu=baseline", "-mno-avx2"])
    subprocess.run([sys.executable, "-m", "ziglang", "cc", *flags, str(src), "-o", str(target)],
                   check=True)
    dll = ct.CDLL(str(target))
    if kind == "scalar":
        assert dll.axia_q16_index_width() == 1
    if kind == "baseline" and platform.machine().lower() in {"amd64", "x86_64"}:
        assert dll.axia_q16_index_width() == 8
    yield dll
    if os.name == "nt":
        from _ctypes import FreeLibrary
        FreeLibrary(dll._handle)


def verify(base, queries, prepared, k):
    raw = np.abs(queries[:, None, :].astype(np.int64) - base.astype(np.int64)).sum(axis=2)
    expected = np.argsort(raw, kind="stable")[:, :k]
    expected_d = np.take_along_axis(raw, expected, axis=1)
    run, ids, distances = prepared.prepare(queries, k)
    for filtered in (True, False, True):
        count = run(filtered)
        assert 0 < count <= len(queries) * (prepared.groups if filtered else len(base))
        np.testing.assert_array_equal(ids, expected)
        np.testing.assert_array_equal(distances, expected_d)
    i, d = prepared.search(queries, k)
    np.testing.assert_array_equal(i, expected)
    np.testing.assert_array_equal(d, expected_d)


@pytest.mark.parametrize("n", [1, 2, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 257, 2600])
def test_width_and_saturation(kernel, n):
    rng = np.random.default_rng(n)
    edges = [-(1 << 24), -131073, -131072, -1025, -1024, -1, 0, 1, 1023, 1024, 130047,
             130048, 131071, 131072, 1 << 24]
    b = rng.choice(edges, (n, 32))
    q = rng.choice(edges, (9, 32))
    b[0], q[0] = edges[0], edges[-1]
    q[1] = b[-1]
    for base, queries in [(b, q), (b >> 8, q >> 8)]:
        idx = PreparedTopK(kernel, base)
        for k in {1, min(10, n), min(n, 64)}:
            verify(base, queries, idx, k)


def test_interleaved_duplicates(kernel):
    # O primeiro grupo fornece 90 candidatos. Os outros empatam com IDs menores.
    base = np.full((360, 32), 500, np.int32)
    base[1::4, 0] = -500
    base[2::4, 1] = -500
    base[3::4, 2] = -500
    idx = PreparedTopK(kernel, base)
    assert idx.groups == 4
    for k in (1, 10, 64):
        verify(base, np.stack([base[0], base[2], base[0] * 0]), idx, k)


def test_groups_and_invalidation(kernel):
    rng = np.random.default_rng(753)
    orig = rng.integers(-115000, 115001, (127, 32), dtype=np.int32)
    base = np.repeat(orig, 8, axis=0)
    rng.shuffle(base)
    snapshot = base.copy()
    idx = PreparedTopK(kernel, base)
    base.fill(0)
    queries = orig[:24].copy()
    run, ids, d = idx.prepare(queries)
    queries.fill(0)
    gc.collect()
    assert run() < len(base) * 24 // 3
    np.testing.assert_array_equal(ids, idx.search(orig[:24])[0])
    verify(snapshot, orig[:24], idx, 10)
    verify(base, orig[:24], PreparedTopK(kernel, base), 10)


def test_collisions_do_not_merge_different_rows(kernel):
    base = np.zeros((512, 32), np.int32)
    base[:, -2] = np.arange(512)
    base[:, -1] = -(base[:, -2] << 5)
    idx = PreparedTopK(kernel, base)
    assert idx.groups == 512
    verify(base, base[::39], idx, 10)


def test_reject_invalid_inputs(kernel):
    b = np.zeros((65, 32), dtype=np.int32)
    idx = PreparedTopK(kernel, b)
    for bad in (b[0], b[:0], b[:, :31], b.astype(float), b - 2**24 - 1, b + 2**24 + 1,
                np.full_like(b, 2**32, dtype=np.uint64)):
        with pytest.raises(ValueError):
            PreparedTopK(kernel, bad)
        with pytest.raises(ValueError):
            idx.search(bad)
    for k in (-1, 0, True, 65, 1.1, "3"):
        with pytest.raises(ValueError):
            idx.prepare(b, k)
    with pytest.raises(ValueError):
        PreparedTopK(kernel, b[:2]).search(b, 3)


@pytest.mark.parametrize("version", ["v5", "v6"])
def test_packaged_dll_selection(tmp_path, monkeypatch, version):
    import axia_topk
    exp = tmp_path / "experimentos" / "q16"
    (exp / "build").mkdir(parents=True)
    default = exp / "build" / f"axia_q16_{version}.dll"
    avx = exp / "build" / f"axia_q16_{version}_avx2.dll"
    default.touch()
    assert axia_topk.packaged_kernel(exp, version) is None
    (tmp_path / "INSTALLER_VERSION.txt").touch()
    monkeypatch.setattr(axia_topk, "_avx2_supported", lambda: True)
    assert axia_topk.packaged_kernel(exp, version) == default
    avx.touch()
    assert axia_topk.packaged_kernel(exp, version) == avx
    monkeypatch.setattr(axia_topk, "_avx2_supported", lambda: False)
    assert axia_topk.packaged_kernel(exp, version) == default
