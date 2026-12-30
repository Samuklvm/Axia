"""Valida a trilha das escolhas, a geometria e os IDs antes de usar os tempos."""
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
if not (AQUI/'assinaturas.py').is_file():
    sys.path.insert(0,str(AQUI.parents[1]/'EXP-102-assinaturas/src'))
from assinaturas import exigir, verificar_assinaturas, conferir_cache

# Buscas, lotes ativos (base 1), soma dos IDs ponderados.
CASOS = {
    'pares_64': (68,range(2,17),17261312),
    'ineditas_64': (1024,(),15269888),
    'livre_64': (1024,(),27909460),
    'fim_64': (1024,(),15394352),
    'inicio_64': (132,range(3,17),17136848),
    'volta_64': (452,(*range(2,6),*range(12,17)),16638992),
    'duas_64': (1024,(),4138296),
    'colisao_64': (1024,(2,),16610358),
    'pares_1': (19,range(16,1025),17261312),
}


def verificar_selecao(txt, *, tripla=False, casos=CASOS):
    linhas = iter(l.strip() for l in txt.splitlines() if l.startswith(('[selecao_l1]','selecao_')))
    exigir(next(linhas,None)=='[selecao_l1] 1024 vetores | 1024 consultas | k=10 | us','Índice')
    exigir(next(linhas,None)==('selecao_us caso lote plano seletor preparo reserva buscas ativos '
                              'mudancas trilha soma bytes montou testemunha'),'Cabeçalho')
    resumo = {}
    for nome,(n,ativos,soma) in casos.items():
        if tripla and nome=='colisao_64':
            ativos = ()
        campos = next(linhas,'').split()
        exigir(len(campos)==15 and campos[:3]==['selecao_us',*nome.split('_')],nome)
        dados = list(map(int,campos[3:]))
        exigir(all(0<=i<=10**12 for i in dados),'Contadores')
        fixo,auto,preparo,reserva = dados[:4]
        exigir(fixo>=preparo and auto>=preparo+reserva,'Tempo do preparo')
        lotes = 1024//int(campos[2])
        trocas = sum((i in ativos)!=(i-1 in ativos) for i in range(1,lotes+1))
        esperado = [n,len(ativos),trocas,sum(ativos),soma,2048,int(bool(ativos)),1+int(not tripla and nome=='colisao_64')]
        exigir(dados[4:]==esperado,'Decisão ou ordenação em '+nome)
        resumo[nome] = dados
    exigir(next(linhas,None)=='selecao_validacao OK | 92160 IDs por metodo | 1152 lotes','Validação')
    exigir(next(linhas,None) is None,'Linha extra')
    return resumo


def testar(txt, *, tripla=False, casos=CASOS):
    print(verificar_selecao(txt,tripla=tripla,casos=casos))
    linha = next(l for l in txt.splitlines() if l.startswith('selecao_us colisao '))
    for j in range(3,15):
        campos = linha.split()
        campos[j] = '-1' if j<5 else str(10**13 if j<7 else int(campos[j])+1)
        try:
            verificar_selecao(txt.replace(linha,' '.join(campos),1),tripla=tripla,casos=casos)
        except ValueError:
            continue
        raise AssertionError('Alteração não detectada em '+str(j))


if __name__=='__main__':
    testar(sys.stdin.buffer.read().decode('utf-8'))
