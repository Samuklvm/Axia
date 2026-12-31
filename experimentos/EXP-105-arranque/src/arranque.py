"""Compara o seletor 0.22 e 0.23 com os mesmos controles e nove perfis."""
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / 'EXP-104-sonda/src'))
from sonda import HASHES, Comparacao, controles_comuns, imprimir
from selecao import CASOS, exigir, testar, verificar_selecao

BASE = '6ea7e251a3c2ae1e42610abe4d1698a2b686e865'
NOVOS = {
    'linux-arm64': 'a981570247bdf0595d9f3c298ebfbe5c325f6a619a255caecf56570cadfa88e9',
    'linux-x64': '9bd9bf166ecf5a369273d27f3547caf65a6b7a904001225fade766353d2c741b',
    'windows-arm64': '23cd64b24e034e99017d79347e65319ae2bf0c43142f49efb6ea4a61928eea87',
    'windows-x64': 'aca7d9a684b503b52fb0788cd5604a3be6087287f2d155f3e30722898ea6731a',
}
PARES = {alvo: dict(A=HASHES[alvo]['B'], B=atual) for alvo, atual in NOVOS.items()}
ANTERIOR = dict(CASOS, colisao_64=(1024, (), CASOS['colisao_64'][2]))
ATUAL = ANTERIOR.copy()
for nome, buscas, ativos in [
    ('pares_64', 4, range(1, 17)),
    ('fim_64', 964, (1,)),
    ('inicio_64', 68, range(2, 17)),
    ('volta_64', 324, (*range(1, 6), *range(11, 17))),
]:
    ATUAL[nome] = buscas, ativos, ANTERIOR[nome][2]

experimento = Comparacao(BASE, dict(A='0.22.0-dev', B='0.23.0-dev'), PARES,
                         dict(selecao=dict(vetores=1024, consultas=1024, perfis=list(ATUAL), k=10)))


def extrair(txt, versao, alvo, comparacao=experimento):
    comparacao.conferir_cabecalho(txt, versao, alvo)
    series = controles_comuns(txt, versao)
    perfis = ANTERIOR if comparacao.versoes[versao] == '0.22.0-dev' else ATUAL
    for nome, t in verificar_selecao(txt, tripla=True, casos=perfis).items():
        series['sonda_'+nome+'_plano'] = [t[0]]
        series['sonda_'+nome+'_seletor'] = [t[1]]
        if versao == 'B':
            for i, v in enumerate(t):
                series[f'sel_{nome}_{i}'] = [v]
    return series


def conferir_trilha(txt, perfis):
    linhas = txt.splitlines()
    exigir(len(linhas) == len(perfis), 'Perfis incompletos')
    for linha, (nome, (buscas, ativos, soma)) in zip(linhas, perfis.items()):
        caso, passo = nome.split('_')
        bits = ''.join('1' if i in ativos else '0' for i in range(1, 1024//int(passo)+1))
        exigir(linha.split() == [caso, passo, str(buscas), str(soma), bits], nome)
    print('AXIA-OK 9 perfis | 1152 lotes | 92160 IDs')


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args:
        testar(sys.stdin.buffer.read().decode('utf-8'), tripla=True, casos=ATUAL)
    elif args in (['--anterior'], ['--atual']):
        conferir_trilha(sys.stdin.buffer.read().decode('ascii'),
                        ATUAL if args[0] == '--atual' else ANTERIOR)
    elif len(args) in (1, 3):
        pasta = Path(args[-1])
        if len(args) == 3:
            experimento.medir(Path(args[0]), Path(args[1]), pasta, extrair)
        experimento.resumir(pasta, extrair, imprimir)
    else:
        raise SystemExit('Uso: arranque.py [--anterior | --atual | [anterior nova] pasta]')
