"""Intercala compiladores da 0.11 e da 0.12. Usa apenas a biblioteca padrão."""
import csv
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

def comparar(antigo, novo, saida):
    linhas = []
    fonte = Path(__file__).with_suffix('.ax')
    with TemporaryDirectory() as tmp:
        executaveis = {}
        for v,ax in [('A',antigo),('B',novo)]:
            executaveis[v] = Path(tmp)/(v+'.exe')
            subprocess.run([ax,'build',fonte,'-o',executaveis[v]],check=True)
        for i,v in enumerate('ABBABAAB',1):
            dados = subprocess.check_output([executaveis[v]],text=True).splitlines()
            if len(dados)!=32:
                raise ValueError('Quantidade de blocos')
            for j,r in enumerate(dados):
                base,bloco,us,total = r.split()
                nome,tam = [('exemplo',57368),('distintas',73752)][j//16]
                if (base,int(bloco),int(total))!=(nome,j%16+1,tam*16) or int(us)<=0:
                    raise ValueError('Bloco inconsistente')
                linhas.append([i,v,base,int(bloco),int(us),int(total)])
    with Path(saida).open('x',newline='',encoding='utf8') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('sessao versao base bloco tempo_16_us bytes_16'.split())
        w.writerows(linhas)
    for base in ('exemplo','distintas'):
        a,b = [median(r[4] for r in linhas if r[1]==v and r[2]==base)/16 for v in 'AB']
        print(base,a,b,f'{100*(b/a-1):+.2f}%')

if __name__=='__main__':
    comparar(*sys.argv[1:])
