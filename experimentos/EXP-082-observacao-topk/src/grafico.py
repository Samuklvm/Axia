"""Renderize uma rodada com python grafico.py CAMINHO_DA_RODADA (matplotlib)."""
import argparse
import json
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter
import numpy as np

PROFILES = [("zig_avx2", "Zig / AVX2"), ("gcc_avx2", "GCC / AVX2"), ("zig_portatil", "Zig / sem AVX2")]


def render(folder):
    dest = folder / "tempo_por_consulta.png"
    if dest.exists():
        raise FileExistsError(dest)
    ink, grey, accent = "#122f46", "#50687b", "#007d76"
    fig, ax = plt.subplots(figsize=(10.2, 5.3))
    fig.subplots_adjust(left=.21, bottom=.23, right=.875, top=.74)
    fig.text(.04, .91, "AXIA     /     EXP-082     /     " + folder.name.upper(), size=10,
             color=accent, weight="bold")
    fig.text(.04, .825, "Tempo por consulta na busca dos dez vizinhos", size=19, color=ink, weight="bold")
    fig.text(.04, .765, "Cada ponto mostra um lote de 2.048 consultas. O losango indica a mediana.",
             size=11, color=grey)
    for i, (profile, label) in enumerate(PROFILES):
        data = json.loads((folder / (profile + ".json")).read_text(encoding="utf-8"))
        count = data["perturbadas"]["consultas"]
        for j, (method, color) in enumerate([("integral", ink), ("filtro", accent)]):
            row = data["tempos_perturbadas"][method]
            series = np.array(row["ns_por_lote"]) / (1000 * count)
            y = 6 - i * 3 - j
            ax.scatter(series, y + np.linspace(-.19, .19, len(series)), color=color, alpha=.48, s=20)
            ax.scatter(median(series), y, marker="D", s=62, color=color, edgecolor="white", zorder=3)
            ax.text(1.02, y, f"{median(series):.2f}".replace(".", ",") + " µs",
                    transform=ax.get_yaxis_transform(), color=color, va="center", weight="bold")
        ax.text(-.03, 5.5 - 3*i, label, transform=ax.get_yaxis_transform(),
                ha="right", va="center", color=ink, weight="bold", size=11)
    ax.set_xscale("log")
    ax.set_xlim(2, 100)
    ax.set_ylim(-1.6, 6.6)
    ax.set_yticks([])
    ax.minorticks_off()
    ax.xaxis.set_major_locator(FixedLocator([2, 5, 10, 20, 50, 100]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.tick_params(colors=grey, length=0, pad=5)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#d2dee2", linewidth=.8)
    for side in ax.spines.values():
        side.set_visible(False)
    for y in (4, 1):
        ax.axhline(y, color="#c6d6db", lw=1)
    fig.text(.04, .096, "◆  Integral", color=ink, weight="bold")
    fig.text(.18, .096, "◆  Com filtro", color=accent, weight="bold")
    fig.text(.385, .096, "Microssegundos, escala logarítmica. Menor é melhor.", color=grey)
    fig.text(.04, .035, "Linux x86-64  /  16 lotes medidos por método  /  índice pronto  /  sem custo de codificação", color=grey, size=9)
    fig.savefig(dest, dpi=135, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pasta", type=Path)
    render(ap.parse_args().pasta)
