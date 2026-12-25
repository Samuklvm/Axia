"""Paridade com um controle int64 independente, inclusive nos cortes das células."""
import numpy as np
import pytest

from observar import Index, check, matrix, temporary_library, timed


@pytest.fixture(scope="module", params=[False, True], ids=["portatil", "nativo"])
def lib(request, tmp_path_factory):
    with temporary_library(tmp_path_factory.mktemp("replay"), request.param) as dll:
        yield dll


@pytest.mark.parametrize("n", [1, 3, 4, 5, 7, 8, 9, 31, 63, 64, 65, 257])
def test_boundaries(lib, n):
    rng = np.random.default_rng(n)
    values = np.array([-(1 << 24), -131073, -131072, -131071, -1025, -1024, -1023,
                       -1, 0, 1, 1023, 1024, 1025, 130048, 131071, 131072, 1 << 24])
    base = rng.choice(values, (n, 32))
    queries = rng.choice(values, (53, 32))
    queries[:3] = [base[0], np.full(32, values.min()), np.full(32, values.max())]
    index = Index(lib, base)
    for k in {1, min(10, n), min(64, n)}:
        result = check(index, queries, k)
        assert result["distancias_com_filtro"] <= n * len(queries)


def test_ties_and_index_snapshot(lib):
    base = np.zeros((77, 32), dtype=np.int32)
    base[1::2] = 1
    index = Index(lib, base)
    base.fill(2048)
    check(index, np.zeros((1, 32), np.int32), 10, np.arange(0, 20, 2)[None, :])
    check(index, np.ones((1, 32), np.int32), 64)
    check(index, np.array([[-(1 << 24)] * 32], dtype=np.int32), 10)


def test_discard_and_order(lib):
    rng = np.random.default_rng(575)
    base = rng.integers(-65536, 65537, (512, 32), dtype=np.int32)
    # Candidatos próximos no início e no fim forçam descarte e reinserção.
    base[:10] = 256
    base[-3:] = -1
    result = check(Index(lib, base), np.zeros((1, 32), dtype=np.int32))
    assert 13 <= result["distancias_com_filtro"] < 512


def test_interval_and_invalid_k(lib):
    valid = np.zeros((64, 32), dtype=np.int32)
    index = Index(lib, valid)
    for k in (0, -1, 65, 1.5):
        with pytest.raises(ValueError):
            index.prepare(valid, k)
    for bad in (valid[0], valid[:0], valid[:, :31], valid.astype(float),
                valid + (1 << 24) + 1, valid - (1 << 24) - 1):
        with pytest.raises(ValueError):
            matrix(bad)


def test_energy_counter_reset(lib):
    x = np.zeros((10, 32), np.int32)
    counter = iter([100, 99, 1, 5] * 18)
    intervals = timed(Index(lib, x), x, lambda: next(counter))
    for row in intervals.values():
        values = row["energia_zona_uj_por_lote"]
        assert values.count(None) == values.count(4) == 8
