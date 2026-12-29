"""ABBABAAB, mantendo as verificações anteriores em A e B."""
from pathlib import Path
from statistics import median
import sys
from assinaturas import CASOS, conferir_cache, verificar_assinaturas
from comparar_cache import HASHES as ANTERIORES
from medicao_fluxo import Comparacao, controles, incluir_fluxo
from retomada import verificar

BASE = '7ba5f507d4c88b555ac196b6c7e984017bf20130'
ATUAIS = {
    'linux-x64': '08914cb4f6be693dd9f2f22563a92591c5f50b6d7dfbdd8b211247afc130df10',
    'linux-arm64': '3c07e64bbc78722851af235d660a3c8da7af7433bd3df480ed42cdc900125c75',
    'windows-x64': 'ea7846a554a94c5a28b9ad0282394851ca05cde590e5b57f2bf8ac38ec73b2a2',
    'windows-arm64': '4a8cc1d4aa66c6aae08010564748be56c863924d1f0fa87359170029ec10003a',
}
HASHES = {cpu:dict(A=ANTERIORES[cpu]['B'], B=digest) for cpu,digest in ATUAIS.items()}
experimento = Comparacao(BASE,dict(A='0.19.0-dev',B='0.20.0-dev'),HASHES,
                         dict(assinaturas=dict(vetores=1024,consultas=1024,perfis=list(CASOS),k=10)))


def extrair(txt,versao,alvo):
    experimento.conferir_cabecalho(txt,versao,alvo)
    series = controles(txt)
    incluir_fluxo(series,txt,verificar(txt),versao=='B',('retorno','engano','parcial'))
    regioes,auto = conferir_cache(txt)
    for nome,tempos in regioes.items():
        for campo,t in zip(('plano','lru','eco','auto'),[*tempos[:3],auto[nome][0]]):
            series[f'reg_{campo}_{nome}'] = [t]
    if versao=='B':
        for nome,valores in verificar_assinaturas(txt).items():
            for i,t in enumerate(valores):
                series[f'ass_{nome}_{i}'] = [t]
    return series


def imprimir(dados):
    for nome in CASOS:
        valores = [median(dados[f'ass_{nome}_{i}']) for i in (0,1,2,3,7,9)]
        f,_,_,a,_,_ = valores
        print('assinatura',nome,*valores,f'{100*(a/f-1):+.2f}%' if f else 'n/d')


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
        raise SystemExit('Uso: comparar.py [anterior nova] diretorio')
