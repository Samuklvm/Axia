"""Confere as duas séries do lote, os controles, as repetições e os IDs."""
from pathlib import Path
from random import Random
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

PASTA = Path(__file__).resolve().parent
if not (PASTA/'conferir.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-092-medicoes/src'))
from conferir import analisar, estado, exigir


def conferir_lotes(txt, forcar=False):
    linhas = txt.splitlines()
    exigir(linhas.count('lote_l1_validacao OK | 640 IDs por metodo e rodada | alocacao interna do lote=0 bytes') == 1,
           'Validação do lote ausente')
    exigir(linhas.count('[lotes_l1] 64 consultas | k=10 | dados reutilizaveis em bytes, saida=5120 trabalho=720') == 1,
           'Tamanho de trabalho')
    def registros(prefixo):
        return [l.split()[1:] for l in linhas if l.startswith(prefixo+' ') and l.split()[1] != 'distintas']

    dados = [list(map(int, r)) for r in registros('lote_l1_us')]
    resumos = registros('lote_l1_resumo')
    exigir(len(resumos) == 2 and all(len(r) == 7 and r[0] in (64, 8) for r in dados), 'Grupos do lote')
    resposta = []
    for distintas, soma in [(64, 870868), (8, 876664)]:
        linhas_grupo = [r for r in dados if r[0] == distintas]
        exigir(len(linhas_grupo) in (6, 12), 'Quantidade de amostras do lote')
        for i, (_, vez, rodada, individual, lote, buscas, controle) in enumerate(linhas_grupo):
            exigir((vez, rodada, buscas, controle) == (1+i//6, 1+i%6, distintas, soma), 'Controle do lote')
            exigir(0 <= min(individual, lote) <= max(individual, lote) <= 10**12, 'Tempos do lote')
        a, b = [[r[j] for r in linhas_grupo] for j in (3,4)]
        repetir = forcar or any(analisar(v[:6])[-1] for v in (a,b))
        exigir(len(a) == (12 if repetir else 6), 'Decisão de repetição')
        situacao = [estado(v[:6], v[6:]) for v in (a,b)]
        resumo, = [r for r in resumos if r[0] == str(distintas)]
        exigir(int(resumo[1]) == len(a) and list(map(float,resumo[2:4])) == [median(a),median(b)]
               and resumo[5:] == situacao, 'Resumo do lote')
        if min(median(a),median(b)) > 0:
            exigir(abs(float(resumo[4])-median(a)/median(b)) <= 0.000501, 'Fator do lote')
        else:
            exigir(resumo[4] == 'n/d', 'Fator sem resolução')
        resposta.extend([*r,*situacao] for r in linhas_grupo)
    return resposta


def conferir_ids(ax):
    rng = Random(93)
    lo, hi = -(2**31), 2**31-1
    def vetor():
        return [rng.choice([lo, hi, rng.randint(lo,hi)]) for _ in range(32)]
    fonte = ['fn principais() {', 'let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);']
    esperado = []
    for n in [1, 32, 33, 68]:
        base = [[lo]*32]+[vetor() for _ in range(n-1)]
        if n in (32, 68):
            base[-1] = base[0]
        qs = [[hi]*32, base[0], base[-1]]+[vetor() for _ in range(9)]
        qs += qs[::-1]
        # Gerar uma saida plana. A referencia usa inteiros de precisao arbitraria.
        fonte += [f'let b{n}: Lista[Lista[Inteiro]] = {base};',
                  f'let q{n}: Lista[Lista[Inteiro]] = {qs};',
                  f'let p{n} = c.preparar_indice_l1(b{n});']
        for k in sorted({1,min(10,n),n}):
            ids = f'ids{n}_{k}'
            fonte += [f'let {ids} = intervalo(0,{len(qs)*k});',
                      f'topk_l1_lote_em(q{n},p{n},{k},{ids},intervalo(0,trabalho_l1({k})));',
                      f'para id em {ids} {{ imprimir(id); }}']
            for q in qs:
                distancias = [sum(abs(x-y) for x,y in zip(v,q)) for v in base]
                esperado.extend(sorted(range(n),key=distancias.__getitem__)[:k])
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        f, exe = d/'teste.ax', d/'teste.exe'
        f.write_text('\n'.join(fonte+['}']),encoding='ascii')
        subprocess.run([ax,'build',f,'-o',exe],check=True)
        observado = list(map(int,subprocess.check_output([exe],text=True).split()))
        exigir(observado == esperado, 'IDs diferentes da ordenação estável em Python')
    print(len(esperado), 'IDs conferidos com Python')


if __name__ == '__main__':
    conferir_ids(Path(sys.argv[1]).resolve())
    for i, path in enumerate(sys.argv[2:]):
        print(len(conferir_lotes(Path(path).read_text(encoding='utf-8'), i==1)), 'rodadas de lote conferidas')
