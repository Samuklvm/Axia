"""Compara a busca Q16 e um filtro exato sem trocar a saída do programa .ax."""
from __future__ import annotations

import argparse
import ctypes as ct
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
import psutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from axia_lang.parser import parse_file
from axia_lang.runtime import CortexRuntime, Runtime
from axia_lang.typechecker import check_program

EXAMPLE = ROOT / "axia_lang" / "examples" / "cortex_top10_l1.ax"


def build(directory, native=True, cc=None):
    """Compila em pasta descartável. Em x86-64, --portatil desabilita AVX2."""
    name = "native" if native else "portable"
    path = Path(directory) / (name + (".dll" if os.name == "nt" else ".so"))
    command = [cc] if cc else [sys.executable, "-m", "ziglang", "cc"]
    flags = ["-O3", "-std=c99", "-shared"]
    if os.name != "nt":
        flags.append("-fPIC")
    if native:
        flags.append("-march=native")
    elif platform.machine().lower() in ("x86_64", "amd64"):
        flags.extend(["-march=x86-64" if cc else "-mcpu=baseline", "-mno-avx2"])
    subprocess.run([*command, *flags, str(HERE / "filtro.c"), "-o", str(path)], check=True)
    lib = ct.CDLL(str(path.resolve()))
    p, i = ct.c_void_p, ct.c_int32
    lib.ax_pack_index.argtypes = [p, i, p]
    lib.ax_pack_index.restype = None
    lib.ax_search.argtypes = [i, p, i, p, p, i, i, p, p]
    lib.ax_search.restype = ct.c_int64
    lib.ax_filter_avx2.argtypes = []
    lib.ax_filter_avx2.restype = i
    if not native and lib.ax_filter_avx2():
        raise RuntimeError("A compilação portátil ainda habilitou AVX2")
    lib.build_flags = flags
    lib.compiler = subprocess.check_output([*command, "--version"], text=True).splitlines()[0]
    return lib


@contextmanager
def temporary_library(directory, native=True, cc=None):
    lib = build(directory, native, cc)
    try:
        yield lib
    finally:
        if os.name == "nt":
            # O Windows mantém o arquivo da biblioteca aberto até o descarregamento.
            from _ctypes import FreeLibrary
            FreeLibrary(lib._handle)


def matrix(x):
    a = np.asarray(x)
    if (a.ndim != 2 or not 1 <= len(a) <= 1 << 20 or a.shape[1] != 32
            or a.dtype.kind not in "iu" or int(a.min()) < -(1 << 24) or int(a.max()) > 1 << 24):
        raise ValueError("Esperada matriz inteira não vazia de 32 colunas, |x| <= 2^24")
    # 32 diferenças de até 2^25 cabem em int32. O índice não depende do chamador.
    copy = np.array(a, dtype=np.int32, copy=True, order="C")
    copy.flags.writeable = False
    return copy


class Index:
    """Os códigos ficam associados a uma cópia dos vetores já codificados por R8."""

    def __init__(self, lib, vectors):
        self._lib = lib
        self._base = matrix(vectors)
        self._codes = np.empty(self._base.shape, dtype=np.uint8)
        self._lib.ax_pack_index(self._base.ctypes.data, len(self._base), self._codes.ctypes.data)
        self._codes.flags.writeable = False

    def prepare(self, queries, k):
        q = matrix(queries)
        if not isinstance(k, int) or not 1 <= k <= min(64, len(self._base)):
            raise ValueError("k fora dos limites do índice")
        ids = np.empty((len(q), k), np.int32)
        distances = np.empty_like(ids)

        def run(filtered):
            exact = self._lib.ax_search(int(filtered), q.ctypes.data, len(q), self._base.ctypes.data,
                                        self._codes.ctypes.data, len(self._base), k,
                                        ids.ctypes.data, distances.ctypes.data)
            if exact < 0:
                raise RuntimeError("O kernel não aceitou o lote")
            return exact

        return run, ids, distances


class ObservedCortex(CortexRuntime):
    """Encaminha sempre a resposta original. A cópia é usada no replay posterior."""

    def topk_l1_avx2(self, query, indice, k=10):
        ids = super().topk_l1_avx2(query, indice, k)
        if not self.work.rows:
            self.work.index_snapshot = matrix(indice)
        if k != 10 or not np.array_equal(indice, self.work.index_snapshot):
            raise ValueError("O exemplo mudou de índice ou de k. Inicie outra sessão.")
        self.work.rows.append((query.copy(), ids.copy()))
        return ids


class Capture(Runtime):
    def _atrator_abrir(self, dll="axia_q16_v5.dll", parametros="run_04/model_params_v4.npz", mul=0):
        self.rows = []
        self.cortex = ObservedCortex(self, dll, parametros, mul)
        return self.cortex


def capture(folder, seed):
    program = parse_file(EXAMPLE)
    check_program(program)
    with Capture(program, folder) as runtime:
        runtime.run()
        if len(runtime.rows) != 64:
            raise ValueError("O programa de referência não produziu as 64 buscas esperadas")
        q, outputs = zip(*runtime.rows)
        base = runtime._b_carregar_features("axia_full_ast_large", n=2600)
        rng = np.random.default_rng(seed)
        x = base[rng.integers(0, len(base), 2048)] + rng.normal(0, 0.02, (2048, 32))
        extra = runtime.cortex.codificar_static(x.astype(np.float32))
        return runtime.index_snapshot, np.stack(q), np.array(outputs), extra


def reference(base, queries, k):
    base = base.astype(np.int64)
    rows = []
    for q in queries:
        d = np.abs(base - q.astype(np.int64)).sum(axis=1)
        ids = np.argsort(d, kind="stable")[:k]
        rows.append((ids, d[ids]))
    ids, distances = zip(*rows)
    return np.stack(ids), np.stack(distances)


def check(index, queries, k=10, captured=None):
    expected = reference(index._base, queries, k)
    if captured is not None:
        np.testing.assert_array_equal(captured, expected[0])
    run, ids, dist = index.prepare(queries, k)
    totals = []
    for mode in (False, True):
        totals.append(run(mode))
        np.testing.assert_array_equal(ids, expected[0])
        np.testing.assert_array_equal(dist, expected[1])
    return {"consultas": len(queries), "k": k, "divergencias": 0,
            "distancias_integrais": totals[0], "distancias_com_filtro": totals[1],
            "sha256_consultas": digest(queries), "sha256_ids": digest(ids),
            "sha256_distancias": digest(dist)}


def digest(a):
    return hashlib.sha256(np.asarray(a, dtype="<i4").tobytes()).hexdigest()


def energy_reader(zone):
    if zone is None:
        return None
    path = zone / "energy_uj"
    if not sys.platform.startswith("linux") or not path.is_file():
        raise ValueError("Informe uma zona powercap com energy_uj disponível para leitura")
    def read():
        return int(path.read_text(encoding="ascii").strip())
    read()
    return read


def latencies(index, queries):
    # Inclui a travessia Python/ctypes, sem cópia de entrada nem criação das saídas.
    times = [[], []]
    for number, q in enumerate(queries):
        run, _, _ = index.prepare(q[None, :], 10)
        for mode in (number % 2, 1 - number % 2):
            t0 = perf_counter_ns()
            run(mode)
            times[mode].append(perf_counter_ns() - t0)
    return {label: dict(zip(("p50", "p95", "p99"),
                             (np.percentile(series, [50, 95, 99]) / 1000).tolist()))
            for label, series in zip(("integral", "filtro"), times)}


def timed(index, queries, read=None):
    run, _, _ = index.prepare(queries, 10)
    times = [[], []]
    energy = [[], []]
    for rep in range(18):
        for mode in (rep % 2, 1 - rep % 2):
            start_uj = read() if read else None
            t0 = perf_counter_ns()
            run(mode)
            elapsed = perf_counter_ns() - t0
            end_uj = read() if read else None
            if rep < 2:
                continue
            times[mode].append(elapsed)
            if read:
                # Descartar reinícios e voltas do contador em vez de estimá-los.
                energy[mode].append(end_uj - start_uj if end_uj >= start_uj else None)
    result = {}
    for mode, label in enumerate(("integral", "filtro")):
        result[label] = {
            "ns_por_lote": times[mode],
            "mediana_us_por_consulta": statistics.median(times[mode]) / len(queries) / 1000,
            "energia_zona_uj_por_lote": energy[mode] if read else None,
        }
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=910247)
    ap.add_argument("--revisao", help="SHA do código para execução a partir de uma exportação sem .git")
    ap.add_argument("--saida", type=Path, help="JSON novo. O padrão é stdout.")
    ap.add_argument("--portatil", action="store_true")
    ap.add_argument("--cc", help="Compilador C do filtro. O padrão é ziglang cc.")
    ap.add_argument("--energia", type=Path, help="Zona Linux powercap opcional. Exige permissão de leitura.")
    args = ap.parse_args()
    t_start = perf_counter_ns()
    stamp = datetime.now(timezone.utc).isoformat()
    revision = args.revisao or subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        ap.error("revisão Git inválida")
    if args.saida and args.saida.exists():
        ap.error("escolha um arquivo novo para preservar rodadas existentes")
    read = energy_reader(args.energia)
    with tempfile.TemporaryDirectory() as td, temporary_library(td, not args.portatil, args.cc) as lib:
        base, q, ids, extra = capture(td, args.seed)
        t0 = perf_counter_ns()
        index = Index(lib, base)
        prep = perf_counter_ns() - t0
        results = {
            "git_commit": revision, "timestamp": stamp,
            "seeds": {"exemplo_ax": 2026, "perturbadas": args.seed},
            "sistema": platform.system(), "compilador": lib.compiler, "flags": lib.build_flags,
            "hardware": {"cpu": platform.machine(), "cpu_logicas": os.cpu_count(),
                         "ram_bytes": psutil.virtual_memory().total, "gpu": "não utilizada"},
            "versoes_bibliotecas": {"python": platform.python_version(), "numpy": np.__version__,
                                    "torch": version("torch"), "ziglang": version("ziglang")},
            "hiperparametros": {"k": 10, "passos": 8, "dimensao": 32, "passo_codigo": 1024,
                               "desvio_ruido": 0.02, "aquecimentos": 2, "lotes": 16},
            "arquivos_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (HERE / "filtro.c", Path(__file__), EXAMPLE,
                                          HERE.parents[1] / "EXP-002c-microkernel-nativo/src/kernel_axia_q16_v5.c")},
            "avx2_filtro": bool(lib.ax_filter_avx2()), "linhas": len(base),
            "sha256_indice": digest(base), "bytes_codigos": index._codes.nbytes,
            "preparo_com_copia_ns": prep, "exemplo_ax": check(index, q, captured=ids),
            "perturbadas": check(index, extra), "energia_zona": args.energia.name if read else None,
            "tempos_perturbadas": timed(index, extra, read),
            "latencia_unitaria_us": latencies(index, extra),
        }
    results["tempo_execucao_segundos"] = (perf_counter_ns() - t_start) / 1e9
    payload = json.dumps(results, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.saida:
        with args.saida.open("x", encoding="utf-8") as f:
            f.write(payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
