"""Reproduz as decisões e os totais da bancada a partir das consultas conhecidas."""
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
if not (AQUI/'regioes.py').is_file():
    sys.path.insert(0,str(AQUI.parents[1]/'EXP-100-regioes/src'))
from regioes import CASOS, chaves, exigir, registrar, verificar_regioes


def conferir_cache(txt):
    regioes = verificar_regioes(txt)
    preparos = {r[1]:int(r[3]) for r in map(str.split,txt.splitlines())
                if r[:1]==['regiao_inicio'] and r[1] in CASOS}
    linhas = iter(l.split() for l in txt.splitlines() if l.startswith('cache_'))
    for campos in ('inicio base extra_automatico','us base lote tempo bytes completa via pontos buscas vagas pausa',
                   'resumo base total_us buscas lotes_cache'):
        exigir(next(linhas,[])==('cache_'+campos).split(),'Cabeçalho do cache')

    def valores(prefixo,n):
        linha = next(linhas,[])
        exigir(linha[:2]==prefixo and len(linha)==n+2,'Formato de '+str(prefixo))
        dados = list(map(int,linha[2:]))
        exigir(all(0<=v<=10**12 for v in dados),'Contador do cache')
        return dados

    resultado = {}
    for caso in CASOS:
        extra, = valores(['cache_inicio',caso],1)
        total = preparos[caso]+extra
        ativos = buscas = completa = 0
        fila,ultima = [],None
        for r in range(1,25):
            i,tempo,*perfil = valores(['cache_us',caso],9)
            total += tempo
            # Todas as consultas destes perfis sao distintas antes da projecao.
            seq = chaves(caso,r)
            pontos = 12-len(set(seq[:6]+seq[-6:]))
            usar = int(pontos>=4)
            completa = max(completa,usar)
            faltas = 64
            if usar:
                ativos += 1
                faltas = 0
                for chave in seq:
                    ultima,contagem = registrar(fila,ultima,chave,True)
                    faltas += contagem[0]
                exigir(faltas<=56,'Caso requer pausa')
            buscas += faltas
            esperado = [3296,completa,usar,pontos,faltas,len(fila),0]
            exigir(i==r and perfil==esperado,f'Decisão do cache em {caso}, lote {r}')
        resumo = valores(['cache_resumo',caso],3)
        exigir(resumo==[total,buscas,ativos],'Total do cache em '+caso)
        resultado[caso] = resumo
    exigir(next(linhas,[])=='cache_validacao OK | 107520 IDs | 168 lotes'.split(),'Validação do cache')
    exigir(next(linhas,None) is None,'Linhas excedentes do cache')
    return regioes,resultado


def testar_adulteracoes(txt):
    for inicio in ('cache_inicio retorno ','cache_us parcial 15 ','cache_resumo interior '):
        original = next(l for l in txt.splitlines() if l.startswith(inicio))
        for j in range(2,len(original.split())):
            campos = original.split()
            campos[j] = str(int(campos[j])+1)
            try:
                conferir_cache(txt.replace(original,' '.join(campos),1))
            except ValueError:
                continue
            raise AssertionError(f'Alteração aceita em {inicio} coluna {j}')


if __name__=='__main__':
    relatorio = sys.stdin.buffer.read().decode('utf-8')
    print(conferir_cache(relatorio)[1])
    testar_adulteracoes(relatorio)
