"""Compara a 0.20 com a 0.21 mantendo os 63 controles e os quatro perfis de assinaturas."""
from pathlib import Path
from statistics import median
import sys
from selecao import CASOS, verificar_assinaturas, conferir_cache, verificar_selecao
from medicao_fluxo import Comparacao, controles, incluir_fluxo
from retomada import verificar

BASE = '93f43b265aac88686b62a5c1f80aaa7466cb444b'
HASHES = {'linux-x64': {'A': '08914cb4f6be693dd9f2f22563a92591c5f50b6d7dfbdd8b211247afc130df10',
               'B': '4a66de12aa9148d30b9813057e007b67192aa2107309166a19a13d3d5421ad11'},
 'windows-x64': {'A': 'ea7846a554a94c5a28b9ad0282394851ca05cde590e5b57f2bf8ac38ec73b2a2',
                 'B': 'f2a47d82f4ce4630537f7112161bac9d1472fb1177f7d5ca6133816ffb389dc7'},
 'linux-arm64': {'A': '3c07e64bbc78722851af235d660a3c8da7af7433bd3df480ed42cdc900125c75',
                 'B': 'eab0e7e875dd05a67d20f1d6057b4ad64a35e0d7e5fc538e6b69bc0789eb646a'},
 'windows-arm64': {'A': '4a8cc1d4aa66c6aae08010564748be56c863924d1f0fa87359170029ec10003a',
                   'B': '2ba82a16d532158de0d8d2389f9060944689a9ca08e437b221c7ceef0e88ac93'}}
experimento = Comparacao(BASE,dict(A='0.20.0-dev',B='0.21.0-dev'),HASHES,
                         dict(selecao=dict(vetores=1024,consultas=1024,perfis=list(CASOS),k=10)))


def controles_comuns(txt,versao):
    series = controles(txt)
    incluir_fluxo(series,txt,verificar(txt),versao=='B',('retorno','engano','parcial'))
    regioes,auto = conferir_cache(txt)
    for nome,t in regioes.items():
        for campo,tempo in zip(('plano','lru','eco','auto'),[*t[:3],auto[nome][0]]):
            series[f'reg_{campo}_{nome}'] = [tempo]
    for nome,t in verificar_assinaturas(txt).items():
        for i,campo in enumerate(('fixo','regioes','auto','assinaturas')):
            series[f'ass_{nome}_{campo}'] = [t[i]]
    return series


def extrair(txt,versao,alvo):
    experimento.conferir_cabecalho(txt,versao,alvo)
    series = controles_comuns(txt,versao)
    if versao=='B':
        for nome,t in verificar_selecao(txt).items():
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
    if len(args)==3:
        comparar(*args)
    elif len(args)==1:
        experimento.resumir(args[0],extrair,imprimir)
    else:
        raise SystemExit('Uso: comparar_selecao.py [anterior nova] diretorio')
