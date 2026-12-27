"""Exporta somente os pesos publicados e estados iniciais dos geradores de entradas."""
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PESOS = ROOT / "experimentos/EXP-002c-microkernel-nativo/resultados/run_04/model_params_v4.npz"


def palavras(numero):
    return [(numero >> (16 * i)) % 65536 for i in range(8)]


def exportar():
    linhas = ["// Gerado por EXP-089-cortex/src/exportar.py a partir do modelo v4.",
              "// Linhas ternarias seguidas pelos 11 parametros escalares de cada neuronio.",
              "fn __modelo_v4() -> Inteiro {",
              "    let p = __alocar(32*152);"]
    with np.load(PESOS, allow_pickle=False) as m:
        for nome, offset in [("W_in", 0), ("W_core", 32)]:
            w = m[nome]
            assert w.shape == (32, 32) and np.isin(w, [-1, 0, 1]).all()
            for i, row in enumerate(w):
                texto = "".join("0+-"[v] for v in row)
                linhas.append(f'    __copy(p+{i*152+offset},__ptr("{texto}")+8,32);')
        campos = ["k_in", "bias_in", "bias_core", "k1", "k2", "sign", "active", "p_damp", "e1", "e2", "s2"]
        linhas.extend(["    // " + " ".join(campos), "    let escala = ["])
        for i in range(32):
            linha = ",".join(str(m[c][i]) for c in campos)
            linhas.append("        " + linha + ("," if i < 31 else "];"))
        linhas.extend(["    para i em intervalo(0,32) {",
                       "        para j em intervalo(0,11) { __st(p+i*152+64+j*8,__ld(__ld(__ptr(escala)+16)+i*88+j*8)); }",
                       "    }", "    retorne p;", "}", "",
                       "// PCG64 antes da primeira amostra. Estado e incremento em base 65536.",
                       "fn __fluxo_inicial(seed: Inteiro) -> Lista[Inteiro] {"])
    for seed in [75, 2026, 42]:
        estado = np.random.PCG64(seed).state["state"]
        valores = palavras(estado["state"]) + palavras(estado["inc"])
        linhas.append(f"    se seed == {seed} {{ retorne {str(valores).replace(' ', '')}; }}")
    linhas += ['    __erro(__ptr("semente PCG64 nao incorporada ao Core"));', '    retorne [];', '}']
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    print(exportar(), end="")
