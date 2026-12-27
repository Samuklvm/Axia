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
from blocos import conferir, conferir_lotes, conferir_poda, exigir, verificar

ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.12.0-dev','B':'0.13.0-dev'}
HASHES = {
    "linux-arm64": {
        "A": "5b4261368a6f4d62d59a76115b7e8ef2d208808862f688648b3753ef20dfd4d2",
        "B": "ddd4d79b3998168c18532324a4a72c214a2c867dce598d896aa4974d658e9e91"
    },
    "linux-x64": {
        "A": "acd89abab1275fc61a7a67aaf7a64c5abe421dbc5272aef7d2ee6ff8514123ec",
        "B": "14bbac31cf41e2f741f1b5e8e233dd288cb1625f6d8cb87657a9bb265376174e"
    },
    "windows-arm64": {
        "A": "85bb2320f697a90dced3eb5d680477145fb2b5eb02dc37e34c6fac60a96e22bb",
        "B": "d506be61e09e3930c5876793ea375e7b8d5b845d4c6d0f2e0f3aaa1fc0bd8a51"
    },
    "windows-x64": {
        "A": "4cb95e59f12f65331b6e1336cfba40f715cae0c8e8b53809d9c02f8318bea803",
        "B": "9aacc451d98b8905329fc4696eace05f1ffb3f145bf4d35e41131dcb579a30fa"
    }
}
BASE = '4f905d096de860243d853d51dfce4e940d922c80'


def extrair(txt, versao, alvo):
    exigir(txt.splitlines()[0]==f'Axia-Core-{VERSOES[versao]} {alvo} trajetorias=200000 derivadas=2000000','Versão')
    conferir(txt)
    conferir_poda(txt)
    lotes = conferir_lotes(txt)
    if versao=='B':
        verificar(txt)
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
    if versao=='B':
        for nome in ('agrupada','intercalada','q16'):
            rows = [r.split() for r in txt.splitlines() if r.startswith(f'bloco_us {nome} 1 ')]
            for j,op in enumerate(('extra','padrao','blocos'),4):
                series[op+'_'+nome] = [int(r[j]) for r in rows]
    for k,v in series.items():
        exigir(len(v)==(10 if k.startswith('grade_') else 6) and min(v)>=0,k)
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
    for k in ('agrupada','intercalada','q16'):
        x,a,b = [valor('B',p+'_'+k) for p in ('extra','padrao','blocos')]
        print(k, 'extra',x,'padrao',a,'blocos',b, f'{a/b:.3f}x' if b else 'n/d')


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
                                     comparacao='primeira tentativa',max_tentativas=2),sha256=hashes,energia_j=None)
    (pasta/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
    resumir(pasta)


if __name__=='__main__':
    if len(sys.argv)==2:
        resumir(Path(sys.argv[1]))
    elif len(sys.argv)==4:
        comparar(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('Uso: comparar.py [anterior nova] diretorio')
