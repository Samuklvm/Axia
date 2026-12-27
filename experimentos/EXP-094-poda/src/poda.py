"""Valida a contagem e a ordem dos vizinhos sem usar o ranking da Axia."""
from bisect import insort
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory

PASTA = Path(__file__).resolve().parent
if not (PASTA/'lotes.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-093-lotes/src'))
from lotes import conferir_lotes, exigir

# Valores reproduzidos a partir dos vetores do EXP-089 por referencia_modelo.py.
PADRAO = [
    ['exemplo', 64,10,0,24576,4290,717792,68640,870868],
    ['distintas',64,10,1,32768,5799,955792,92784,854661],
    ['completa',1,512,1,512,0,16384,0,33624990],
]


def conferir_poda(txt):
    linhas = txt.splitlines()
    exigir(linhas.count('poda_validacao OK | 1792 IDs conferidos')==1,'Validação da poda ausente')
    dados = [r.split()[1:] for r in linhas if r.startswith('poda_l1 ') and not r.startswith('poda_l1 base ')]
    registros = [[r[0], *map(int,r[1:])] for r in dados]
    exigir(registros==PADRAO,'Contagem ou soma de controle da poda')
    return registros


def referencia(base, q, k, plano):
    # Calcular todas as distâncias. Determinar a possibilidade de corte
    # pela lista anterior de pares completos, inclusive nos empates.
    apta = len(base)>=16 and all(-2**26<=x<2**26 for v in [*base,q] for x in v)
    ranking = []
    vistas = set()
    cortes = vetores = 0
    for i,v in enumerate(base):
        dif = [abs(int(x)-int(y)) for x,y in zip(v,q)]
        if plano or tuple(v) not in vistas:
            vetores += 1
            if apta and i>=k and sum(dif[:16])>=ranking[k-1][0]:
                cortes += 1
        vistas.add(tuple(v))
        insort(ranking,(sum(dif),i))
    ids = [i for _,i in ranking[:k]]
    return [vetores,cortes,vetores*32-cortes*16,*ids]


def conferir_ids(ax):
    rng = Random(94)
    lo,hi = -2**26,2**26-1
    casos = []
    programa = ['fn principais() {', 'let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);']
    for i,n in enumerate((15,16,17,31,32,33,34,67,95)):
        base = [[lo]*32,[hi]*32]+[[rng.randint(lo,hi) for _ in range(32)] for _ in range(n-2)]
        if i%2 == 0:
            base[3::4] = base[1::4][:n//4]
        if n==34:
            base[-1][-1] = hi+1
        qs = [base[0],base[1],[0]*32,[rng.randint(lo,hi) for _ in range(32)]]
        for j,x in enumerate((lo-1,hi+1,-2**31,2**31-1)):
            q = [0]*32
            q[(j*9+i)%32] = x
            qs.append(q)
        programa += [f'let b{i}: Lista[Lista[Inteiro]] = {base};',
                     f'let p{i} = c.preparar_indice_l1(b{i});',
                     f'let qs{i}: Lista[Lista[Inteiro]] = {qs};',
                     f'calibrar_l1(p{i},qs{i},10);',
                     f'para q em qs{i} {{ para k em [1,2,10,{n}] {{ para plano em [0,1] {{',
                     f'let perfil = perfil_l1(q,p{i},k,plano);',
                     'para valor em perfil { imprimir(valor); } } } }']
        for q in qs:
            for k in (1,2,10,n):
                for plano in (0,1):
                    casos.append(referencia(base,q,k,plano))
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        f, exe = d/'teste.ax', d/'teste.exe'
        f.write_text('\n'.join(programa+['}']),encoding='ascii')
        subprocess.run([ax,'build',f,'-o',exe],check=True)
        resultado = list(map(int,subprocess.check_output([exe],text=True).split()))
        exigir(resultado==[v for caso in casos for v in caso], 'Contagem ou IDs diferentes da referência')
    print(len(casos),'perfis,',sum(len(c)-3 for c in casos),'IDs exatos')


if __name__=='__main__':
    conferir_ids(Path(sys.argv[1]).resolve())
    for arquivo in sys.argv[2:]:
        print(len(conferir_poda(Path(arquivo).read_text(encoding='utf-8'))),'contagens do relatório verificadas')
