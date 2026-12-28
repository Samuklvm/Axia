"""Audita as 49 decisões, inclusive os ciclos reais e o custo de escolha."""
from pathlib import Path
from statistics import median
import sys

PASTA = Path(__file__).resolve().parent
if not (PASTA/'filtro.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-096-filtro/src'))
from filtro import exigir, conferir, conferir_lotes, conferir_poda, verificar_blocos, verificar as verificar_filtro

# horizonte, buscas por lote, candidato, distintas amostradas, bytes de preparo
CASOS = {
    'q16': (32,64,3,64,18216),
    'agrupada': (32,64,1,64,3304),
    'intercalada': (32,64,2,64,3304),
    'curta': (1,64,0,0,120),
    'repetida': (32,1,0,1,632),
    'colapso': (32,64,0,64,17896),
    'mudanca': (32,64,1,64,3304),
}


def escolha(cand, u, a, b, tempo, h):
    if tempo<0 or min(a,b)<=0 or b*100>90*a:
        return 0
    ganho = (a-b)/2 * (u/8) * h
    return cand if ganho>tempo else 0


def razao(a,b,s):
    if min(a,b)>0:
        exigir(abs(float(s)-a/b)<=0.000501,'Razão de tempo')
    else:
        exigir(s=='n/d','Resolução insuficiente')


def verificar(txt):
    linhas = txt.splitlines()
    exigir(linhas.count('plano_validacao OK | 640 IDs por metodo e lote')==1,'Validação de planos')
    def dados(chave):
        return [r.split()[1:] for r in linhas if r.startswith(chave+' ') and r.split()[1]!='base']
    brutos = dados('plano_us')
    resumos = dados('plano_resumo')
    exigir([r[0] for r in resumos]==list(CASOS),'Ordem dos resumos de planos')
    exigir([r[0] for r in brutos]==[x for x in CASOS for _ in range(7)],'Ordem das amostras de planos')
    resultado = {}
    for nome,h0,p0,a0,b0,t0,f0,x0,y0,z0 in resumos:
        h, buscas, cand, u, memoria = CASOS[nome]
        exigir(int(h0)==h,'Horizonte')
        custos, normais, planos, totais, modos = [],[],[],[],[]
        rows = [list(map(int,r[1:])) for r in brutos if r[0]==nome]
        for i,(r,hor,n,c,modo,via,m,a,b,t,mem,p,x,y,recuos) in enumerate(rows,1):
            exigir((r,hor,n,c,via,m,mem)==(i,h,h if i==7 else 1,buscas,cand,u,memoria),'Perfil '+nome)
            exigir(0<=min(p,x,y)<=max(p,x,y)<=10**12 and -1<=t<=p,'Relógio')
            exigir(0<=min(a,b)<=max(a,b)<=2*10**9 and (a==0)==(b==0),'Tempos da amostra')
            exigir(cand or a==b==0,'Amostra dispensada')
            exigir(escolha(via,m,a,b,t,h)==modo,'Seleção '+nome)
            esperado = 61*n if nome=='mudanca' and modo else 0
            exigir(recuos==esperado,'Recuos '+nome)
            modos.append(modo)
            if i<7:
                custos.append(p)
                normais.append(x)
                planos.append(y)
                totais.append(p+h*y)
            else:
                exigir([int(x0),int(y0)]==[x,p+y],'Ciclo real')
                razao(x,p+y,z0)
        medianas = [median(v) for v in (custos,normais,planos,totais)]
        exigir(medianas==list(map(float,[p0,a0,b0,t0])),'Medianas de planos')
        razao(h*medianas[1],medianas[3],f0)
        resultado[nome] = [custos,[h*a for a in normais],totais,[int(x0)],[int(y0)],modos]
    return resultado


if __name__=='__main__':
    for arquivo in sys.argv[1:]:
        d = verificar(Path(arquivo).read_text(encoding='utf-8'))
        print(arquivo,sum(len(v[-1]) for v in d.values()),'decisões conferidas')
