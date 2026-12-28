"""Recalcula os resumos e valida a contagem da bancada."""
from pathlib import Path
from statistics import median
import sys

PASTA = Path(__file__).resolve().parent
if not (PASTA/'blocos.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-095-blocos/src'))
from blocos import analisar, estado, exigir, conferir, conferir_poda, conferir_lotes, verificar as verificar_blocos

PADRAO = {
    'q16': [16448, 1039, 32768, 28578, 4190, 870868],
    'distintas': [16448, 1039, 32768, 28553, 4215, 854661],
    'ruido': [16448, 1039, 32768, 28543, 4225, 848575],
    'colisao': [16448, 3, 32768, 30271, 2497, 109540],
    'varios': [16448, 0, 0, 0, 0, 109540],
}


def verificar(txt, forcar=False):
    linhas = txt.splitlines()
    exigir(linhas.count('filtro_validacao OK | 3200 IDs por metodo e rodada') == 1, 'Validação de filtro')
    def dados(chave):
        return [r.split()[1:] for r in linhas if r.startswith(chave+' ') and r.split()[1]!='base']
    perfis = dados('filtro_perfil')
    exigir([[r[0], *map(int,r[1:])] for r in perfis] == [[n,*v] for n,v in PADRAO.items()], 'Perfis por filtro')
    amostras = dados('filtro_us')
    resumos = dados('filtro_resumo')
    exigir([r[0] for r in resumos] == list(PADRAO), 'Ordem dos resumos')
    exigir(all(len(r)==6 and r[0] in PADRAO for r in amostras), 'Séries de filtro')
    for nome, n, x, a, b, fator, *estados in resumos:
        rows = [list(map(int,r[1:])) for r in amostras if r[0]==nome]
        exigir(len(rows)==int(n) and len(rows) in (6,12), 'Quantidade de rodadas')
        for i,(vez,r,*t) in enumerate(rows):
            exigir((vez,r)==(i//6+1,i%6+1) and 0<=min(t)<=max(t)<=10**12, 'Sequência ou tempo inválido')
        series = list(zip(*rows))[2:]
        repetir = forcar or any(analisar(v[:6])[-1] for v in series)
        exigir(len(rows)==(12 if repetir else 6),'Decisão de repetição')
        exigir([median(v) for v in series]==list(map(float,(x,a,b))), 'Mediana de filtro')
        exigir(estados==[estado(v[:6],v[6:]) for v in series], 'Qualidade de filtro')
        if min(float(a),float(b))>0:
            exigir(abs(float(fator)-float(a)/float(b))<=0.000501, 'Fator de filtro')
        else:
            exigir(fator=='n/d','Fator sem resolução')
    return resumos


if __name__ == '__main__':
    for j, path in enumerate(sys.argv[1:]):
        print(verificar(Path(path).read_text(encoding='utf-8'), j==1))
