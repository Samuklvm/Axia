"""Confere a sondagem sem ranking contra os conjuntos do EXP-095."""
from pathlib import Path
from tempfile import TemporaryDirectory
from random import Random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'EXP-095-blocos/src'))
from referencia import verificar, exigir


def testar(ax):
    rng = Random(99)
    bases = []
    for n in [1,31,63,64,65,67,95,96,97,127,128,129,161,256,513]:
        def ponto(g):
            return [g*4000+rng.randrange(-5,6) for _ in range(32)]
        bases.append([ponto(i//32) for i in range(n)])
        if n>=64 and n%32==0:
            bases.append([ponto(i%(n//32)) for i in range(n)])
    bases += [[[0]*32]*128, [[-2**31]*32]*32+[[2**31-1]*32]*32+[[0]*32]]
    chamadas = ['''fn principais() {
        let c = atrator.abrir("axia_q16_v5.dll","run_04/model_params_v4.npz",0);''']
    funcoes, esperado = [], []
    modos = set()
    for i,base in enumerate(bases):
        n = len(base)
        ks = sorted({1,n,*[k for k in (2,10,31,32,33) if k<=n]})
        qs = [base[0],base[-1],base[n//2],[0]*32,[-2**31]*32,[2**31-1]*32,
              [2000]*32,[rng.randrange(-6000,6000) for _ in range(32)]]
        modo,*perfis = verificar(base,qs,ks)
        modos.add(modo)
        esperado.extend(p[2] for p in perfis)
        chamadas.append(f'caso{i}(c);')
        funcoes.append(f'''fn caso{i}(c: CortexQ16) {{
            let base: Lista[Lista[Inteiro]] = {base};
            let qs: Lista[Lista[Inteiro]] = {qs};
            let b = preparar_blocos_l1(c.preparar_indice_l1(base));
            afirmar(modo_blocos_l1(b)=={modo},"diretorio");
            para q em qs {{
                para k em {ks} {{
                    let n = contar_descartes_l1(q,b,k=k);
                    afirmar(n==lista_obter(perfil_blocos_l1(q,b,k),2),"geometria");
                    imprimir(n);
                }}
            }}
        }}''')
    exigir(modos=={0,1,2},'Cobertura de modos')
    with TemporaryDirectory() as tmp:
        src,exe = Path(tmp)/'cortes.ax',Path(tmp)/'cortes.exe'
        src.write_text('\n'.join(chamadas+['}']+funcoes),encoding='ascii')
        subprocess.run([ax,'build',src,'-o',exe],check=True,timeout=90)
        lidos = subprocess.check_output([exe],text=True,timeout=90).splitlines()
        exigir(list(map(int,lidos))==esperado,'Divergência nos descartes')
    print(len(bases),'bases,',len(esperado),'sondagens conferidas')


if __name__=='__main__':
    testar(Path(sys.argv[1]).resolve())
