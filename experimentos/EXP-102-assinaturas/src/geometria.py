"""Usa as saídas de Axia para auditar a isometria e cada ID por cálculo direto."""
from itertools import combinations
import sys
from assinaturas import exigir
from regioes import registrar


def l1(x,y):
    exigir(len(x)==len(y),'Dimensão inconsistente')
    return sum(abs(a-b) for a,b in zip(x,y))


def mapa(base):
    classes = {}
    simples = []
    for j,col in enumerate(zip(*base)):
        tipos = len(set(col))
        if tipos==2:
            mascara = tuple(x==col[0] for x in col)
            classes.setdefault(mascara,[]).append(j)
        elif tipos>2:
            simples.append(j)
    grupos = []
    for indices in classes.values():
        if len(indices)>1:
            grupos.append(indices)
        else:
            simples.extend(indices)
    return grupos,sorted(simples)


def validar_base(ler):
    base,imagens = zip(*[(ler(32),ler()) for _ in range(66)])
    qs,chaves = zip(*[(ler(32),ler()) for _ in range(40)])
    grupos,simples = mapa(base)
    dim = len(grupos)+len(simples)
    caixa = [(min(c),max(c)) for c in zip(*base)]
    for i,j in combinations(range(66),2):
        exigir(l1(base[i],base[j])==l1(imagens[i],imagens[j]),'Distância entre linhas')
    ordens = []
    for q,chave in zip(qs,chaves):
        proj = [min(max(v,lo),hi) for v,(lo,hi) in zip(q,caixa)]
        exigir(len(chave)==dim and chave[len(grupos):]==[proj[j] for j in simples],'Eixos')
        deslocamento = l1(q,proj)
        distancias = [l1(q,x) for x in base]
        exigir(distancias==[deslocamento+l1(chave,y) for y in imagens],'Distância à consulta')
        ordens.append(sorted(range(66),key=lambda i:(distancias[i],i)))
    for k in (1,10,32,66):
        fila,ultima = [],None
        for _ in range(3):
            totais = [0,0,0]
            for chave in chaves:
                ultima,cont = registrar(fila,ultima,tuple(chave),True)
                totais = [x+y for x,y in zip(totais,cont)]
            perfil = [1488+32*k,dim,len(grupos),sum(map(len,grupos)),len(fila),40-totais[0],*totais]
            exigir(ler(9)==perfil,'Perfil e política de substituição')
            exigir(ler(40*k)==[v for ordem in ordens for v in ordem[:k]],'Classificação')
    return dim


def validar(texto):
    linhas = iter(texto.splitlines())

    def ler(n=None):
        tamanho,*v = map(int,next(linhas).split())
        exigir(tamanho==len(v) and (n is None or n==tamanho),'Vetor incompleto')
        return v

    dims = [validar_base(ler) for _ in range(8)]
    exigir(next(linhas,None) is None and dims==[0,1,16,18,31,15,32,32],'Conjunto de bases')
    print('8 bases | 17160 pares | 21120 distâncias de consulta | 104640 IDs | dimensões',dims)


if __name__=='__main__':
    validar(sys.stdin.buffer.read().decode('ascii'))
