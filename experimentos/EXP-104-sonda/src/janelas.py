"""Verificação independente das partições de oito posições e das massas de colisão."""
from collections import Counter
import sys


def palavras(prefixo=(0,)):
    if len(prefixo)==8:
        yield prefixo
    else:
        for simbolo in range(max(prefixo)+2):
            yield from palavras(prefixo+(simbolo,))


def verificar(linhas):
    contagem = Counter()
    for v in palavras():
        k = len(set(v))
        massa = sum(n*n for n in Counter(v).values())
        codigo = int(''.join(map(str,v)),8)
        esperado = [codigo,k,massa,int(k<=4)]
        if list(map(int,next(linhas,'').split()))!=esperado:
            raise ValueError(f'{v} {esperado}')
        contagem[k,massa] += 1
    if next(linhas,None) is not None or sum(contagem.values())!=4140:
        raise ValueError('Bell(8)')
    for (k,massa),n in sorted(contagem.items()):
        print(k,massa,n)
    print('AXIA-OK',sum(contagem.values()),sum(n for (k,m),n in contagem.items() if k<=4))


if __name__=='__main__':
    verificar(iter(sys.stdin))
