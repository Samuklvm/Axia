"""Verifica a vida útil do temporário de soma numa cópia instrumentada do Core."""
import argparse
from pathlib import Path
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory

AXIA = Path(__file__).resolve().parents[3] / "axia"
PROGRAMA = """
fn principais() {
    let minimo = f64_de_bits(1);
    let v = [minimo, minimo];
    let g = partes_soma_f64(v);
    para i em intervalo(0,32) {
        afirmar(bits_f64(soma_f64(v))==2,"resultado");
    }
    afirmar(lista_obter(g,0)==1 && lista_obter(g,1)==2,"lista preservada");
    imprimir("AXIA-OK");
}
"""


def trocar(s, a, b):
    if s.count(a) != 1:
        raise ValueError("Ponto de instrumentação alterado")
    return s.replace(a, b)


def verificar(ax):
    with TemporaryDirectory(prefix="arena109-") as pasta:
        tmp = Path(pasta)
        for padrao in ("*.ax", "rt/*.ax", "matematica/informacao.ax"):
            for origem in AXIA.glob(padrao):
                destino = tmp / origem.relative_to(AXIA)
                destino.parent.mkdir(parents=True, exist_ok=True)
                copyfile(origem, destino)
        p = tmp / "rt/soma_f64.ax"
        if p.read_bytes() not in ax.read_bytes():
            raise ValueError("Fonte de soma diferente da semente")
        texto = p.read_text(encoding="utf-8")
        marcador = "    let p = __partes_soma_f64(v);"
        # As chamadas pares precisam de uma página nova. A segunda chamada
        # em cada página deve iniciar exatamente onde começou a primeira.
        texto = trocar(texto, marcador, """    let antes = __cursor();
    let limite = __limite();
""" + marcador)
        libera = "    se __cursor()==p+600 { __avancar(p); }"
        texto = trocar(texto, libera, libera + """
    se __cursor()!=p { __sair(71); }
    se p==antes && limite==__limite() {
        __saida(1,__ptr("mesmo "));
        __alocar(limite-__cursor());
    } senao {
        __saida(1,__ptr("novo "));
    }
""")
        p.write_bytes(texto.encode())
        (tmp / "teste.ax").write_bytes(PROGRAMA.encode())
        compilador = tmp / ("teste-core" + ax.suffix)
        programa = tmp / ("teste" + ax.suffix)
        for c, src, dst in ((ax, "axia.ax", compilador), (compilador, "teste.ax", programa)):
            run([c, "build", src, "-o", dst], cwd=tmp, timeout=60, check=True)
        r = run([programa], check=True, cwd=tmp, timeout=15, capture_output=True)
        if r.stdout.split() != [b"mesmo", b"novo"] * 16 + [b"AXIA-OK"]:
            raise AssertionError((r.stdout, r.stderr))
    print("AXIA-OK | 16 reusos | 16 trocas de pagina | partes preservadas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", type=Path)
    verificar(parser.parse_args().axia.resolve())
