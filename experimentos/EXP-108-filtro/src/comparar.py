"""Compara o preparo do filtro e os 97 controles comuns das versões 0.23 e 0.24."""
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / 'EXP-105-arranque/src'))
from arranque import NOVOS, Comparacao, experimento, extrair, exigir, imprimir

BASE = '8fbc5059b073394faa3b4f01da023f1ff2fed319'
ATUAIS = {
    'linux-arm64': 'f5a1ea5077db7f7e01077a3da774685e1136b66c41bb1874bae2aa6c043d950d',
    'linux-x64': '5eb0de0d2c037e5146623e8f7671518cf24885c1110399638b001fa8011bfabb',
    'windows-arm64': '22a019662eb20f540d644e24e88b2c19046a81b3571f1232301917c6f2c4ac13',
    'windows-x64': 'f76695d220cb15f08ceefae6812f1384743f218a55362f6471ae1716e5dd989f',
}
PARES = {alvo: dict(A=NOVOS[alvo], B=atual) for alvo, atual in ATUAIS.items()}
PERFIS = ('q16', 'distintas', 'ruido', 'colisao', 'varios')
ab = Comparacao(BASE, dict(A='0.23.0-dev', B='0.24.0-dev'), PARES,
                dict(**experimento.extras, preparo_filtro=PERFIS))


def tempos(txt, versao, alvo, comparacao=ab):
    series = extrair(txt, versao, alvo, comparacao)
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
