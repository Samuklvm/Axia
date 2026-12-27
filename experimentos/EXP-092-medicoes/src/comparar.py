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

from conferir import conferir, exigir

A = '130af41eb48131e22b74a1c39364603cb6e507a2'
ORDEM = 'ABBABAAB'
VERSOES = {'A':'0.9.0-dev', 'B':'0.10.0-dev'}
HASHES = {
    "linux-arm64": [
        "70932590172c46210ab7bb141718c13a4ed7aa6ec426b1d021d65af17fe00bc1",
        "758fab4e2cdf2710dfd2afb5833b40e652edc96ee438b1de6c8beeb53859a32f"
    ],
    "linux-x64": [
        "a5fddd3a0ee209d025c6db0fe4a1d96f3cfae2537ffe81ccb17a91bcc4bec519",
        "e24d79b41ad384538c3d3338cdd08442de9dd98d77c7cd7c57738e1726a45c38"
    ],
    "windows-arm64": [
        "96ae2e4541c9c55627064080ef0e935f2b1ce6de7baa930c9388d74bda16e102",
        "ac62ca095d8bcce43eddc907e2a471dde9ce5d2be2dd90a557e6c58554162002"
    ],
    "windows-x64": [
        "c6ee27a5f2e7e0e8b231cc0b039db734ce0d53f6ae991ae05c5e6cfe9626fcd7",
        "d381fae8ef3d78157531e83b074dbb47d2777724952cdbd39b992b7ef50d1d23"
    ]
}
PASTA = Path(__file__).resolve().parent


def controles():
    # A 0.9 e a 0.10 compartilham o perfil de colunas B do EXP-091.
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
    series = {'buscas':[], 'grades':[], 'qualidade':[]}
    for i, v in enumerate(ORDEM,1):
        with TemporaryDirectory() as temp:
            subprocess.run([executaveis[v]], cwd=temp, stdout=subprocess.DEVNULL, timeout=180, check=True)
            path, = Path(temp).glob('Axia-bancada-*.txt')
            txt = path.read_text(encoding='utf-8')
        perfil.VERSOES['B'] = VERSOES[v]
        b,g,_ = perfil.conferir(txt,'B',alvo)
        series['buscas'].extend([[i,v,*r] for r in b])
        series['grades'].extend([[i,v,*r] for r in g])
        if v=='B':
            series['qualidade'].extend([[i,v,*r] for r in conferir(txt)])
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
               'qualidade':'grupo metodo tentativa mediana_us mad_us picos deriva_us motivo estado tempos_us'}
    for nome, rows in series.items():
        with (saida/(nome+'.csv')).open('x', newline='',encoding='utf-8') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(('sessao versao '+titulos[nome]).split())
            w.writerows(rows)
    (saida/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
    resumo = perfil.resumir(series['buscas'],series['grades']).replace('0.9.0-dev','0.10.0-dev').replace('0.8.1-dev','0.9.0-dev')
    (saida/'resumo.txt').write_bytes(resumo.encode())
    print(resumo)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for chave in ('antiga','nova','saida'):
        p.add_argument(chave,type=Path)
    comparar(**vars(p.parse_args()))
