"""Compara logsumexp e softmax com Decimal. Uso: python -B referencia.py AXIA

Erros absoluto e relativo são medidos contra a referência decimal. Distância
em ULP conta os passos entre os binary64 da resposta e da referência, com
os dois zeros na mesma posição. Acordo entre duas precisões decimais é um
controle de estabilidade, sem garantia de arredondamento correto.
"""
import argparse
from decimal import Decimal as D, localcontext
from math import inf, isfinite, nextafter
from pathlib import Path
from random import Random
from struct import Struct
from sys import float_info
import subprocess
import tempfile


F64, I64, U64, N = map(Struct, ("<d", "<q", "<Q", "<I"))
MAX, MIN, U = float_info.max, float_info.min, float.fromhex("0x1p-1074")
ULPS = 8
REL = D("2e-13")
ABS_LOG = D("2e-15")
NORMALIZACAO = D("2e-14")
CORTE = 2000


def casos():
    """Valores já quantizados em binary64, transmitidos por seus bits."""
    for i, x in enumerate((0.0, -0.0, U, -U, MIN, -MIN, 1.0, -1.0, MAX, -MAX)):
        yield f"unico{i}", (x,)
    for i, v in enumerate((
        (0.0, -0.0), (U, -U, MIN, -MIN), (1.0, 2.0, 3.0),
        (1000.0, 1001.0, 999.0), (-1000.0, -999.0, -1001.0),
        (1000.0, -1000.0, 0.0, 1000.0), (MAX, MAX, -MAX),
        (-MAX, -MAX, -MAX), (MAX, nextafter(MAX, 0.0), MAX),
        (-MAX, nextafter(-MAX, 0.0)), (0.0, -MAX, -1000.0, -2001.0),
        (1e16, 1e16 - 2.0, 1e16 - 4.0), (-1e16, -1e16 + 2.0),
        (0.0, -37.0, -37.0, -37.0), (0.0,) + (-40.0,) * 256,
        (-1000.0,) * 127, (1000.0,) * 64 + (999.5,) * 64,
        (1.0, nextafter(1.0, 0.0), nextafter(1.0, inf)),
    )):
        yield f"perfil{i}", v
    # Quatro parcelas que isoladamente arredondam para zero somam um
    # subnormal representável na saída logarítmica.
    yield "cauda_acumulada746", (0.0,) + (-746.0,) * 4
    # A contribuição de cada cauda deve ser observável até o subnormal.
    for d in (1e-12, 0.25, 1, 10, 30, 36, 37, 50, 100, 500, 700,
              708, 709, 710, 720, 740, 744, 745, 746, 750, 1000, 2000, 2001):
        yield f"cauda{d}", (0.0, -float(d))
    # O máximo cancela quase todo o logaritmo da soma das exponenciais.
    with localcontext() as c:
        c.prec = 90
        for n in (2, 3, 7, 16, 31):
            x = -float(D(n).ln())
            for i, valor in enumerate((nextafter(x, -inf), x, nextafter(x, inf))):
                yield f"cancelamento{n}_{i}", (valor,) * n
        for d in (1, 4, 10, 20, 35, 50):
            x = -float((1 + D(-d).exp()).ln())
            yield f"cancelamento_cauda{d}", (x, x-d)
    # Depois da primeira correção, expandir sem mudar os casos anteriores.
    gerador = Random(11401)
    with localcontext() as c:
        c.prec = 105
        for i in range(32):
            caudas = tuple(-gerador.uniform(0.01, 38.0) for _ in range(1 + i % 9))
            desloc = -float((1 + sum(D.from_float(d).exp() for d in caudas)).ln())
            for j, x in enumerate((nextafter(desloc, -inf), desloc, nextafter(desloc, inf))):
                v = (x,) + tuple(x + d for d in caudas)
                yield f"cancelamento_var{i}_{j}", v
                yield f"cancelamento_inverso{i}_{j}", v[::-1]
    for n in (2, 4, 16, 64, 128):
        yield f"caudas_subnormais{n}", (0.0,) + (-746.0,) * n
    for n in (4, 8, 32, 64, 256):
        yield f"cancelamento_subnormal{n}", (-U,) + (-746.0,) * n
    rng = Random(114)
    for i in range(36):
        v = tuple(rng.uniform(-1, 1) * (1, 30, 360, 1000)[i % 4]
                  for _ in range(rng.randrange(2, 17)))
        yield f"aleatorio{i}", v
        yield f"inverso{i}", v[::-1]


def referencia(v, precisao):
    with localcontext() as c:
        c.prec = precisao
        xs = tuple(map(D.from_float, v))
        m = max(xs)
        # A massa descartada é < n*exp(-2000). O denominador é >= 1,
        # logo a mesma cota vale para o erro absoluto em log e por peso.
        ds = [x - m for x in xs]
        pesos = [d.exp() if d >= -CORTE else D(0) for d in ds]
        i = xs.index(m)
        resto = sum(pesos[:i] + pesos[i+1:], D(0))
        total = 1 + resto
        # Preservar log(1+r) quando 1+r normalmente arredondaria para 1.
        if resto and resto < 1:
            c.prec = precisao - resto.adjusted()
        log = (1 + resto).ln()
        c.prec = precisao
        probs = tuple(p / total for p in pesos)
        # Quando o máximo tem 309 dígitos, a soma final a 140 dígitos
        # deformaria até o inteiro da entrada. Preservar o termo principal
        # e casas suficientes para a correção logarítmica.
        c.prec = max(precisao, len(m.as_tuple().digits), precisao + m.adjusted() - log.adjusted())
        return (m + log if log else m, *probs), sum(d < -CORTE for d in ds)


def oraculo(v):
    a, _ = referencia(v, 80)
    b, cortes = referencia(v, 140)
    if tuple(map(float, a)) != tuple(map(float, b)):
        raise ArithmeticError(f"Referência instável em {v}")
    if any(not valor.is_finite() for valor in b):
        raise ArithmeticError("Referência não finita")
    with localcontext() as c:
        c.prec = 140
        if abs(sum(b[1:]) - 1) > D("1e-130"):
            raise ArithmeticError("Falha na normalização decimal")
    return b, cortes


def indice(x):
    b, = I64.unpack(F64.pack(x))
    return b if b >= 0 else -(b + 2**63)


class Erros:
    def __init__(self, nome):
        self.nome = nome
        self.n = self.iguais = self.perdidos = self.subnormais = 0
        self.sem_relativo = self.alertas = 0
        self.piores = {}

    def registrar(self, chave, valor, caso):
        if chave not in self.piores or valor > self.piores[chave][0]:
            self.piores[chave] = (valor, caso)

    def medir(self, caso, obtido, esperado, cancelamento=False):
        self.n += 1
        alvo = float(esperado)
        if not isfinite(obtido):
            raise AssertionError(f"{caso} {self.nome} não finito")
        if self.nome == "softmax" and not 0 <= obtido <= 1:
            raise AssertionError(f"{caso} probabilidade inválida {obtido!r}")
        ulps = abs(indice(alvo) - indice(obtido))
        absoluto = abs(D.from_float(obtido) - esperado)
        self.iguais += ulps == 0
        if obtido == 0 and alvo != 0:
            self.perdidos += 1
            print(f"PERDA {self.nome} {caso} esperado {alvo!r} ULP {ulps}")
        self.subnormais += 0 < abs(alvo) < MIN
        self.registrar("ULP", ulps, caso)
        self.registrar("absoluto", absoluto, caso)
        aceito = ulps <= ULPS
        if alvo != 0:
            relativo = absoluto / abs(esperado)
            self.registrar("relativo", relativo, caso)
            if abs(alvo) >= MIN:
                self.registrar("relativo_normal", relativo, caso)
            if self.nome == "softmax":
                aceito |= relativo <= REL
        else:
            self.sem_relativo += 1
        if self.nome == "logsumexp":
            aceito |= absoluto <= ABS_LOG
        if cancelamento:
            self.registrar("absoluto_cancelamento", absoluto, caso)
        if abs(alvo) < MIN or abs(obtido) < MIN:
            aceito = ulps == 0
        if not aceito or (alvo < 0 < obtido) or (obtido < 0 < alvo):
            if self.alertas < 6:
                print(f"DESVIO {self.nome} {caso} {obtido!r} esperado {alvo!r} "
                      f"erro {absoluto:.5E} ULP {ulps}")
            self.alertas += 1

    def relatar(self):
        print(f"{self.nome} | {self.n} resultados | {self.iguais} a 0 ULP "
              f"| {self.subnormais} alvos subnormais | {self.perdidos} perdas para zero "
              f"| {self.sem_relativo} alvos nulos sem erro relativo | {self.alertas} desvios")
        for nome, (valor, caso) in self.piores.items():
            texto = str(valor) if isinstance(valor, int) else f"{valor:.8E}"
            print(f"  max {nome} {texto} em {caso}")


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
    enquanto p<tamanho_texto(d) {
        let n = ler32(d,p);
        p = p+4;
        let v: Lista[Real] = [];
        para i em intervalo(0,n) {
            lista_adicionar(v,f64_de_bits(ler64(d,p+8*i)));
        }
        se lista_tamanho(args)>0 {
            se lista_obter(args,0)=="softmax" {
                imprimir(lista_tamanho(softmax_f64(v)));
            } senao {
                imprimir(bits_f64(logsumexp_f64(v)));
            }
            retorne;
        }
        let log = bits_f64(logsumexp_f64(v));
        let probs = softmax_f64(v);
        afirmar(lista_tamanho(probs)==n,"tamanho de softmax");
        afirmar(bits_f64(soma_log_exp_f64(v))==log,"alias");
        imprimir(log);
        para i em intervalo(0,n) {
            afirmar(bits_f64(lista_obter(v,i))==ler64(d,p+8*i),"entrada alterada");
            imprimir(bits_f64(lista_obter(probs,i)));
        }
        p = p+8*n;
    }
}
"""


def rejeicoes(exe):
    erros = 0
    for b in (None, 0x7ff0000000000000, 0xfff0000000000000,
              0x7ff0000000000001, 0xfff8000000000000):
        if b is None:
            dados = N.pack(0)
            erro = b"Axia: lista vazia em softmax"
        else:
            dados = N.pack(3) + F64.pack(MAX) + U64.pack(b) + F64.pack(-MAX)
            erro = b"Axia: termo nao finito em softmax"
        (exe.parent / "casos.bin").write_bytes(dados)
        for modo in ("softmax", "logsumexp"):
            p = subprocess.run([exe, modo], cwd=exe.parent, capture_output=True, timeout=30)
            if (p.returncode, p.stdout.strip(), p.stderr.strip()) != (1, b"", erro):
                raise AssertionError(f"{modo} {b} {p.returncode} {p.stdout!r} {p.stderr!r}")
            erros += 1
    return erros


def executar(exe, testes):
    dados = b"".join(N.pack(len(v)) + b"".join(map(F64.pack, v)) for _, v in testes)
    (exe.parent / "casos.bin").write_bytes(dados)
    p = subprocess.run([exe], cwd=exe.parent, capture_output=True, timeout=30)
    if p.returncode or p.stderr:
        raise RuntimeError(f"Axia {p.returncode} {p.stderr!r} {p.stdout[-150:]!r}")
    linhas = p.stdout.splitlines()
    if len(linhas) != sum(1 + len(v) for _, v in testes):
        raise AssertionError(f"Quantidade de resultados inesperada {len(linhas)}")
    return (F64.unpack(I64.pack(int(x)))[0] for x in linhas)


def conferir(exe=None):
    testes = list(casos())
    saidas = executar(exe, testes) if exe else None
    log, probs = Erros("logsumexp"), Erros("softmax")
    cortes = termos = fora = 0
    for nome, v in testes:
        alvo, descartes = oraculo(v)
        termos += len(v)
        cortes += descartes
        if saidas is None:
            continue
        log.medir(nome, next(saidas), alvo[0], nome.startswith("cancelamento"))
        probabilidades = []
        for j, ref in enumerate(alvo[1:]):
            valor = next(saidas)
            probs.medir(f"{nome}[{j}]", valor, ref)
            probabilidades.append(D.from_float(valor))
        # Um binary64 em [0,1] exige até 1.074 casas decimais. Medir
        # também a massa abaixo da resolução de uma soma feita em f64.
        with localcontext() as c:
            c.prec = 1100
            erro = abs(sum(probabilidades) - 1)
        probs.registrar("normalizacao", erro, nome)
        fora += erro > NORMALIZACAO
    print(f"{len(testes)} vetores | {termos} termos | {cortes} diferenças acima de "
          f"{CORTE} | Decimal 80 e 140")
    if not exe:
        print("PYTHON-OK | somente referências decimais")
        return
    print(f"Tolerâncias por valor | até {ULPS} ULP ou, em softmax, relativo <= {REL} "
          f"| log também aceita absoluto <= {ABS_LOG} "
          f"| normalização <= {NORMALIZACAO}")
    log.relatar()
    probs.relatar()
    erros = rejeicoes(exe)
    if log.alertas or probs.alertas or fora:
        raise AssertionError(f"{log.alertas + probs.alertas} desvios numéricos, "
                             f"{fora} somas fora da tolerância, {erros} rejeições corretas")
    print(f"AXIA-OK | {erros} rejeições | tolerâncias empíricas, sem garantia de arredondamento")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", nargs="?", type=Path)
    parser.add_argument("--somente-python", action="store_true")
    args = parser.parse_args()
    if args.somente_python:
        conferir()
    elif args.axia:
        with tempfile.TemporaryDirectory(prefix="axia114-") as d:
            tmp = Path(d)
            (tmp / "teste.ax").write_text(AXIA, encoding="ascii")
            exe = tmp / ("teste.exe" if args.axia.suffix.lower() == ".exe" else "teste")
            subprocess.run([args.axia.resolve(), "build", "teste.ax", "-o", exe.name],
                           cwd=tmp, check=True, timeout=30)
            conferir(exe)
    else:
        parser.error("Informe o compilador ou use --somente-python")
