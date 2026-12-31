"""Confere a origem dos tokens e o custo lógico das duas colunas do compilador."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


EXT = ".exe" if os.name == "nt" else ""
ALVOS = ("linux-x64", "linux-arm64", "windows-x64", "windows-arm64")
# Ordem em que catalogar acrescenta módulos, com dois imports repetidos.
# Cada elemento não vazio de uma linha, separado por espaço, é um token.
FONTES = {
    "inicio.ax": [
        "importar p . a ;", "importar vazio ;", "importar p . b ;", "importar p . a ;",
        "fn principais ( ) {", 'imprimir ( embutir_ax ( "dados.ax" ) , a ( ) , b ( ) ) ;', "}",
    ],
    "p/a.ax": [
        "importar sub . c ;", "fn a ( ) -> Texto {",
        'retorne embutir_ax ( "dados.ax" ) ;', "}",
    ],
    "vazio.ax": [],
    "p/b.ax": ["importar sub . c ;", "", "fn b ( ) -> Texto { retorne c ( ) ; }"],
    "p/sub/c.ax": ["fn c ( ) -> Texto {", 'retorne embutir_ax ( "dados.ax" ) ;', "}"],
}


def exigir(condicao, contexto):
    if not condicao:
        raise ValueError(contexto)


def executar(pasta, *args):
    r = subprocess.run(args, cwd=pasta, capture_output=True, timeout=90)
    return r.returncode, r.stdout, r.stderr


def compilar(ax, fonte, exe, alvo=None):
    destino = ("--target", alvo) if alvo else ()
    rc, saida, erro = executar(fonte.parent, ax, "build", fonte.name, "-o", exe, *destino)
    exigir(rc == 0 and exe.is_file(), (fonte.name, rc, saida, erro))


def exemplo(pasta, ax, nome):
    exe = pasta / (nome + EXT)
    compilar(ax, pasta / "inicio.ax", exe)
    r = executar(pasta, exe)
    exigir(r == (0, b"raiz pacote subpasta\n", b""), r)
    return exe.read_bytes()


def comparar_imagens(pasta, base, ax):
    for alvo in ALVOS:
        a, b = pasta / f"a-{alvo}", pasta / f"b-{alvo}"
        compilar(base, pasta / "inicio.ax", a, alvo)
        compilar(ax, pasta / "inicio.ax", b, alvo)
        exigir(a.read_bytes() == b.read_bytes(), f"Executáveis distintos em {alvo}")
    print(f"AXIA-OK | {len(ALVOS)} imagens do exemplo identicas")


def preparar(pasta):
    (pasta / "p/sub").mkdir(parents=True)
    for nome, linhas in FONTES.items():
        fonte = "\n".join(linhas)
        if nome == "inicio.ax":
            fonte = "\ufeff" + fonte.replace("\n", "\r\n")
        (pasta / nome).write_bytes(fonte.encode("utf8"))
    for dir_, dado in (("", b"raiz"), ("p", b"pacote"), ("p/sub", b"subpasta")):
        (pasta / dir_ / "dados.ax").write_bytes(dado)


def rejeitar(pasta, ax, mensagem):
    r = executar(pasta, ax, "check", "erro.ax")
    esperado = (1, b"", f"Axia: {mensagem}\n".encode())
    exigir(r == esperado, (r, esperado))


def diagnosticos(pasta, ax):
    principal = pasta / "erro.ax"
    principal.write_bytes(b"importar p.mod;\nfn principais() {}")
    casos = (
        ("x", "1 esperado fn [ x ]"),
        ("fn f() {}\n;", "2 esperado fn [ ; ]"),
        ('fn f() { let x = "um\ndois"; let y = 5 }', "2 esperado ; [ } ]"),
        ('fn f() { let x = "um\ndois";\n bad(); }',
         "3 funcao desconhecida ou argumentos invalidos: bad() [ ; ]"),
        ("\n" * 65536 + "errado", "65537 esperado fn [ errado ]"),
        ('fn f() { let x = "\\x"; }', "1 escape invalido"),
    )
    for fonte, esperado in casos:
        (pasta / "p/mod.ax").write_bytes(fonte.encode())
        rejeitar(pasta, ax, "p/mod.ax:" + esperado)
    # O índice do último módulo excede 255, contando a biblioteca embutida.
    for i in range(254):
        (pasta / f"m{i}.ax").write_bytes(b"")
    ultimo = pasta / "m254.ax"
    ultimo.write_bytes(b"\nfalha")
    imports = "".join(f"importar m{i};\n" for i in range(255))
    principal.write_bytes((imports + "fn principais() {}").encode())
    rejeitar(pasta, ax, "m254.ax:2 esperado fn [ falha ]")
    ultimo.write_bytes(b"")
    r = executar(pasta, ax, "check", "erro.ax")
    exigir(r == (0, b"status: OK\n", b""), r)
    principal.write_bytes((imports + "importar extra;\nfn principais() {}").encode())
    rejeitar(pasta, ax, "erro.ax:257 muitos modulos [ fn ]")
    return len(casos) + 2


SONDA = """
    imprimir("TOTAL",lista_tamanho(ts(e,0)),lista_tamanho(ns(m,14)),lista_tamanho(ts(e,8)),arquivos_rt);
    para i em intervalo(ult(m,15),lista_tamanho(ts(e,0))) {
        imprimir(arquivo_token(e,m,i),linha_token(m,i));
    }
"""


def conferir_origens(pasta, ax, core):
    copia = pasta / "core"
    for padrao in ("*.ax", "rt/*.ax", "matematica/informacao.ax"):
        for p in core.glob(padrao):
            destino = copia / p.relative_to(core)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, destino)
    fonte = copia / "axia.ax"
    # A cópia usada para a sonda deve reproduzir o compilador sob teste.
    refeito = pasta / ("refeito" + EXT)
    compilar(ax, fonte, refeito)
    exigir(refeito.read_bytes() == ax.read_bytes(), "O compilador não corresponde à árvore atual")
    texto = fonte.read_text(encoding="utf8")
    antes = "    let origem_principal = lex("
    depois = '    token(e, m, origem_principal, 0, "<EOF>");'
    exigir(texto.count(antes) == texto.count(depois) == 1, "Rever pontos da sonda")
    texto = texto.replace(antes, "    let arquivos_rt = lista_tamanho(ts(e,8));\n" + antes)
    fonte.write_bytes(texto.replace(depois, depois + SONDA).encode())
    sonda = pasta / ("sonda" + EXT)
    compilar(ax, fonte, sonda)
    rc, saida, erro = executar(pasta, sonda, "check", "inicio.ax")
    exigir(rc == 0 and not erro, (rc, erro))
    linhas = saida.decode().splitlines()
    nome, t, origens, f, rt = linhas.pop(0).split()
    t, origens, f, rt = map(int, (t, origens, f, rt))
    exigir(nome == "TOTAL" and t == origens and f == rt + len(FONTES) and 0 < rt < f < t,
           (nome, t, origens, f, rt))
    esperado = [f"{arquivo} {i}" for arquivo, partes in FONTES.items()
                for i, linha in enumerate(partes, 1) for _ in linha.split()]
    esperado.append("inicio.ax 0")
    exigir(linhas == esperado + ["status: OK"], (linhas, esperado))
    exigir(100 * (t - f) >= 49 * (2 * t), "Economia lógica inferior a 49%")
    print(f"{len(esperado)} origens conferidas | T={t} F={f} | origem logica {16*t} -> {8*(t+f)} B")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("axia", type=Path)
    cli.add_argument("--core", type=Path, default=Path("axia"))
    cli.add_argument("--anterior", type=Path, help="Controle opcional com o Core 0.25")
    cli.add_argument("--comparar-binarios", action="store_true",
                     help="Só para isolar a mudança de origem, com biblioteca e gerador inalterados")
    args = cli.parse_args()
    if args.comparar_binarios and not args.anterior:
        cli.error("--comparar-binarios exige --anterior")
    ax = args.axia.resolve(strict=True)
    with TemporaryDirectory(prefix="axia115-") as tmp:
        pasta = Path(tmp)
        preparar(pasta)
        atual = exemplo(pasta, ax, "atual")
        conferidos = diagnosticos(pasta, ax)
        if args.anterior:
            base = args.anterior.resolve(strict=True)
            antigo = exemplo(pasta, base, "antigo")
            diagnosticos(pasta, base)
            if args.comparar_binarios:
                exigir(antigo == atual, "Executáveis distintos para o exemplo")
                comparar_imagens(pasta, base, ax)
        conferir_origens(pasta, ax, args.core.resolve(strict=True))
        print(f"AXIA-OK | {conferidos} diagnosticos | 256 modulos | imports e embutir_ax")


if __name__ == "__main__":
    main()
