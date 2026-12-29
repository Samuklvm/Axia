"""Controle independente, só biblioteca padrão. Enumera os custos e as somas ordenadas."""
from pathlib import Path
from fractions import Fraction
from selecao import CASOS, exigir


def custo(b,t,h):
    return h if h<t else t-1+b


def horizonte():
    texto = []
    pares = misturas = 0
    for b in range(2,13):
        dias = range(1,2*b+1)
        pes = [b**j*(b-1)**(b-1-j) for j in range(b)]
        razao = Fraction(b**b,sum(pes))
        piores = [max(Fraction(custo(b,t,h),min(h,b)) for h in dias)
                  for t in range(1,2*b+2)]
        exigir(min(piores)==piores[b-1]==Fraction(2*b-1,b),'Limiar')
        for h in dias:
            valor = sum(w*custo(b,t,h) for t,w in enumerate(pes,1))
            exigir(Fraction(valor,sum(pes)*min(h,b))==razao,'Mistura')
        pares += len(piores)*len(dias)
        misturas += len(dias)
        texto.append(f'{b} {2*b-1} {b} {razao.numerator} {razao.denominator}')
    texto.append(f'AXIA-OK {pares} {misturas}')
    arq = Path(__file__).resolve().parents[1]/'resultados/run_01/horizonte.txt'
    exigir(arq.read_text().splitlines()==texto,'Horizonte')


def chave(nome,i):
    if nome=='livre':
        return (31*i+1,)
    if nome=='duas':
        return tuple(5000+17*j+(i if j>=10 else 0) for j in range(16))
    if nome=='colisao':
        return tuple(5000+17*j+i*((j==10)-(j==11)) for j in range(16))
    if (nome=='ineditas' or (nome=='inicio' and i<64) or (nome=='fim' and i>=64)
            or (nome=='volta' and 320<=i<640)):
        return tuple(5000+i+17*j for j in range(16))
    return tuple(4400+3900*((i+j)%4) for j in range(16))


def somas():
    # Colunas pareadas. Para cada soma s, a contribuicao e s ou 24576-s.
    lados = []
    for i in range(1024):
        bits = [(i>>j)&1 for j in range(10)]
        bits += [bits[0]^bits[j] for j in range(1,7)]
        lados.append([j for j,b in enumerate(bits) if b])
    cache = {}
    for perfil,(_,_,esperado) in CASOS.items():
        soma = 0
        nome = perfil.split('_')[0]
        for i in range(1024):
            s = chave(nome,i)
            if s not in cache:
                if nome=='livre':
                    dist = [32*abs(32*x-s[0]) for x in range(1024)]
                else:
                    dif = [24576-2*v for v in s]
                    dist = [sum(dif[j] for j in linha) for linha in lados]
                ids = sorted(range(1024),key=dist.__getitem__)[:10]
                cache[s] = sum(j*x for j,x in enumerate(ids,1))
            soma += cache[s]
        exigir(soma==esperado,perfil)


if __name__=='__main__':
    horizonte()
    somas()
    print('AXIA-OK',len(CASOS))
