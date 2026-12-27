"""Compara duas bancadas oficiais em processos separados e conserva as rodadas."""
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
FORMAS = {(1, 1): (16, 0, 75519584), (64, 1): (4, 1, 75759104),
          (1, 48): (4, 2, 75695232), (64, 48): (1, 3, 78569472)}
VERSOES = {"A": "0.8.0-dev", "B": "0.8.1-dev"}
BASE = "6184054f3e4a07d150f8a6432342de03b96fc397"
ANTIGA = {"windows-x64": "29c736ceedae0becf5cefa5092ae0e419a644fc9fff2b46e2338e6147fb2f6d0",
          "linux-x64": "cb15972b43166c3ece9c2bd11d6ce75d70120374834c003dcc7ef639f208dbaa",
          "windows-arm64": "531d64ad1acd22cca361a2b0a76ffdf80fa568a95e573fdea38e9a056580850d",
          "linux-arm64": "708fc09e025effac77547659a3bf6cc7bada3eb071d7c4baff6c69ea7b743cf1"}


def conferir(txt, versao, sistema):
    linhas = txt.splitlines()
    cab = f"Axia-Core-{versao} {sistema} trajetorias=200000 derivadas=2000000"
    controles = ["[validacao] OK", "grades_conferidas=220 celulas_conferidas=2703360",
                 "l1_validacao OK | 14 reconstrucoes | 896 consultas conferidas | 8960 IDs",
                 "pares_ciclo=16777216 retornos_ciclo=16777216"]
    if not linhas or linhas[0] != cab or any(linhas.count(c) != 1 for c in controles):
        raise ValueError("Versão, plataforma ou controles incorretos")
    amostras = [list(map(int, l.split()[1:])) for l in linhas
                if l.startswith("grade_us ") and not l.startswith("grade_us largura")]
    resumos = [l.split()[1:] for l in linhas
               if l.startswith("grade_resumo ") and not l.startswith("grade_resumo largura")]
    if len(amostras) != 40 or len(resumos) != 4:
        raise ValueError("Relatório de grades incompleto")
    for i, ((w, h), (lotes, plano, soma)) in enumerate(FORMAS.items()):
        fatia = amostras[i*10:i*10+10]
        for j, linha in enumerate(fatia, 1):
            if len(linha) != 8 or linha[:3] != [w, h, j] or min(linha[3:]) < 0:
                raise ValueError("Rodada inválida")
        r = resumos[i]
        tempos = [median(l[k] for l in fatia) for k in (3, 7)]
        if (len(r) != 8 or list(map(int, r[:4])) != [w, h, lotes, plano]
                or int(r[-1]) != soma or list(map(float, r[4:6])) != tempos):
            raise ValueError("Plano, soma ou medianas divergentes")
    return amostras


def resumir(dados):
    for w, h in FORMAS:
        am = {v: [r for r in dados if r[1:4] == [v, w, h]] for v in VERSOES}
        a, b = [median(l[-1] for l in rows) for rows in am.values()]
        ref = median(l[5] for l in am["B"])
        print(f"{w}x{h} A-auto={a} B-auto={b} B-direto={ref} us "
              f"vitorias_B_auto_vs_direto={sum(r[-1] < r[5] for r in am['B'])}/40")


def comparar(antiga, nova, saida):
    inicio = monotonic()
    momento = datetime.now(timezone.utc).isoformat(timespec="seconds")
    executaveis = {"A": antiga.resolve(), "B": nova.resolve()}
    hashes = {v: sha256(p.read_bytes()).hexdigest() for v, p in executaveis.items()}
    sistema = next((k for k, v in ANTIGA.items() if v == hashes["A"]), None)
    if sistema is None:
        raise ValueError("A bancada A precisa ser a original da 0.8.0-dev")
    if saida.exists():
        raise FileExistsError("Use um novo diretório para cada rodada")
    dados = []
    for i, v in enumerate(ORDEM, 1):
        with TemporaryDirectory() as d:
            subprocess.run([executaveis[v]], cwd=d, check=True, stdout=subprocess.DEVNULL,
                           timeout=120)
            relatorio, = Path(d).glob("Axia-bancada-*.txt")
            linhas = conferir(relatorio.read_text(encoding="utf-8"), VERSOES[v], sistema)
        dados.extend([[i, v, *r] for r in linhas])
        print(f"Sessao {i} {v} OK", flush=True)
    meta = dict(git_commit=BASE, referencia="Commit da bancada A. Os hashes identificam A e B.",
                timestamp=momento, tempo_execucao_segundos=round(monotonic()-inicio, 5),
                seeds=[], hardware=dict(cpu=sistema, threads=1, gpu="sem uso",
                                        ram="sem leitura", afinidade=sorted(os.sched_getaffinity(0))
                                        if hasattr(os, "sched_getaffinity") else None),
                versoes_bibliotecas=dict(python=platform.python_version(), core=VERSOES),
                hiperparametros=dict(ordem=ORDEM, grade=[128, 96], retangulos=1024,
                                     aquecimentos=1, rodadas=10, lotes_por_forma={f"{w}x{h}": t[0] for (w,h), t in FORMAS.items()}),
                sha256=hashes, energia_j=None)
    saida.mkdir(parents=True)
    with (saida / "grades.csv").open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("sessao versao largura altura rodada direto_us x_us y_us xy_us auto_us".split())
        w.writerows(dados)
    (saida / "metadados.json").write_bytes((json.dumps(meta, indent=2, ensure_ascii=False)+"\n").encode())
    resumir(dados)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for nome in ("antiga", "nova", "saida"):
        p.add_argument(nome, type=Path)
    comparar(**vars(p.parse_args()))
