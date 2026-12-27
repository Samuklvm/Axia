"""Confronta a Axia com ordenação exaustiva de inteiros e contagem por conjuntos."""
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import combinations
import subprocess
import sys

from blocos import PADRAO, exigir


def distancia(x,y):
    return sum(abs(a-b) for a,b in zip(x,y))


def diretorio(base):
    n = len(base)
    m = (n+31)//32
    if n<64:
        return 0,[]
    planos = [[list(range(i,min(i+32,n))) for i in range(0,n,32)]]
    if n%32==0:
        planos.append([list(range(i,n,m)) for i in range(m)])
    for modo,particao in enumerate(planos,1):
        bolas = []
        for ids in particao:
            c = base[ids[0]]
            bolas.append((c,max(distancia(c,base[i]) for i in ids),ids))
        if m>64 or any(distancia(x,y)>r+s for (x,r,_),(y,s,_) in combinations(bolas,2)):
            return modo,bolas
    return 0,[]


def verificar(base,qs,ks):
    modo, bolas = diretorio(base)
    yield modo
    for q in qs:
        ordem = sorted((distancia(v,q),i) for i,v in enumerate(base))
        limites = [(distancia(q,c)-r,distancia(q,c)+r,ids) for c,r,ids in bolas]
        for k in ks:
            ids = [i for _,i in ordem[:k]]
            ativos = limites if k<=32 else []
            teto = min((alto for _,alto,v in ativos if len(v)>=k),default=None)
            descartes = [v for baixo,_,v in ativos if baixo>teto]
            fora = {i for v in descartes for i in v}
            exigir(fora.isdisjoint(ids),'Corte incorreto')
            yield [len(ativos),len(descartes),len(fora),*ids]


def controles():
    def vetor(g,i):
        return [(g-32)*4096+(37*i+13*j+g*j*i)%251 for j in range(32)]
    base = [vetor(g,i) for g in range(64) for i in range(32)]
    qs = [vetor(g,32) for g in range(64)]
    for nome,dados in [('agrupada',base),('intercalada',sorted(range(len(base)),key=lambda i:i%32))]:
        if nome=='intercalada':
            dados = [base[i] for i in dados]
        modo,*perfis = verificar(dados,qs,[10])
        soma = sum((j+1)*i for r in perfis for j,i in enumerate(r[3:]))
        exigir([modo,2064,*[sum(r[j] for r in perfis) for j in range(3)],len(dados)*64,soma]==PADRAO[nome],nome)


def testar(ax):
    programa = ['''fn principais() {
    let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);''']
    funcoes = []
    esperado = []
    total = perfis = 0
    modos = set()
    casos = [(n,0) for n in [1,2,15,31,32,33,63,64,65,73,95,96,97,129,161,2049]]
    casos += [(n,1) for n in [64,96,128,160,256]]+[(97,2),(160,2),(128,3)]
    for t,(n,tipo) in enumerate(casos):
        # Coordenadas geradas em Axia e Python. Colunas repetidas, caudas e dois extremos de i32.
        def vetor(i):
            g = (i%(n//32) if tipo==1 else i//32)
            if tipo==2:
                return [(-2**31 if g%2==0 else 2**31-1)]*32
            if tipo==3:
                return [100*(i%2)]*32
            return [2000*g+((i%7)*j+13)%17 for j in range(32)]
        base = [vetor(i) for i in range(n)]
        qs = [base[0],base[-1],[0]*32,[1013]*32,[-2**31]*32,[2**31-1]*32]
        ks = list(range(1,n+1)) if n<=97 else [1,2,10,15,16,31,32,33,n]
        modo,*refs = verificar(base,qs,ks)
        modos.add(modo)
        esperado.append([modo])
        esperado.extend(refs)
        total += sum(len(r)-3 for r in refs)
        perfis += len(refs)
        programa.append(f'caso{t}(c);')
        funcoes.append(f'''fn caso{t}(c: CortexQ16) {{
        let base{t}: Lista[Lista[Inteiro]] = [];
        para i em intervalo(0,{n}) {{
            mut g = i/32;
            se {tipo}==1 {{ g = i%{max(n//32,1)}; }}
            let v: Lista[Inteiro] = [];
            para j em intervalo(0,32) {{
                mut z = 2000*g+((i%7)*j+13)%17;
                se {tipo}==2 {{
                    z = -2147483648;
                    se g%2==1 {{ z = 2147483647; }}
                }}
                se {tipo}==3 {{ z = 100*(i%2); }}
                lista_adicionar(v,z);
            }}
            lista_adicionar(base{t},v);
        }}
        let p{t} = c.preparar_indice_l1(base{t});
        let b{t} = preparar_blocos_l1(p{t});
        imprimir(modo_blocos_l1(b{t}));
        let qs{t}: Lista[Lista[Inteiro]] = {qs};
        para q em qs{t} {{
            para k em {ks} {{
                let r = perfil_blocos_l1(q,b{t},k);
                mut s = "";
                para x em r {{ s = s+" "+texto(x); }}
                imprimir(s);
            }}
        }}
        }}''')
    exigir(modos=={0,1,2},'Cobertura de planos')
    with TemporaryDirectory() as temp:
        src = Path(temp)/'blocos.ax'
        exe = Path(temp)/'blocos.exe'
        src.write_text('\n'.join(programa+['}']+funcoes),encoding='ascii')
        subprocess.run([ax,'build',src,'-o',exe],check=True)
        linhas = subprocess.check_output([exe],text=True,timeout=100).splitlines()
        exigir(len(linhas)==len(esperado),'Contagem de perfis')
        for i,(s,r) in enumerate(zip(linhas,esperado)):
            exigir(list(map(int,s.split()))==r,f'Divergência na linha {i+1}')
    print(len(casos),'bases,',perfis,'perfis,',total,'IDs exatos')


if __name__=='__main__':
    testar(Path(sys.argv[1]).resolve())
    controles()
