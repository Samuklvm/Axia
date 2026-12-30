"""Compara o preparo do filtro e os 97 controles comuns das versões 0.23 e 0.24."""
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / 'EXP-105-arranque/src'))
from arranque import NOVOS, Comparacao, experimento, extrair, exigir, imprimir

BASE = '8fbc5059b073394faa3b4f01da023f1ff2fed319'
ATUAIS = {
    'linux-arm64': '66f8d328e1c0a3bf6b32a911b404a2353c72b3869ba7c198b1e7355989464cc9',
    'linux-x64': '2c9e2e2983b8f829a3d9f3723f256b2bb4592678c8bf8b0b8bd39246acc0b782',
    'windows-arm64': '16587fda2fbb680bcace93f17bc42fe9183574f54c27fbc1d9479f82d8e7aa6c',
    'windows-x64': 'c66baf50a1bd482a46fbe89d65d39f1469deb40ec7a7d747582ae0bb7c85aef3',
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
