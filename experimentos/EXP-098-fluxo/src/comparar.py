"""Compara oito processos completos e mantém as amostras dos controles."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from fluxo import CENARIOS, verificar_plano, verificar_filtro, verificar_blocos, conferir, conferir_lotes, conferir_poda, exigir, verificar

ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.15.0-dev','B':'0.16.0-dev'}
HASHES = {
    "linux-arm64": {
        "A": "58d218cc7ecdea9dd253e68bebad107fc00d31b4dcc12e40c8f42e0dfa8bcba2",
        "B": "6dbc0f389e52ff7593d82984d4018c637245803262923b8887a096fee8bc9274"
    },
    "linux-x64": {
        "A": "85463fd2108c8c44c4005fa3f7664667a68d004ea85e2606fea0c15e1a9c397b",
        "B": "2360deef2fa7ab5072e42ce19f2e9cf4bbbbe6213930ce2b8b2a16c108d08f41"
    },
    "windows-arm64": {
        "A": "17ead85718acafc16b7e7d570a70205921dcee56f4bed055bd1759ab1ad3a6a6",
        "B": "6f718d37ea15e3b0614977667a33793dc3de766096b7dc2b25d9cfae4f07de2f"
    },
    "windows-x64": {
        "A": "1a01d17a675b59ce01dad212d04e7372ee7e192df585512a61b37d76d3a01298",
        "B": "169b448da8246cdaed51a17739dce57c92824bec86cb0113145cf4b625432940"
    }
}
BASE = 'de5f13b166c1ace1b6b53ca3c6c6230f0a8cd89e'


def extrair(txt, versao, alvo):
    exigir(txt.splitlines()[0]==f'Axia-Core-{VERSOES[versao]} {alvo} trajetorias=200000 derivadas=2000000','Versão')
    conferir(txt)
    conferir_poda(txt)
    lotes = conferir_lotes(txt)
    verificar_blocos(txt)
    verificar_filtro(txt)
    series = {}
    for n in (64,8):
        series[f'lote_{n}'] = [r[4] for r in lotes if r[0]==n and r[1]==1]
    for nome in ('exemplo','distintas'):
        rows = [r.split() for r in txt.splitlines() if r.startswith('l1_us '+nome+' ')]
        for j,op in [(3,'preparo'),(5,'busca')]:
            series[op+'_'+nome] = [int(r[j]) for r in rows]
    for h in (1,48):
        rows = [r.split() for r in txt.splitlines() if r.startswith(f'grade_us 64 {h} ')]
        series[f'grade_64x{h}'] = [int(r[-1]) for r in rows]
    for nome in ('agrupada','intercalada','q16'):
        rows = [r.split() for r in txt.splitlines() if r.startswith(f'bloco_us {nome} 1 ')]
        series['blocos_'+nome] = [int(r[6]) for r in rows]
    for nome in ('q16','distintas','ruido','colisao','varios'):
        rows = [r.split() for r in txt.splitlines() if r.startswith(f'filtro_us {nome} 1 ')]
        series['filtro_'+nome] = [int(r[6]) for r in rows]
    for k,v in series.items():
        exigir(len(v)==(10 if k.startswith('grade_') else 6) and min(v)>=0,k)
    for nome, listas in verificar_plano(txt).items():
        series['plano_'+nome] = listas[4]
    if versao=='B':
        for nome, lista in verificar(txt).items():
            for op, valor in zip(('padrao','fixo','fluxo','testes','trocas','final'),lista):
                series[op+'_'+nome] = [valor]
    return series


def resumir(pasta):
    meta = json.loads((pasta/'metadados.json').read_text(encoding='utf-8'))
    alvo = meta['hardware']['cpu']
    exigir(meta['sha256']==HASHES[alvo] and meta['hiperparametros']['ordem']==ORDEM,'Proveniência')
    dados = {v:{} for v in 'AB'}
    for i,v in enumerate(ORDEM,1):
        txt = (pasta/f'{i:02}_{v}.txt').read_text(encoding='utf-8')
        for nome, tempos in extrair(txt,v,alvo).items():
            dados[v].setdefault(nome,[]).extend(tempos)
    def valor(v,k):
        return median(dados[v][k])
    for k in dados['A']:
        a,b = [valor(v,k) for v in 'AB']
        print(k, a, b, f'{100*(b/a-1):+.2f}%' if a else 'n/d')
    for k in CENARIOS:
        a,b,c,d,e = [valor('B',p+'_'+k) for p in ('padrao','fixo','fluxo','testes','trocas')]
        print(k,'padrao',a,'fixo',b,'fluxo',c,f'{b/c:.3f}x' if c else 'n/d',
              'testes',d,'trocas',e,'finais',dados['B']['final_'+k])


def comparar(antiga,nova,pasta):
    exes = {'A':antiga.resolve(), 'B':nova.resolve()}
    hashes = {k:sha256(p.read_bytes()).hexdigest() for k,p in exes.items()}
    alvo = next((k for k,h in HASHES.items() if hashes==h),None)
    exigir(alvo,'Par de executáveis desconhecido')
    pasta.mkdir(parents=True)
    inicio = monotonic()
    agora = datetime.now(timezone.utc).isoformat(timespec='seconds')
    for i,v in enumerate(ORDEM,1):
        with TemporaryDirectory() as tmp:
            subprocess.run([exes[v]],cwd=tmp,check=True,stdout=subprocess.DEVNULL,timeout=180)
            src, = Path(tmp).glob('Axia-bancada-*.txt')
            raw = src.read_bytes()
        (pasta/f'{i:02}_{v}.txt').write_bytes(raw)
        extrair(raw.decode(),v,alvo)
        print(f'{i}/8 {v} OK',flush=True)
    meta = dict(git_commit=BASE,referencia='Commit A. Os hashes identificam os dois executáveis.',
                timestamp=agora,tempo_execucao_segundos=round(monotonic()-inicio,4),seeds=[75,2026],
                hardware=dict(cpu=alvo,threads=1,gpu='sem uso',ram='sem leitura',
                              afinidade=sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None),
                versoes_bibliotecas=dict(python=platform.python_version(),core=VERSOES),
                hiperparametros=dict(ordem=ORDEM,vetores=[512,2048],bloco=32,k=10,consultas=64,
                                     comparacao='primeira tentativa',max_tentativas=2,
                                     horizontes=[1,32],lotes_fluxo=24,ciclos_por_caso=1),sha256=hashes,energia_j=None)
    (pasta/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
    resumir(pasta)


if __name__=='__main__':
    if len(sys.argv)==2:
        resumir(Path(sys.argv[1]))
    elif len(sys.argv)==4:
        comparar(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('Uso: comparar.py [anterior nova] diretorio')
