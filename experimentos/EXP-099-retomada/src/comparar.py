"""Comparação de oito processos com os controles de fluxo L1."""
from pathlib import Path
import sys
from retomada import verificar, verificar_anterior
from medicao_fluxo import Comparacao, ORDEM, controles, incluir_fluxo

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


experimento = Comparacao(BASE,VERSOES,HASHES,{})


def extrair(txt,versao,alvo):
    experimento.conferir_cabecalho(txt,versao,alvo)
    series = controles(txt)
    resultados = verificar(txt) if versao=='B' else verificar_anterior(txt)
    incluir_fluxo(series,txt,resultados,versao=='B',('retorno','engano'))
    return series


def resumir(pasta):
    experimento.resumir(pasta,extrair)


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
