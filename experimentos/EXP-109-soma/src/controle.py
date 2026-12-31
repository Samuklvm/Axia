"""Regressão do Core 0.25 em relação à 0.24. Execute com dois binários e uma pasta nova."""
from functools import partial
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / 'EXP-108-filtro/src'))
from comparar import ATUAIS, Comparacao, ab, imprimir, tempos

BASE = 'ae9872b19dd8a7eb9d3d820cfd1fd02461dfa1f4'
NOVOS = {
    "linux-arm64": "ccf57fbdcbe15c601d458cefc69665a822a8561a381f8dc0925d156cda4863ff",
    "linux-x64": "4534a109de1a0cbc080383c868fdf245b92bb6ccfbb1f417a5ff83d766d3a4e9",
    "windows-arm64": "447bf5d3e81fd16fbb84418d0557267c86c746e6cdf69118d2ea3689c41691c5",
    "windows-x64": "5f5d5ddf64905be1f8a6e2bd77ecf55fd0ce65c8467822894df65138907ed364"
}
PARES = {alvo: dict(A=ATUAIS[alvo], B=h) for alvo, h in NOVOS.items()}
versoes = dict(A='0.24.0-dev', B='0.25.0-dev')
controle = Comparacao(BASE, versoes, PARES, ab.extras)
extrair = partial(tempos, comparacao=controle)

if __name__ == '__main__':
    args = list(map(Path, sys.argv[1:]))
    if len(args) not in (1, 3):
        raise SystemExit('Uso: controle.py [anterior nova] pasta')
    if len(args) == 3:
        controle.medir(*args, extrair)
    controle.resumir(args[-1], extrair, imprimir)
