"""Compara o preparo do filtro e os 97 controles comuns das versões 0.23 e 0.24."""
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / 'EXP-105-arranque/src'))
from arranque import NOVOS, Comparacao, experimento, extrair, exigir, imprimir

BASE = '8fbc5059b073394faa3b4f01da023f1ff2fed319'
ATUAIS = {
    'linux-arm64': 'cd75df8a4713d998d1c3b5019d97286ee5afa8937ed212f6d011aade5e27ef66',
    'linux-x64': '65ee73715cba38609d702cedcd82942fd14a7b06f42948eb5b7b778e8f63c174',
    'windows-arm64': '9e3a45907c8390c2a96cefa886ded5b520e1b2c06ea724c03f0605e382a9abf6',
    'windows-x64': '36f677b333665b7ed647500703d31e2e6e9ee26446ca978ea69b944655d787b4',
}
PARES = {alvo: dict(A=NOVOS[alvo], B=atual) for alvo, atual in ATUAIS.items()}
PERFIS = ('q16', 'distintas', 'ruido', 'colisao', 'varios')
ab = Comparacao(BASE, dict(A='0.23.0-dev', B='0.24.0-dev'), PARES,
                dict(**experimento.extras, preparo_filtro=PERFIS))


def tempos(txt, versao, alvo):
    series = extrair(txt, versao, alvo, ab)
    for perfil in PERFIS:
        amostra = [int(linha.split()[4]) for linha in txt.splitlines()
                   if linha.startswith(f'filtro_us {perfil} 1 ')]
        exigir(len(amostra) == 6 and min(amostra) >= 0, perfil)
        series[f'preparo_filtro_{perfil}'] = amostra
    return series


if __name__ == '__main__':
    args = list(map(Path, sys.argv[1:]))
    if len(args) not in (1, 3):
        raise SystemExit('Uso: comparar.py [anterior nova] pasta')
    if len(args) == 3:
        ab.medir(*args, tempos)
    ab.resumir(args[-1], tempos, imprimir)
