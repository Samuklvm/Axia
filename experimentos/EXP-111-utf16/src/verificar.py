"""Testa caminhos nativos. Em Windows mede a reserva de uma cópia instrumentada."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


CASOS = {
    "ascii": "a" * 24,
    "cedilha": "ç" * 24,
    "cjk": "漢" * 24,
    "suplementar": "🧭" * 24,
    "misto": "ação 測試 🛰",
    "curto": "ç",
}
INVALIDOS = (b"\xff", b"\xe2\x82", b"\xed\xa0\x80", b"\xc0\xaf")
PROGRAMA = """
fn principais() {
    let dir = lista_obter(argumentos(),0);
    se dir=="erro" {
        let caminho = sistema.ler_texto("invalido.bin");
        afirmar(!sistema.arquivo_existe(caminho),"nome invalido existente");
        imprimir("OK");
        retorne;
    }
    let arq = dir+"/"+dir+".dat";
    afirmar(sistema.criar_diretorio(dir),"pasta");
    afirmar(sistema.criar_diretorio(dir),"pasta existente");
    afirmar(!sistema.arquivo_existe(arq),"intruso");
    afirmar(sistema.criar_dados(arq,dir),"criar");
    afirmar(!sistema.criar_dados(arq,"troca"),"exclusividade");
    afirmar(sistema.arquivo_existe(arq),"existencia");
    afirmar(sistema.ler_texto(arq)==dir,"ler");
    afirmar(!sistema.criar_diretorio(arq),"arquivo nao e pasta");
    afirmar(sistema.salvar_dados(arq,dir+"!"),"gravar");
    afirmar(sistema.ler_texto(arq)==dir+"!","reler");
    imprimir("OK");
}
"""

# A medição ocorre antes de qualquer alocação para emitir a linha do relatório.
SONDA = r"""
fn __alocar_caminho_teste(n: Inteiro) -> Inteiro {
    let w = __alocar(n);
    let reservado = __cursor()-w;
    __saida(1,__cat(__cat(__decimal(n),__ptr(" ")),__cat(__decimal(reservado),__ptr("\n"))));
    retorne w;
}
"""


def exigir(ok, msg):
    if not ok:
        raise AssertionError(msg)


def custo(nome, anterior):
    pedido = 2 * (len(nome.encode("utf-8")) + 1) if anterior else len(nome.encode("utf-16-le")) + 2
    return pedido, (pedido + 7) // 8 * 8


def compilar(ax, fonte, destino):
    subprocess.run([ax, "build", fonte.name, "-o", destino], cwd=fonte.parent, check=True, timeout=120)


def medir_compilador(ax, pasta, windows):
    raiz = next((p / "axia" for p in (*Path(__file__).resolve().parents, Path.cwd())
                 if (p / "axia/rt/windows.ax").is_file()), None)
    exigir(raiz is not None, "Árvore axia/rt ausente no repositório")
    copia = pasta / "core"
    for padrao in ("*.ax", "rt/*.ax", "matematica/informacao.ax"):
        for origem in raiz.glob(padrao):
            destino = copia / origem.relative_to(raiz)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origem, destino)
    arquivo = copia / "rt/windows.ax"
    if windows is None:
        # embutir_ax mantém os bytes do módulo Windows no compilador nativo.
        # Não atribuir uma medição da árvore nova a um executável anterior.
        exigir(arquivo.read_bytes() in ax.read_bytes(),
               "O runtime Windows embutido no compilador difere de axia/rt/windows.ax")
    texto = (windows or arquivo).read_text(encoding="utf-8")
    inicio = texto.index("fn __utf16(")
    fim = texto.index("\n}", inicio)
    corpo = texto[inicio:fim]
    exigir(corpo.count("__alocar(") == 1, "Revise o ponto de medição de __utf16")
    corpo = corpo.replace("__alocar(", "__alocar_caminho_teste(")
    arquivo.write_bytes((texto[:inicio] + corpo + texto[fim:] + SONDA).encode("utf-8"))
    medidor = pasta / "medidor.exe"
    compilar(ax, copia / "axia.ax", medidor)
    return medidor


def testar(ax, pasta, medir=False, anterior=False):
    pasta.mkdir()
    fonte = pasta / "teste ç漢🧭.ax"
    exe = pasta / "programa ç漢🧭.exe"
    fonte.write_bytes(PROGRAMA.encode("utf-8"))
    compilar(ax, fonte, exe)
    registros = []
    for grupo, nome in CASOS.items():
        arq = nome + "/" + nome + ".dat"
        saida = subprocess.check_output([exe, nome], cwd=pasta, timeout=15).splitlines()
        exigir(saida and saida.pop() == b"OK", f"Falha funcional em {grupo}")
        exigir((pasta / arq).read_bytes() == (nome + "!").encode("utf-8"), f"Conteúdo em {grupo}")
        caminhos = [nome] * 2 + [arq] * 8
        esperado = [custo(p, anterior) for p in caminhos] if medir else []
        lido = [tuple(map(int, linha.split())) for linha in saida]
        exigir(lido == esperado, f"{grupo} recebeu {lido}, esperado {esperado}")
        if medir:
            registros.extend(lido)
            antes = sum(custo(p, True)[1] for p in caminhos)
            atual = sum(reserva for pedido, reserva in lido)
            print(f"{grupo}  {antes} -> {atual} B  economia {100*(antes-atual)/antes:.2f}%")
    for dados in INVALIDOS:
        (pasta / "invalido.bin").write_bytes(dados)
        r = subprocess.run([exe, "erro"], cwd=pasta, capture_output=True, timeout=15)
        if os.name == "nt":
            exigir(r.returncode == 74, f"UTF-8 inválido {dados!r} retornou {r.returncode}")
        else:
            exigir(r.returncode == 0 and r.stdout.strip() == b"OK", "Caminho nativo de bytes")
    if medir:
        pedido, reservado = map(sum, zip(*registros))
        referencia = (9960, 10208) if anterior else (5316, 5536)
        exigir(len(registros) == 60 and (pedido, reservado) == referencia,
               f"Totais inesperados em {len(registros)} reservas, {pedido} e {reservado} B")
        print(f"{len(registros)} reservas, {pedido} B pedidos e {reservado} B na arena")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("axia", type=Path)
    cli.add_argument("--windows", type=Path, help="Substituir rt/windows.ax só na cópia de medição")
    cli.add_argument("--anterior", action="store_true", help="Esperar a reserva antiga na cópia")
    args = cli.parse_args()
    ax = args.axia.resolve(strict=True)
    with TemporaryDirectory(prefix="ensaio-", dir=Path(__file__).resolve().parent) as tmp:
        pasta = Path(tmp)
        testar(ax, pasta / "direto")
        print(f"{len(CASOS)} grupos e {len(INVALIDOS)} entradas inválidas no compilador informado")
        if os.name == "nt":
            medidor = medir_compilador(ax, pasta, args.windows)
            testar(medidor, pasta / "sonda", medir=True, anterior=args.anterior)
        else:
            print("Linux usa os bytes do caminho, sem reserva UTF-16.")


if __name__ == "__main__":
    main()
