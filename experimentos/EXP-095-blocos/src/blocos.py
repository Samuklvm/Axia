"""Recalcula os resumos e valida a contagem da bancada."""
from pathlib import Path
from statistics import median
import sys

PASTA = Path(__file__).resolve().parent
if not (PASTA/'poda.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-094-poda/src'))
from poda import conferir_lotes, conferir_poda
from conferir import analisar, estado, exigir, conferir

PADRAO = {
    'agrupada': [1, 2064, 4096, 4032, 129024, 131072, 3601997],
    'intercalada': [2, 2064, 4096, 4032, 129024, 131072, 3556448],
    'q16': [0, 528, 0, 0, 0, 32768, 870868],
}


def verificar(txt, forcar=False):
    linhas = txt.splitlines()
    exigir(linhas.count('blocos_validacao OK | 1920 IDs por metodo e rodada') == 1, 'Validação de blocos')
    def dados(chave):
        return [r.split()[1:] for r in linhas if r.startswith(chave+' ') and r.split()[1]!='base']
    perfis = dados('bloco_perfil')
    exigir([[r[0], *map(int,r[1:])] for r in perfis] == [[n,*v] for n,v in PADRAO.items()], 'Perfis por bloco')
    amostras = dados('bloco_us')
    resumos = dados('bloco_resumo')
    exigir([r[0] for r in resumos] == list(PADRAO), 'Ordem dos resumos')
    exigir(all(len(r)==6 and r[0] in PADRAO for r in amostras), 'Séries de blocos')
    for nome, n, x, a, b, fator, *estados in resumos:
        rows = [list(map(int,r[1:])) for r in amostras if r[0]==nome]
        exigir(len(rows)==int(n) and len(rows) in (6,12), 'Quantidade de rodadas')
        for i,(vez,r,*t) in enumerate(rows):
            exigir((vez,r)==(i//6+1,i%6+1) and 0<=min(t)<=max(t)<=10**12, 'Sequência ou tempo inválido')
        series = list(zip(*rows))[2:]
        repetir = forcar or any(analisar(v[:6])[-1] for v in series)
        exigir(len(rows)==(12 if repetir else 6),'Decisão de repetição')
        exigir([median(v) for v in series]==list(map(float,(x,a,b))), 'Mediana de blocos')
        exigir(estados==[estado(v[:6],v[6:]) for v in series], 'Qualidade de blocos')
        if min(float(a),float(b))>0:
            exigir(abs(float(fator)-float(a)/float(b))<=0.000501, 'Fator de blocos')
        else:
            exigir(fator=='n/d','Fator sem resolução')
    return resumos


if __name__ == '__main__':
    for j, path in enumerate(sys.argv[1:]):
        print(verificar(Path(path).read_text(encoding='utf-8'), j==1))
