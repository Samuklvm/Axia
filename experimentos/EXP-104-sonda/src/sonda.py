"""0.21 e 0.22 · 79 controles anteriores, dois tempos para cada um dos nove perfis."""
from pathlib import Path
from statistics import median
import sys

AQUI = Path(__file__).resolve().parent
if not (AQUI/'selecao.py').is_file():
    sys.path.insert(0,str(AQUI.parents[1]/'EXP-103-selecao/src'))
from selecao import CASOS, verificar_selecao, testar
from medicao_fluxo import Comparacao
from comparar_selecao import controles_comuns

BASE = 'b8711dad7c2e8ced6287d0a316c7a757db100ac8'
HASHES = {'linux-x64': {'A': '4a66de12aa9148d30b9813057e007b67192aa2107309166a19a13d3d5421ad11',
               'B': '7a3937359c15a0f90543c8393645c1a140598e3be48e9e6bda6eb35266afaa34'},
 'windows-x64': {'A': 'f2a47d82f4ce4630537f7112161bac9d1472fb1177f7d5ca6133816ffb389dc7',
                 'B': '44a74a41b219aee3c0da9f8bef94c7045110ff28e586ba91a5a81923452f7783'},
 'linux-arm64': {'A': 'eab0e7e875dd05a67d20f1d6057b4ad64a35e0d7e5fc538e6b69bc0789eb646a',
                 'B': 'ce081f4810db36f5ff99cee47eb1bf2e1398a8e963c0e2c867efe2bdb6c3c324'},
 'windows-arm64': {'A': '2ba82a16d532158de0d8d2389f9060944689a9ca08e437b221c7ceef0e88ac93',
                   'B': '0ad62c0ecd35c9ef8be9f27df5a4b7a4fd014683aa5c3ca01627129430f0eb2c'}}
experimento = Comparacao(BASE,dict(A='0.21.0-dev',B='0.22.0-dev'),HASHES,
                         dict(selecao=dict(vetores=1024,consultas=1024,perfis=list(CASOS),k=10)))


def extrair(txt,versao,alvo):
    experimento.conferir_cabecalho(txt,versao,alvo)
    series = controles_comuns(txt,versao)
    for nome,t in verificar_selecao(txt,tripla=versao=='B').items():
        series['sonda_'+nome+'_plano'] = [t[0]]
        series['sonda_'+nome+'_seletor'] = [t[1]]
        if versao=='B':
            for i,v in enumerate(t):
                series[f'sel_{nome}_{i}'] = [v]
    return series


def imprimir(dados):
    for nome in CASOS:
        valores = [median(dados[f'sel_{nome}_{i}']) for i in (0,1,4,5,6,10)]
        f,a = valores[:2]
        print('selecao',nome,*valores,f'{100*(a/f-1):+.2f}%' if f else 'n/d')


def comparar(antiga,nova,pasta):
    experimento.medir(antiga,nova,pasta,extrair)
    experimento.resumir(pasta,extrair,imprimir)


if __name__=='__main__':
    args = list(map(Path,sys.argv[1:]))
    if not args:
        testar(sys.stdin.buffer.read().decode('utf-8'),tripla=True)
    elif len(args)==3:
        comparar(*args)
    elif len(args)==1:
        experimento.resumir(args[0],extrair,imprimir)
    else:
        raise SystemExit('Uso: sonda.py [anterior nova] diretorio')
