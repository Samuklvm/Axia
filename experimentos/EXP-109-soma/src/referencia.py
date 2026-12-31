"""Oráculo da soma exata em f64. Uso: python -B referencia.py CAMINHO_AXIA"""
import argparse
from fractions import Fraction
from itertools import islice, permutations
from math import ldexp
from pathlib import Path
from random import Random
from struct import Struct
import subprocess
import tempfile


SINAL = 1 << 63
NORMAL = 1 << 52
INFINITO = 2047 << 52
MAXIMO = INFINITO - 1
F64, U64, I64 = Struct("<d"), Struct("<Q"), Struct("<q")
TAMANHO = Struct("<I")
# Sinal deslocado em 1, 71 dígitos, indicador de arredondamento finito, bits.
SAIDA = Struct("<I71IIq")
LOTE = 256


def bits(x):
    return U64.unpack(F64.pack(x))[0]


def unidades(b):
    """Decodificação inteira em múltiplos de 2^-1074, sem aritmética real."""
    expoente, fracao = divmod(b & (SINAL - 1), NORMAL)
    if expoente == 2047:
        raise ValueError("Termo não finito")
    n = (NORMAL + fracao) << (expoente - 1) if expoente else fracao
    return -n if b & SINAL else n


def referencia(termos):
    total = sum(map(unidades, termos))
    exato = sum((Fraction.from_float(F64.unpack(U64.pack(b))[0]) for b in termos),
                Fraction(0))
    if exato * (1 << 1074) != total or total.bit_length() > 71 * 30:
        raise AssertionError("Inconsistência entre o oráculo racional e o inteiro")
    sinal = (total > 0) - (total < 0)
    digitos = [(abs(total) >> (30 * j)) & ((1 << 30) - 1) for j in range(71)]
    try:
        # Uma única conversão da fração exata, incluindo empates e zero positivo.
        esperado = I64.unpack(F64.pack(float(exato)))[0]
    except OverflowError:
        esperado = None
    return SAIDA.pack(sinal + 1, *digitos, esperado is not None, esperado or 0), esperado


def casos():
    rng = Random(109)
    um = bits(1.0)
    meia = bits(2.0 ** -53)
    limite = bits(2.0 ** 970)
    yield ()
    yield (SINAL, SINAL)
    yield (0, SINAL, 0)
    for sinal in (0, SINAL):
        for termos in [
            (1,), (NORMAL - 1, 1), (NORMAL, SINAL | 1),
            (NORMAL, SINAL | (NORMAL - 1)), (MAXIMO, MAXIMO),
            (MAXIMO, limite, SINAL | 1), (MAXIMO, limite), (MAXIMO, limite, 1),
            (MAXIMO,) * 32, (MAXIMO,) * 32 + (SINAL | MAXIMO,) * 32 + (1,),
            (1,) * 1024, (um, meia, 1), (um, meia, SINAL | 1), (um + 1, meia),
        ]:
            yield tuple(x ^ sinal for x in termos)
    for termos in [(um, bits(2.0 ** 53), SINAL | bits(2.0 ** 53)),
                   (MAXIMO, MAXIMO, SINAL | MAXIMO, SINAL | MAXIMO, 1),
                   (NORMAL, SINAL | (NORMAL - 1), SINAL | 1, SINAL)]:
        yield from sorted(set(permutations(termos)))

    # Todos os expoentes finitos. A meia ULP é representável a partir de e=2.
    for e in range(2047):
        sinal = SINAL if e % 4 >= 2 else 0
        x = sinal | (e << 52) | (rng.getrandbits(51) << 1) | (e % 2)
        yield (x,)
        if e >= 2:
            metade = sinal | bits(ldexp(1.0, e - 1076))
            yield (x, metade)
            if e % 30 == 0:
                yield (x, metade, sinal | 1)
                yield (x, metade, (SINAL ^ sinal) | 1)
                # Empate com transporte da mantissa para o expoente seguinte.
                yield (sinal | (((e + 1) << 52) - 1), metade)

    for _ in range(256):
        v = [rng.randrange(INFINITO) | rng.choice((0, SINAL))
             for _ in range(rng.randrange(2, 33))]
        yield tuple(v)
        rng.shuffle(v)
        yield tuple(v)
        opostos = [b ^ SINAL for b in v] + v + [rng.choice((1, SINAL | 1))]
        rng.shuffle(opostos)
        yield tuple(opostos)


AXIA = """
fn ler32(d: Texto, p: Inteiro) -> Inteiro {
    retorne codigo_caractere(d,p)+256*codigo_caractere(d,p+1)
        +65536*codigo_caractere(d,p+2)+16777216*codigo_caractere(d,p+3);
}
fn ler64(d: Texto, p: Inteiro) -> Inteiro {
    mut alto = ler32(d,p+4);
    se alto>=2147483648 { alto = alto-4294967296; }
    retorne alto*4294967296+ler32(d,p);
}
fn principais() {
    let d = sistema.ler_texto("casos.bin");
    let args = argumentos();
    mut p = 0;
    mut feitos = 0;
    enquanto p<tamanho_texto(d) {
        let n = ler32(d,p);
        p = p+4;
        let v: Lista[Real] = [];
        para j em intervalo(0,n) {
            let b = ler64(d,p+8*j);
            lista_adicionar(v,f64_de_bits(b));
            afirmar(bits_f64(lista_obter(v,j))==b,"ida e volta dos bits");
        }
        p = p+8*n;
        se lista_tamanho(args)>0 {
            se lista_obter(args,0)=="soma" { imprimir(bits_f64(soma_f64(v))); }
            senao { imprimir(lista_tamanho(partes_soma_f64(v))); }
            retorne;
        }
        let a = partes_soma_f64(v);
        afirmar(lista_tamanho(a)==72,"tamanho das partes");
        para j em intervalo(0,72) {
            mut esperado = ler32(d,p+4*j);
            se j==0 { esperado = esperado-1; }
            se lista_obter(a,j)!=esperado {
                imprimir("partes",feitos,j,lista_obter(a,j),esperado);
                afirmar(falso,"parte divergente");
            }
        }
        se ler32(d,p+288)==1 {
            let obtido = bits_f64(soma_f64(v));
            let previsto = ler64(d,p+292);
            se obtido!=previsto {
                imprimir("soma",feitos,obtido,previsto);
                afirmar(falso,"arredondamento divergente");
            }
        }
        p = p+300;
        feitos = feitos+1;
    }
    afirmar(p==tamanho_texto(d),"tamanho dos dados");
    imprimir("AXIA-OK",feitos);
}
"""


def entrada(termos):
    return TAMANHO.pack(len(termos)) + b"".join(U64.pack(b) for b in termos)


def executar(exe, dados, pos, modo=None, erro=None):
    (exe.parent / "casos.bin").write_bytes(dados)
    proc = subprocess.run([exe, *([modo] if modo else [])], cwd=exe.parent,
                          capture_output=True, timeout=30)
    esperado = (1, b"", erro) if erro else (0, f"AXIA-OK {pos[1]}".encode(), b"")
    atual = proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    if atual != esperado:
        raise AssertionError(f"{pos} {modo}: {atual!r}, esperado {esperado!r}")


def conferir(exe=None):
    gerador = casos()
    n = termos = rejeicoes = 0
    excessos = []
    while lote := list(islice(gerador, LOTE)):
        dados = bytearray()
        for v in lote:
            saida, resultado = referencia(v)
            dados.extend(entrada(v))
            dados.extend(saida)
            termos += len(v)
            if resultado is None:
                excessos.append(v)
        if exe:
            executar(exe, dados, (n, len(lote)))
        n += len(lote)

    if exe:
        for i, v in enumerate(excessos):
            executar(exe, entrada(v), i, "soma", b"Axia: soma fora da faixa f64")
            rejeicoes += 1
        for b in (INFINITO, SINAL | INFINITO, INFINITO | 1, SINAL | INFINITO | (1 << 51)):
            for modo in ("soma", "partes"):
                executar(exe, entrada((MAXIMO, b, SINAL | MAXIMO)), hex(b), modo,
                         b"Axia: termo nao finito na soma f64")
                rejeicoes += 1
    print("AXIA-OK" if exe else "PYTHON-OK", f"| {n} totais exatos | {termos} termos",
          f"| {n-len(excessos)} somas finitas | {len(excessos)} excessos | {rejeicoes} rejeições testadas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", nargs="?", type=Path)
    parser.add_argument("--somente-python", action="store_true")
    args = parser.parse_args()
    if args.somente_python:
        conferir()
    elif args.axia:
        with tempfile.TemporaryDirectory(prefix="axia109-") as pasta:
            tmp = Path(pasta)
            (tmp / "teste.ax").write_text(AXIA, encoding="ascii")
            exe = tmp / ("teste.exe" if args.axia.suffix.lower() == ".exe" else "teste")
            subprocess.run([args.axia.resolve(), "build", "teste.ax", "-o", exe.name],
                           cwd=tmp, timeout=30, check=True)
            conferir(exe)
    else:
        parser.error("Informe o compilador ou use --somente-python")
