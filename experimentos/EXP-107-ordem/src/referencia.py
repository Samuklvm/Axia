"""Confira o ranking L1 completo com Python. Uso: python -B referencia.py CAMINHO_AXIA"""
import argparse
from pathlib import Path
from random import Random
from struct import Struct
import subprocess
import tempfile


LO, HI = -(2**31), 2**31 - 1
VETOR = Struct("<32i")
TAMANHOS = (255, 256, 257, 512, 767, 768, 769, 1025)


def casos():
    rng = Random(107)
    for n in TAMANHOS:
        # Os extremos impõem ordens opostas e o ponto central produz empates.
        linha = [(i,) * 32 for i in range(n)]
        yield "rampa", linha, [linha[0], linha[-1], linha[n // 2], (-1,) * 32]

        # Linhas diferentes com a mesma norma, repetições intercaladas e via 0.
        pool = [tuple(rng.choice((-1, 1)) for _ in range(32)) for _ in range(n // 2)]
        base = [pool[i % len(pool)] for i in range(n)]
        rng.shuffle(base)
        yield "empates", base, [(0,) * 32, pool[0], pool[-1], (2,) * 32]

        # Para a origem LO, incluem 0, 2^32-2, 2^32-1, 2^32, 2^32+1
        # e a distância máxima 32*(2^32-1). A ordem deve usar todos os bits.
        minimo, maximo = (LO,) * 32, (HI,) * 32
        base = [minimo, maximo, (HI - 1,) + (LO,) * 31]
        base += [(HI, LO + d) + (LO,) * 30 for d in range(3)]
        base += [tuple(rng.randint(LO, HI) for _ in range(32)) for _ in range(n - 6)]
        if n % 2:
            base[-3:] = [minimo, maximo, base[3]]
        rng.shuffle(base)
        yield "largos", base, [minimo, maximo, (LO, HI) * 16, (0,) * 32]

    yield "um_grupo", [(HI,) * 32] * 257, [(x,) * 32 for x in (LO, HI, 0, 1)]


def gravar(arquivo, base, qs):
    # As consultas 0..2 formam o lote. A quarta testa o mesmo índice depois.
    n = len(base)
    with arquivo.open("wb") as f:
        f.write(Struct("<ii").pack(n, len(set(base))))
        for v in base + qs:
            f.write(VETOR.pack(*v))
        for q in qs:
            dist = [sum(abs(x - y) for x, y in zip(q, v)) for v in base]
            ordem = sorted(range(n), key=lambda i: (dist[i], i))
            f.write(Struct(f"<{n}i").pack(*ordem))


AXIA = """
fn i32(dados: Texto, pos: Inteiro) -> Inteiro {
    let p = 4*pos;
    mut x = codigo_caractere(dados,p)+256*codigo_caractere(dados,p+1)
        +65536*codigo_caractere(dados,p+2)+16777216*codigo_caractere(dados,p+3);
    se x>=2147483648 { x = x-4294967296; }
    retorne x;
}

fn vetor(dados: Texto, pos: Inteiro, n: Inteiro) -> Lista[Inteiro] {
    let v: Lista[Inteiro] = [];
    para i em intervalo(0,n) { lista_adicionar(v,i32(dados,pos+i)); }
    retorne v;
}

fn conferir(ids: Lista[Inteiro], inicio: Inteiro, ref: Lista[Inteiro], k: Inteiro, nome: Texto) {
    para i em intervalo(0,k) {
        se lista_obter(ids,inicio+i)!=lista_obter(ref,i) {
            imprimir(nome,k,i,lista_obter(ids,inicio+i),lista_obter(ref,i));
            afirmar(falso,"ordem L1 divergente");
        }
    }
}

fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);
    let dados = sistema.ler_texto("caso.bin");
    let n = i32(dados,0);
    let u = i32(dados,1);
    let fim = 2+32*(n+4);
    afirmar(tamanho_texto(dados)==4*(fim+4*n),"entrada");
    let base: Lista[Lista[Inteiro]] = [];
    let qs: Lista[Lista[Inteiro]] = [];
    let refs: Lista[Lista[Inteiro]] = [];
    para i em intervalo(0,n) { lista_adicionar(base,vetor(dados,2+32*i,32)); }
    para i em intervalo(0,4) {
        lista_adicionar(qs,vetor(dados,2+32*(n+i),32));
        lista_adicionar(refs,vetor(dados,fim+i*n,n));
    }
    let p = c.preparar_indice_l1(base);
    let via = plano_l1(p);
    afirmar((via==0 && u<n) || (via==1 && u==n),"via inicial");
    afirmar(unicos_indice_l1(p)==u && bytes_indice_l1(p)==24+16*n+128*u,"metadados");
    se n>=16384 {
        para i em intervalo(0,2) {
            let ids = c.topk_l1_preparado(lista_obter(qs,i),p,n);
            afirmar(lista_tamanho(ids)==n,"tamanho grande");
            conferir(ids,0,lista_obter(refs,i),n,"limite da amostra");
        }
        imprimir("AXIA-LIMITE",2*n);
        retorne;
    }
    let lote = [lista_obter(qs,0),lista_obter(qs,1),lista_obter(qs,2),lista_obter(qs,0)];
    let ids = intervalo(0,4*n);
    let area = intervalo(0,trabalho_l1(n));
    afirmar(topk_l1_lote_em(lote,p,n,ids,area)==3,"buscas do lote");
    para i em intervalo(0,4) {
        conferir(ids,i*n,lista_obter(refs,i%3),n,"lote");
    }
    mut total = 4*n;
    // Primeiras consultas completas, controles em outra consulta e nova ordem completa.
    para i em intervalo(0,4) {
        let q = lista_obter(qs,i);
        let ref = lista_obter(refs,i);
        mut ks = [n];
        se i==3 { ks = [7,n-1,n]; }
        para k em ks {
            let v = c.topk_l1_preparado(q,p,k);
            afirmar(lista_tamanho(v)==k,"tamanho preparado");
            conferir(v,0,ref,k,"preparado");
            para modo em [0,1] {
                let r = topk_l1_via(q,p,k,modo);
                let perfil = perfil_l1(q,p,k,modo);
                afirmar(lista_tamanho(r)==k && lista_tamanho(perfil)==k+3,"tamanhos");
                conferir(r,0,ref,k,"via");
                conferir(perfil,3,ref,k,"perfil");
                mut vetores = n;
                se modo==0 { vetores = u; }
                let podas = lista_obter(perfil,1);
                afirmar(lista_obter(perfil,0)==vetores && podas>=0 && podas<=vetores,"vetores");
                afirmar(k<n || podas==0,"poda indevida na ordem completa");
                afirmar(lista_obter(perfil,2)==32*vetores-16*podas,"coordenadas");
            }
            total = total+5*k;
        }
    }
    afirmar(plano_l1(p)==via && unicos_indice_l1(p)==u,"indice preservado");
    let rec = restaurar_indice_l1(p);
    afirmar(lista_tamanho(rec)==n,"restauracao");
    para i em intervalo(0,n) {
        let original = vetor(dados,2+32*i,32);
        afirmar(lista_obter(rec,i)==original && lista_obter(base,i)==original,"linha alterada");
    }
    imprimir("AXIA-OK",total);
}
"""


def executar(axia):
    total = bases = 0
    with tempfile.TemporaryDirectory(prefix="ordem-") as pasta:
        tmp = Path(pasta)
        exe = tmp / ("teste.exe" if axia.suffix.lower() == ".exe" else "teste")
        (tmp / "teste.ax").write_text(AXIA, encoding="ascii")
        subprocess.run([axia, "build", "teste.ax", "-o", exe.name], cwd=tmp, check=True, timeout=60)
        for nome, base, qs in casos():
            gravar(tmp / "caso.bin", base, qs)
            n = len(base)
            esperado = 4*n + 5*(4*n + 7 + n - 1)
            r = subprocess.run([exe], cwd=tmp, capture_output=True, timeout=60)
            if r.returncode or r.stdout.split() != [b"AXIA-OK", str(esperado).encode()]:
                raise RuntimeError(f"{nome}, n={n}, retorno={r.returncode}, {r.stdout!r} {r.stderr!r}")
            total += esperado
            bases += 1
        for n in (16384, 16385):
            linha = [(i,) * 32 for i in range(n)]
            gravar(tmp / "caso.bin", linha, [linha[0], linha[-1]] * 2)
            r = subprocess.run([exe], cwd=tmp, capture_output=True, timeout=60)
            if r.returncode or r.stdout.split() != [b"AXIA-LIMITE", str(2*n).encode()]:
                raise RuntimeError(f"limite, n={n}, retorno={r.returncode}, {r.stdout!r} {r.stderr!r}")
    print("AXIA-OK | 2 bases adicionais | 65538 IDs | n=16384,16385")
    print(f"AXIA-OK | {bases} bases | {total} IDs | 2 vias | k=7,n-1,n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", type=Path)
    executar(parser.parse_args().axia.resolve())
