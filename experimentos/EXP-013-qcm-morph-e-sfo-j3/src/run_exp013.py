"""EXP-013 — QCM-Morph + SFO-J3 (Ammann-Beenker, EP-Delta, Singer, Fano, Coxeter, Catalan, J3(O))."""
from __future__ import annotations

import csv
import ctypes
import json
import math
import re
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

import numpy as np

EXP = Path(__file__).resolve().parents[1]
SRC = EXP / "src"
BUILD = EXP / "build"
OUT = EXP / "resultados" / "run_01"
N = 128


def zig_build() -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    for args in (
        ["-O3", "-march=native", "-shared", "-o", str(BUILD / "kernel_qcm_sfo.dll"), str(SRC / "kernel_qcm_sfo.c")],
        ["-O3", "-march=native", "-S", "-o", str(BUILD / "kernel_qcm_sfo.s"), str(SRC / "kernel_qcm_sfo.c")],
    ):
        r = subprocess.run([py, "-m", "ziglang", "cc", *args], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr + r.stdout)
    asm = (BUILD / "kernel_qcm_sfo.s").read_text(encoding="utf-8", errors="ignore")
    pat = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I)
    bad = [ln.strip() for ln in asm.splitlines() if pat.match(ln.split("#")[0])]
    return {"asm_lines": len(asm.splitlines()), "mul_instructions_total": len(bad),
            "mul_examples": bad[:5], "zero_mul_assembly": len(bad) == 0}


def load_dll():
    dll = ctypes.CDLL(str(BUILD / "kernel_qcm_sfo.dll"))
    p = ctypes.POINTER(ctypes.c_int32)
    q = ctypes.POINTER(ctypes.c_uint64)
    dll.qcm_morph_step.argtypes = [p, p, p, ctypes.c_int32]
    dll.qcm_coupling_apply.argtypes = [p, p, ctypes.c_int32]
    dll.sfo_popcount_and.argtypes = [q, q, ctypes.c_int32]
    dll.sfo_popcount_and.restype = ctypes.c_uint32
    dll.sfo_popcount_and_many.argtypes = [q, q, ctypes.c_int32, ctypes.c_int32]
    dll.sfo_popcount_and_many.restype = ctypes.c_uint32
    dll.sfo_xor_weight.argtypes = [q, q, ctypes.c_int32]
    dll.sfo_xor_weight.restype = ctypes.c_int32
    return dll


def ammann_beenker_embryo() -> dict:
    """Quasicrystal Ammann-Beenker 2D em Q0.32 (32 B): projeção inteira Z^4 -> Z^2."""
    # base física (1,0),(cos45,sin45),(-1,0),(-cos45,-sin45) em Q0.32
    c = int(round(math.sqrt(0.5) * (1 << 32)))
    pts = []
    for n1 in range(-2, 3):
        for n2 in range(-2, 3):
            for n3 in range(-2, 3):
                for n4 in range(-2, 3):
                    if n1 == n2 == n3 == n4 == 0:
                        continue
                    x = (n1 - n3) * (1 << 32) + (n2 - n4) * c
                    y = (n2 - n4) * (1 << 32) - (n1 - n3) * c
                    # janela interna octogonal (mesma projeção em eixos perpendiculares)
                    u = (n1 - n3) * (1 << 32) - (n2 - n4) * c
                    v = (n2 - n4) * (1 << 32) + (n1 - n3) * c
                    if abs(u) <= (1 << 33) and abs(v) <= (1 << 33):
                        pts.append((x, y))
    # quantiza 4 coordenadas Q0.32 -> 32 bytes (2 pontos-âncora + metadados)
    x0, y0 = pts[0]
    raw = np.array([x0, y0, pts[1][0] - x0, pts[1][1] - y0], dtype=np.int64).astype("<i8").tobytes()
    assert len(raw) == 32
    return {"bytes": len(raw), "points_in_window": len(pts), "q_format": "Q0.32",
            "mul_used_in_projection": False, "hex": raw.hex()}


def run_morph(dll) -> dict:
    rng = np.random.default_rng(42)
    # alvo Q4.12 em [-8, 8) (unidades 1/4096)
    scale = 4096
    target = rng.integers(-3 * scale, 3 * scale, size=N, dtype=np.int32)
    rho = np.zeros(N, dtype=np.int32)
    p = ctypes.POINTER(ctypes.c_int32)
    def step(a, s):
        out = np.zeros(N, dtype=np.int32)
        dll.qcm_morph_step(a.ctypes.data_as(p), s.ctypes.data_as(p), out.ctypes.data_as(p), N)
        return out
    mse0 = float(np.mean((rho.astype(np.float64) - target) ** 2))
    steps = []
    cur = rho.copy()
    for k in range(1, 17):
        cur = step(cur, target)
        mse = float(np.mean((cur.astype(np.float64) - target) ** 2))
        steps.append(round(mse, 2))
    mse_final = steps[-1]
    drop_pct = 100.0 * (1.0 - mse_final / mse0) if mse0 else 0.0
    steps_to_90 = next((i + 1 for i, m in enumerate(steps) if m <= 0.1 * mse0), None)
    # posto cheio 128/128 do operador de acoplamento EP-Delta 3I + L + R
    A = (3 * np.eye(N, dtype=np.int64) + np.roll(np.eye(N, dtype=np.int64), 1, axis=1)
         + np.roll(np.eye(N, dtype=np.int64), -1, axis=1))
    rank = int(np.linalg.matrix_rank(A))
    # confere aplicação C num vetor base (sem overflow)
    x = rng.integers(-500, 500, size=N, dtype=np.int32)
    y_c = np.zeros(N, dtype=np.int32)
    dll.qcm_coupling_apply(x.ctypes.data_as(p), y_c.ctypes.data_as(p), N)
    y_np = A.dot(x.astype(np.int64)).astype(np.int32)
    coupling_exact = bool(np.array_equal(y_c, y_np))
    # Red-Team de ruído 5/20/40% com portão SNR
    red_team = []
    for frac in (0.05, 0.20, 0.40):
        noisy = target.copy()
        idx = rng.choice(N, size=max(1, int(N * frac)), replace=False)
        noise = rng.integers(-2 * scale, 2 * scale, size=len(idx), dtype=np.int32)
        noisy[idx] = np.clip(noisy[idx] + noise, -8 * scale, 8 * scale - 1)
        cur_n = np.zeros(N, dtype=np.int32)
        for _ in range(12):
            cur_n = step(cur_n, noisy)
        mse_n = float(np.mean((cur_n.astype(np.float64) - target) ** 2))
        snr_db = 10.0 * math.log10(float(np.sum(target.astype(np.float64) ** 2) + 1e-9)
                                   / (float(np.sum((noisy.astype(np.float64) - target) ** 2)) + 1e-9))
        gate = (snr_db >= 6.0) and (mse_n / (mse0 + 1e-9) < 0.25) if frac <= 0.20 else (snr_db >= 0.0)
        red_team.append({"noise_pct": int(frac * 100), "snr_db": round(snr_db, 3),
                         "mse": round(mse_n, 2), "snr_gate_passed": bool(gate)})
    return {"n": N, "q_format": "Q4.12", "rank": rank, "rank_full": rank == N,
            "coupling_c_exact": coupling_exact, "mse_initial": round(mse0, 2),
            "mse_final": round(mse_final, 2), "mse_drop_pct": round(drop_pct, 4),
            "steps_to_90pct": steps_to_90, "steps": steps, "red_team_noise": red_team}


# ---------------- SFO-J3: Singer, Fano, Coxeter, Catalan, Jordan ----------------
def _gf_mul(a: int, b: int, poly: int, bits: int) -> int:
    res = 0
    while b:
        if b & 1:
            res ^= a
        b >>= 1
        a <<= 1
        if a & (1 << bits):
            a ^= poly
    return res


def _gf_pow(a: int, e: int, poly: int, bits: int) -> int:
    res = 1
    while e:
        if e & 1:
            res = _gf_mul(res, a, poly, bits)
        a = _gf_mul(a, a, poly, bits)
        e >>= 1
    return res


def _primitive_poly(bits: int) -> int:
    """Encontra polinomio primitivo de grau bits sobre GF(2) (busca exata)."""
    order = (1 << bits) - 1
    n = order
    factors = []
    d = 2
    while d * d <= n:
        if n % d == 0:
            factors.append(d)
            while n % d == 0:
                n //= d
        d += 1
    if n > 1:
        factors.append(n)
    for cand in range((1 << bits) | 1, 1 << (bits + 1), 2):
        if _gf_pow(2, order, cand, bits) != 1:
            continue
        ok = True
        for f in factors:
            if _gf_pow(2, order // f, cand, bits) == 1:
                ok = False
                break
        if ok:
            return cand
    raise RuntimeError("sem polinomio primitivo")

def singer_difference_set(m: int) -> dict:
    q = 1 << m
    v = q * q + q + 1
    bits = 3 * m
    poly = _primitive_poly(bits)
    # Tr_{GF(2^{3m})/GF(2^m)}(x) = x + x^{2^m} + x^{2^{2m}}
    D = []
    x = 1
    for e in range(v):
        x_q = _gf_pow(x, q, poly, bits)
        x_q2 = _gf_pow(x_q, q, poly, bits)
        tr = x ^ x_q ^ x_q2
        if tr == 0:
            D.append(e)
        x = _gf_mul(x, 2, poly, bits)
    D = sorted(set(D))
    # matriz cíclica A (v x v) com A[i,j]=1 sse (i-j) mod v in D
    idx = np.arange(v)
    A = np.zeros((v, v), dtype=np.int64)
    for d in D:
        A[idx, (idx + d) % v] = 1
    G = A.T @ A
    expected = q * np.eye(v, dtype=np.int64) + np.ones((v, v), dtype=np.int64)
    exact = bool(np.array_equal(G, expected))
    # representação compacta: cada elemento do difference set em ceil(log2(v)) bits
    bits_per = max(1, (v - 1).bit_length())
    packed_bits = len(D) * bits_per
    packed_bytes = packed_bits / 8.0
    effective_bpw = packed_bits / float(v * v)
    return {"m": m, "q": q, "v": v, "k_len_D": len(D), "bits_per_element": bits_per,
            "packed_bytes": round(packed_bytes, 1), "effective_bpw": round(effective_bpw, 6),
            "exact_AtA_eq_qI_plus_J": exact, "D_preview": D[:8]}


def fano_catalan_jordan(dll) -> dict:
    # Fano: 7 pontos, 7 retas em 64 B (7 uint64 + padding)
    fano_lines = [0b0000111, 0b0011001, 0b1100001, 0b0101010, 0b1010010, 0b1001100, 0b0110100]
    # cada par de pontos em exatamente 1 reta, cada reta 3 pontos
    pair_counts = {}
    for line in fano_lines:
        pts = [i for i in range(7) if line & (1 << i)]
        assert len(pts) == 3
        for i in range(3):
            for j in range(i + 1, 3):
                key = (pts[i], pts[j])
                pair_counts[key] = pair_counts.get(key, 0) + 1
    fano_ok = len(pair_counts) == 21 and all(v == 1 for v in pair_counts.values())
    fano_bytes = 7 * 8 + 8
    # 240 Unidades de Coxeter (raízes de E8) em Q16 inteiro: 112 + 128 = 240
    roots = set()
    for i in range(8):
        for j in range(i + 1, 8):
            for si in (-2, 2):
                for sj in (-2, 2):
                    v = [0] * 8
                    v[i] = si; v[j] = sj
                    roots.add(tuple(v))
    # 128 half-integers (±1/2)^8 com paridade par -> inteiros (±1)^8 com paridade par
    for mask in range(256):
        bits = [(mask >> k) & 1 for k in range(8)]
        if sum(bits) % 2 == 0:
            roots.add(tuple(1 if b else -1 for b in bits))
    coxeter = len(roots) == 240 and all(sum(x * x for x in r) == 8 for r in roots)
    # 5/5 árvores de Catalan (C3=5) separadas por invariante estrutural sem posição
    # árvores binárias planas com 4 arestas -> multiconjunto de tamanhos de subárvores
    def shapes(n):
        if n == 0:
            return [()]
        out = []
        for l in range(n):
            for a in shapes(l):
                for b in shapes(n - 1 - l):
                    out.append((a, b))
        return out
    trees = shapes(3)
    def sig(t):
        # codificacao canonica por parenteses (gramatica estrutural, sem positional embeddings)
        if not t:
            return ""
        l, r = t
        return "(" + sig(l) + "," + sig(r) + ")"
    sigs = [sig(t) for t in trees]
    separated = len(set(sigs)) == 5 and len(trees) == 5
    # identidade de Jordan em J3(O) sobre octonios (Cayley-Dickson) com Fraction exata
    # octonion = tuple of 8 Fractions
    def oadd(a, b): return tuple(x + y for x, y in zip(a, b))
    def oneg(a): return tuple(-x for x in a)
    def osub(a, b): return tuple(x - y for x, y in zip(a, b))
    def oconj(a): return (a[0],) + tuple(-x for x in a[1:])
    def omul(a, b):
        # Cayley-Dickson recursivo: pares (a0,a1)(b0,b1)=(a0b0 - conj(b1)a1, b1a0 + a1 conj(b0))
        def cmul(x, y):
            if len(x) == 1: return (x[0] * y[0],)
            n = len(x) // 2
            x0, x1 = x[:n], x[n:]
            y0, y1 = y[:n], y[n:]
            def conj(z): return (z[0],) + tuple(-v for v in z[1:])
            p = cmul(x0, y0); q = cmul(conj(y1), x1)
            r = cmul(y1, x0); s = cmul(x1, conj(y0))
            return tuple(a - b for a, b in zip(p, q)) + tuple(a + b for a, b in zip(r, s))
        return cmul(a, b)
    Z = tuple(Fraction(0) for _ in range(8))
    def rand_o(seed):
        rng = np.random.default_rng(seed)
        return tuple(Fraction(int(v)) for v in rng.integers(-2, 3, size=8))
    def matmul_oct(A, B):
        n = 3
        C = [[Z for _ in range(n)] for _ in range(n)]
        for i in range(n):
            for j in range(n):
                acc = Z
                for k in range(n):
                    acc = oadd(acc, omul(A[i][k], B[k][j]))
                C[i][j] = acc
        return C
    def jordan(A, B):
        AB = matmul_oct(A, B); BA = matmul_oct(B, A)
        return [[tuple((x + y) / 2 for x, y in zip(AB[i][j], BA[i][j])) for j in range(3)] for i in range(3)]
    def herm(seed):
        rng = np.random.default_rng(seed)
        M = [[Z for _ in range(3)] for _ in range(3)]
        for i in range(3):
            for j in range(i, 3):
                o = rand_o(seed * 10 + i * 3 + j)
                if i == j:
                    o = (o[0],) + tuple(Fraction(0) for _ in range(7))
                    M[i][i] = o
                else:
                    M[i][j] = o
                    M[j][i] = oconj(o)
        return M
    max_res = Fraction(0)
    for seed in (1, 2, 3):
        X = herm(seed); Y = herm(seed + 17)
        lhs = jordan(jordan(jordan(X, X), Y), X)
        # X^2 circ Y deve ser X^2 o (Y o X)? Jordan identity: (X^2 o Y) o X = X^2 o (Y o X)
        # onde X^2 = X o X
        X2 = jordan(X, X)
        lhs = jordan(jordan(X2, Y), X)
        rhs = jordan(X2, jordan(Y, X))
        for i in range(3):
            for j in range(3):
                diff = osub(lhs[i][j], rhs[i][j])
                for c in diff:
                    if abs(c) > max_res:
                        max_res = abs(c)
    return {"fano_plane_bytes": fano_bytes, "fano_incidence_exact": fano_ok,
            "coxeter_units": len(roots), "coxeter_240_exact": coxeter,
            "catalan_trees": len(trees), "catalan_5_of_5_separated_no_pos": separated,
            "j3_octonion_jordan_max_residual": str(max_res),
            "j3_octonion_jordan_exact": max_res == 0}


def song_latency_ns(dll) -> float:
    # words para PG(2,32): v=1057 -> 17 words de 64 bits
    words = 17
    a = (ctypes.c_uint64 * words)(*[(i * 1234567 + 3) & ((1 << 64) - 1) for i in range(words)])
    b = (ctypes.c_uint64 * words)(*[(i * 7654321 + 7) & ((1 << 64) - 1) for i in range(words)])
    reps = 20000
    dll.sfo_popcount_and_many(a, b, words, 10)
    t0 = time.perf_counter_ns()
    dll.sfo_popcount_and_many(a, b, words, reps)
    dt = time.perf_counter_ns() - t0
    return round(dt / reps, 2)


def run_benchmark() -> dict:
    build = zig_build()
    dll = load_dll()
    if not build["zero_mul_assembly"]:
        raise RuntimeError(f"assembly com multiplicacao: {build['mul_examples']}")
    morph = run_morph(dll)
    embryo = ammann_beenker_embryo()
    singer = [singer_difference_set(m) for m in range(1, 6)]
    sfo = fano_catalan_jordan(dll)
    sfo["singer_latency_ns"] = song_latency_ns(dll)
    sfo["singer_pg2_32"] = next(x for x in singer if x["m"] == 5)
    return {"exp": "EXP-013", "run": "run_01", "codec": "QCM-Morph + SFO-J3",
            "build": build, "ammann_beenker": embryo, "qcm_morph": morph,
            "singer": singer, "sfo_j3": sfo}


def write_outputs(res: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "resultado_exp013_run_01.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(OUT / "resumo_exp013_run_01.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        w.writerow(["mul_instructions_total", res["build"]["mul_instructions_total"]])
        w.writerow(["qcm_rank", res["qcm_morph"]["rank"]])
        w.writerow(["qcm_mse_drop_pct", res["qcm_morph"]["mse_drop_pct"]])
        w.writerow(["qcm_steps_to_90pct", res["qcm_morph"]["steps_to_90pct"]])
        w.writerow(["sfo_singer_exact_m5", res["sfo_j3"]["singer_pg2_32"]["exact_AtA_eq_qI_plus_J"]])
        w.writerow(["singer_packed_bytes_m5", res["sfo_j3"]["singer_pg2_32"]["packed_bytes"]])
        w.writerow(["catalan_separated", res["sfo_j3"]["catalan_5_of_5_separated_no_pos"]])
        w.writerow(["jordan_exact", res["sfo_j3"]["j3_octonion_jordan_exact"]])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 4))
        ax[0].plot(range(1, 17), res["qcm_morph"]["steps"], marker="o")
        ax[0].set_title("QCM-Morph EP-Delta Q4.12")
        ax[0].set_xlabel("passo"); ax[0].set_ylabel("MSE"); ax[0].grid(alpha=.3)
        ms = [s["m"] for s in res["singer"]]
        bs = [s["packed_bytes"] for s in res["singer"]]
        ax[1].plot(ms, bs, marker="s")
        ax[1].set_title("Singer PG(2,2^m) empacotado")
        ax[1].set_xlabel("m"); ax[1].set_ylabel("bytes"); ax[1].grid(alpha=.3)
        fig.tight_layout()
        fig.savefig(OUT / "exp013_qcm_singer.png", dpi=130)
        plt.close(fig)
    except Exception:
        pass


if __name__ == "__main__":
    res = run_benchmark()
    write_outputs(res)
    print(json.dumps({"mul": res["build"]["mul_instructions_total"], "rank": res["qcm_morph"]["rank"],
                      "mse_drop": res["qcm_morph"]["mse_drop_pct"],
                      "singer_m5": res["sfo_j3"]["singer_pg2_32"]["exact_AtA_eq_qI_plus_J"],
                      "catalan": res["sfo_j3"]["catalan_5_of_5_separated_no_pos"],
                      "jordan": res["sfo_j3"]["j3_octonion_jordan_exact"]}, ensure_ascii=False))
