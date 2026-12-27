"""Recalcula cada diagnóstico com statistics.median, sem usar dados de hardware."""
from collections import Counter
from pathlib import Path
from random import Random
from statistics import median
from tempfile import TemporaryDirectory
import subprocess
import sys


def exigir(ok, msg):
    if not ok:
        raise ValueError(msg)


MOTIVOS = ('ok', 'resolucao', 'pico', 'dispersao', 'deriva')
GRUPOS = {
    'base': ['passos', 'salto', 'manual', 'jato'],
    **{f'lote_{2**i}': ['passos', 'salto', 'afim'] for i in range(9)},
    **{f'grade_{f}': ['direto', 'x', 'y', 'xy', 'auto'] for f in ('1x1', '64x1', '1x48', '64x48')},
    **{f'leitura_{k}': ['reler', 'manual', 'projetar'] for k in (1, 8, 64, 1024)},
    **{f'l1_{b}': ['preparo', 'direto', 'preparado'] for b in ('exemplo', 'distintas')},
}


def analisar(v):
    m = median(v)
    d = [abs(x-m) for x in v]
    mad = median(d)
    picos = sum(x > max(2, 0.40*m) for x in d)
    h = len(v)//2
    deriva = abs(median(v[:h])-median(v[h:]))
    sinais = [0 in v, picos > 0, mad > max(2, 0.08*m), deriva > max(2, 0.15*m)]
    motivo = next((i for i, s in enumerate(sinais, 1) if s), 0)
    return m, mad, picos, deriva, motivo


def estado(a, b):
    if not b:
        return 'estavel'
    m, *_, motivo = analisar(a)
    n, *_, segundo = analisar(b)
    if motivo == 1 or segundo or abs(m-n) > max(2, 0.10*m):
        return 'inconclusiva'
    return 'confirmada'


def conferir(txt, forcar=False):
    linhas = txt.splitlines()
    modo = 'confirmar' if forcar else 'automatico'
    exigir('[validacao] OK' in linhas and sum(l.startswith('[qualidade] '+modo+' ') for l in linhas) == 1,
           'Relatório ou modo incorreto')
    amostras = {}
    observadas = []
    for l in linhas:
        f = l.split()
        if not f or f[1:2] == ['grupo']:
            continue
        if f[0] == 'amostra_us':
            g, met = f[1:3]
            k = (g, met, int(f[3]))
            v = list(map(int, f[4:]))
            exigir(k not in amostras and g in GRUPOS and met in GRUPOS[g] and k[-1] in (1, 2), k)
            exigir(len(v) == (10 if g.startswith('grade_') else 6) and 0 <= min(v) <= max(v) <= 10**12, k)
            amostras[k] = v
        elif f[0] in ('repetido', 'variacao', 'qualidade', 'rever') or l.startswith('series='):
            observadas.append(l)

    previstas, dados = [], []
    repetidos = pendentes = 0
    for grupo, metodos in GRUPOS.items():
        inicial = [amostras[grupo, m, 1] for m in metodos]
        repetir = forcar or any(analisar(v)[-1] != 0 for v in inicial)
        if repetir:
            previstas.append('repetido '+grupo)
            repetidos += 1
        if grupo == 'base':
            bruto = [l.split()[1:5] for l in linhas[2:8]]
        elif grupo.startswith('lote_'):
            k = grupo.split('_')[1]
            resumo, = [l.split() for l in linhas if l.startswith(k+' ') and '/6 ' in l]
            exigir([float(x) for x in resumo[1:4]] == list(map(median, inicial)), grupo)
            bruto = None
        else:
            familia, nome = grupo.split('_', 1)
            prefixo = familia+'_us '+(nome.replace('x',' ') if familia == 'grade' else nome)+' '
            bruto = [l[len(prefixo):].split()[1:] for l in linhas if l.startswith(prefixo)]
        if bruto is not None:
            exigir(bruto == [[str(x) for x in row] for row in zip(*inicial)], grupo+' tempos')
        for metodo, a in zip(metodos, inicial):
            b = amostras.get((grupo, metodo, 2), [])
            exigir(bool(b) == repetir, grupo+' repetição parcial ou indevida')
            chave = grupo+' '+metodo
            status = estado(a, b)
            for i, v in enumerate((a, b), 1):
                if not v:
                    continue
                m, mad, p, drift, codigo = analisar(v)
                previstas.append(f'variacao {chave} {i} {m:.3f} {mad:.3f} {p} {drift:.3f} {MOTIVOS[codigo]}')
                dados.append([grupo, metodo, i, m, mad, p, drift, MOTIVOS[codigo], status, ' '.join(map(str, v))])
            if status == 'inconclusiva':
                pendentes += 1
                previstas.append('rever '+chave)
            previstas.append(f'qualidade {chave} {len(a+b)} {median(a+b):.3f} {status}')
    previstas.append(f'series=69 grupos=20 repetidos={repetidos} inconclusivas={pendentes}')
    exigir(Counter(previstas) == Counter(observadas), str((Counter(previstas)-Counter(observadas)).most_common(3)))
    return dados


def sinteticos(ax):
    rng = Random(92)
    casos = [[100]*6, [0]*6, [1,1,1,2,2,3], [100]*5+[140], [100]*5+[141],
             [92,108]*3, [91,109]*3, [92]*3+[108]*3, [93]*3+[108]*3, [1,2,3,4,5,7],
             [10**12]*5+[0], [10**12]*6, [0]+[100]*5, [100,100,100,100,101,102]]
    for n in (6, 10):
        for _ in range(128):
            c = rng.randint(2, 100000)
            casos.append([max(0, c+rng.randint(-c//4, c//4)) for _ in range(n)])
    pares = [(v, [100]*len(v)) for v in casos]+[([100]*6, [n]*6) for n in (89, 90, 110, 111)]
    pares += [([100]*6, [100]*5+[200]), ([100]*6, [0]*6)]
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        fonte = Path(__file__).resolve().parents[3]/'axia/matematica/bancada_qualidade.ax'
        (d/'bancada_qualidade.ax').write_bytes(fonte.read_bytes())
        programa = '''importar bancada_qualidade;
fn verificar(v: Lista[Inteiro], w: Lista[Inteiro]) {
    let a = diagnostico(v);
    let b = diagnostico(w);
    imprimir(lista_obter(a,0),lista_obter(a,1),lista_obter(a,2),lista_obter(a,3),lista_obter(a,4),resultado_serie(a,b));
}
fn main() {
'''
        (d/'teste.ax').write_text(programa+''.join(f'verificar({v},{w});\n' for v,w in pares)+'}', encoding='ascii')
        exe = d/'teste.exe'
        subprocess.run([ax, 'build', d/'teste.ax', '-o', exe], check=True)
        linhas = subprocess.check_output([exe], text=True).splitlines()
        exigir(len(linhas)==len(pares), 'Quantidade de séries sintéticas')
        for (v,w), l in zip(pares, linhas):
            m, mad, p, delta, codigo = analisar(v)
            esperado = [int(2*m),int(4*mad),p,int(2*delta),codigo,estado(v,w)]
            exigir(l.split()==list(map(str,esperado)), (v,w,l,esperado))
        print(len(pares), 'pares de séries conferidos')


if __name__ == '__main__':
    sinteticos(Path(sys.argv[1]).resolve())
    for i, path in enumerate(sys.argv[2:]):
        linhas = conferir(Path(path).read_text(encoding='utf-8'), forcar=i==1)
        print(len(linhas), 'tentativas verificadas')
