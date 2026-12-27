"""Revê os CSV sem executar os binários. Cada ensaio usa oito processos."""
import csv
import json
from pathlib import Path
from statistics import median
import sys

from comparar import A, HASHES, ORDEM, VERSOES, exigir
from lotes import analisar, estado


def ler(d):
    meta = json.loads((d/'metadados.json').read_text(encoding='utf-8'))
    alvo = meta['hardware']['cpu']
    exigir(meta['git_commit'] == A and meta['versoes_bibliotecas']['core'] == VERSOES, d)
    exigir(meta['hiperparametros']['ordem'] == ORDEM, d)
    exigir([meta['sha256'][v] for v in 'AB'] == HASHES[alvo], d)
    def abrir(nome):
        with (d/(nome+'.csv')).open(encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f))
    b, g, l = map(abrir, ('buscas', 'grades', 'lotes'))
    for rows, chave, grupos, n in [(b, 'base', ('exemplo','distintas'), 6),
                                   (g, 'forma', ('1x1','64x1','1x48','64x48'), 10)]:
        esperado = [(str(i),v,z,str(t)) for i,v in enumerate(ORDEM,1) for z in grupos for t in range(1,n+1)]
        exigir([(r['sessao'], r['versao'], r[chave], r['rodada']) for r in rows] == esperado, d)
        exigir(all(0 <= int(x) <= 10**12 for r in rows for k,x in r.items() if k.endswith('_us')), d)
    vistos = 0
    for i,v in enumerate(ORDEM,1):
        if v != 'B':
            continue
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
        medidas['lote '+n] = [median(int(r[k]) for r in l if r['distintas']==n and r['tentativa']=='1')
                              for k in ('individual_us','lote_us')]
    pendentes = sum(r[k]=='inconclusiva' for r in l if r['rodada']==r['tentativa']=='1'
                    for k in ('estado_individual','estado_lote'))
    return medidas, pendentes, len(registros)*16


if __name__ == '__main__':
    pastas = list(map(Path,sys.argv[1:])) or sorted((Path(__file__).resolve().parents[1]/'resultados').glob('run_*'))
    for pasta in pastas:
        medidas, pendentes, total = resumir([pasta])
        print(pasta.name, f'{pendentes}/{total} séries de lote inconclusivas')
        for nome,(a,b) in medidas.items():
            delta = f'{100*(b/a-1):+.2f}%' if a else 'n/d'
            print(f'{nome} | {a} -> {b} us | {delta}')
