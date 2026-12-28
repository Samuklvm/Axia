"""Comparação de oito processos com os controles de fluxo L1."""
from pathlib import Path
import sys
from statistics import median
from regioes import CASOS, verificar_regioes
from retomada import verificar
from medicao_fluxo import Comparacao, ORDEM, controles, incluir_fluxo

VERSOES = {'A':'0.17.0-dev','B':'0.18.0-dev'}
# As colunas identificam os executáveis A e B, respectivamente.
PARES = {
    'linux-arm64': ('7c7cbbac59396805f8aab751f2c4acfc335e05c1b0dc8c734e850eda8f87eb12',
                     '78bbb00a0c917389d31fff430cf52ab6d0064e59ce41655f06c72a2dc0a21e91'),
    'linux-x64': ('7dc893de8f2bdba34e7409f0bfac0ad028ca7f68567e72b07e8d7c0db9f56c84',
                   '0227c68482bb2d91c042905db15fe891621d9b884b3824b102a61ee61690fb00'),
    'windows-arm64': ('1c216dabaf8170fdeaece96372e4c2c7f79dfdbdcd77f3baa6a81fdd785bbcdf',
                       'f6e490c10f35923dd4f1b3626b4f7d07721b6ceb8975e5f93a230eaa4696cc58'),
    'windows-x64': ('9d28d3e18cc281235c684829c7fa7d791ba31b4aaeafb3ff1771467ecd35a085',
                     'a7c6a4dae6d28b92b761dc3c38dc13da4a589b120b616913793bf55b179818fc'),
}
HASHES = {alvo: dict(A=a,B=b) for alvo,(a,b) in PARES.items()}
BASE = '51c5443e794867bc38f3e5a676d87b68047766ff'


experimento = Comparacao(BASE,VERSOES,HASHES,{'regioes':dict(lotes=24,vagas=4,perfis=CASOS)})


def extrair(txt,versao,alvo):
    experimento.conferir_cabecalho(txt,versao,alvo)
    series = controles(txt)
    if versao=='B':
        for nome,totais in verificar_regioes(txt).items():
            for prefixo,tempo in zip(('fixo','lru','eco','nl','ne'),totais):
                series['regiao_'+prefixo+'_'+nome] = [tempo]
    incluir_fluxo(series,txt,verificar(txt),versao=='B',('retorno','engano','parcial'))
    return series


def exibir_regioes(dados):
    for nome in CASOS:
        tempos = [median(dados[f'regiao_{p}_{nome}']) for p in ('fixo','lru','eco','nl','ne')]
        fixo,_,protegido,_,_ = tempos
        delta = f'{100*(protegido/fixo-1):+.2f}%' if fixo else 'n/d'
        print('regiao',nome,*tempos,delta)


def resumir(pasta):
    experimento.resumir(pasta,extrair,exibir_regioes)


def comparar(antiga,nova,pasta):
    experimento.medir(antiga,nova,pasta,extrair)
    resumir(pasta)


if __name__=='__main__':
    if len(sys.argv)==2:
        resumir(Path(sys.argv[1]))
    elif len(sys.argv)==4:
        comparar(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('Uso: comparar.py [anterior nova] diretorio')
