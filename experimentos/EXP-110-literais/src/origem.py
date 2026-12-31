"""Reconstrói a semente atual com a semente 0.24 e a junção de transição."""
import argparse
from pathlib import Path
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory

AXIA = Path(__file__).resolve().parents[3] / "axia"


def conferir(anterior, atual):
    with TemporaryDirectory(prefix="ponte-") as pasta:
        tmp = Path(pasta)
        copia = tmp / "fontes"
        for padrao in ("*.ax", "rt/*.ax", "matematica/informacao.ax"):
            for origem in AXIA.glob(padrao):
                destino = copia / origem.relative_to(AXIA)
                destino.parent.mkdir(parents=True, exist_ok=True)
                copyfile(origem, destino)
        leitura = copia / "leitura.ax"
        original = leitura.read_bytes()
        leitura.write_bytes(original + b"\n" + (AXIA / "origem/juncao.ax").read_bytes())
        ponte = tmp / ("ponte" + atual.suffix)
        saida = tmp / ("segunda" + atual.suffix)
        run([anterior, "build", "axia.ax", "-o", ponte], cwd=copia, check=True, timeout=90)
        leitura.write_bytes(original)
        run([ponte, "build", "axia.ax", "-o", saida], cwd=copia, check=True, timeout=90)
        if saida.read_bytes() != atual.read_bytes():
            raise AssertionError("A semente obtida com a ponte difere da distribuída")
    print("AXIA-OK | 0.24 -> ponte -> semente atual")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("anterior", type=Path)
    parser.add_argument("atual", type=Path)
    op = parser.parse_args()
    conferir(op.anterior.resolve(), op.atual.resolve())
