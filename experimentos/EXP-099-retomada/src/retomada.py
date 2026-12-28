"""Reproduz transições e somas sem usar os modos seguintes como entrada."""
from pathlib import Path
import sys

PASTA = Path(__file__).resolve().parent
if not (PASTA/'fluxo.py').is_file():
    sys.path.insert(0, str(PASTA.parents[1]/'EXP-098-fluxo/src'))
from fluxo import (CENARIOS as ANTERIORES, exigir, razao, conferir, conferir_lotes,
                   conferir_poda, verificar_blocos, verificar_filtro, verificar_plano,
                   verificar as verificar_anterior, fase as fase_anterior)

CENARIOS = {nome:(via,tam+48,ativo) for nome,(via,tam,ativo) in ANTERIORES.items()}
CENARIOS.update(persistente=(1,704,True),parcial=(1,704,True))


def lotes(nome):
    return 32 if nome=='persistente' else 24


def fase(nome,i):
    if nome=='persistente':
        return 2
    return fase_anterior('retorno' if nome=='parcial' else nome,i)


def validar_tempo(a,b,v):
    exigir((a==b==v==0) or (2<=min(a,b)<=max(a,b)<=2*10**9 and 0<=v<=4),'Cronometragem')


def simular(nome, inicial, registros):
    via, tam, _ = CENARIOS[nome]
    atual = inicial
    perda = pendente = espera = testes = trocas = bom = salvo = 0
    limpo = curtos = aceitos = 0
    custos = [0,0,0]
    for i,row in enumerate(registros,1):
        numero,classe,anterior,*perfil,tp,td,tf = row
        exigir((numero,classe,anterior)==(i,fase(nome,i),atual),'Ordem '+nome)
        exigir(len(perfil)==23 and 0<=min(tp,td,tf)<=max(tp,td,tf)<=10**12,'Amostra')
        custos = [s+t for s,t in zip(custos,(tp,td,tf))]
        a,b,v = perfil[8:11]
        ca,cb,cv = perfil[20:23]
        anterior_limpo,limpo = limpo,0
        curto = False
        parcial = nome=='parcial' and i==15
        externo = classe==2
        isca = nome=='engano' and i==11
        sonda = -2
        usado = atual
        if salvo and not atual:
            sonda = 2016 if isca or not externo else 0
            if sonda>=1536:
                usado = salvo
        recuos = (60 if isca else 61) if usado and externo else 0
        if parcial and usado:
            recuos = 21
        sinal = 0
        medir = False
        if atual:
            if recuos>=32:
                sinal = -1
                bom = 0
                perda += 1
                if perda==2:
                    atual = perda = 0
                    trocas += 1
            else:
                perda = 0
                bom = min(bom+1,2)
                if bom==2:
                    salvo = atual
        elif espera:
            espera -= 1
        else:
            if usado and recuos>=32:
                perda += 1
                if perda==2:
                    salvo = perda = 0
            elif not externo and (usado or not parcial):
                sinal = via
                if usado:
                    perda = 0
            medir = bool(sinal and pendente==sinal)
            pendente = 0 if medir else sinal
            if pendente and usado in (1,2) and not recuos:
                limpo = usado
            if medir:
                salvo = perda = 0
                curto = usado in (1,2) and anterior_limpo==usado and not recuos
                if curto:
                    curtos += 1
                    validar_tempo(ca,cb,cv)
                    if cv>=3 and 4*cb<=3*ca:
                        medir = False
                        aceitos += 1
                        atual = via
                        trocas += 1
                if medir:
                    testes += 1
                    validar_tempo(a,b,v)
                    if v>=3 and b*10<=9*a:
                        atual = via
                        trocas += 1
                    else:
                        espera = 6
        if not curto:
            exigir(ca==cb==cv==0,'Tempos sem confirmação curta')
        if not medir:
            exigir(a==b==v==0,'Tempos sem comparação')
        esperado = [atual,recuos,perda,pendente,int(bool(pendente)),espera,testes,trocas,
                    a,b,v,tam,sinal,salvo,bom,usado,sonda,limpo,curtos,aceitos,ca,cb,cv]
        exigir(perfil==esperado,f'{nome} lote {i}, recebido {perfil}, esperado {esperado}')
    return custos,[testes,trocas,atual,curtos,aceitos]


def verificar(txt):
    linhas = txt.splitlines()
    exigir(linhas.count('fluxo_validacao OK | 143360 IDs por metodo | 224 lotes')==1,'Validação de fluxo')
    def dados(chave,n):
        rows = [r.split()[1:] for r in linhas if r.startswith(chave+' ') and r.split()[1]!='base']
        exigir([v[0] for v in rows]==[k for k in CENARIOS for _ in range(n or lotes(k))],chave)
        return rows
    inicio,brutos,resumo = dados('fluxo_inicio',1),dados('fluxo_us',0),dados('fluxo_resumo',1)
    resultados = {}
    for h,totais in zip(inicio,resumo):
        nome = h[0]
        ini,mem,pd,pf = map(int,h[1:])
        via,tam,preparado = CENARIOS[nome]
        exigir(ini in (0,via if preparado else 0) and mem==tam and 0<=min(pd,pf)<=max(pd,pf)<=10**12,'Início '+nome)
        valores = [list(map(int,r[1:])) for r in brutos if r[0]==nome]
        custos,final = simular(nome,ini,valores)
        custos[1] += pd
        custos[2] += pd+pf
        exigir(custos==list(map(int,totais[1:4])) and final[:3]==list(map(int,totais[5:])),'Totais '+nome)
        razao(custos[1],custos[2],totais[4])
        resultados[nome] = [*custos,*final]
    return resultados


if __name__=='__main__':
    for path in sys.argv[1:]:
        resultados = verificar(Path(path).read_text(encoding='utf-8'))
        print(path,sum(map(lotes,resultados)),'transições e',len(resultados),'ciclos conferidos')
