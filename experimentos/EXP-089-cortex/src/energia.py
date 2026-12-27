"""Mede o processo inteiro. Em Linux, --zona aponta para uma zona powercap legível."""
import argparse
import json
from pathlib import Path
import subprocess
import time


def ler(zona):
    if zona is None:
        return None
    return int((zona / "energy_uj").read_text(encoding="ascii").strip())


def diferenca(a, b):
    # Uma queda pode ser reinício ou volta do contador. Zero pode ser baixa resolução.
    if a is None or b is None or b <= a or a < 0:
        return None
    return (b - a) / 1_000_000


def executar(exe, metodo, lotes, zona):
    inicial = ler(zona)
    inicio = time.perf_counter_ns()
    saida = subprocess.check_output([exe, "--carga", metodo, str(lotes)], text=True)
    duracao = (time.perf_counter_ns() - inicio) / 1e9
    final = ler(zona)
    campos = saida.split()
    if len(campos) != 6 or campos[:5] != ["carga_l1", metodo, str(lotes), str(64*lotes), str(907981*lotes)]:
        raise ValueError("Controle da carga divergente")
    joules = diferenca(inicial, final)
    return dict(metodo=metodo, lotes=lotes, consultas=64*lotes, controle=int(campos[4]),
                interno_us=int(campos[5]), processo_s=duracao, inicio_uj=inicial,
                fim_uj=final, zona_j=joules,
                zona_j_por_consulta=None if joules is None else joules/(64*lotes))


def medir(exe, lotes, zona):
    if not 1 <= lotes <= 2048:
        raise ValueError("Use de 1 a 2048 lotes")
    if zona is not None:
        ler(zona)
    for metodo in ("direta", "indice"):
        executar(exe, metodo, lotes, zona)
    ensaios = []
    # ABBA e BAAB equilibram as posições. Nenhuma estimativa de joules via tempo.
    for metodo in ("direta", "indice", "indice", "direta", "indice", "direta", "direta", "indice"):
        r = executar(exe, metodo, lotes, zona)
        if zona is not None:
            a = ler(zona)
            t = time.perf_counter_ns()
            time.sleep(r["processo_s"])
            b = ler(zona)
            r["repouso_s"] = (time.perf_counter_ns() - t) / 1e9
            r["repouso_j"] = diferenca(a, b)
        ensaios.append(r)
    return {"zona": None if zona is None else zona.name, "ensaios": ensaios}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bancada", type=Path)
    p.add_argument("--lotes", type=int, default=128)
    p.add_argument("--zona", type=Path)
    op = p.parse_args()
    try:
        print(json.dumps(medir(op.bancada.resolve(), op.lotes, op.zona), indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError) as erro:
        p.error(str(erro))
