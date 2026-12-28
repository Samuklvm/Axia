"""Ordenação integral e resposta do fluxo verificadas sem usar o ranking do Core."""
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import subprocess
import sys
from fluxo import exigir
from plano import escolha


def conferir(ax):
    rng = Random(98)
    def v(m):
        return [rng.randrange(-m,m) for _ in range(32)]
    casos = [[v(m) for _ in range(n)] for n,m in
             [(1,3),(15,30),(16,500),(33,700),(63,2**26),(64,2**31),(65,400),(97,2**25)]]
    casos += [[[10000*(i//32)]*32 for i in range(96)],[[10000*(i%3)]*32 for i in range(96)],
              [[0]*32]*60+[[2**26-1]*32]*4, [[-2**26]*32,[2**26-1]*32]*32]
    funcoes = ["""fn imprimir_ids(ids: Lista[Inteiro]) {
        mut s = "";
        para x em ids { s = s+" "+texto(x); }
        imprimir(s);
    }"""]
    programa = ['''fn principais() {
        let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);''']
    esperados = []
    for j,base in enumerate(casos):
        n = len(base)
        cal = [list(range(i,i+32)) for i in range(69)]
        qs = [base[-1],base[0],v(200),[-2**31]*32,[2**31-1]*32,v(300),base[0],v(1000)]
        qs.extend(v(10000) for _ in range(20))
        ks = sorted({1,min(n,10),min(n,32),min(n,33),n})
        ordem = [sorted(range(n),key=lambda i:(sum(abs(x-y) for x,y in zip(q,base[i])),i)) for q in qs]
        for k in ks:
            for h in [1,7,8,32,1000000]:
                esperados.append((h,n,k,[i for ids in ordem for i in ids[:k]]))
        programa.append(f'caso{j}(c);')
        funcoes.append(f'''fn caso{j}(c: CortexQ16) {{
            let base: Lista[Lista[Inteiro]] = {base};
            let p = c.preparar_indice_l1(base);
            let cal: Lista[Lista[Inteiro]] = {cal};
            let qs: Lista[Lista[Inteiro]] = {qs};
            para k em {ks} {{
                let saida = intervalo(0,{len(qs)}*k);
                let area = intervalo(0,trabalho_l1(k));
                para h em [1,7,8,32,1000000] {{
                    let d = preparar_plano_l1(p,cal,k,h);
                    let antes = perfil_plano_l1(d);
                    let f = acompanhar_plano_l1(d);
                    para r em intervalo(0,4) {{
                        topk_l1_lote_em(qs,f,k,saida,area);
                        imprimir_ids(saida);
                    }}
                    afirmar(antes==perfil_plano_l1(d),"plano");
                    mut s = "";
                    para x em perfil_plano_l1(d) {{ s = s+" "+texto(x); }}
                    imprimir(s);
                }}
            }}
        }}''')
    with TemporaryDirectory() as temp:
        src = Path(temp)/'fluxo.ax'
        exe = Path(temp)/'fluxo.exe'
        src.write_text('\n'.join(programa+['}']+funcoes),encoding='ascii')
        subprocess.run([ax,'build',src,'-o',exe],check=True,timeout=60)
        linhas = subprocess.check_output([exe],text=True,timeout=100).splitlines()
    exigir(len(linhas)==5*len(esperados),'Quantidade de decisões')
    for j,(h,n,k,ids) in enumerate(esperados):
        modo,cand,m,a,b,t,mem = map(int,linhas[5*j+4].split())
        for linha in linhas[5*j:5*j+4]:
            exigir(list(map(int,linha.split()))==ids,'Ordem ou ID divergente')
        exigir(modo==escolha(cand,m,a,b,t,h),'Plano divergente')
        if h<8 or n<16 or k==n:
            exigir((modo,cand,m,mem)==(0,0,0,120),'Preparo dispensável')
        else:
            exigir(m==64 and cand in (0,1,2,3),'Amostra distribuída')
    print(len(casos),'bases,',len(esperados),'fluxos,',4*sum(len(e[-1]) for e in esperados),'IDs exatos')


if __name__=='__main__':
    conferir(Path(sys.argv[1]).resolve())
