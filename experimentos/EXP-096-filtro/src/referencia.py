"""Ordem exaustiva dos inteiros originais e prova por candidato, sem SIMD."""
from bisect import insort
from collections import Counter
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import subprocess
import sys

from filtro import exigir


def rapido(v):
    return min(v)>=-2**26 and max(v)<2**26


def preparar(base):
    n = len(base)
    if n<16 or not all(map(rapido,base)):
        return 32,0,None,[]
    linhas = set(map(tuple,base))
    baixos,altos = sorted(map(min,linhas)),sorted(map(max,linhas))
    lo,hi = baixos[0],altos[-1]
    if len(linhas)>=16 and hi-lo+1>4*(altos[-2]-baixos[1]+1):
        lo,hi = baixos[1],altos[-2]
    passo = (hi-lo)//256+1
    def codigo(v):
        return tuple(min(255,max(0,(x-lo)//passo)) for x in v)
    codigos = list(map(codigo,base))
    if passo>1 and max(Counter(codigos).values())>3*n/4:
        return 64+32*n,0,None,[]
    return 64+32*n,passo,codigo,codigos


def distancia(x,y):
    return sum(abs(a-b) for a,b in zip(x,y))


def perfil(base,indice,q,k):
    _,passo,codigo,codigos = indice
    dist = [(distancia(v,q),i) for i,v in enumerate(base)]
    ids = [i for d,i in sorted(dist)[:k]]
    if not passo or not rapido(q) or k==len(base):
        return [0,0,0,*ids]
    cq = codigo(q)
    prefixo = []
    cortes = 0
    for d,i in dist:
        limite = sum(abs(a-b)*passo-(passo-1) for a,b in zip(codigos[i],cq))
        exigir(limite<=d,'Limite acima da distância real')
        if len(prefixo)>=k and limite>=prefixo[k-1]:
            exigir(i not in ids,'Descarte indevido')
            cortes += 1
        insort(prefixo,d)  # inclui até os vetores que o código nativo descartou
    return [passo,len(base),cortes,*ids]


def testar(ax):
    rng = Random(96)
    def vetor(m):
        return [rng.randint(-m,m-1) for j in range(32)]
    casos = [[vetor(m) for _ in range(n)] for n,m in
             [(1,8),(15,256),(16,128),(17,129),(19,256),(31,2**26),(32,2**31),(33,65536),(65,300)]]
    casos.extend([[[0]*32]*n+[[1024]*32]*(16-n) for n in (11,12,13,16)])
    casos.extend([[[i]*32 for i in range(30)]+[[-2**26]*32,[2**26-1]*32],
                  [[-2**26]*32,[2**26-1]*32]*16,
                  [[0]*32]*15+[[2**26]*32],[[i%7]*32 for i in range(25)]])
    programa = ['''fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);''']
    funcoes,esperado = [],[]
    total = perfis = 0
    for t,base in enumerate(casos):
        indice = preparar(base)
        n = len(base)
        qs = [base[0],base[-1],vetor(600),[0]*32,[-2**26]*32,[2**26-1]*32,[-2**31]*32,[2**31-1]*32]
        ks = sorted({1,min(n,2),min(10,n),max(1,n-1),n})
        esperado.append([indice[0]])
        for q in qs:
            for k in ks:
                esperado.append(perfil(base,indice,q,k))
                total += k
                perfis += 1
        programa.append(f'caso{t}(c);')
        funcoes.append(f'''fn caso{t}(c: CortexQ16) {{
            let base: Lista[Lista[Inteiro]] = {base};
            let f = preparar_filtro_l1(c.preparar_indice_l1(base));
            imprimir(bytes_filtro_l1(f));
            let qs: Lista[Lista[Inteiro]] = {qs};
            para q em qs {{
                para k em {ks} {{
                    let r = perfil_filtro_l1(q,f,k);
                    mut s = "";
                    para x em r {{ s = s+" "+texto(x); }}
                    imprimir(s);
                }}
            }}
        }}''')
    with TemporaryDirectory() as temp:
        src = Path(temp)/'filtro.ax'
        exe = Path(temp)/'filtro.exe'
        src.write_text('\n'.join(programa+['}']+funcoes),encoding='ascii')
        subprocess.run([ax,'build',src,'-o',exe],check=True)
        linhas = subprocess.check_output([exe],text=True,timeout=100).splitlines()
        exigir(len(linhas)==len(esperado),'Contagem de perfis')
        for i,(s,r) in enumerate(zip(linhas,esperado)):
            exigir(list(map(int,s.split()))==r,f'Divergência na linha {i+1} {s} {r}')
    print(len(casos),'bases,',perfis,'perfis,',total,'IDs exatos')


if __name__=='__main__':
    testar(Path(sys.argv[1]).resolve())
