"""Confere geometria, contagens e somas antes de aceitar as medições."""
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
if not (AQUI/'cache_l1.py').is_file():
    sys.path.insert(0,str(AQUI.parents[1]/'EXP-101-cache/src'))
from cache_l1 import conferir_cache, exigir

CASOS = {'pares_1': (4,17261312), 'pares_64': (4,17261312),
         'ineditas_64': (1024,15269888), 'livre_64': (1024,27909460)}
CABECALHO = ('assinatura_us caso lote fixo regioes auto assinaturas plano extra_reg '
             'extra_auto extra_ass buscas_controles buscas_ass soma bytes dimensoes grupos eixos')


def verificar_assinaturas(txt):
    linhas = iter(s.strip() for s in txt.splitlines() if s.startswith(('assinatura_', '[assinaturas_l1]')))
    exigir(next(linhas,None)=='[assinaturas_l1] 1024 vetores | 1024 consultas | k=10 | us','Base')
    exigir(next(linhas,None)==CABECALHO,'Cabeçalho')
    resumo = {}
    for nome,(buscas,soma) in CASOS.items():
        linha = next(linhas,'').split()
        exigir(linha[:3]==['assinatura_us',*nome.split('_')] and len(linha)==18,'Formato '+nome)
        dados = list(map(int,linha[3:]))
        exigir(all(0<=v<=10**12 for v in dados),'Faixa dos dados')
        extras = [0,*dados[5:8]]
        exigir(all(t>=dados[4]+e for t,e in zip(dados[:4],extras)),'Custo de preparo')
        geometria = [32,0,0] if nome=='livre_64' else [16,16,32]
        exigir(dados[8:]==[3072,buscas,soma,1808,*geometria],'Controles '+nome)
        resumo[nome] = dados
    exigir(next(linhas,None)=='assinatura_validacao OK | 40960 IDs por metodo | 1072 lotes','Validação')
    exigir(next(linhas,None) is None,'Saída extra')
    return resumo


def adulteracoes(txt):
    original = next(l for l in txt.splitlines() if l.startswith('assinatura_us pares 64 '))
    for j in range(3,18):
        linha = original.split()
        linha[j] = '-1' if j<7 else str(10**11 if j<11 else int(linha[j])+1)
        try:
            verificar_assinaturas(txt.replace(original,' '.join(linha),1))
        except ValueError:
            continue
        raise AssertionError(f'Adulteração aceita na coluna {j}')


if __name__=='__main__':
    texto = sys.stdin.buffer.read().decode('utf-8')
    print(verificar_assinaturas(texto))
    adulteracoes(texto)
