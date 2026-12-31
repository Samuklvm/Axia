"""Mede ordem completa (0.23/0.24) e o seletor isolado (0.22/0.24)."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

ORDEM = 'ABBABAAB'
CASOS = ('ordenada', 'inversa', 'permutada', 'empates', 'quase', 'escada')
RAIZ = Path(__file__).resolve().parents[3]


def ordem(saida, versao):
    linhas = iter(saida.splitlines())
    dados = {}
    for n in (256, 512, 768, 4096):
        for caso in CASOS:
            amostras = []
            for r in range(1, 4):
                campos = next(linhas, '').split()
                if len(campos) != 4 or campos[:3] != [caso, str(n), str(r)] or int(campos[3]) < 0:
                    raise ValueError(f'{versao} {caso} {n} {r}')
                amostras.append(int(campos[3]))
            dados[f'ordem_{caso}_{n}'] = median(amostras)
    if next(linhas, None) is not None:
        raise ValueError('Amostras excedentes')
    return dados


def pares(saida, versao):
    campos = saida.split()
    if campos[:3] != ['selecao_us', 'pares', '64'] or len(campos) != 15:
        raise ValueError('Perfil de pares')
    fixo, seletor, plano, reserva, *perfil = map(int, campos[3:])
    inicio = [68, 15, 1, 135] if versao == 'A' else [4, 16, 1, 136]
    if perfil != inicio + [17261312, 2048, 1, 1] or not (
            min(plano, reserva) >= 0 and fixo >= plano and seletor >= plano + reserva):
        raise ValueError('Decisão, soma ou tempo de pares')
    return dict(isolado_seletor=seletor, isolado_plano=fixo, isolado_preparo=plano)


def medir(antigo, novo, fonte, leitura, pasta):
    pasta.mkdir(parents=True)
    assinaturas = {}
    with TemporaryDirectory() as tmp:
        programas = {}
        for marca, axia in [('A', antigo), ('B', novo)]:
            programas[marca] = Path(tmp) / (marca + '.exe')
            assinaturas[marca] = sha256(axia.read_bytes()).hexdigest()
            subprocess.run([axia.resolve(), 'build', fonte, '-o', programas[marca]], check=True)
        (pasta/'compiladores.json').write_text(json.dumps(assinaturas, indent=2), encoding='ascii')
        for i, marca in enumerate(ORDEM, 1):
            saida = subprocess.check_output([programas[marca]], cwd=tmp, timeout=60)
            (pasta/f'{i:02}_{marca}.txt').write_bytes(saida)
            leitura(saida.decode('ascii'), marca)


def resumir(pasta, leitura):
    series = {'A': {}, 'B': {}}
    for i, marca in enumerate(ORDEM, 1):
        saida = (pasta/f'{i:02}_{marca}.txt').read_text(encoding='ascii')
        for nome, valor in leitura(saida, marca).items():
            series[marca].setdefault(nome, []).append(valor)
    for nome in series['A']:
        a, b = (median(series[marca][nome]) for marca in 'AB')
        print(nome, a, b, f'{100*(b/a-1):+.2f}%' if a else 'n/d')


if __name__ == '__main__':
    args = list(map(Path, sys.argv[1:]))
    if len(args) not in (1, 4):
        raise SystemExit('Uso: comparar.py [axia022 axia023 axia024] pasta')
    destino = args[-1]
    if len(args) == 4:
        a, b, c = args[:3]
        medir(b, c, Path(__file__).with_name('medir.ax'), ordem, destino/'ordem')
        medir(a, c, RAIZ/'axia/matematica/controle_pares.ax', pares, destino/'pares')
    resumir(destino/'ordem', ordem)
    resumir(destino/'pares', pares)
