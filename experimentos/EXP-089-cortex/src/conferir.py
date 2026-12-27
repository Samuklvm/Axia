"""Compara o Core nativo com uma referência NumPy e, opcionalmente, o kernel C v5."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import subprocess
import numpy as np
from exportar import PESOS, ROOT, exportar


def referencia(x):
    with np.load(PESOS, allow_pickle=False) as dados:
        m = dict(dados)

    def shift(v, k):
        return (v << np.maximum(k, 0)) >> np.maximum(-k, 0)

    def ativar(v):
        c = v.clip(-65536, 65536)
        return c + ((v - c) >> 2)

    xt = ativar(shift(x @ m["W_in"].T, m["k_in"]) + m["bias_in"])
    h = xt.clip(-262144, 262144)
    for _ in range(8):
        a = ativar(h) @ m["W_core"].T
        phi = (shift(a, m["k1"]) + shift(a, m["k2"]) * m["sign"]) * m["active"]
        h += ((phi + xt + m["bias_core"]).clip(-262144, 262144) - h) >> m["p_damp"]
    return shift(h, m["e1"]) + m["s2"] * shift(h, m["e2"])


def conferir(ax, lib=None):
    here = Path(__file__).resolve().parent
    if (ROOT / "axia/rt/modelo_v4.ax").read_text() != exportar():
        raise ValueError("Pesos ou estados iniciais diferentes da referência")
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / "inspecionar.exe"
        subprocess.run([ax, "build", here / "inspecionar.ax", "-o", exe], check=True)
        linhas = iter(subprocess.check_output([exe], cwd=tmp, text=True).splitlines())

    def ler():
        return np.asarray([int(v) for v in next(linhas).split()], dtype=np.int64)

    u, tamanho = ler()
    v = np.random.default_rng(75).uniform(-0.5, 0.5, (512, 32)).astype(np.float32)
    v[1::4] = v[::4]
    x = np.rint(v.astype(np.float64) * 65536).astype(np.int64)
    y = referencia(x)
    assert len(np.unique(y, axis=0)) == u
    if lib is not None:
        sys.path.insert(0, str(PESOS.parents[2] / "src"))
        from axia_v5_runtime import AxiaQ16V5
        modelo = AxiaQ16V5(dll_path=Path(lib).resolve(), auto_build=False)
        np.testing.assert_array_equal(modelo.encode_static(v), y)
        print("Kernel C v5 e NumPy coincidem")
    for nome, matriz in [("entrada", x), ("R8", y), ("restaurada", y)]:
        np.testing.assert_array_equal(np.stack([ler() for _ in matriz]), matriz, err_msg=nome)
        print(nome, matriz.size, "OK")
    for seed in (2026, 42, 75):
        perguntas = np.random.default_rng(seed).integers(0, len(x), 64)
        soma = 0
        for i in perguntas:
            np.testing.assert_array_equal(ler(), x[i])
            np.testing.assert_array_equal(ler(), y[i])
            distancia = np.abs(y-y[i]).sum(axis=1)
            ids = np.lexsort((np.arange(len(y)), distancia))[:10]
            np.testing.assert_array_equal(ler(), ids)
            soma += sum((j+1)*int(v) for j, v in enumerate(ids))
        print("semente", seed, "640 IDs OK, controle", soma)
    assert next(linhas, None) is None
    print("linhas distintas", u, "bytes", tamanho)


if __name__ == "__main__":
    conferir(Path(sys.argv[1]).resolve(), *sys.argv[2:])
