"""Compara a busca L1 e as grades em duas versões, sem dependências externas."""
import argparse
import csv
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

ORDEM = "ABBABAAB"
VERSOES = {"A": "0.8.1-dev", "B": "0.9.0-dev"}
BASE = "dd82a5a6907ea3ad9d1d51ff1581e2c5b32061dc"
ANTIGA = {
    "linux-x64": "4b33be43acb6b103fad7ac5bf03e9fe7a9c19ca1eeeea441402b3cfb6735b80e",
    "windows-x64": "8c1290f1cdf26d3d31df1647c1a10cae0e3d48900aad3fb9965069d13e22a0a3",
    "linux-arm64": "7ec4b14973c6ca4eac4ef2d23aa39e9b84b4ae5153e7e275ffa661a35a32f257",
    "windows-arm64": "506f3e3635cd8652e560d6f59e5f656027451d911ad61324e8093f4fb41e56af",
}
BASES = {"exemplo": (384, 57368, 907981, 0), "distintas": (512, 73752, 918603, 1)}
FORMAS = {"1x1": 75519584, "64x1": 75759104, "1x48": 75695232, "64x48": 78569472}


def exigir(ok, msg):
    if not ok:
        raise ValueError(msg)


def conferir(txt, versao, alvo):
    linhas = txt.splitlines()
    titulo = f"Axia-Core-{VERSOES[versao]} {alvo} trajetorias=200000 derivadas=2000000"
    exigir(linhas and linhas[0] == titulo, "Bancada ou arquitetura inesperada")
    for item in ("[validacao] OK", "grades_conferidas=220 celulas_conferidas=2703360",
                 "l1_validacao OK | 14 reconstrucoes | 896 consultas conferidas | 8960 IDs",
                 "pares_ciclo=16777216 retornos_ciclo=16777216"):
        exigir(linhas.count(item) == 1, item)

    def ler(prefixo, total):
        rows = [l.split() for l in linhas if l.startswith(prefixo + " ")]
        exigir(len(rows) == total, "Contagem incorreta em " + prefixo)
        return rows

    buscas, grades, planos = [], [], []
    for base, (u, tamanho, soma, inicial) in BASES.items():
        dados = [list(map(int, r[2:])) for r in ler("l1_us " + base, 6)]
        for i, r in enumerate(dados, 1):
            exigir(len(r) == 4 and r[0] == i and min(r[1:]) >= 0, "Tempos L1")
            buscas.append([base, *r])
        resumo, = ler("l1_resumo " + base, 1)
        exigir(list(map(int, resumo[2:5])) == [512, u, tamanho] and int(resumo[9]) == soma,
               "Índice ou controle divergente")
        exigir(list(map(float, resumo[5:8])) == [median(r[i] for r in dados) for i in (1, 2, 3)],
               "Medianas divergentes")
        if versao == "B":
            linha, = ler("l1_plano " + base, 1)
            a, b, g, l, custo, tempo, ids = map(int, linha[2:])
            exigir(a == inicial and min(custo, tempo) >= 0 and ids == soma, "Controle da calibração")
            exigir((g == l == -1) or min(g, l) > 0, "Tempos de calibração")
            previsto = inicial
            if min(g, l) > 0:
                if 100*g < 95*l:
                    previsto = 0
                elif 100*l < 95*g:
                    previsto = 1
            exigir(b == previsto, "Troca de plano indevida")
            planos.append([base, a, b, g, l, custo, tempo, ids])
    if versao == "B":
        exigir("pares_validacao OK | 4097 inteiros restaurados" in linhas, "Pares")
        exigir("adaptativo_validacao OK | 128 consultas | 1280 IDs por estrategia" in linhas, "Planos")
    for plano, (forma, soma) in enumerate(FORMAS.items()):
        chave = forma.replace("x", " ")
        resumo, = ler("grade_resumo " + chave, 1)
        exigir(int(resumo[4]) == plano and int(resumo[-1]) == soma, "Controle da grade")
        for i, row in enumerate(ler("grade_us " + chave, 10), 1):
            valores = list(map(int, row[3:]))
            exigir(len(valores) == 6 and valores[0] == i and min(valores[1:]) >= 0, "Rodada de grade")
            grades.append([forma, *valores])
    return buscas, grades, planos


def resumir(buscas, grades):
    linhas = ["A = 0.8.1-dev | B = 0.9.0-dev | medianas em microssegundos"]
    for nome, banco, campo in [("L1", buscas, 6), ("grade", grades, 8)]:
        for caso in (BASES if nome == "L1" else FORMAS):
            a, b = (median(r[campo] for r in banco if r[1] == v and r[2] == caso) for v in "AB")
            delta = f"{100*(b/a-1):+.2f}%" if a else "n/d"
            linhas.append(f"{nome} {caso} | A {a} | B {b} | tempo {delta}")
    return "\n".join(linhas) + "\n"


def comparar(antiga, nova, saida):
    ini = monotonic()
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    caminhos = {"A": antiga.resolve(), "B": nova.resolve()}
    hashes = {v: sha256(p.read_bytes()).hexdigest() for v, p in caminhos.items()}
    alvo = next((x for x, valor in ANTIGA.items() if valor == hashes["A"]), None)
    exigir(alvo, "Use a bancada original da 0.8.1-dev como referência")
    exigir(not saida.exists(), "Use um diretório de saída novo")
    dados = [[], [], []]
    for sessao, v in enumerate(ORDEM, 1):
        with TemporaryDirectory() as pasta:
            subprocess.run([caminhos[v]], cwd=pasta, check=True, timeout=120, stdout=subprocess.DEVNULL)
            rel, = Path(pasta).glob("Axia-bancada-*.txt")
            for tabela, registros in zip(dados, conferir(rel.read_text(encoding="utf-8"), v, alvo)):
                tabela.extend([[sessao, v, *r] for r in registros])
        print(f"{sessao}/8 {v} OK", flush=True)
    meta = dict(git_commit=BASE, referencia="Commit A. Os hashes identificam ambos os binários.",
                timestamp=stamp, tempo_execucao_segundos=round(monotonic()-ini, 5),
                seeds=[75, 2026], hardware=dict(cpu=alvo, threads=1, gpu="sem uso", ram="sem leitura",
                    afinidade=sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None),
                versoes_bibliotecas=dict(python=platform.python_version(), core=VERSOES),
                hiperparametros=dict(ordem=ORDEM, vetores=512, k=10, consultas=64,
                                     rodadas_l1=6, rodadas_grade=10, aquecimentos=1),
                sha256=hashes, energia_j=None)
    saida.mkdir(parents=True)
    headers = {"buscas": "base rodada preparo_us direto_us preparado_us",
               "grades": "forma rodada direto_us x_us y_us xy_us auto_us",
               "planos": "base inicial escolhido grupos_2xmediana_us linhas_2xmediana_us calibrar_us busca64_us soma_ids"}
    for (nome, colunas), linhas in zip(headers.items(), dados):
        with (saida / (nome + ".csv")).open("x", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(("sessao versao " + colunas).split())
            w.writerows(linhas)
    (saida / "metadados.json").write_bytes((json.dumps(meta, ensure_ascii=False, indent=2)+"\n").encode())
    resumo = resumir(*dados[:2])
    (saida / "resumo.txt").write_bytes(resumo.encode())
    print(resumo)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for chave in ("antiga", "nova", "saida"):
        p.add_argument(chave, type=Path)
    comparar(**vars(p.parse_args()))
