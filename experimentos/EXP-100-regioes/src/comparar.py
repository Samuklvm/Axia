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
from regioes import verificar_regioes, CASOS
from retomada import CENARIOS, verificar_plano, verificar_filtro, verificar_blocos, conferir, conferir_lotes, conferir_poda, exigir, verificar

ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.17.0-dev','B':'0.18.0-dev'}
HASHES = {
    "linux-arm64": {
        "A": "7c7cbbac59396805f8aab751f2c4acfc335e05c1b0dc8c734e850eda8f87eb12",
        "B": "78bbb00a0c917389d31fff430cf52ab6d0064e59ce41655f06c72a2dc0a21e91"
    },
    "linux-x64": {
        "A": "7dc893de8f2bdba34e7409f0bfac0ad028ca7f68567e72b07e8d7c0db9f56c84",
        "B": "0227c68482bb2d91c042905db15fe891621d9b884b3824b102a61ee61690fb00"
    },
    "windows-arm64": {
        "A": "1c216dabaf8170fdeaece96372e4c2c7f79dfdbdcd77f3baa6a81fdd785bbcdf",
        "B": "f6e490c10f35923dd4f1b3626b4f7d07721b6ceb8975e5f93a230eaa4696cc58"
    },
    "windows-x64": {
        "A": "9d28d3e18cc281235c684829c7fa7d791ba31b4aaeafb3ff1771467ecd35a085",
        "B": "a7c6a4dae6d28b92b761dc3c38dc13da4a589b120b616913793bf55b179818fc"
    }
}
BASE = '51c5443e794867bc38f3e5a676d87b68047766ff'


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
    resultados = verificar(txt)
    if versao=='B':
        for nome,totais in verificar_regioes(txt).items():
            for prefixo,tempo in zip(('fixo','lru','eco','nl','ne'),totais):
                series['regiao_'+prefixo+'_'+nome] = [tempo]
    for nome, lista in resultados.items():
        series['ciclo_'+nome] = [lista[2]]
        if versao=='B':
            for op, valor in zip(('padrao','fixo','fluxo','testes','trocas','final','curtos','aceitos'),lista):
                series[op+'_'+nome] = [valor]
    for nome in ('retorno','engano','parcial'):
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
    for k in CASOS:
        a,b,c,d,e = [valor('B','regiao_'+p+'_'+k) for p in ('fixo','lru','eco','nl','ne')]
        print('regiao',k,a,b,c,d,e,f'{100*(c/a-1):+.2f}%' if a else 'n/d')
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
                                     horizontes=[1,32],lotes_fluxo=[24,32],regioes=dict(lotes=24,vagas=4,perfis=CASOS),ciclos_por_caso=1),sha256=hashes,energia_j=None)
    (pasta/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
    resumir(pasta)


if __name__=='__main__':
    if len(sys.argv)==2:
        resumir(Path(sys.argv[1]))
    elif len(sys.argv)==4:
        comparar(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('Uso: comparar.py [anterior nova] diretorio')
