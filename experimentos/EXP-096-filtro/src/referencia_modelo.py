"""Recalcula os cinco perfis da bancada sem executar o Core."""
from pathlib import Path
from runpy import run_path
import sys
import numpy as np
from referencia import preparar, perfil
from filtro import PADRAO, exigir


def conferir():
    modelo = Path(__file__).resolve().parents[2]/'EXP-089-cortex/src/conferir.py'
    sys.path.insert(0,str(modelo.parent))
    codificar = run_path(str(modelo))['referencia']
    v = np.random.default_rng(75).uniform(-0.5,0.5,(512,32)).astype(np.float32)
    v[1::4] = v[::4]
    y = codificar(np.rint(v.astype(np.float64)*65536).astype(np.int64)).tolist()
    unicos = [[i,*r[1:]] for i,r in enumerate(y)]
    qs = unicos[:64]
    ru = [[x+(127*i+379*j)%4097-2048 for j,x in enumerate(q)] for i,q in enumerate(qs)]
    perto = [list(range(i,i+32)) for i in range(511)]
    longe = [list(range(i,i+32)) for i in range(60000000,60000004)]
    for nome,base,consultas in [('q16',y,qs),('distintas',unicos,qs),('ruido',y,ru),
                                ('colisao',perto+longe[:1],perto[:64]),
                                ('varios',perto[:508]+longe,perto[:64])]:
        indice = preparar(base)
        perfis = [perfil(base,indice,q,10) for q in consultas]
        codigos = sum(r[1] for r in perfis)
        cortes = sum(r[2] for r in perfis)
        soma = sum((j+1)*i for r in perfis for j,i in enumerate(r[3:]))
        atual = [indice[0],indice[1],codigos,cortes,codigos-cortes,soma]
        exigir(atual==PADRAO[nome],f'{nome} {atual}')
        print(nome,atual)


if __name__=='__main__':
    conferir()
