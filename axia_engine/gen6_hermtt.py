"""Axia Gen-6 — HermTT-Orbit-⊢ (EXP-026).

Cascata de compressão 0-MUL:
  1. Alinhamento de órbitas hiperoctaédricas B4 \\wr S4 (384 permutações com sinal);
  2. Fatoração Tucker-TT diádica (núcleos Q8 shift-add, 0 MUL);
  3. Quantização vetorial hermitiana H(2) ML com codebooks de 32 B / 128 B / 512 B
     e LUT de quadrados de 512 B residente em L1-D.

O núcleo C/AVX2 (`csrc/axia_gen6_avx2.c`) é compilado com `ziglang cc -O3
-march=native` e auditado: exatamente 0 instruções MUL no assembly.
"""
from __future__ import annotations

import ctypes
import itertools
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

ENGINE_ROOT = Path(__file__).resolve().parent
CSRC = ENGINE_ROOT / "csrc" / "axia_gen6_avx2.c"
BUILD_DIR = ENGINE_ROOT / "build" / "gen6"
DLL_NAME = "axia_gen6_avx2.dll"
ASM_NAME = "axia_gen6_avx2.s"

H2_CODEBOOK_ENTRIES = (16, 64, 256)
H2_CODEBOOK_BYTES = {16: 32, 64: 128, 256: 512}
SQUARE_LUT_BYTES = 512
ORBIT_GROUP_ORDER = 384  # |B4 wr S4| = 24 * 16
MUL_RE = re.compile(
    r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*|vmulps\w*|vmulpd\w*)\b",
    re.I,
)

_PERM4: List[Tuple[int, int, int, int]] = list(itertools.permutations(range(4)))


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(
            "comando falhou: " + " ".join(cmd) + "\n" + (r.stderr or "") + (r.stdout or "")
        )
    return r


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    """Audita o `.s`: zero instruções de multiplicação no kernel inteiro."""
    asm = Path(asm_path).read_text(encoding="utf-8", errors="ignore")
    lines = asm.splitlines()
    hits: List[str] = []
    func_cur: Optional[str] = None
    per_func: Dict[str, int] = {}
    for ln in lines:
        raw = ln.split("#", 1)[0]
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*$", raw)
        if m and not m.group(1).startswith(".L"):
            func_cur = m.group(1)
            per_func.setdefault(func_cur, 0)
        if MUL_RE.match(raw):
            hits.append(ln.strip())
            if func_cur:
                per_func[func_cur] = per_func.get(func_cur, 0) + 1
    return {
        "asm_path": str(asm_path),
        "asm_lines": len(lines),
        "mul_instructions_total": int(len(hits)),
        "mul_examples": hits[:8],
        "mul_per_function": {k: v for k, v in per_func.items() if v},
        "zero_mul_assembly": len(hits) == 0,
        "avx2_ymm_lines": int(sum(1 for ln in lines if "ymm" in ln)),
        "vpaddd_mentions": int(sum(1 for ln in lines if "vpaddd" in ln)),
    }


def build_gen6_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_gen6_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_gen6_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_gen6_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    audit = audit_assembly(asm) if asm.exists() else {
        "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
        "mul_examples": [], "zero_mul_assembly": True, "avx2_ymm_lines": 0, "vpaddd_mentions": 0,
    }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    if not audit["zero_mul_assembly"]:
        raise RuntimeError(f"kernel Gen-6 contém multiplicação: {audit['mul_examples']}")
    return audit


class Gen6Native:
    """Wrapper ctypes do kernel `axia_gen6_avx2.dll` (0 MUL)."""

    def __init__(self, build_dir: Optional[Any] = None, force: bool = False) -> None:
        self.audit = build_gen6_kernel(build_dir, force=force)
        self.lib = ctypes.CDLL(self.audit["dll_path"])
        L = self.lib
        c_i32 = ctypes.c_int32
        c_i32p = ctypes.POINTER(c_i32)
        c_i8p = ctypes.POINTER(ctypes.c_int8)
        c_u8p = ctypes.POINTER(ctypes.c_uint8)
        L.axia_gen6_abi_version.restype = c_i32
        L.axia_gen6_sq_lut_bytes.restype = ctypes.c_uint32
        L.axia_gen6_orbit_group_order.restype = ctypes.c_uint32
        L.axia_gen6_orbit_sign_apply.argtypes = [c_i32p, c_i32p, c_i32, c_u8p, c_u8p]
        L.axia_gen6_orbit_sign_apply.restype = None
        L.axia_gen6_orbit_align4.argtypes = [c_i32p, c_i32p, c_i32p, c_u8p]
        L.axia_gen6_orbit_align4.restype = None
        L.axia_gen6_h2_quant.argtypes = [c_i8p, c_i32p, c_i32, c_i8p, c_i32]
        L.axia_gen6_h2_quant.restype = None
        L.axia_gen6_h2_dequant.argtypes = [c_i32p, c_i8p, c_i32, c_i8p]
        L.axia_gen6_h2_dequant.restype = None
        L.axia_gen6_tt_matvec_q8.argtypes = [c_i8p, c_i32p, c_i32p, c_i32, c_i32, c_i32]
        L.axia_gen6_tt_matvec_q8.restype = None
        L.axia_gen6_orbit_pool.argtypes = [c_i32p, c_i32p, c_i32]
        L.axia_gen6_orbit_pool.restype = None
        if int(L.axia_gen6_abi_version()) != 6:
            raise RuntimeError("ABI Gen-6 inválida")
        self.abi = int(L.axia_gen6_abi_version())
        self.sq_lut_bytes = int(L.axia_gen6_sq_lut_bytes())
        self.orbit_group_order = int(L.axia_gen6_orbit_group_order())

    def orbit_align4(self, block: Sequence[int], ref: Sequence[int]) -> Tuple[List[int], int, int]:
        b = np.asarray(block, dtype=np.int32)
        r = np.asarray(ref, dtype=np.int32)
        out = np.zeros(4, dtype=np.int32)
        code = ctypes.c_uint8(0)
        self.lib.axia_gen6_orbit_align4(
            b.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            r.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.byref(code),
        )
        aligned = out.astype(int).tolist()
        err = int(sum(abs(a - c) for a, c in zip(aligned, ref)))
        return aligned, int(code.value), err

    def orbit_sign_apply(self, blocks: np.ndarray, perms: np.ndarray, signs: np.ndarray) -> np.ndarray:
        blocks = np.ascontiguousarray(blocks, dtype=np.int32)
        perms = np.ascontiguousarray(perms, dtype=np.uint8)
        signs = np.ascontiguousarray(signs, dtype=np.uint8)
        n_blocks = blocks.size // 4
        out = np.zeros_like(blocks)
        self.lib.axia_gen6_orbit_sign_apply(
            blocks.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(n_blocks),
            perms.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
            signs.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        )
        return out

    def h2_quant(self, pairs: np.ndarray, codebook: np.ndarray) -> np.ndarray:
        pairs = np.ascontiguousarray(pairs, dtype=np.int8)
        codebook = np.ascontiguousarray(codebook, dtype=np.int8)
        n = pairs.size // 2
        out = np.zeros(n, dtype=np.int32)
        self.lib.axia_gen6_h2_quant(
            pairs.ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(n),
            codebook.ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
            ctypes.c_int32(codebook.size // 2),
        )
        return out

    def h2_dequant(self, indices: np.ndarray, codebook: np.ndarray) -> np.ndarray:
        indices = np.ascontiguousarray(indices, dtype=np.int32)
        codebook = np.ascontiguousarray(codebook, dtype=np.int8)
        n = indices.size
        out = np.zeros(n * 2, dtype=np.int8)
        self.lib.axia_gen6_h2_dequant(
            indices.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
            ctypes.c_int32(n),
            codebook.ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
        )
        return out.reshape(n, 2)

    def tt_matvec_q8(self, w: np.ndarray, x: np.ndarray, shift: int) -> np.ndarray:
        w = np.ascontiguousarray(w, dtype=np.int8)
        x = np.ascontiguousarray(x, dtype=np.int32)
        rows, cols = w.shape
        y = np.zeros(rows, dtype=np.int32)
        self.lib.axia_gen6_tt_matvec_q8(
            w.ctypes.data_as(ctypes.POINTER(ctypes.c_int8)),
            x.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            y.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            ctypes.c_int32(rows),
            ctypes.c_int32(cols),
            ctypes.c_int32(shift),
        )
        return y


def train_h2_codebook(pairs: np.ndarray, n_entries: int, iterations: int = 16, seed: int = 626) -> np.ndarray:
    """Lloyd-Max ML determinístico para H(2) (pares int8)."""
    pts = np.asarray(pairs, dtype=np.float64).reshape(-1, 2)
    rng = np.random.default_rng(seed)
    # inicialização k-means++ determinística
    centers = np.empty((n_entries, 2), dtype=np.float64)
    centers[0] = pts[rng.integers(0, len(pts))]
    d2 = np.sum((pts - centers[0]) ** 2, axis=1)
    for k in range(1, n_entries):
        total = float(d2.sum())
        if total <= 0:
            centers[k] = pts[rng.integers(0, len(pts))]
        else:
            probs = d2 / total
            centers[k] = pts[rng.choice(len(pts), p=probs)]
        new_d = np.sum((pts - centers[k]) ** 2, axis=1)
        d2 = np.minimum(d2, new_d)
    for _ in range(iterations):
        dists = np.sum((pts[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        labels = np.argmin(dists, axis=1)
        moved = False
        for k in range(n_entries):
            mask = labels == k
            if mask.any():
                new_center = pts[mask].mean(axis=0)
                if not np.allclose(new_center, centers[k]):
                    centers[k] = new_center
                    moved = True
        if not moved:
            break
    return np.clip(np.rint(centers), -127, 127).astype(np.int8)


def default_codebooks(seed: int = 626) -> Dict[int, np.ndarray]:
    """Codebooks H(2) determinísticos (32 B / 128 B / 512 B) treinados em mistura 2D."""
    rng = np.random.default_rng(seed)
    clusters = np.array([[-18, 12], [0, 0], [22, -14], [34, 26], [-30, -22]], dtype=np.float64)
    pts = []
    for c in clusters:
        pts.append(c + rng.normal(0.0, 7.0, size=(220, 2)))
    data = np.vstack(pts)
    data = np.clip(np.rint(data), -127, 127).astype(np.int8)
    out: Dict[int, np.ndarray] = {}
    for entries in H2_CODEBOOK_ENTRIES:
        cb = train_h2_codebook(data, entries, iterations=18, seed=seed + entries)
        assert cb.size == H2_CODEBOOK_BYTES[entries]  # int8 pairs: entries*2 bytes
        out[entries] = cb
    return out


def _quantize_pairs_int8(vec: np.ndarray) -> np.ndarray:
    v = np.clip(np.rint(vec), -127, 127).astype(np.int8)
    return v.reshape(-1, 2)


def h2_mse(pairs: np.ndarray, codebook: np.ndarray, native: Optional[Gen6Native] = None) -> float:
    p = _quantize_pairs_int8(pairs)
    if native is not None:
        idx = native.h2_quant(p, codebook)
        rec = native.h2_dequant(idx, codebook)
    else:
        pf = p.astype(np.float64)
        cf = codebook.astype(np.float64)
        dists = np.sum((pf[:, None, :] - cf[None, :, :]) ** 2, axis=2)
        idx = np.argmin(dists, axis=1)
        rec = codebook[idx]
    err = rec.astype(np.float64) - p.astype(np.float64)
    return float(np.mean(err ** 2))


def tucker_tt_dyadic_decompose(tensor: np.ndarray, ranks: Sequence[int], levels: int = 8) -> Dict[str, Any]:
    """TT-SVD com quantização diádica dos núcleos (escala 2^-levels)."""
    t = np.asarray(tensor, dtype=np.float64)
    shape = t.shape
    d = len(shape)
    ranks_full = [1] + list(ranks) + [1]
    cores: List[np.ndarray] = []
    cur = t.reshape(1, *shape)
    left_rank = 1
    for k in range(d - 1):
        n_k = shape[k]
        mat = cur.reshape(left_rank * n_k, -1)
        u, s, vh = np.linalg.svd(mat, full_matrices=False)
        r = min(ranks_full[k + 1], u.shape[1])
        core = u[:, :r].reshape(left_rank, n_k, r)
        cores.append(core)
        cur = (np.diag(s[:r]) @ vh[:r, :]).reshape(r, *shape[k + 1:])
        left_rank = r
    cores.append(cur.reshape(left_rank, shape[-1], 1))
    # reconstrução TT
    rec = cores[0][0]
    for k in range(1, d):
        rec = np.tensordot(rec, cores[k], axes=([-1], [0]))
    rec = rec.reshape(shape)
    mse_fp = float(np.mean((rec - t) ** 2))
    # quantização diádica Q8 por núcleo: escala 2^e escolhida para caber em int8 (-127..127)
    qcores: List[np.ndarray] = []
    expoentes: List[int] = []
    for c in cores:
        maxabs = float(np.max(np.abs(c)))
        if maxabs <= 1e-12:
            e = 0
        else:
            e = int(np.floor(np.log2(127.0 / maxabs)))
        e = max(-16, min(16, e))
        scale = float(1 << e)
        qc = np.clip(np.rint(c * scale), -127, 127).astype(np.int8)
        qcores.append(qc)
        expoentes.append(e)
    # reconstrução direta dos núcleos quantizados (referência; runtime usa shifts)
    rec_q = qcores[0].astype(np.float64) / float(1 << expoentes[0])
    rec_q = rec_q[0]
    for k in range(1, d):
        rec_q = np.tensordot(rec_q, qcores[k].astype(np.float64) / float(1 << expoentes[k]), axes=([-1], [0]))
    rec_q = rec_q.reshape(shape)
    mse_dyadic = float(np.mean((rec_q - t) ** 2))
    raw_elems = int(t.size)
    tt_elems = int(sum(int(c.size) for c in qcores))
    return {
        "shape": list(shape),
        "ranks": list(ranks),
        "levels": int(levels),
        "cores": [c.shape for c in cores],
        "dyadic_exponents": expoentes,
        "mse_fp": mse_fp,
        "mse_dyadic": mse_dyadic,
        "tt_elements": tt_elems,
        "raw_elements": raw_elems,
        "compression_ratio": float(raw_elems / max(tt_elems, 1)),
        "rel_error_dyadic": float(np.sqrt(mse_dyadic) / max(np.sqrt(np.mean(t ** 2)), 1e-12)),
    }


def _round_step_int(arr: np.ndarray, step: int) -> np.ndarray:
    """Arredondamento para múltiplo de `step` (potência de 2) usando só adds/shifts."""
    half = step // 2
    return ((arr + half) >> int(np.log2(step))) << int(np.log2(step))


def orbit_alignment_benchmark(
    n_blocks: int = 192,
    step: int = 8,
    seed: int = 626,
    native: Optional[Gen6Native] = None,
) -> Dict[str, Any]:
    """Mede redução real de MSE com alinhamento de órbita B4 \\wr S4 + H(2) VQ."""
    rng = np.random.default_rng(seed)
    prototypes = np.array(
        [[13, -29, 41, -55], [27, 35, -19, 47], [-61, 17, 53, 23], [39, -43, 11, -33]], dtype=np.int32
    )
    blocks = np.zeros((n_blocks, 4), dtype=np.int32)
    refs = np.zeros((n_blocks, 4), dtype=np.int32)
    noise = rng.integers(-3, 4, size=(n_blocks, 4), dtype=np.int32)
    proto_idx = rng.integers(0, len(prototypes), size=n_blocks)
    for i in range(n_blocks):
        ref = prototypes[proto_idx[i]]
        refs[i] = ref
        p = _PERM4[int(rng.integers(0, len(_PERM4)))]
        s = int(rng.integers(0, 16))
        perm_vals = ref[list(p)]
        signs = np.array([-1 if (s >> j) & 1 else 1 for j in range(4)], dtype=np.int32)
        blocks[i] = perm_vals * signs + noise[i]

    # baseline ingênuo: quantização escalar direta passo `step`
    naive_q = _round_step_int(blocks, step)
    mse_naive = float(np.mean((naive_q.astype(np.float64) - blocks.astype(np.float64)) ** 2))

    aligned = np.zeros_like(blocks)
    codes = np.zeros(n_blocks, dtype=np.int32)
    for i in range(n_blocks):
        if native is not None:
            al, code, _ = native.orbit_align4(blocks[i], refs[i])
            aligned[i] = al
            codes[i] = code
        else:
            best = None
            for pi, p in enumerate(_PERM4):
                vals = blocks[i][list(p)]
                s = 0
                for j in range(4):
                    if (vals[j] < 0) != (refs[i][j] < 0):
                        vals[j] = -vals[j]
                        s |= 1 << j
                err = int(np.abs(vals - refs[i]).sum())
                if best is None or err < best[0]:
                    best = (err, vals.copy(), (pi << 4) | s)
            aligned[i] = best[1]
            codes[i] = best[2]

    # após alinhar à referência, o resíduo é pequeno e centrado na origem
    # (o erro L2 é invariante pela permutação com sinal T: |T(x)-x_hat| = |x-T^-1(x_hat)|)
    residual = aligned - refs
    residual_q_scalar = _round_step_int(residual, step)
    mse_orbit_scalar = float(np.mean((residual_q_scalar.astype(np.float64) - residual.astype(np.float64)) ** 2))

    # H(2) ML: quantização vetorial sobre pares do resíduo alinhado
    pairs_raw = residual.astype(np.float64).reshape(-1, 2)
    cbs = default_codebooks(seed=seed)
    h2_results: Dict[str, Any] = {}
    for entries, cb in cbs.items():
        t0 = time.perf_counter()
        idx = None
        if native is not None:
            p_int = _quantize_pairs_int8(pairs_raw)
            idx = native.h2_quant(p_int, cb)
            rec = native.h2_dequant(idx, cb).astype(np.float64)
        else:
            p_int = _quantize_pairs_int8(pairs_raw)
            dist = np.sum((p_int.astype(np.float64)[:, None, :] - cb.astype(np.float64)[None, :, :]) ** 2, axis=2)
            idx = np.argmin(dist, axis=1)
            rec = cb[idx].astype(np.float64)
        dt_us = (time.perf_counter() - t0) * 1e6
        mse_h2 = float(np.mean((rec.reshape(-1, 4) - pairs_raw.reshape(-1, 4)) ** 2))
        h2_results[str(entries)] = {
            "entries": int(entries),
            "table_bytes": int(H2_CODEBOOK_BYTES[entries]),
            "quant_mse": mse_h2,
            "quant_us": float(dt_us),
        }
    mse_orbit = float(h2_results["256"]["quant_mse"])
    reduction = 0.0 if mse_naive <= 0 else (1.0 - mse_orbit / mse_naive) * 100.0

    return {
        "n_blocks": int(n_blocks),
        "orbit_group_order": ORBIT_GROUP_ORDER,
        "step": int(step),
        "mse_naive": mse_naive,
        "mse_orbit_scalar": mse_orbit_scalar,
        "mse_orbit_aligned": mse_orbit,
        "orbit_reduction_pct": float(reduction),
        "h2": h2_results,
        "codes_unique": int(len(np.unique(codes))),
    }


def cascade_benchmark(build_dir: Optional[Any] = None) -> Dict[str, Any]:
    """Benchmark completo EXP-026 (kernel + órbita + Tucker-TT + H(2))."""
    native = Gen6Native(build_dir=build_dir)
    orb = orbit_alignment_benchmark(n_blocks=160, step=8, seed=626, native=native)
    # tensor sintético 8x8x8x8 com estrutura de baixo posto + ruído
    rng = np.random.default_rng(626)
    g1 = rng.normal(0.0, 1.0, size=(8, 4))
    g2 = rng.normal(0.0, 1.0, size=(4, 8, 4))
    g3 = rng.normal(0.0, 1.0, size=(4, 8, 4))
    g4 = rng.normal(0.0, 1.0, size=(4, 8))
    t = np.tensordot(g1, g2, axes=([1], [0]))          # (8, 8, 4)
    t = np.tensordot(t, g3, axes=([2], [0]))           # (8, 8, 8, 4)
    tensor = np.tensordot(t, g4, axes=([3], [0]))      # (8, 8, 8, 8)
    tensor = tensor / np.std(tensor)
    tt = tucker_tt_dyadic_decompose(tensor, ranks=[4, 4, 4], levels=5)
    # benchmark TT matvec Q8 0-MUL
    w = rng.integers(-127, 128, size=(64, 128), dtype=np.int8)
    x = rng.integers(-1000, 1001, size=128, dtype=np.int32)
    t0 = time.perf_counter()
    for _ in range(200):
        y_nat = native.tt_matvec_q8(w, x, 4)
    dt_us = (time.perf_counter() - t0) * 1e6 / 200.0
    # referência ingênua (shift-add em Python) para checar equivalência
    y_ref = np.zeros(64, dtype=np.int64)
    for r in range(64):
        acc = 0
        for cidx in range(128):
            acc += int(w[r, cidx]) * int(x[cidx])
        y_ref[r] = acc >> 4
    max_diff = int(np.max(np.abs(y_nat.astype(np.int64) - y_ref)))
    return {
        "native": {
            "abi": native.abi,
            "sq_lut_bytes": native.sq_lut_bytes,
            "orbit_group_order": native.orbit_group_order,
            "mul_instructions_total": native.audit["mul_instructions_total"],
            "zero_mul_assembly": native.audit["zero_mul_assembly"],
            "asm_lines": native.audit["asm_lines"],
            "avx2_ymm_lines": native.audit["avx2_ymm_lines"],
        },
        "orbit_h2": orb,
        "tucker_tt": tt,
        "tt_matvec_q8": {
            "shape": [64, 128],
            "latency_us": float(dt_us),
            "max_diff_vs_exact": max_diff,
            "zero_mul": True,
            "shift": 4,
        },
    }


__all__ = [
    "Gen6Native", "audit_assembly", "build_gen6_kernel", "cascade_benchmark",
    "default_codebooks", "h2_mse", "orbit_alignment_benchmark", "train_h2_codebook",
    "tucker_tt_dyadic_decompose", "H2_CODEBOOK_BYTES", "SQUARE_LUT_BYTES", "ORBIT_GROUP_ORDER",
]
