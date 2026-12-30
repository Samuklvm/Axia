"""EXP-108. Execute python -B referencia_filtro.py CAMINHO_AXIA."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


for raiz in (*Path(__file__).resolve().parents, Path.cwd()):
    pasta = raiz / "experimentos/EXP-096-filtro/src"
    if (pasta / "referencia.py").is_file():
        sys.path.insert(0, str(pasta))
        break
else:
    raise FileNotFoundError("Execute dentro do repositório da Axia com o EXP-096 disponível.")

from referencia import exigir, perfil, preparar


LO, HI = -(2**26), 2**26 - 1


def casos():
    # Um múltiplo exato e seus vizinhos expõem arredondamento do recíproco.
    # Duas linhas atingem cada ponta, para que a faixa não seja aparada.
    for p in (1, 3, 1039, 524287, 524288):
        topo = LO + 256 * p - 1
        base = [[LO] * 32, [LO, topo] * 16, [topo] * 32]
        for nivel in (1, 2, 63, 127, 128, 254, 255):
            for desvio in (-1, 0, 1):
                base.append([min(topo, LO + nivel * p + desvio)] * 32)
        yield f"passo_{p}", base, p

    # As oito primeiras linhas delimitam o interior. Um único eixo tardio
    # pode invalidar a inclusão, até na segunda metade da última linha.
    centro = [[(17 * i + 31 * j) % 517 - 258 for j in range(32)] for i in range(32)]
    centro[:4] = [[-258] * 32, [258] * 32, [-258, 258] * 16, [258, -258] * 16]
    esquerda = [LO] + centro[5][1:]
    direita = centro[6][:-1] + [HI]
    yield "interior", centro, 3
    yield "dois_extremos", centro + [esquerda, direita], 3
    yield "mesma_linha", centro + [[LO] + centro[7][1:-1] + [HI]], 3
    yield "empate_extremos", centro + [esquerda, direita, [LO, HI] * 16], 524288
    # Crescimento monotônico força a revisão da faixa e a retomada.
    yield "rampa", [[i * 500 + j for j in range(32)] for i in range(66)], 128

    # Cópias intercaladas antes da primeira ocorrência dos grupos seguintes.
    # Os extremos repetidos continuam contando apenas uma vez no aparo.
    intercalada = [v for i, linha in enumerate(centro) for v in (linha, centro[i // 3])]
    yield "expansao", [esquerda] * 3 + intercalada + [direita] * 3, 3
    # O colapso só ocorre acima de três quartos dos IDs originais.
    for n in (24, 25):
        yield f"colapso_{n}", [[0] * 32] * n + [[i * 256] * 32 for i in range(1, 33 - n)], 9 if n == 24 else 0
    yield "fora_i27", centro + [[HI + 1] * 32], 0


AXIA = """
fn ler(dados: Lista[Texto], inicio: Inteiro, n: Inteiro) -> Lista[Lista[Inteiro]] {
    let linhas: Lista[Lista[Inteiro]] = [];
    para i em intervalo(inicio,inicio+n) {
        let v: Lista[Inteiro] = [];
        para j em intervalo(0,32) { lista_adicionar(v,inteiro(lista_obter(dados,i*32+j))); }
        lista_adicionar(linhas,v);
    }
    retorne linhas;
}

fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let dados = dividir(sistema.ler_texto("dados.txt")," ");
    mut pos = 0;
    para n em @TAMANHOS@ {
        let base = ler(dados,pos,n);
        let qs = ler(dados,pos+n,8);
        pos = pos+n+8;
        let p = c.preparar_indice_l1(base);
        let f = preparar_filtro_l1(p);
        imprimir(bytes_filtro_l1(f));
        para k em [1,7,n] {
            let ids = intervalo(0,8*k);
            let buscas = topk_l1_lote_em(qs,f,k,ids,intervalo(0,trabalho_l1(k)));
            afirmar(buscas>0 && buscas<8,"consulta repetida");
            para i em intervalo(0,8) {
                let q = lista_obter(qs,i);
                let r = perfil_filtro_l1(q,f,k);
                let avulsa = topk_l1_filtrado(q,f,k);
                afirmar(lista_tamanho(r)==k+3 && lista_tamanho(avulsa)==k,"tamanho");
                para j em intervalo(0,k) {
                    let id = lista_obter(r,j+3);
                    afirmar(id==lista_obter(ids,i*k+j) && id==lista_obter(avulsa,j),"lote e avulsa");
                }
                mut linha = "";
                para x em r { linha = linha+" "+texto(x); }
                imprimir(linha);
            }
        }
        let restaurada = restaurar_indice_l1(p);
        para i em intervalo(0,n) {
            afirmar(lista_obter(base,i)==lista_obter(restaurada,i),"indice alterado");
        }
    }
}
"""


def testar(ax):
    tamanhos, vetores, esperado = [], [], []
    perfis = ids = cortes = 0
    for nome, base, passo in casos():
        n = len(base)
        indice = preparar(base)
        exigir(indice[1] == passo, f"Passo previsto para {nome}")
        qs = [base[0], base[0], base[-1], base[n // 2], [0] * 32,
              [LO] * 32, [HI] * 32, [LO - 1, HI + 1] * 16]
        tamanhos.append(n)
        vetores.extend(base + qs)
        esperado.append((f"{nome} bytes", [indice[0]]))
        for k in (1, 7, n):
            for i, q in enumerate(qs):
                r = perfil(base, indice, q, k)
                esperado.append((f"{nome} k={k} q={i}", r))
                perfis += 1
                ids += k
                cortes += r[2]

    with TemporaryDirectory() as tmp:
        pasta = Path(tmp)
        src, exe = pasta / "filtro.ax", pasta / "filtro.exe"
        src.write_text(AXIA.replace("@TAMANHOS@", str(tamanhos)), encoding="ascii")
        (pasta / "dados.txt").write_text(" ".join(str(x) for v in vetores for x in v), encoding="ascii")
        subprocess.run([ax, "build", src, "-o", exe], check=True, cwd=pasta, timeout=120)
        linhas = subprocess.check_output([exe], cwd=pasta, text=True, timeout=120).splitlines()
    exigir(len(linhas) == len(esperado), f"Saída com {len(linhas)} linhas, esperadas {len(esperado)}")
    for s, (caso, ref) in zip(linhas, esperado):
        obtido = list(map(int, s.split()))
        exigir(obtido == ref, f"{caso} recebeu {obtido}, esperado {ref}")
    print(len(tamanhos), "bases,", perfis, "perfis,", cortes, "cortes,", ids, "IDs por via")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("axia", type=Path)
    testar(cli.parse_args().axia.resolve())
