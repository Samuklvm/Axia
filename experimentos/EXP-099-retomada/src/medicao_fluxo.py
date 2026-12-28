"""Coleta e comparação dos controles comuns às bancadas de fluxo L1."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

from retomada import (CENARIOS, conferir, conferir_lotes, conferir_poda, exigir,
                      verificar_blocos, verificar_filtro, verificar_plano)

ORDEM = 'ABBABAAB'


def controles(txt):
    """Extrai só a primeira tentativa depois de conferir as séries completas."""
    conferir(txt)
    conferir_poda(txt)
    lotes = conferir_lotes(txt)
    verificar_blocos(txt)
    verificar_filtro(txt)
    linhas = [linha.split() for linha in txt.splitlines()]

    def amostras(prefixo, coluna, quantidade=6):
        valores = [int(campos[coluna]) for campos in linhas if campos[:len(prefixo)]==prefixo]
        exigir(len(valores)==quantidade and min(valores)>=0,' '.join(prefixo))
        return valores

    series = {}
    for n in (64,8):
        tempos = [r[4] for r in lotes if r[0]==n and r[1]==1]
        exigir(len(tempos)==6 and min(tempos)>=0,f'lote_{n}')
        series[f'lote_{n}'] = tempos
    for base in ('exemplo','distintas'):
        prefixo = ['l1_us',base]
        series['preparo_'+base] = amostras(prefixo,3)
        series['busca_'+base] = amostras(prefixo,5)
    for altura in ('1','48'):
        series['grade_64x'+altura] = amostras(['grade_us','64',altura],-1,10)
    for tipo,perfis in [('bloco',('agrupada','intercalada','q16')),
                        ('filtro',('q16','distintas','ruido','colisao','varios'))]:
        chave = 'blocos_' if tipo=='bloco' else 'filtro_'
        for perfil in perfis:
            series[chave+perfil] = amostras([tipo+'_us',perfil,'1'],6)
    for nome, listas in verificar_plano(txt).items():
        series['plano_'+nome] = listas[4]
    return series


def incluir_fluxo(series,txt,resultados,detalhar,perfis):
    campos = ('padrao','fixo','fluxo','testes','trocas','final','curtos','aceitos')
    for nome,valores in resultados.items():
        series['ciclo_'+nome] = [valores[2]]
        if detalhar:
            exigir(len(valores)==len(campos),nome)
            for campo,valor in zip(campos,valores):
                series[campo+'_'+nome] = [valor]
    for perfil in perfis:
        prefixo = f'fluxo_us {perfil} 16 '
        linha, = (s for s in txt.splitlines() if s.startswith(prefixo))
        series['lote16_'+perfil] = [int(linha.split()[-1])]


def exibir_fluxos(dados):
    for nome in CENARIOS:
        def serie(campo):
            return dados[campo+'_'+nome]
        padrao,fixo,fluxo = (median(serie(c)) for c in ('padrao','fixo','fluxo'))
        print(nome,'padrao',padrao,'fixo',fixo,'fluxo',fluxo,
              f'{fixo/fluxo:.3f}x' if fluxo else 'n/d',
              'completos',median(serie('testes')),'trocas',median(serie('trocas')),
              'finais',serie('final'),'curtos',sum(serie('curtos')),'aceitos',sum(serie('aceitos')))


def executar_bancada(executavel):
    with TemporaryDirectory() as tmp:
        subprocess.run([executavel],cwd=tmp,check=True,stdout=subprocess.DEVNULL,timeout=180)
        arquivo, = Path(tmp).glob('Axia-bancada-*.txt')
        return arquivo.read_bytes()


def rodadas(pasta):
    for i,v in enumerate(ORDEM,1):
        yield i,v,pasta/f'{i:02}_{v}.txt'


@dataclass(frozen=True)
class Comparacao:
    base: str
    versoes: dict
    hashes: dict
    extras: dict

    def conferir_cabecalho(self,txt,versao,alvo):
        esperado = f'Axia-Core-{self.versoes[versao]} {alvo} trajetorias=200000 derivadas=2000000'
        exigir(txt.partition('\n')[0].rstrip('\r')==esperado,'Versão')

    def resumir(self,pasta,extrair,exibir_extras=None):
        meta = json.loads((pasta/'metadados.json').read_text(encoding='utf-8'))
        alvo = meta['hardware']['cpu']
        exigir(meta['sha256']==self.hashes[alvo] and meta['hiperparametros']['ordem']==ORDEM,
               'Proveniência')
        dados = {v:defaultdict(list) for v in 'AB'}
        for _,v,arquivo in rodadas(pasta):
            series = extrair(arquivo.read_text(encoding='utf-8'),v,alvo)
            for nome,tempos in series.items():
                dados[v][nome].extend(tempos)
        for nome,anterior in dados['A'].items():
            a,b = median(anterior),median(dados['B'][nome])
            variacao = f'{100*(b/a-1):+.2f}%' if a else 'n/d'
            print(nome,a,b,variacao)
        if exibir_extras:
            exibir_extras(dados['B'])
        exibir_fluxos(dados['B'])

    def medir(self,antiga,nova,pasta,extrair):
        binarios = dict(A=antiga.resolve(),B=nova.resolve())
        par = {v:sha256(f.read_bytes()).hexdigest() for v,f in binarios.items()}
        alvo = next((cpu for cpu,valores in self.hashes.items() if par==valores),None)
        exigir(alvo,'Par de executáveis desconhecido')
        pasta.mkdir(parents=True)
        inicio = monotonic()
        agora = datetime.now(timezone.utc).isoformat(timespec='seconds')
        for i,v,arquivo in rodadas(pasta):
            raw = executar_bancada(binarios[v])
            arquivo.write_bytes(raw)
            extrair(raw.decode('utf-8'),v,alvo)
            print(f'{i}/{len(ORDEM)} {v} OK',flush=True)
        parametros = dict(ordem=ORDEM,vetores=[512,2048],bloco=32,k=10,consultas=64,
                          comparacao='primeira tentativa',max_tentativas=2,horizontes=[1,32],
                          lotes_fluxo=[24,32],ciclos_por_caso=1,**self.extras)
        cpu = dict(cpu=alvo,threads=1,gpu='sem uso',ram='sem leitura')
        cpu['afinidade'] = sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None
        meta = dict(git_commit=self.base,referencia='Commit A. Os hashes identificam os dois executáveis.',
                    timestamp=agora,tempo_execucao_segundos=round(monotonic()-inicio,4),
                    seeds=[75,2026],hardware=cpu,hiperparametros=parametros,sha256=par,energia_j=None,
                    versoes_bibliotecas=dict(python=platform.python_version(),core=self.versoes))
        (pasta/'metadados.json').write_bytes((json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode())
