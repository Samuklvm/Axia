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
from retomada import CENARIOS, verificar_anterior, verificar_plano, verificar_filtro, verificar_blocos, conferir, conferir_lotes, conferir_poda, exigir, verificar

ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.16.0-dev','B':'0.17.0-dev'}
HASHES = {
    "linux-arm64": {
        "A": "6dbc0f389e52ff7593d82984d4018c637245803262923b8887a096fee8bc9274",
        "B": "7c7cbbac59396805f8aab751f2c4acfc335e05c1b0dc8c734e850eda8f87eb12"
    },
    "linux-x64": {
        "A": "fe5e75cb9c87034aaa59ce5aaaeaae008ef685a1d1433793ad759471aed0e540",
        "B": "7dc893de8f2bdba34e7409f0bfac0ad028ca7f68567e72b07e8d7c0db9f56c84"
    },
    "windows-arm64": {
        "A": "6f718d37ea15e3b0614977667a33793dc3de766096b7dc2b25d9cfae4f07de2f",
        "B": "1c216dabaf8170fdeaece96372e4c2c7f79dfdbdcd77f3baa6a81fdd785bbcdf"
    },
    "windows-x64": {
        "A": "6d72a70ca6185677d875786a330eab8d620d305191056a16506fe2c3cbde5c4b",
        "B": "9d28d3e18cc281235c684829c7fa7d791ba31b4aaeafb3ff1771467ecd35a085"
    }
}
BASE = '3936f0decec28abc7bf2168f7da941dc341b8ce6'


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
    resultados = verificar(txt) if versao=='B' else verificar_anterior(txt)
    for nome, lista in resultados.items():
        series['ciclo_'+nome] = [lista[2]]
        if versao=='B':
            for op, valor in zip(('padrao','fixo','fluxo','testes','trocas','final','curtos','aceitos'),lista):
                series[op+'_'+nome] = [valor]
    for nome in ('retorno','engano'):
        row, = [l.split() for l in txt.splitlines() if l.startswith(f'fluxo_us {nome} 16 ')]
        series['lote16_'+nome] = [int(row[-1])]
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
              'completos',d,'trocas',e,'finais',dados['B']['final_'+k],
              'curtos',sum(dados['B']['curtos_'+k]),'aceitos',sum(dados['B']['aceitos_'+k]))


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
                                     horizontes=[1,32],lotes_fluxo=[24,32],ciclos_por_caso=1),sha256=hashes,energia_j=None)
    (pasta/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
    resumir(pasta)


if __name__=='__main__':
    if len(sys.argv)==2:
        resumir(Path(sys.argv[1]))
    elif len(sys.argv)==4:
        comparar(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('Uso: comparar.py [anterior nova] diretorio')
