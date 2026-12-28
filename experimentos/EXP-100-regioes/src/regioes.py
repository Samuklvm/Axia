"""Conferência independente das projeções, faltas, substituições e totais."""
from pathlib import Path
import sys

PASTA = Path(__file__).resolve().parent
if not (PASTA/'retomada.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-099-retomada/src'))
from retomada import exigir

CASOS = ('retorno','parcial','interior','quatro','cinco','franja','dupla')


def registrar(fila, ultima, chave, eco):
    # A lista vai da mais antiga para a mais recente.
    # Um conjunto em vez do prefixo ordenado usado no Core.
    expulsa,vistas = ultima if ultima is not None else (None,set())
    falta = chave not in fila
    troca = falta and len(fila)==4
    desvio = troca and eco and chave==expulsa and len(vistas)==4
    if troca:
        expulsa = fila.pop(-1 if desvio else 0)
    if not falta:
        fila.remove(chave)
    fila.append(chave)
    if desvio:
        vistas.clear()
    if len(vistas)<4:
        vistas.add(chave)
    return (expulsa,vistas), (int(falta),int(troca),int(desvio))


def chaves(nome,r):
    # Cada bloco proximo tem 32 vetores. Os intervalos por grupo sao
    # disjuntos inclusive apos a projecao. Nos perfis de rodizio ha uma
    # coordenada negativa, ou uma coordenada interior de valor 0 a 3.
    if nome=='dupla':
        return [i if i<5 else 4*((i-5)%2) for i in range(64*r-64,64*r)]
    if nome in ('quatro','cinco','franja'):
        return [i%(5 if nome=='cinco' else 4) for i in range(64*r-64,64*r)]
    if nome!='interior' and 7<=r<=14:
        return ['externa']*64
    n = 40 if nome=='parcial' and r==15 else 64
    return list(range(n))+['externa']*(64-n)


def verificar_regioes(txt):
    linhas = [s.split() for s in txt.splitlines() if s.startswith('regiao_')]
    exigir(linhas and ' '.join(linhas[-1])=='regiao_validacao OK | 107520 IDs por metodo | 168 lotes','Validação das regiões')
    dados = iter(linhas[3:-1])
    def obter(caso,tipo,n):
        row = next(dados,[])
        exigir(row[:2]==['regiao_'+tipo,caso] and len(row)==n+2,'Linha de regiões '+caso)
        v = list(map(int,row[2:]))
        exigir(min(v)>=0 and max(v)<=10**12,'Faixa de valores')
        return v
    res = {}
    for caso in CASOS:
        modo,p,a,b = obter(caso,'inicio',4)
        exigir(modo in (0,1),'Modo inicial')
        totais = [p,p+a,p+b,0,0]
        filas,ultimas = [[],[]],[None,None]
        for r in range(1,25):
            i,*row = obter(caso,'us',16)
            exigir(r==i,'Ordem dos lotes')
            for j in range(3):
                totais[j] += row[j]
            for t in range(2):
                buscas = trocas = desvios = 0
                for chave in chaves(caso,r):
                    ultimas[t],(f,s,d) = registrar(filas[t],ultimas[t],chave,bool(t))
                    buscas += f
                    trocas += s
                    desvios += d
                totais[3+t] += buscas
                perfil = [1520,len(filas[t]),64-buscas,buscas,trocas,desvios]
                exigir(row[3+6*t:9+6*t]==perfil,f'Perfil {caso} lote {i}, política {t}')
        exigir(obter(caso,'resumo',5)==totais,'Totais de '+caso)
        res[caso] = totais
    exigir(next(dados,None) is None,'Sobra no relatório')
    return res


if __name__=='__main__':
    if len(sys.argv)!=1:
        raise SystemExit("Uso: python regioes.py < relatorio.txt")
    txt = sys.stdin.buffer.read().decode("utf-8")
    print(verificar_regioes(txt))
    # Cada campo numérico da primeira amostra deve fazer diferença.
    linha = next(s for s in txt.splitlines() if s.startswith('regiao_us retorno 1 '))
    for i in range(2,len(linha.split())):
        v = linha.split()
        v[i] = str(int(v[i])+1)
        try:
            verificar_regioes(txt.replace(linha,' '.join(v),1))
        except ValueError:
            continue
        raise AssertionError('Campo aceito após adulteração')
