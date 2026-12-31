"""Compara crescimento de listas no fim da arena com o algoritmo da 0.25."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import subprocess

AQUI = Path(__file__).resolve().parent
EXT = ".exe" if os.name == "nt" else ""
ANTIGA = """fn __adicionar(p: Inteiro, valor: Inteiro) -> Inteiro {
    let n: Inteiro = __ld(p);
    mut dados: Inteiro = __ld(p + 16);
    se n == __ld(p + 8) {
        let cap: Inteiro = 4 + n * 2;
        let novo: Inteiro = __alocar(cap * 8);
        se n > 0 { __copy(novo, dados, n * 8); }
        dados = novo;
        __st(p + 16, dados);
        __st(p + 8, cap);
    }
    __st(dados + n * 8, valor);
    __st(p, n + 1);
    retorne p;
}
"""
SONDA = """
fn __sonda_lista(p: Inteiro, modo: Inteiro) -> Inteiro {
    se modo==0 { retorne __cursor(); }
    se modo==1 { retorne __ld(p+16); }
    se modo==2 { retorne __ld(p+8); }
    se modo==3 { retorne __limite()-__cursor(); }
    se modo!=64 && modo!=56 { __sair(99); }
    // Deixar 32 bytes para os quatro primeiros dados, mais o restante.
    se __limite()-__cursor()<96 { __alocar(96); }
    __alocar(__limite()-__cursor()-32-modo);
    retorne 0;
}
"""
BUILTIN = """    se nome=="sonda_lista" && args=="Ii" {
        rt(e,m,"__sonda_lista");
        retorne "i";
    }
"""


def exigir(cond, msg):
    if not cond:
        raise AssertionError(msg)


def trocar(t, antiga, nova):
    exigir(t.count(antiga) == 1, "Rever ponto de instrumentacao")
    return t.replace(antiga, nova)


def copiar(core, destino):
    for padrao in ("*.ax", "rt/*.ax", "matematica/informacao.ax"):
        for p in core.glob(padrao):
            q = destino / p.relative_to(core)
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(p.read_bytes())


def gerar(ax, src, exe):
    r = subprocess.run([ax, "build", src, "-o", exe], capture_output=True,
                       cwd=src.parent, timeout=60)
    exigir(r.returncode == 0, (src, r.stdout, r.stderr))
    return exe


def rodar(exe, retorno=0):
    r = subprocess.run([exe], capture_output=True, cwd=exe.parent, timeout=15)
    exigir(r.returncode == retorno and not r.stderr, (exe, r.returncode, r.stdout, r.stderr))
    return r.stdout.decode("ascii").splitlines()


def custos(n, estender):
    cap = soma = trocas = copia = 0
    while cap < n:
        if not estender and cap:
            trocas += 1
            copia += cap * 8
        cap = 4 + 2 * cap
        soma += cap
    return [24 + 8 * (cap if estender else soma), trocas, copia]


def esperado(estender):
    muda = int(not estender)
    return [
        ["isolada", *custos(4092, estender)],
        ["intercaladas", *(2*x for x in custos(252, False))],
        ["retomada", 96 + 8 * (28 if muda else 16), muda],
        ["partes", 8 * (148 if muda else 76), muda],
        ["juncao", 8 * (10 if muda else 7), muda],
        ["l1", 64, 1],
        ["escapes", custos(257, estender)[0] + 272],
        ["borda", 64, muda, muda * (1048576 - 96)],
        ["borda", 56, 1, 1048576 - 96],
    ]


def conferir(ax, core, pasta, anterior=None):
    for tag, compilador in [("nova", ax), ("antiga", anterior)]:
        if compilador:
            exe = gerar(compilador, AQUI / "listas.ax", pasta / (tag + EXT))
            exigir(rodar(exe) == ["AXIA-OK"], tag)
    copia = pasta / "core"
    copiar(core, copia)
    base = copia / "rt/base.ax"
    corpo = base.read_text(encoding="utf8")
    exigir(base.read_bytes() in ax.read_bytes(), "Runtime embutido difere da fonte nova")
    inicio = corpo.index("fn __adicionar(")
    fim = corpo.index("\n}", inicio) + 3
    controle = corpo[:inicio] + ANTIGA + corpo[fim:]
    if anterior:
        exigir(controle.encode() in anterior.read_bytes(), "Runtime antigo difere da referencia")
    exp = copia / "expressoes.ax"
    marca = '    se nome == "lista_tamanho" && tamanho_texto(args) == 1 {'
    exp.write_bytes(trocar(exp.read_text(encoding="utf8"), marca, BUILTIN + marca).encode())
    for tag, runtime, estender in [("a", controle, False), ("b", corpo, True)]:
        base.write_bytes((runtime + SONDA).encode())
        medidor = gerar(ax, copia / "axia.ax", pasta / ("medidor" + tag + EXT))
        exe = gerar(medidor, AQUI / "reserva.ax", pasta / ("teste" + tag + EXT))
        linhas = rodar(exe)
        referencia = [" ".join(map(str, linha)) for linha in esperado(estender)]
        exigir(linhas == referencia, (tag, linhas, referencia))
        print(tag, "|", " | ".join(linhas))

    # Diminuir os dois limites de 1 GiB para 224 bytes somente na copia.
    # O crescimento de 12 para 28 cabe exatamente. O de 28 para 60 deve
    # falhar mesmo com espaco livre na arena e o bloco ainda no fim.
    exigir(corpo.count("1073741824") == 2, "Rever os limites das reservas")
    base.write_bytes(corpo.replace("1073741824", "224").encode())
    reduzido = gerar(ax, copia / "axia.ax", pasta / ("reduzido" + EXT))
    for n, codigo in [(28, 0), (29, 70)]:
        fonte = pasta / "limite.ax"
        fonte.write_text(f"""fn principais() {{
    let v: Lista[Inteiro] = [];
    para i em intervalo(0,{n}) {{ lista_adicionar(v,i); }}
    afirmar(lista_tamanho(v)=={n},"tamanho");
}}
""", encoding="ascii")
        exe = gerar(reduzido, fonte, pasta / (f"limite{n}" + EXT))
        rodar(exe, codigo)
    print("AXIA-OK | 9 cenarios | 2 limites em escala")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", type=Path)
    parser.add_argument("--anterior", type=Path)
    parser.add_argument("--core", type=Path)
    op = parser.parse_args()
    core = op.core or next(p / "axia" for p in AQUI.parents if (p / "axia/rt/base.ax").is_file())
    with TemporaryDirectory(prefix="listas-") as d:
        conferir(op.axia.resolve(), core.resolve(), Path(d),
                 op.anterior.resolve() if op.anterior else None)
