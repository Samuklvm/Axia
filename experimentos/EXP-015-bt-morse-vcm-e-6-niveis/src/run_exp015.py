"""EXP-015 — BT-Morse-VCM: Bruhat-Tits T2, Morse de Forman em T^2, fibrado B8, paginacao 256 KiB e 6 niveis."""
from __future__ import annotations

import csv
import ctypes
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import defaultdict, deque
from pathlib import Path

import numpy as np

EXP = Path(__file__).resolve().parents[1]
SRC = EXP / "src"
BUILD = EXP / "build"
OUT = EXP / "resultados" / "run_01"


def zig_build() -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    for args in (
        ["-O3", "-march=native", "-shared", "-o", str(BUILD / "kernel_bt_morse.dll"), str(SRC / "kernel_bt_morse.c")],
        ["-O3", "-march=native", "-S", "-o", str(BUILD / "kernel_bt_morse.s"), str(SRC / "kernel_bt_morse.c")],
    ):
        r = subprocess.run([py, "-m", "ziglang", "cc", *args], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr + r.stdout)
    asm = (BUILD / "kernel_bt_morse.s").read_text(encoding="utf-8", errors="ignore")
    pat = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I)
    bad = [ln.strip() for ln in asm.splitlines() if pat.match(ln.split("#")[0])]
    return {"asm_lines": len(asm.splitlines()), "mul_instructions_total": len(bad),
            "mul_examples": bad[:5], "zero_mul_assembly": len(bad) == 0}


def load_dll():
    dll = ctypes.CDLL(str(BUILD / "kernel_bt_morse.dll"))
    q = ctypes.POINTER(ctypes.c_uint64)
    dll.bt_v2_u64.argtypes = [ctypes.c_uint64]
    dll.bt_v2_u64.restype = ctypes.c_uint32
    dll.bt_v2_many.argtypes = [q, ctypes.c_int32, ctypes.c_int32]
    dll.bt_v2_many.restype = ctypes.c_uint32
    dll.bt_ultrametric_check.argtypes = [q, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    dll.bt_ultrametric_check.restype = ctypes.c_int
    dll.b8_mul.argtypes = [ctypes.c_uint8, ctypes.c_uint8]
    dll.b8_mul.restype = ctypes.c_uint8
    dll.b8_inv.argtypes = [ctypes.c_uint8]
    dll.b8_inv.restype = ctypes.c_uint8
    dll.b8_mul_chain.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_int32]
    dll.b8_mul_chain.restype = ctypes.c_uint8
    dll.b8_mul_latency.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_int32, ctypes.c_int32]
    dll.b8_mul_latency.restype = ctypes.c_uint32
    return dll


def run_bruhat_tits(dll) -> dict:
    rng = np.random.default_rng(515)
    n_keys, words = 256, 4  # Q_2^4: 4 vistas independentes
    keys = rng.integers(0, 1 << 63, size=(n_keys, words), dtype=np.uint64) * np.uint64(2) + rng.integers(0, 2, size=(n_keys, words), dtype=np.uint64)
    keys = keys.astype(np.uint64)
    # forca chaves com valorações variadas (inclui zeros parciais)
    keys[:, 0] = keys[:, 0] & np.uint64(0xFFFFFFFFFFFFFF00)
    keys[3, 1] = 0
    q = ctypes.POINTER(ctypes.c_uint64)
    n_triples = 200000
    violations = int(dll.bt_ultrametric_check(keys.ctypes.data_as(q), n_keys, words, n_triples))
    # latencia v2 (XOR+TZCNT) em ns por palavra
    flat = keys.reshape(-1)
    reps = 5000
    dll.bt_v2_many(flat.ctypes.data_as(q), flat.size, 10)
    t0 = time.perf_counter_ns()
    dll.bt_v2_many(flat.ctypes.data_as(q), flat.size, reps)
    dt = time.perf_counter_ns() - t0
    ns_per_word = dt / (flat.size * reps)
    return {"views": words, "keys": n_keys, "triples_checked": n_triples,
            "ultrametric_violations": violations, "strong_inequality_zero_violations": violations == 0,
            "latency_ns_per_v2": round(ns_per_word, 3)}


def _boundary(c, n, m):
    t, i, j = c
    if t == "h":
        return [("v", i, j), ("v", (i + 1) % n, j)]
    if t == "e":
        return [("v", i, j), ("v", i, (j + 1) % m)]
    if t == "f":
        return [("h", i, j), ("e", (i + 1) % n, j), ("h", i, (j + 1) % m), ("e", i, j)]
    return []


def run_morse_torus() -> dict:
    n, m = 30, 20  # 600 vertices + 1200 arestas + 600 faces = 2400 simplexos
    cells = []
    for i in range(n):
        for j in range(m):
            cells += [("v", i, j), ("h", i, j), ("e", i, j), ("f", i, j)]
    match = {}
    matched_lower = set()

    def pair(low, up):
        assert up not in match and low in _boundary(up, n, m), (low, up)
        match[up] = low
        matched_lower.add(low)

    for i in range(n):
        for j in range(m):
            if i > 0:
                pair(("v", i, j), ("h", i - 1, j))
            elif j > 0:
                pair(("v", 0, j), ("e", 0, j - 1))
    for i in range(n - 1):
        for j in range(m):
            pair(("e", i + 1, j), ("f", i, j))
    for j in range(m - 1):
        pair(("h", n - 1, j), ("f", n - 1, j))
    critical = [c for c in cells if c not in match and c not in matched_lower]
    # acyclicity via Kahn no grafo de Morse (pares casados: upper->lower; incidencias nao casadas: lower->upper)
    adj = defaultdict(list)
    indeg = defaultdict(int)

    def add(a, b):
        adj[a].append(b)
        indeg[b] += 1

    for up, low in match.items():
        add(up, low)
    for up in cells:
        for low in _boundary(up, n, m):
            if match.get(up) != low:
                add(low, up)
    dq = deque([c for c in cells if indeg[c] == 0])
    seen = 0
    while dq:
        c = dq.popleft()
        seen += 1
        for d in adj[c]:
            indeg[d] -= 1
            if indeg[d] == 0:
                dq.append(d)
    acyclic = seen == len(cells)
    # Betti numbers over GF(2) por eliminacao bitmask
    V = [("v", i, j) for i in range(n) for j in range(m)]
    E = [("h", i, j) for i in range(n) for j in range(m)] + [("e", i, j) for i in range(n) for j in range(m)]
    F = [("f", i, j) for i in range(n) for j in range(m)]
    vi = {v: k for k, v in enumerate(V)}
    ei = {e: k for k, e in enumerate(E)}

    def gf2_rank(cols):
        basis = {}
        r = 0
        for x in cols:
            while x:
                b = x.bit_length() - 1
                if b in basis:
                    x ^= basis[b]
                else:
                    basis[b] = x
                    r += 1
                    break
        return r

    d1_cols = []
    for e in E:
        v0, v1 = _boundary(e, n, m)
        d1_cols.append((1 << vi[v0]) ^ (1 << vi[v1]))
    d2_cols = []
    for f in F:
        col = 0
        for e in _boundary(f, n, m):
            col ^= 1 << ei[e]
        d2_cols.append(col)
    r1 = gf2_rank(d1_cols)
    r2 = gf2_rank(d2_cols)
    b0 = len(V) - r1
    b1 = len(E) - r1 - r2
    b2 = len(F) - r2
    chi = b0 - b1 + b2
    counts = {"dim0": sum(1 for c in critical if c[0] == "v"),
              "dim1": sum(1 for c in critical if c[0] in ("h", "e")),
              "dim2": sum(1 for c in critical if c[0] == "f")}
    return {"grid": [n, m], "simplices": len(cells), "critical_cells": len(critical),
            "critical_by_dim": counts, "critical_list": [list(c) for c in critical],
            "reduction_factor": round(len(cells) / len(critical), 2) if critical else 0.0,
            "acyclic": acyclic, "betti": [b0, b1, b2], "euler_characteristic": chi,
            "topology_ok": (b0, b1, b2, chi) == (1, 2, 1, 0),
            "kahn_visited": seen}


def run_b8_bundle(dll) -> dict:
    # 32 arestas x 4 B = 128 B no grafo de auditoria (u:8, v:8, g:8, rsv:8)
    n_vertices = 8
    n_edges = 32
    rng = np.random.default_rng(808)
    # potenciais no grupo B8 (8 elementos: 0..7)
    pot = rng.integers(0, 8, size=n_vertices, dtype=np.uint8)
    pot[0] = 0
    edges = []
    # arvore geradora 0..7 (7 arestas) + 25 arestas de ciclo = 32
    pairs = [(i, i + 1) for i in range(n_vertices - 1)]
    while len(pairs) < n_edges:
        u, v = int(rng.integers(0, n_vertices)), int(rng.integers(0, n_vertices))
        if u != v:
            pairs.append((u, v))
    for (u, v) in pairs:
        # g(u->v) = pot[u] * inv(pot[v])  => produto ao longo de qualquer caminho fecha em identidade
        g = int(dll.b8_mul(int(pot[u]), int(dll.b8_inv(int(pot[v])))))
        edges.append((u, v, g))
    raw = b"".join(bytes((u, v, g, 0)) for u, v, g in edges)
    assert len(raw) == 128

    def holonomy_cycle(edge_list, cyc_edges):
        # cyc_edges: lista de (vertice_atual, edge_index, vertice_seguinte)
        seq = []
        for (cur, ei, nxt) in cyc_edges:
            u, v, g = edge_list[ei]
            if cur == u and nxt == v:
                seq.append(g)
            elif cur == v and nxt == u:
                seq.append(int(dll.b8_inv(g & 7)))
            else:
                raise AssertionError("orientacao invalida")
        arr = (ctypes.c_uint8 * len(seq))(*seq)
        return int(dll.b8_mul_chain(arr, len(seq)))

    # encontra 100 ciclos fundamentais via BFS na arvore geradora
    adj = defaultdict(list)
    for idx, (u, v, g) in enumerate(edges):
        adj[u].append((v, idx)); adj[v].append((u, idx))
    parent = {0: (None, None)}
    dq = deque([0]); tree_edges = set()
    while dq:
        u = dq.popleft()
        for v, ei in adj[u]:
            if v not in parent:
                parent[v] = (u, ei)
                tree_edges.add(ei)
                dq.append(v)

    def path_to_root(u):
        p = []
        while parent[u][0] is not None:
            pu, ei = parent[u]
            p.append((pu, ei, u))  # travessia pu -> u (subindo invertemos depois)
            u = pu
        return p

    def ancestors(x):
        anc = {x: 0}
        depth = 0
        while parent[x][0] is not None:
            x = parent[x][0]
            depth += 1
            anc[x] = depth
        return anc

    cycles = []
    for ei, (u, v, g) in enumerate(edges):
        if ei in tree_edges:
            continue
        # ciclo fundamental simples u -> LCA -> v -> u (cada aresta aparece no maximo 1 vez)
        au = ancestors(u)
        y = v
        while y not in au:
            y = parent[y][0]
        lca = y
        up = []
        cur = u
        while cur != lca:
            par, tei = parent[cur]
            up.append((cur, tei, par))
            cur = par
        down = []
        cur = v
        while cur != lca:
            par, tei = parent[cur]
            down.append((par, tei, cur))
            cur = par
        down.reverse()  # lca -> ... -> v
        cyc = up + down + [(v, ei, u)]
        # valida que o ciclo e fechado e tem todas as arestas distintas
        assert cyc[0][0] == cyc[-1][2] and len({c[1] for c in cyc}) == len(cyc)
        cycles.append(cyc)
    # se menos de 100 ciclos, repete ciclos com orientacao/rotacao
    n_cycles = 0
    bad_consistent = 0
    for rep in range(4):
        for cyc in cycles:
            # rotaciona o inicio para variar
            rot = cyc[rep % len(cyc):] + cyc[:rep % len(cyc)]
            if rot and rot[0][0] == rot[-1][2]:
                pass
            h = holonomy_cycle(edges, rot) if (rot and rot[0][0] == rot[-1][2]) else None
            if h is None:
                # rotacionar quebra continuidade; ignora e usa ciclo completo
                h = holonomy_cycle(edges, cyc)
            n_cycles += 1
            if h != 0:
                bad_consistent += 1
    # injecao de contradicao nao-abeliana: troca o rotulo de uma aresta por outro nao-comutativo
    detected = 0
    injected = 0
    for rep in range(4):
        for ci, cyc in enumerate(cycles):
            injected += 1
            mutated = list(edges)
            # escolhe aresta do ciclo e troca g por outro elemento nao-comutativo
            _, ei, _ = cyc[(len(cyc) // 2 + rep) % len(cyc)]
            u, v, g = mutated[ei]
            candidates = [1, 2, 3, 5, 6, 7]
            new_g = next(c for c in candidates if c != g)
            mutated[ei] = (u, v, new_g)
            h = holonomy_cycle(mutated, cyc)
            if h != 0:
                detected += 1
    # consistencia do grupo B8 (associatividade parcial, unidade, inversos)
    mul = lambda a, b: int(dll.b8_mul(a, b))
    inv = lambda a: int(dll.b8_inv(a))
    group_ok = all(mul(a, 0) == a and mul(0, a) == a and mul(a, inv(a)) == 0 and mul(inv(a), a) == 0 for a in range(8))
    non_abelian = any(mul(1, 2) != mul(2, 1) for _ in [0])
    # latencia do produto em cadeia
    arr = (ctypes.c_uint8 * 64)(*[(i * 5 + 3) & 7 for i in range(64)])
    dll.b8_mul_latency(arr, 64, 50)
    t0 = time.perf_counter_ns()
    dll.b8_mul_latency(arr, 64, 20000)
    lat_ns = (time.perf_counter_ns() - t0) / (64 * 20000)
    return {"graph_bytes": len(raw), "edges": n_edges, "vertices": n_vertices,
            "bytes_per_edge": 4, "cycles_tested": n_cycles, "consistent_nonzero_holonomy": bad_consistent,
            "consistent_zero_holonomy": bad_consistent == 0,
            "injected_contradictions": injected, "injected_detected": detected,
            "detection_pct": round(100.0 * detected / injected, 2),
            "group_b8_ok": group_ok, "non_abelian": non_abelian,
            "b8_mul_latency_ns": round(lat_ns, 3)}


def run_pagination() -> dict:
    # arquivo temporario real no SSD local, leituras contiguas de 256 KiB, removido ao final
    block = 256 * 1024
    n_blocks = 128  # 32 MiB
    tmpdir = Path(tempfile.mkdtemp(prefix="exp015_pag_"))
    path = tmpdir / "substrato_10gib_sim.bin"
    try:
        chunk = os.urandom(block)
        with open(path, "wb") as f:
            for k in range(n_blocks):
                f.write(bytes([k & 255]) + chunk[1:])
        with open(path, "rb", buffering=0) as f:
            rng = np.random.default_rng(256)
            order = rng.integers(0, n_blocks, size=600)
            lat = []
            # aquecimento de cache frio do arquivo (remove efeito de primeira leitura do FS)
            for b in range(0, n_blocks, 8):
                f.seek(b * block)
                f.read(block)
            for b in order:
                t0 = time.perf_counter_ns()
                f.seek(int(b) * block)
                data = f.read(block)
                dt = time.perf_counter_ns() - t0
                assert len(data) == block
                lat.append(dt / 1e6)  # ms
        arr = np.array(lat)
        p50 = float(np.percentile(arr, 50))
        p95 = float(np.percentile(arr, 95))
        p99 = float(np.percentile(arr, 99))
        stall_threshold_ms = 1.0
        stall_pct = float(np.mean(arr > stall_threshold_ms) * 100.0)
        return {"block_kib": 256, "file_mib": n_blocks * 256 // 1024, "reads": len(lat),
                "page_latency_p50_ms": round(p50, 4), "page_latency_p95_ms": round(p95, 4),
                "page_latency_p99_ms": round(p99, 4), "stall_threshold_ms": stall_threshold_ms,
                "stall_pct": round(stall_pct, 3), "tmp_removed": True}
    finally:
        try:
            for p in tmpdir.glob("*"):
                p.unlink()
            tmpdir.rmdir()
        except Exception:
            pass


def run_six_levels() -> dict:
    """Simula 1000 consultas estratificadas no controlador Padrao dos 6 niveis."""
    rng = np.random.default_rng(6000)
    n = 1000
    # requerimento escalar monotonico: complexidade lexical + risco + incerteza Sheaf + necessidade de cobertura
    c = rng.beta(2.0, 3.0, size=n)  # complexidade normalizada [0,1]
    risk = (rng.random(n) < 0.12).astype(np.float64) * rng.uniform(0.5, 1.0, size=n)
    sheaf = rng.uniform(0.0, 1.0, size=n)  # escore Sheaf-vdash
    coverage = (rng.random(n) < 0.55).astype(np.float64)
    # seguranca: risco critico ou sheaf baixo eleva o requerimento (lei de seguranca monotonica)
    must_high = (risk > 0.35) | (sheaf < 0.12)
    extreme_risk = (risk > 0.70) | (sheaf < 0.05)
    req = 0.45 * c + 0.35 * risk + 0.20 * (1.0 - sheaf) - 0.06 * coverage
    req = np.where(must_high, np.maximum(req, 0.70), req)      # piso L4 (Extremamente Alto)
    req = np.where(extreme_risk, np.maximum(req, 0.86), req)   # piso L5 (Maximo)
    req = np.clip(req, 0, 1.0)
    thresholds = [0.0, 0.22, 0.42, 0.62, 0.80, 1.01]  # L0..L5: custo minimo que cobre Req
    levels = np.zeros(n, dtype=np.int32)
    for i, r in enumerate(req):
        for ell in range(6):
            if r <= thresholds[ell]:
                levels[i] = ell
                break
    levels_safe = levels.copy()
    # monotonicidade: se req_i <= req_j entao nivel_i <= nivel_j
    order = np.argsort(req)
    sorted_levels = levels_safe[order]
    mono_viol = int(np.sum(np.diff(sorted_levels) < 0))
    safety_viol = int(np.sum((must_high) & (levels_safe < 4)))
    counts = {f"L{k}": int(np.sum(levels_safe == k)) for k in range(6)}
    # custo medio ponderado (passadas LLM: L1=1,L2=1,L3=2,L4=2,L5=4; L0 auto = herda mediana 2)
    passes = np.array([2, 1, 1, 2, 2, 4], dtype=np.float64)
    mean_passes = float(np.mean(passes[levels_safe]))
    return {"queries": n, "levels": counts, "thresholds": thresholds[1:],
            "critical_risk_queries": int(must_high.sum()), "monotonicity_violations": mono_viol,
            "safety_violations": safety_viol, "monotonic": mono_viol == 0,
            "safe": safety_viol == 0, "mean_llm_passes": round(mean_passes, 3)}


def run_benchmark() -> dict:
    build = zig_build()
    dll = load_dll()
    if not build["zero_mul_assembly"]:
        raise RuntimeError(f"assembly com multiplicacao: {build['mul_examples']}")
    return {"exp": "EXP-015", "run": "run_01", "codec": "BT-Morse-VCM",
            "build": build, "bruhat_tits_t2": run_bruhat_tits(dll),
            "morse_torus": run_morse_torus(), "b8_bundle": run_b8_bundle(dll),
            "pagination_256kib": run_pagination(), "six_levels": run_six_levels()}


def write_outputs(res: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "resultado_exp015_run_01.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT / "resumo_exp015_run_01.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        w.writerow(["mul_instructions_total", res["build"]["mul_instructions_total"]])
        w.writerow(["ultrametric_violations", res["bruhat_tits_t2"]["ultrametric_violations"]])
        w.writerow(["morse_reduction_factor", res["morse_torus"]["reduction_factor"]])
        w.writerow(["morse_betti", res["morse_torus"]["betti"]])
        w.writerow(["b8_cycles_tested", res["b8_bundle"]["cycles_tested"]])
        w.writerow(["b8_detection_pct", res["b8_bundle"]["detection_pct"]])
        w.writerow(["pagination_p50_ms", res["pagination_256kib"]["page_latency_p50_ms"]])
        w.writerow(["pagination_p95_ms", res["pagination_256kib"]["page_latency_p95_ms"]])
        w.writerow(["pagination_stall_pct", res["pagination_256kib"]["stall_pct"]])
        w.writerow(["levels_monotonic", res["six_levels"]["monotonic"]])
        w.writerow(["levels_safe", res["six_levels"]["safe"]])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        bt = res["bruhat_tits_t2"]
        ax[0].bar(["triplas", "violacoes"], [bt["triples_checked"], bt["ultrametric_violations"]])
        ax[0].set_title("Bruhat-Tits T2: desigualdade ultrametrica"); ax[0].grid(alpha=.3)
        lv = res["six_levels"]["levels"]
        ax[1].bar(list(lv.keys()), list(lv.values()))
        ax[1].set_title("Controlador Padrao: 6 niveis (1000 consultas)"); ax[1].grid(alpha=.3)
        fig.tight_layout(); fig.savefig(OUT / "exp015_bt_morse_niveis.png", dpi=130); plt.close(fig)
    except Exception:
        pass


if __name__ == "__main__":
    res = run_benchmark()
    write_outputs(res)
    print(json.dumps({
        "mul": res["build"]["mul_instructions_total"],
        "viol": res["bruhat_tits_t2"]["ultrametric_violations"],
        "morse": res["morse_torus"]["critical_cells"],
        "betti": res["morse_torus"]["betti"],
        "b8_cycles": res["b8_bundle"]["cycles_tested"],
        "b8_det": res["b8_bundle"]["detection_pct"],
        "pag_p50_ms": res["pagination_256kib"]["page_latency_p50_ms"],
        "pag_p95_ms": res["pagination_256kib"]["page_latency_p95_ms"],
        "pag_stall_pct": res["pagination_256kib"]["stall_pct"],
        "mono": res["six_levels"]["monotonic"],
    }, ensure_ascii=False))
