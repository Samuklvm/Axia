"""Reproduz as três cargas com o modelo NumPy do EXP-089, sem o Core."""
from pathlib import Path
import sys
from poda import PADRAO, referencia, exigir
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'EXP-089-cortex/src'))
import numpy as np
from runpy import run_path
codificar = run_path(str(Path(sys.path[0])/'conferir.py'))['referencia']


def conferir():
    v = np.random.default_rng(75).uniform(-0.5,0.5,(512,32)).astype(np.float32)
    v[1::4] = v[::4]
    y = codificar(np.rint(v.astype(np.float64)*65536).astype(np.int64)).tolist()
    unicos = [[i,*r[1:]] for i,r in enumerate(y)]
    for registro in PADRAO:
        nome,n,k,plano = registro[:4]
        base = y if nome=='exemplo' else unicos
        resultados = [referencia(base,q,k,plano) for q in unicos[:n]]
        total,cortes,calculadas = [sum(r[j] for r in resultados) for j in range(3)]
        soma = sum((j+1)*id for r in resultados for j,id in enumerate(r[3:]))
        exigir(registro[4:]==[total,cortes,calculadas,total*32-calculadas,soma],nome)
        print(nome,cortes,'cortes,',total*32-calculadas,'coordenadas omitidas')


if __name__=='__main__':
    conferir()
