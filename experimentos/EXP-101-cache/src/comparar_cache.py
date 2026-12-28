"""Compara 0.18 e 0.19. O custo das quatro escolhas é medido dentro de B."""
from pathlib import Path
from statistics import median
import sys
from cache_l1 import CASOS, conferir_cache, verificar_regioes
from medicao_fluxo import Comparacao, controles, incluir_fluxo
from retomada import verificar

BASE = '92496637f6a93745c7357724a2ea442cbb5bc50c'
VERSOES = dict(A='0.18.0-dev',B='0.19.0-dev')
HASHES = {
    'linux-arm64': dict(A='78bbb00a0c917389d31fff430cf52ab6d0064e59ce41655f06c72a2dc0a21e91',
                        B='942e22a619d64cdc76a81987888808758e17d620d9ccae38fe9cefacedadf7ed'),
    'linux-x64': dict(A='0227c68482bb2d91c042905db15fe891621d9b884b3824b102a61ee61690fb00',
                      B='4644212dbb36c182e60198b8d73dee497d99c957aac900316c6d0173b30fc6c4'),
    'windows-arm64': dict(A='f6e490c10f35923dd4f1b3626b4f7d07721b6ceb8975e5f93a230eaa4696cc58',
                          B='5137f3c7d6d8019bcf274a993ce2287c576455738885187bca61e22ea5f1a0fa'),
    'windows-x64': dict(A='a7c6a4dae6d28b92b761dc3c38dc13da4a589b120b616913793bf55b179818fc',
                        B='795d485f20d094ba53fec150389289a4d7aa5b3379edbbac0044460d77d0ff2c'),
}
experimento = Comparacao(BASE,VERSOES,HASHES,dict(cache=dict(lotes=24,vagas=4,perfis=CASOS,
                                                            amostra=12,limiar=4,pausa=3)))


def extrair(txt,versao,alvo):
    experimento.conferir_cabecalho(txt,versao,alvo)
    series = controles(txt)
    incluir_fluxo(series,txt,verificar(txt),versao=='B',('retorno','engano','parcial'))
    if versao=='A':
        verificar_regioes(txt)
    else:
        regioes,automatico = conferir_cache(txt)
        for nome in CASOS:
            campos = ('fixo','lru','eco','nl','ne','auto','na','ativos')
            for campo,valor in zip(campos,regioes[nome]+automatico[nome]):
                series[f'cache_{campo}_{nome}'] = [valor]
    return series


def exibir_cache(dados):
    for nome in CASOS:
        campos = ('fixo','lru','eco','auto','nl','na','ativos')
        f,l,e,a,b,c,n = (median(dados[f'cache_{chave}_{nome}']) for chave in campos)
        delta = f'{100*(a/f-1):+.2f}%' if f else 'n/d'
        print('cache',nome,f,l,e,a,b,c,n,delta)


def comparar(antiga,nova,pasta):
    experimento.medir(antiga,nova,pasta,extrair)
    experimento.resumir(pasta,extrair,exibir_cache)


if __name__=='__main__':
    args = list(map(Path,sys.argv[1:]))
    if len(args)==3:
        comparar(*args)
    elif len(args)==1:
        experimento.resumir(args[0],extrair,exibir_cache)
    else:
        raise SystemExit('Uso: comparar_cache.py [anterior nova] diretorio')
