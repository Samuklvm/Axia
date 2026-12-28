"""Compara o Core com a enumeração das escolhas de substituição sem antecipação de carga."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from regioes import exigir, registrar


def minimo(seq):
    custos = {frozenset():0}
    for chave in seq:
        proximos = {}
        for fila,custo in custos.items():
            if chave in fila:
                opcoes = [fila]
            elif len(fila)<4:
                opcoes = [fila|{chave}]
            else:
                opcoes = [(fila-{x})|{chave} for x in fila]
            for nova in opcoes:
                v = custo+(chave not in fila)
                proximos[nova] = min(v,proximos.get(nova,v))
        custos = proximos
    return min(custos.values())


def simular(seq,eco):
    fila,ultima,total = [],None,0
    for chave in seq:
        ultima,(f,_,_) = registrar(fila,ultima,chave,eco)
        total += f
    return total


def conferir(ax):
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/'paginacao.exe'
        subprocess.run([ax,'build',Path(__file__).with_suffix('.ax'),'-o',exe],check=True,timeout=60)
        linhas = subprocess.check_output([exe],text=True,timeout=60).splitlines()
    vistos,exemplos,contagem = set(),{},Counter()
    for s in linhas:
        codigo,a,b = map(int,s.split())
        seq = tuple(map(int,f'{codigo:08d}'))
        exigir(len(seq)==8 and seq not in vistos,'Sequência repetida ou longa')
        exigir(all(x<5 and x<=1+max(seq[:i],default=-1) for i,x in enumerate(seq)),'Renomeação')
        vistos.add(seq)
        opt = minimo(seq)
        exigir((a,b)==(simular(seq,False),simular(seq,True)) and opt<=min(a,b),'Divergência em '+s)
        tipo = 'melhor' if b<a else 'pior' if b>a else 'empate'
        contagem[tipo] += 1
        contagem['otimo_lru'] += a==opt
        contagem['otimo_eco'] += b==opt
        exemplos.setdefault(tipo,(''.join(map(str,seq)),a,b,opt))
    # S(n,k) = k*S(n-1,k)+S(n-1,k-1), somado ate k=5.
    q = [1,0,0,0,0,0]
    for _ in range(8):
        q = [0]+[k*q[k]+q[k-1] for k in range(1,6)]
    exigir(len(vistos)==sum(q) and all(contagem[k] for k in ('melhor','pior','empate')),'Cobertura')
    print(len(vistos),dict(contagem),exemplos)
    dupla = [0,1,2,3,4]+[i%2*4 for i in range(1531)]
    exigir((simular(dupla,False),simular(dupla,True),minimo(dupla))==(6,7,5),'Alternância')
    for n in [8,24,1536]:
        seq = [i%5 for i in range(n)]
        print(n,'ciclo de cinco. LRU, retorno, ótimo',simular(seq,False),simular(seq,True),minimo(seq))


if __name__=='__main__':
    conferir(Path(sys.argv[1]).resolve())
