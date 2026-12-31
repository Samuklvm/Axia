"""Verifica a recursão terminal no alvo local e as quatro imagens cruzadas."""
import argparse
import os
from pathlib import Path
from struct import pack, unpack_from
import subprocess
from tempfile import TemporaryDirectory

AQUI = Path(__file__).resolve().parent
ARIDADES = [4, 3, 6, 4, 2, 17]
ALVOS = ("linux-x64", "windows-x64", "linux-arm64", "windows-arm64")
REJEICOES = (
    ("f(x)", "valido"),  # Controle positivo no mesmo contexto dos erros.
    ("f(x,1)", "tipo esperado i, recebido ii"),
    ("f()", "tipo esperado i, recebido "),
    ("f(1.0)", "tipo esperado i, recebido r"),
    ("f(x=1)", "rotulo nao previsto"),
    # A lista vazia é compatível com I (lista), mas o parâmetro aqui é i (escalar).
    ("f([])", "tipo esperado i, recebido ?"),
    ("f(ausente)", "variavel desconhecida ausente"),
    ("f(x) && verdadeiro", "tipo esperado b, recebido i"),
)


def exigir(cond, detalhe):
    if not cond:
        raise AssertionError(detalhe)


def gerar(ax, fonte, dst, alvo=None):
    args = [ax, "build", fonte, "-o", dst]
    if alvo:
        args += ["--target", alvo]
    subprocess.run(args, cwd=dst.parent, capture_output=True, check=True, timeout=30)
    return dst.read_bytes()


def executar(exe):
    r = subprocess.run([exe], cwd=exe.parent, capture_output=True, timeout=15)
    exigir((r.returncode, r.stdout.strip(), r.stderr) == (0, b"AXIA-OK", b""),
           (exe.name, r.returncode, r.stdout, r.stderr))


def copiar(j, arm):
    if arm:
        # LDR X0,[SP],#16 seguido de STR X0,[X29,#delta].
        delta = 16 * (j + 1)
        return pack("<II", 0xF84107E0, 0xF9000000 | (29 << 5) | ((delta // 8) << 10))
    return bytes.fromhex("58 48 89 85") + pack("<i", 16 + 8 * j)


def conferir_saltos(img, alvo):
    arm = alvo.endswith("arm64")
    prologo = bytes.fromhex("fd7bbfa9fd030091" if arm else "554889e5")
    volta = bytes.fromhex("bf030091fd7bc1a8" if arm else "c9e9")
    pos = 0
    encontrados = []
    while (inicio := img.find(copiar(0, arm), pos)) >= 0:
        pos = inicio
        j = 0
        while img.startswith(copiar(j, arm), pos):
            j += 1
            pos += 8
        exigir(img.startswith(volta, pos), (alvo, "restauracao", pos))
        pos += len(volta)
        if arm:
            op, = unpack_from("<I", img, pos)
            exigir(pos % 4 == 0 and op >> 26 == 0b000101, (alvo, "B", pos))
            delta = (op & 0x03FFFFFF) - 0x04000000
            destino = pos + 4 * delta
        else:
            delta, = unpack_from("<i", img, pos)
            destino = pos + 4 + delta
        exigir(0 < destino < inicio and destino == img.rfind(prologo, 0, inicio),
               (alvo, "prologo de destino", destino, inicio))
        encontrados.append(j)
    return encontrados


def diagnosticos(ax, pasta):
    linhas = []
    for exp, motivo in REJEICOES:
        fonte = f"fn f(x: Inteiro) -> Inteiro {{ retorne {exp}; }}\nfn principais() {{}}\n"
        (pasta / "rejeitar.ax").write_text(fonte, encoding="ascii")
        r = subprocess.run([ax, "check", "rejeitar.ax"], cwd=pasta, capture_output=True, timeout=15)
        if motivo == "valido":
            exigir(r.returncode == 0, (exp, r.stderr))
        else:
            exigir(r.returncode != 0 and motivo.encode("ascii") in r.stderr, (exp, r.stderr))
            linhas.append((r.returncode, r.stderr.strip()))
    return linhas


def largura(ax, pasta, sufixo):
    # Limite de 480 posicoes, inclusive os parametros. Testa o maior
    # deslocamento de escrita no quadro e o limite logo acima dele.
    parametros = ",".join(f"p{i}: i64" for i in range(480))
    trocas = ",".join(f"p{i}" for i in range(479, 0, -1))
    valores = ",".join(str(i) for i in range(1, 480))
    texto = f"""
fn largo({parametros}) -> i64 {{
    if p0==0 {{ return p1*1000+p479; }}
    return largo(p0-1,{trocas});
}}
fn main() {{
    assert(largo(1,{valores})==479001,"largura");
    print("AXIA-OK");
}}
"""
    fonte = pasta / "largo.ax"
    fonte.write_text(texto, encoding="ascii")
    exe = pasta / ("largo" + sufixo)
    gerar(ax, fonte, exe)
    executar(exe)
    for alvo in ALVOS:
        img = gerar(ax, fonte, pasta / f"largo-{alvo}.bin", alvo)
        exigir(conferir_saltos(img, alvo) == [480], (alvo, "largura"))
    cheio = texto.replace("if p0==0", "let extra = 0; if p0==0")
    fonte.write_text(cheio, encoding="ascii")
    r = subprocess.run([ax, "check", fonte], cwd=pasta, capture_output=True, timeout=15)
    exigir(r.returncode != 0 and b"quadro local muito grande" in r.stderr, r.stderr)
    return r.returncode, r.stderr.strip()


def conferir(ax, anterior, pasta):
    sufixo = ".exe" if os.name == "nt" else ""
    for nome in ("caudas", "controles"):
        src = AQUI / (nome + ".ax")
        exe = pasta / (nome + sufixo)
        gerar(ax, src, exe)
        executar(exe)
        for alvo in ALVOS:
            imagem = gerar(ax, src, pasta / f"{nome}-{alvo}.bin", alvo)
            achados = conferir_saltos(imagem, alvo)
            exigir(achados == (ARIDADES if nome == "caudas" else []), (alvo, nome, achados))
            if anterior and nome == "controles":
                antiga = gerar(anterior, src, pasta / f"anterior-{alvo}.bin", alvo)
                exigir(antiga == imagem, (alvo, "controle diferente da semente"))
    limite = largura(ax, pasta, sufixo)
    rejeitados = diagnosticos(ax, pasta)
    if anterior:
        exigir(rejeitados == diagnosticos(anterior, pasta), "diagnosticos alterados")
    rejeitados.append(limite)
    print(f"AXIA-OK | 6 caudas + 480 parametros | 7 controles | 4 alvos | {len(rejeitados)} rejeicoes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axia", type=Path)
    parser.add_argument("--anterior", type=Path)
    op = parser.parse_args()
    with TemporaryDirectory(prefix="cauda-") as d:
        conferir(op.axia.resolve(), op.anterior.resolve() if op.anterior else None, Path(d))
