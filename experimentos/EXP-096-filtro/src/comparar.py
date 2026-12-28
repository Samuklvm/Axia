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
from filtro import verificar_blocos, conferir, conferir_lotes, conferir_poda, exigir, verificar

ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.13.0-dev','B':'0.14.0-dev'}
HASHES = {
    "linux-arm64": {
        "A": "ddd4d79b3998168c18532324a4a72c214a2c867dce598d896aa4974d658e9e91",
        "B": "3e8a8a82af28862c37254f58189b0494b441aca90590fd1f6757651065714b4a"
    },
    "linux-x64": {
        "A": "14bbac31cf41e2f741f1b5e8e233dd288cb1625f6d8cb87657a9bb265376174e",
        "B": "d0a1e49da376f31fb9c5be215276f42f1afa67d418f0b8b31c23e1fd4b9821e9"
    },
    "windows-arm64": {
        "A": "d506be61e09e3930c5876793ea375e7b8d5b845d4c6d0f2e0f3aaa1fc0bd8a51",
        "B": "f673c6d98042694ae0502e5c8ab9f1222731cae1c755e36d11438a00eb9e0e24"
    },
    "windows-x64": {
        "A": "9aacc451d98b8905329fc4696eace05f1ffb3f145bf4d35e41131dcb579a30fa",
        "B": "ec1a20ae7ff61818b3e216375c09d8aa08b480cd533dcb3ba0dc2258ba5f946e"
    }
}
BASE = '423cae77fe04cbe5175143ae0ffc2967e51f5bc4'


def extrair(txt, versao, alvo):
    exigir(txt.splitlines()[0]==f'Axia-Core-{VERSOES[versao]} {alvo} trajetorias=200000 derivadas=2000000','Versão')
    conferir(txt)
    conferir_poda(txt)
    lotes = conferir_lotes(txt)
    verificar_blocos(txt)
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
    for nome in ('agrupada','intercalada','q16'):
        rows = [r.split() for r in txt.splitlines() if r.startswith(f'bloco_us {nome} 1 ')]
        series['blocos_'+nome] = [int(r[6]) for r in rows]
    if versao=='B':
        for nome in ('q16','distintas','ruido','colisao','varios'):
            rows = [r.split() for r in txt.splitlines() if r.startswith(f'filtro_us {nome} 1 ')]
            for j,op in enumerate(('extra','padrao','filtro'),4):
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
    for k in ('q16','distintas','ruido','colisao','varios'):
        x,a,b = [valor('B',p+'_'+k) for p in ('extra','padrao','filtro')]
        print(k, 'extra',x,'padrao',a,'filtro',b, f'{a/b:.3f}x' if b else 'n/d')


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
