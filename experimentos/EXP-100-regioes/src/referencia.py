"""Gera programas Axia e verifica cada ID com uma ordenação integral em Python."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import subprocess
import sys
from regioes import exigir, registrar


def conferir(ax):
    rng = Random(100)
    lo,hi = -2**31,2**31-1
    def ponto(m):
        return [rng.randrange(-m,m) for _ in range(32)]
    bases = [[ponto(m) for _ in range(n)] for n,m in
             [(1,5),(2,40),(15,4),(16,100),(31,2**31),(33,10),(64,128),(65,2**26),(97,500)]]
    bases += [[[1000*(i//32)]*32 for i in range(128)],[[1000*(i%4)]*32 for i in range(128)],
              [[lo]*32,[hi]*32,[-1]*32,[0]*32]*17,[[0]*32]*70,
              [[-9]+[1]*31,[9]+[1]*31,[9]+[1]*31,[-9]+[1]*31]]
    programa = ['''fn principais() {
        let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);''']
    funcoes,esperados = [],[]
    for h,base in enumerate(bases):
        n = len(base)
        ks = sorted({k for k in (1,2,10,31,32,33,n) if k<=n})
        caixa = [(min(col),max(col)) for col in zip(*base)]
        # Perguntas que coincidem em 31 coordenadas, mas podem trocar a ordem.
        qs = [base[0],base[-1],[lo]*32,[hi]*32,[1]*32,[-1]*32,[lo]*32,
              *[[i]+[hi-i]*31 for i in range(6)],*[[i]+[hi]*31 for i in range(5)],
              *[ponto(1000) for _ in range(4)],base[0]]
        chaves = [tuple(max(a,min(b,v)) for v,(a,b) in zip(q,caixa)) for q in qs]
        ordem = [sorted(range(n),key=lambda j:(sum(abs(a-b) for a,b in zip(q,base[j])),j)) for q in qs]
        cal = [list(range(i,i+32)) for i in range(64)]
        programa.append(f'caso{h}(c);')
        funcoes.append(f'''fn caso{h}(c: CortexQ16) {{
            let base: Lista[Lista[Inteiro]] = {base};
            let p = c.preparar_indice_l1(base);
            let qs: Lista[Lista[Inteiro]] = {qs};
            let amostra: Lista[Lista[Inteiro]] = {cal};
            para k em {ks} {{
                let ids = intervalo(0,{len(qs)}*k);
                let area = intervalo(0,trabalho_l1(k));
                let d = preparar_plano_l1(p,amostra,k,32);
                let antes = perfil_plano_l1(d);
                para modo em intervalo(0,2) {{
                    let cache = preparar_regioes_l1(d,modo==1);
                    para vez em intervalo(0,3) {{
                        let buscas = topk_l1_lote_em(qs,cache,k,ids,area);
                        mut s = texto(buscas);
                        para i em perfil_regioes_l1(cache) {{ s = s+" "+texto(i); }}
                        para i em ids {{ s = s+" "+texto(i); }}
                        imprimir(s);
                    }}
                }}
                afirmar(antes==perfil_plano_l1(d),"plano");
            }}
        }}''')
        for k in ks:
            for eco in (False,True):
                fila,ultima = [],None
                for _ in range(3):
                    b = t = d = 0
                    for chave in chaves:
                        ultima,(x,y,z) = registrar(fila,ultima,chave,eco)
                        b,t,d = b+x,t+y,d+z
                    esperados.append([b,1200+32*k,len(fila),len(qs)-b,b,t,d]+[i for linha in ordem for i in linha[:k]])
    with TemporaryDirectory() as tmp:
        src,exe = Path(tmp)/'teste.ax',Path(tmp)/'teste.exe'
        src.write_text('\n'.join(programa+['}']+funcoes),encoding='ascii')
        subprocess.run([ax,'build',src,'-o',exe],check=True,timeout=60)
        linhas = subprocess.check_output([exe],text=True,timeout=90).splitlines()
    exigir(len(linhas)==len(esperados),'Quantidade de saídas')
    for i,(linha,ref) in enumerate(zip(linhas,esperados)):
        exigir(list(map(int,linha.split()))==ref,f'Perfil ou ID errado no lote {i}')
    print(len(bases),'bases,',len(linhas),'lotes,',sum(len(v)-7 for v in esperados),'IDs')


if __name__=='__main__':
    conferir(Path(sys.argv[1]).resolve())
