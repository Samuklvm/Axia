"""Compara o Core com distâncias L1 exatas. Uso: python -B diferencial.py CAMINHO_AXIA"""
import argparse
from collections import OrderedDict
from itertools import islice
from pathlib import Path
from random import Random
from struct import Struct
import subprocess
import tempfile


LO, HI = -(2**31), 2**31 - 1
LOTES = (15, 16, 64)
VETOR = Struct("<32i")


def casos():
    rng = Random(105)
    # Cada bit das máscaras corresponde a uma linha da amostra 1, 2, 4, ...
    mascaras = [1, 2, 4, 8, 16, 32, 3, 5, 6, 7, 9, 10, 11, 12, 13, 14]
    pares = []
    for i in range(64):
        linha = []
        for m in mascaras:
            bit = (i & m).bit_count() % 2
            linha.extend([1024 * bit, 2048 * (1 - bit)])
        pares.append(linha)
    # As pontas têm consultas distintas, mas só quatro somas por par.
    qs = []
    for i in range(64):
        if i < 16 or i >= 56:
            q = []
            for j in range(16):
                q.extend([i + 1, 2048 - (256 + 64 * (i % 4) + j) + i + 1])
        else:
            q = [rng.randint(-1024, 3072) for _ in range(32)]
        qs.append(q)
    qs[16:20] = [[LO] * 32, [HI] * 32, [512, 1024] * 16, pares[-1]]
    yield "adjacentes", pares, qs
    yield "separados", [x[::2] + x[1::2] for x in pares], qs
    for nome in ("ambiguos", "inversao", "terceiro", "constantes"):
        base = [x.copy() for x in pares]
        if nome == "ambiguos":
            # Mesma amostra para dois pares, partições distintas na última linha.
            for x in base[:-1]:
                x[-2:] = x[:2]
            base[-1][-2:] = [0, 2048]
        elif nome == "inversao":
            base[-1][1] = 2048 - base[-1][1]
        elif nome == "terceiro":
            base[-1][-1] = 1023
        else:
            for x in base:
                x[12:16] = [LO, HI, 0, -1]
        yield nome, base, qs
    largos = [[LO if x == 0 else HI for x in linha] for linha in pares]
    yield "pares_i32", largos, qs
    yield "soma_i64", [[LO] * 32, [HI] * 32, [LO] * 32], qs
    yield "empates", [pares[0]] * 4, qs
    yield "livres", [[rng.randint(LO, HI) for _ in range(32)] for _ in range(65)], qs


def mapa(base):
    classes = {}
    simples = []
    limites = []
    for j, col in enumerate(zip(*base)):
        limites.append((min(col), max(col)))
        distintos = len(set(col))
        if distintos == 2:
            lado = tuple(v == col[0] for v in col)
            classes.setdefault(lado, []).append(j)
        elif distintos > 2:
            simples.append(j)
    grupos = [g for g in classes.values() if len(g) > 1]
    simples.extend(g[0] for g in classes.values() if len(g) == 1)
    simples.sort()

    def projetar(v):
        p = [max(a, min(b, x)) for x, (a, b) in zip(v, limites)]
        somas = [sum(abs(p[j] - base[0][j]) for j in g) for g in grupos]
        return tuple(somas + [p[j] for j in simples])

    return projetar, (len(grupos) + len(simples), len(grupos), sum(map(len, grupos)))


def cache(chaves):
    """Quatro entradas e retorno protegido, do primeiro ao último lote."""
    fila, vistas, expulsa = OrderedDict(), set(), None
    for n in LOTES:
        faltas = trocas = desvios = 0
        for chave in chaves[:n]:
            if chave in fila:
                fila.move_to_end(chave)
            else:
                faltas += 1
                if len(fila) == 4:
                    trocas += 1
                    desvio = chave == expulsa and len(vistas) == 4
                    expulsa, _ = fila.popitem(last=desvio)
                    if desvio:
                        desvios += 1
                        vistas.clear()
                fila[chave] = None
            if len(vistas) < 4:
                vistas.add(chave)
        yield len(fila), n - faltas, faltas, trocas, desvios


AXIA = """
fn ler(dados: Texto, inicio: Inteiro, n: Inteiro) -> Lista[Lista[Inteiro]] {
    let vs: Lista[Lista[Inteiro]] = [];
    para i em intervalo(inicio,inicio+n) {
        let v: Lista[Inteiro] = [];
        para j em intervalo(0,32) {
            let p = i*128+j*4;
            mut x = codigo_caractere(dados,p)+256*codigo_caractere(dados,p+1)
                +65536*codigo_caractere(dados,p+2)+16777216*codigo_caractere(dados,p+3);
            se x>=2147483648 { x = x-4294967296; }
            lista_adicionar(v,x);
        }
        lista_adicionar(vs,v);
    }
    retorne vs;
}

fn emitir(v: Lista[Inteiro]) {
    mut linha = texto(lista_tamanho(v));
    mut pos = 0;
    para x em v {
        linha = linha+" "+texto(x);
        pos = pos+1;
        se pos%64==0 { imprimir(linha); linha = ""; }
    }
    se linha!="" { imprimir(linha); }
}

fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let dados = sistema.ler_texto("vetores.bin");
    mut pos = 0;
    para n em @BASES@ {
        let base = ler(dados,pos,n);
        let p = c.preparar_indice_l1(base);
        pos = pos+n;
        let qs = ler(dados,pos,64);
        para k em [1,n] {
            let plano = preparar_plano_l1(p,qs,k,3);
            let a = preparar_assinaturas_l1(plano);
            let area = intervalo(0,trabalho_l1(k));
            se k==1 {
                para v em base { emitir(coordenadas_l1(v,a)); }
                para q em qs { emitir(coordenadas_l1(q,a)); }
            }
            para m em @LOTES@ {
                let h = preparar_seletor_l1(plano);
                let lote = ler(dados,pos,m);
                let ids = intervalo(0,m*k);
                let outros = intervalo(0,m*k);
                let r = topk_l1_lote_em(lote,a,k,ids,area);
                let s = topk_l1_lote_em(lote,h,k,outros,area);
                let perfil = perfil_assinaturas_l1(a);
                afirmar(lista_obter(perfil,6)==r && lista_obter(perfil_seletor_l1(h),4)==s,"buscas");
                emitir(perfil);
                emitir(ids);
                emitir(outros);
            }
        }
        pos = pos+64;
    }
    afirmar(tamanho_texto(dados)==pos*128,"tamanho");
}
"""


def executar(axia, testes):
    with tempfile.TemporaryDirectory(prefix="axia-105-") as pasta:
        tmp = Path(pasta)
        with (tmp / "vetores.bin").open("wb") as arq:
            for _, base, qs in testes:
                for v in base + qs:
                    arq.write(VETOR.pack(*v))
        tamanhos = [len(base) for _, base, _ in testes]
        fonte = AXIA.replace("@BASES@", str(tamanhos)).replace("@LOTES@", str(list(LOTES)))
        (tmp / "teste.ax").write_text(fonte, encoding="ascii")
        exe = tmp / ("teste.exe" if axia.suffix.lower() == ".exe" else "teste")
        subprocess.run([axia, "build", "teste.ax", "-o", exe.name], cwd=tmp, check=True, timeout=30)
        return subprocess.check_output([exe], cwd=tmp, timeout=30)


def conferir(saida, testes):
    dados = iter(map(int, saida.split()))
    ids = coordenadas = perfis = 0
    for nome, base, qs in testes:
        projetar, info = mapa(base)
        chaves = list(map(projetar, qs))
        ordens = []
        for q in qs:
            d = [sum(abs(x - y) for x, y in zip(v, q)) for v in base]
            ordens.append(sorted(range(len(base)), key=lambda i: (d[i], i)))

        def verificar(rotulo, esperado):
            if next(dados, None) != len(esperado):
                raise ValueError(f"{nome} {rotulo} com tamanho incorreto")
            for j, (x, y) in enumerate(zip(islice(dados, len(esperado)), esperado, strict=True)):
                if x != y:
                    raise ValueError(f"{nome} {rotulo}[{j}] = {x}, esperado {y}")

        for i, v in enumerate(base + qs):
            verificar(f"coordenadas {i}", projetar(v))
            coordenadas += 1
        for k in (1, len(base)):
            for m, contagem in zip(LOTES, cache(chaves), strict=True):
                lote = f"k={k}, lote={m}"
                verificar(f"perfil {lote}", (1488 + 32*k, *info, *contagem))
                perfis += 1
                esperado = [i for ordem in ordens[:m] for i in ordem[:k]]
                for nome_via in ("AssinaturasL1", "SeletorL1"):
                    verificar(f"{nome_via} {lote}", esperado)
                    ids += len(esperado)
    if next(dados, None) is not None:
        raise ValueError("Sobra após o último lote")
    print(f"AXIA-OK | {len(testes)} bases | {coordenadas} projeções | {perfis} perfis | {ids} IDs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", type=Path)
    args = parser.parse_args()
    testes = list(casos())
    conferir(executar(args.axia.resolve(), testes), testes)
