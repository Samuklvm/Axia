"""Comparação entre processos, usando apenas a primeira tentativa de cada grupo."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

from statistics import median
from poda import conferir_lotes, conferir_poda
from conferir import conferir, exigir

A = '9d60e424efa5e52a5ebf9a8d191557347b6ae7d2'
ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.11.0-dev', 'B':'0.12.0-dev'}
HASHES = {
    "linux-arm64": [
        "d3b0b4257536e7c4440049671b263e926b92afef5530ab45f8014322dcba53cc",
        "5b4261368a6f4d62d59a76115b7e8ef2d208808862f688648b3753ef20dfd4d2"
    ],
    "linux-x64": [
        "5d5acef0cfa2e812b3aa2b4bb53c9e8ab4c65fd9b834a999d6ab16258c610e19",
        "acd89abab1275fc61a7a67aaf7a64c5abe421dbc5272aef7d2ee6ff8514123ec"
    ],
    "windows-arm64": [
        "cb61c739466f9c433f5f8b15dfa6799619577d5f4c0000265650108a4dffa139",
        "85bb2320f697a90dced3eb5d680477145fb2b5eb02dc37e34c6fac60a96e22bb"
    ],
    "windows-x64": [
        "f030487682bad4b0be217e1d3ca11934b66b17cfdd5c4af82ea3c597947c3b3a",
        "4cb95e59f12f65331b6e1336cfba40f715cae0c8e8b53809d9c02f8318bea803"
    ]
}
PASTA = Path(__file__).resolve().parent


def controles():
    # A 0.11 e a 0.12 compartilham o perfil de colunas B do EXP-091.
    modulo = PASTA/'controles_091.py'
    if not modulo.is_file():
        modulo = PASTA.parents[1]/'EXP-091-adaptativo/src/comparar.py'
    spec = spec_from_file_location('exp091', modulo)
    anterior = module_from_spec(spec)
    spec.loader.exec_module(anterior)
    return anterior


def comparar(antiga, nova, saida):
    exigir(not saida.exists(), 'Escolha um diretório de saída novo')
    executaveis = {'A': antiga.resolve(), 'B': nova.resolve()}
    hashes = {k:sha256(p.read_bytes()).hexdigest() for k,p in executaveis.items()}
    alvo = next((k for k,v in HASHES.items() if v==[hashes['A'],hashes['B']]), None)
    exigir(alvo, 'Confira os hashes das duas bancadas e a arquitetura')
    perfil = controles()
    inicio = monotonic()
    agora = datetime.now(timezone.utc).isoformat(timespec='seconds')
    series = {'buscas':[], 'grades':[], 'lotes':[], 'poda':[]}
    for i, v in enumerate(ORDEM,1):
        with TemporaryDirectory() as temp:
            subprocess.run([executaveis[v]], cwd=temp, stdout=subprocess.DEVNULL, timeout=180, check=True)
            path, = Path(temp).glob('Axia-bancada-*.txt')
            txt = path.read_text(encoding='utf-8')
        perfil.VERSOES['B'] = VERSOES[v]
        b,g,_ = perfil.conferir(txt,'B',alvo)
        series['buscas'].extend([[i,v,*r] for r in b])
        series['grades'].extend([[i,v,*r] for r in g])
        conferir(txt)
        series['lotes'].extend([[i,v,*r] for r in conferir_lotes(txt)])
        if v=='B':
            series['poda'].extend([[i,v,*r] for r in conferir_poda(txt)])
        print(f'{i}/8 {v} OK',flush=True)
    meta = dict(git_commit=A, referencia='Commit A. Os hashes identificam os dois executáveis.',
                timestamp=agora, tempo_execucao_segundos=round(monotonic()-inicio,5), seeds=[75,2026],
                hardware=dict(cpu=alvo, threads=1, gpu='sem uso', ram='sem leitura',
                              afinidade=sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None),
                versoes_bibliotecas=dict(python=platform.python_version(),core=VERSOES),
                hiperparametros=dict(ordem=ORDEM,vetores=512,k=10,consultas=64,rodadas_l1=6,rodadas_grade=10,
                                     comparacao='primeira tentativa',max_tentativas=2),sha256=hashes,energia_j=None)
    saida.mkdir(parents=True)
    titulos = {'buscas':'base rodada preparo_us direto_us preparado_us',
               'grades':'forma rodada direto_us x_us y_us xy_us auto_us',
               'poda':'base consultas k plano vetores cortes calculadas omitidas soma_ids',
               'lotes':'distintas tentativa rodada individual_us lote_us buscas soma_ids estado_individual estado_lote'}
    for nome, rows in series.items():
        with (saida/(nome+'.csv')).open('x', newline='',encoding='utf-8') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(('sessao versao '+titulos[nome]).split())
            w.writerows(rows)
    (saida/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
    resumo = perfil.resumir(series['buscas'],series['grades']).replace('0.9.0-dev','0.12.0-dev').replace('0.8.1-dev','0.11.0-dev')
    def linha(nome, a, b):
        delta = f"{100*(b/a-1):+.2f}%" if a else 'n/d'
        return f"{nome} | {a} -> {b} us | tempo {delta}\n"
    for caso in ('exemplo','distintas'):
        valores = [median(r[4] for r in series['buscas'] if r[1]==v and r[2]==caso) for v in 'AB']
        resumo += linha('Preparo A -> B '+caso, *valores)
    for n in (64,8):
        valores = [median(r[6] for r in series['lotes'] if r[1]==v and r[2]==n and r[3]==1) for v in 'AB']
        resumo += linha(f'Lote A -> B, {n} distintas', *valores)
    for _,_,nome,_,_,_,vetores,cortes,_,omitidas,_ in series['poda'][:3]:
        resumo += f'{nome} | {cortes} cortes | {omitidas}/{32*vetores} coordenadas omitidas em B\n'
    resumo += 'Primeira tentativa de cada processo, incluindo os tempos com alerta. Consulte lotes.csv.\n'
    (saida/'resumo.txt').write_bytes(resumo.encode())
    print(resumo)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for chave in ('antiga','nova','saida'):
        p.add_argument(chave,type=Path)
    comparar(**vars(p.parse_args()))
