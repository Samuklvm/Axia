"""Reutiliza os controles da 0.25 na comparação com a 0.26."""
from functools import partial
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP / "EXP-109-soma/src"))
from controle import NOVOS as ANTERIORES, Comparacao, ab, imprimir, tempos

BASE = "57e20e17a2469e317a10977248a6640bb8c77053"
NOVOS = {
    "linux-arm64": "dfc8052dee5088826b6203f38a02d873653743c8a4721f6c06b7a145eb4210a0",
    "linux-x64": "2217f8f317ad12d457e71f3c1ac74d7c69de0cca6ded155e80113e460e352900",
    "windows-arm64": "440af70a12ebb06c63cdfb9899863e8333d9caddd1779df6952bac4effd4012f",
    "windows-x64": "a8a25f14b04e7cc704ae7e03a79d10a4efac31851359273252fb7c80243d0bdb"
}
PARES = {alvo: dict(A=ANTERIORES[alvo], B=h) for alvo, h in NOVOS.items()}
versoes = dict(A="0.25.0-dev", B="0.26.0-dev")
comparacao = Comparacao(BASE, versoes, PARES, ab.extras)
extrair = partial(tempos, comparacao=comparacao)

if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) not in (1, 3):
        raise SystemExit("Uso: regressao.py [anterior nova] pasta")
    if len(args) == 3:
        comparacao.medir(*args, extrair)
    comparacao.resumir(args[-1], extrair, imprimir)
