"""Oráculo integral, com desempate pelo ID, inclusive na transição entre lotes."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from cache_l1 import AQUI, exigir


def vetor(i,fase):
    if fase==6:
        return [0]*32
    if fase==4 or (fase==5 and not 6<=i<58):
        linha = [2000+i]*32
        if fase==5:
            linha[i%5] = -2000-i
        return linha
    if fase in (1,2) or (fase==3 and 6<=i<58):
        linha = [2**31-1-i]*32
        if fase==2:
            linha[i%5] = i-2**31
        return linha
    return [((i+3)*(j+5)*127+i*11)%991-495 for j in range(32)]


def ranking(linha,base):
    def distancia(j):
        return sum(abs(x-y) for x,y in zip(linha,base[j]))
    return sorted(range(len(base)),key=distancia)


def validar(saida):
    linhas = iter(saida.splitlines())
    lotes = ids = 0
    modos = set()
    for n in (1,7,8,9,17,32,33,65,129):
        base = [vetor(2*(j//2),0) for j in range(n)]
        referencias = [[ranking(vetor(i,fase),base) for i in range(64)] for fase in range(7)]
        for k in (1,(n+1)//2,n):
            for fase in (0,1,2,3,4,5,6,1):
                for m in (1,11,12,13,64):
                    atual = list(map(int,next(linhas).split()))
                    exigir(atual[:4]==[n,k,fase,m],'Ordem dos testes')
                    via,buscas,pausa = atual[4:]
                    exigir(via in (0,1) and 0<=buscas<=m and 0<=pausa<=3,'Perfil da decisão')
                    if m<12 or fase==6:
                        exigir(via==0,'Ativação sem repetição útil')
                    if m==64 and fase in (3,5) and n==129:
                        modos.add((fase,via,pausa))
                    for ordem in referencias[fase][:m]:
                        exigir(list(map(int,next(linhas).split()))==ordem[:k],f'IDs no lote {lotes}')
                        ids += k
                    lotes += 1
    exigir(next(linhas,None) is None,'Saída extra')
    exigir({(3,0,0),(5,1,3)}<=modos,'Bordas enganosas')
    print(lotes,'lotes,',ids,'IDs, decisões nas bordas',sorted(modos))


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        exe = Path(tmp)/'admissao.exe'
        subprocess.run([sys.argv[1],'build',AQUI/'admissao.ax','-o',exe],check=True,timeout=60)
        validar(subprocess.check_output([exe],text=True,timeout=90))
