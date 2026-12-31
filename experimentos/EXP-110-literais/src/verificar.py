"""Confere literais e junção no Core nativo, com comparação anterior opcional."""
import argparse
from itertools import product
import os
from pathlib import Path
import subprocess
import tempfile


def literais():
    # Pares explícitos de fonte e conteúdo, incluindo todos os pares de escapes.
    mapa = {r"\n": "\n", r"\r": "\r", r"\t": "\t", r"\\": "\\", r'\"': '"'}
    yield "", ""
    for t in ("$abc", "sem escape", "ação", "e\u0301", "短文🌊", "a\0b", "a\nb", "a\r\nb"):
        yield t, t
    for esc, valor in mapa.items():
        for antes, depois in (("", ""), ("A", ""), ("", "Z"), ("ç", "♥")):
            yield antes + esc + depois, antes + valor + depois
    for a, b in product(mapa, repeat=2):
        yield a + b, mapa[a] + mapa[b]
        yield a + "\0X\n" + b, mapa[a] + "\0X\n" + mapa[b]
    for n in (3, 4, 5, 11, 12, 13, 64, 128, 256):
        yield r"\n" * n, "\n" * n
    yield r"\tmiolo" * 128, "\tmiolo" * 128


def invalidos():
    yield '"aberto', "2 texto aberto"
    yield '"a\nb\\n', "3 texto aberto"
    yield '"a\\"', "2 texto aberto"
    yield '"a\\', "2 escape invalido"
    yield '"a\\0"', "2 escape invalido"
    yield '"a\\\nb"', "2 escape invalido"
    yield '"a\\n\\t\\z"', "2 escape invalido"
    yield '"a\nb\\n\n\\z"', "4 escape invalido"
    yield '"a\\r\\n";\r\nlet b = "\\q"', "3 escape invalido"


API = r'''
fn principais() {
    let sem: Lista[Texto] = [];
    afirmar(JUNTAR([])=="" && JUNTAR(sem)=="","lista vazia");
    afirmar(JUNTAR([""])=="" && JUNTAR(["",""])=="","vazios");
    afirmar(JUNTAR(["único"])=="único","uma parte");
    let p = ["a","","🌊",caractere_codigo(0),"b"];
    let s = JUNTAR(p);
    afirmar(s=="a🌊"+caractere_codigo(0)+"b","texto binario");
    afirmar(lista_tamanho(p)==5 && lista_obter(p,2)=="🌊","preservar lista");
    lista_adicionar(p,"fim");
    afirmar(JUNTAR(p)==s+"fim" && tamanho_texto(s)==7,"resultado imutavel");
    para i em intervalo(0,257) { lista_adicionar(sem,caractere_codigo(i%256)); }
    let bytes = JUNTAR(sem);
    afirmar(tamanho_texto(bytes)==257,"tamanho");
    para i em intervalo(0,257) { afirmar(codigo_caractere(bytes,i)==i%256,"valor"); }
    imprimir("AXIA-OK");
}
'''


def processo(tmp, *args):
    r = subprocess.run(args, cwd=tmp, capture_output=True, timeout=60)
    return r.returncode, r.stdout, r.stderr


def compilar(tmp, axia, nome, fonte, esperado):
    (tmp / "teste.ax").write_bytes(fonte.encode("utf8"))
    exe = tmp / (nome + (".exe" if os.name == "nt" else ""))
    rc, out, err = processo(tmp, axia, "build", "teste.ax", "-o", exe.name)
    if rc or not exe.is_file():
        raise ValueError(f"{nome} compilação falhou {rc} {out!r} {err!r}")
    rc, out, err = processo(tmp, exe)
    if rc or out != esperado or err:
        raise ValueError(f"{nome} saída divergente {rc} {out[:160]!r} {err!r}")
    return exe.read_bytes()


def rejeitar(tmp, axia, fonte, trecho):
    (tmp / "erro.ax").write_bytes(fonte.encode("utf8"))
    r = processo(tmp, axia, "check", "erro.ax")
    if r[0] != 1 or trecho.encode() not in r[2]:
        raise ValueError(f"Diagnóstico incorreto para {fonte!r} com {axia.name} {r!r}")
    return r


def verificar(tmp, anterior, novo, comparar):
    amostras = list(literais())
    erros = list(invalidos())
    if (len(amostras), len(erros)) != (89, 9):
        raise ValueError("Cobertura de literais ou diagnósticos alterada")
    fonte = "\ufefffn principais() {\n" + "".join(f'imprimir("{s}");\n' for s, _ in amostras) + "}\n"
    esperado = "".join(v + "\n" for _, v in amostras).encode("utf8")
    b = compilar(tmp, novo, "depois", fonte, esperado)
    if anterior is not None:
        a = compilar(tmp, anterior, "antes", fonte, esperado)
        if comparar and a != b:
            raise ValueError("Binário do programa de literais mudou")
    for literal, mensagem in erros:
        fonte = "fn principais() {\nlet a = " + literal
        trecho = "erro.ax:" + mensagem
        atual = rejeitar(tmp, novo, fonte, trecho)
        if atual != (1, b"", ("Axia: " + trecho + "\n").encode()):
            raise ValueError(f"Diagnóstico inesperado para {literal!r} {atual!r}")
        if anterior is not None and rejeitar(tmp, anterior, fonte, trecho) != atual:
            raise ValueError(f"Diagnósticos divergentes para {literal!r}")
    api = []
    for nome in ("juntar_textos", "join_texts"):
        api.append(compilar(tmp, novo, nome, API.replace("JUNTAR", nome), b"AXIA-OK\n"))
        rejeitar(tmp, novo, f"fn main() {{ {nome}([1,2]); }}", "tipo esperado S")
        rejeitar(tmp, novo, f'fn main() {{ {nome}(["a"],""); }}', "tipo esperado S")
    if api[0] != api[1]:
        raise ValueError("Os aliases PT e EN emitiram binários diferentes")
    rejeitar(tmp, novo, "fn main() { __juntar_textos(0); }", "nome reservado ao runtime")
    sombra = 'fn join_texts(i: Inteiro) -> Inteiro { retorne i+1; } fn main() { print(join_texts(3)); }'
    compilar(tmp, novo, "sombra", sombra, b"4\n")
    print(f"AXIA-OK | {len(amostras)} literais | {len(erros)} diagnosticos"
          " | 5 rejeicoes | PT/EN | precedencia local")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("anterior", type=Path, nargs="?", help="semente anterior, opcional")
    cli.add_argument("novo", type=Path, help="compilador nativo a validar")
    cli.add_argument("--comparar-binarios", action="store_true",
                     help="exige os mesmos bytes do executável com os dois compiladores")
    args = cli.parse_args()
    if args.comparar_binarios and args.anterior is None:
        cli.error("--comparar-binarios exige os dois compiladores")
    anterior = args.anterior.resolve() if args.anterior is not None else None
    with tempfile.TemporaryDirectory(prefix="axia-110-") as pasta:
        verificar(Path(pasta), anterior, args.novo.resolve(), args.comparar_binarios)
