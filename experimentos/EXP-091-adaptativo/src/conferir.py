"""Oráculos independentes para levantamento i64 e leitura de microjoules."""
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory


def i64(n):
    return (n + 2**63) % 2**64 - 2**63


def referencia(v):
    # Recursão sobre os valores médios, com detalhes intercalados ao voltar.
    if len(v) < 2:
        return v
    a, b = v[::2], v[1::2]
    detalhes = [i64(y-x) for x, y in zip(a, b)]
    for i, d in enumerate(detalhes):
        metade = (abs(d)//2) * (-1 if d < 0 else 1)
        a[i] = i64(a[i] + metade)
    out = v[:]
    out[::2], out[1::2] = referencia(a), detalhes
    return out


def montar(ax, pasta, nome, codigo):
    fonte, exe = pasta/(nome+".ax"), pasta/(nome+".exe")
    fonte.write_text(codigo, encoding="ascii")
    subprocess.run([ax, "build", fonte, "-o", exe], check=True)
    return exe


def conferir(ax, pasta):
    rng = Random(91)
    teste = [[-(2**63), 0, 2**63-1], [2**63-1, -(2**63)], [0, -(2**63)]]
    teste += [[i64(rng.getrandbits(64)) for _ in range(n)]
              for n in (1, 2, 3, 5, 8, 13, 31, 32, 33, 64, 65, 127, 129, 257)]
    programa = """fn avaliar(v: Lista[Inteiro]) {
        levantar_em(v);
        para x em v { imprimir(x); }
        recompor_em(v);
        para x em v { imprimir(x); }
    }
    fn main() {
    """ + "".join(f"avaliar({v});\n" for v in teste) + "}"
    exe = montar(ax, pasta, "coeficientes", programa)
    valores = [int(x) for x in subprocess.check_output([exe], text=True).split()]
    esperado = [x for v in teste for x in referencia(v)+v]
    if esperado != valores:
        raise ValueError("Coeficientes ou inversão divergentes")
    print(len(esperado)//2, "coeficientes e originais OK")

    exe = montar(ax, pasta, "contador", """fn main() {
        imprimir(sistema.contador_uj(lista_obter(argumentos(),0)));
    }""")
    arquivo = pasta/"energia espaço.txt"
    casos = [(None,-1),(b"", -1),(b"0", 0),(b"123\n", 123),(b"000345\r\n", 345),
             (b"9"*40, -1),(b"-1", -1),(b"1 2", -1),(b"2.5", -1),(b"3\n7", -1),
             (b"9223372036854775807\r\n", 2**63-1),(b"9223372036854775808", -1),
             (b"\n", -1),(b"1\x00", -1),(b"2\r", -1)]
    for raw, valor in casos:
        if raw is not None:
            arquivo.write_bytes(raw)
        real = int(subprocess.check_output([exe, arquivo], text=True))
        if real != valor:
            raise ValueError((raw, valor, real))
    print(len(casos), "entradas sintéticas do contador OK")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        conferir(Path(sys.argv[1]).resolve(), Path(tmp))
