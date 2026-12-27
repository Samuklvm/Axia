"""Revê os CSV sem executar os binários. Cada ensaio usa oito processos."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

from comparar import A, HASHES, ORDEM, VERSOES, exigir
from lotes import analisar, estado
from poda import PADRAO


INICIAL = {
    "linux-arm64": [
        "d3b0b4257536e7c4440049671b263e926b92afef5530ab45f8014322dcba53cc",
        "5b4261368a6f4d62d59a76115b7e8ef2d208808862f688648b3753ef20dfd4d2"
    ],
    "linux-x64": [
        "5d5acef0cfa2e812b3aa2b4bb53c9e8ab4c65fd9b834a999d6ab16258c610e19",
        "bebd56c81fe9ea70a6ccc20954380dda2fb60bc5be9b5c4728351175fdad88e5"
    ],
    "windows-arm64": [
        "cb61c739466f9c433f5f8b15dfa6799619577d5f4c0000265650108a4dffa139",
        "85bb2320f697a90dced3eb5d680477145fb2b5eb02dc37e34c6fac60a96e22bb"
    ],
    "windows-x64": [
        "f030487682bad4b0be217e1d3ca11934b66b17cfdd5c4af82ea3c597947c3b3a",
        "fabdbae774d119e11a525111d395b92622b7295fdb8a79da30c9ec688c1a20b5"
    ]
}


def ler(d):
    meta = json.loads((d/'metadados.json').read_text(encoding='utf-8'))
    alvo = meta['hardware']['cpu']
    exigir(meta['git_commit'] == A and meta['versoes_bibliotecas']['core'] == VERSOES, d)
    exigir(meta['hiperparametros']['ordem'] == ORDEM, d)
    esperado = INICIAL if int(d.name.split('_')[-1]) <= 7 else HASHES
    exigir([meta['sha256'][v] for v in 'AB'] == esperado[alvo], d)
    def abrir(nome):
        with (d/(nome+'.csv')).open(encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f))
    b, g, l = map(abrir, ('buscas', 'grades', 'lotes'))
    for rows, chave, grupos, n in [(b, 'base', ('exemplo','distintas'), 6),
                                   (g, 'forma', ('1x1','64x1','1x48','64x48'), 10)]:
        esperado = [(str(i),v,z,str(t)) for i,v in enumerate(ORDEM,1) for z in grupos for t in range(1,n+1)]
        exigir([(r['sessao'], r['versao'], r[chave], r['rodada']) for r in rows] == esperado, d)
        exigir(all(0 <= int(x) <= 10**12 for r in rows for k,x in r.items() if k.endswith('_us')), d)
    exigir(all(list(r.keys())==['sessao','versao','distintas','tentativa','rodada','individual_us','lote_us',
                                'buscas','soma_ids','estado_individual','estado_lote'] for r in l),d)
    vistos = 0
    for i,v in enumerate(ORDEM,1):
        for n, controle in [('64','870868'),('8','876664')]:
            grupo = [r for r in l if r['sessao']==str(i) and r['distintas']==n]
            vistos += len(grupo)
            exigir(len(grupo) in (6,12), d)
            for j,r in enumerate(grupo):
                exigir(r['versao']==v and r['buscas']==n and r['soma_ids']==controle, d)
                exigir(int(r['tentativa'])==1+j//6 and int(r['rodada'])==1+j%6, d)
            repetir = False
            for k in ('individual','lote'):
                t = [int(r[k+'_us']) for r in grupo]
                exigir(0 <= min(t) <= max(t) <= 10**12, d)
                repetir |= bool(analisar(t[:6])[-1])
                exigir(all(r['estado_'+k]==estado(t[:6],t[6:]) for r in grupo), d)
            exigir(len(grupo)==(12 if repetir else 6), d)
    exigir(len(l)==vistos,d)
    contagens = abrir('poda')
    previsto = [[str(i),v,*map(str,linha)] for i,v in enumerate(ORDEM,1) if v=='B' for linha in PADRAO]
    exigir([list(r.values()) for r in contagens]==previsto,d)
    return alvo,b,g,l


def resumir(pastas):
    registros = [ler(p) for p in pastas]
    exigir(len({r[0] for r in registros})==1,'Separe as plataformas')
    b,g,l = [[r for reg in registros for r in reg[i]] for i in (1,2,3)]
    medidas = {}
    for nome, rows, campo, grupo, casos in [
        ('preparo',b,'preparo_us','base',('exemplo','distintas')),
        ('busca',b,'preparado_us','base',('exemplo','distintas')),
        ('grade',g,'auto_us','forma',('64x1','64x48'))]:
        for caso in casos:
            medidas[nome+' '+caso] = [median(int(r[campo]) for r in rows if r['versao']==v and r[grupo]==caso)
                                        for v in 'AB']
    for n in ('64','8'):
        medidas['lote '+n] = [median(int(r['lote_us']) for r in l if r['distintas']==n and
                                    r['tentativa']=='1' and r['versao']==v) for v in 'AB']
    pendentes = sum(r[k]=='inconclusiva' for r in l if r['rodada']==r['tentativa']=='1'
                    for k in ('estado_individual','estado_lote'))
    return medidas, pendentes, len(registros)*32


if __name__ == '__main__':
    pastas = list(map(Path,sys.argv[1:])) or sorted((Path(__file__).resolve().parents[1]/'resultados').glob('run_*'))
    exigir(pastas, 'Sem dados de desempenho')
    for pasta in pastas:
        medidas, pendentes, total = resumir([pasta])
        print(pasta.name, f'{pendentes}/{total} séries de lote inconclusivas')
        for nome,(a,b) in medidas.items():
            delta = f'{100*(b/a-1):+.2f}%' if a else 'n/d'
            print(f'{nome} | {a} -> {b} us | {delta}')
