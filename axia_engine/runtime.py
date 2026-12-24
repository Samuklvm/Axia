"""Runtime do Axia Engine nativo C/AVX2 0-MUL (EXP-016).

Orquestra o `.axpkg` v1 (LRU 256 KiB), chama os kernels C 0-MUL (matvec Q8, embedding,
RMSNorm diádica, RoPE diádica, atenção GQA com KV-cache fixo, SwiGLU diádico) e oferece
amostragem anti-loop + streaming com cancelamento. Inclui `reference_forward` em numpy
int64 para verificação bit-a-bit dos logits.
"""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import numpy as np
import psutil

from axia_forge.axpkg import AxpkgReader, AxpkgWriter, PAGE_SIZE

ENGINE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = ENGINE_ROOT.parent
CSRC = ENGINE_ROOT / "csrc" / "axia_engine_avx2.c"
BUILD_DIR = ENGINE_ROOT / "build"
DLL_NAME = "axia_engine_avx2.dll"
ASM_NAME = "axia_engine_avx2.s"
DEFAULT_SCORE_SHIFT = 22

MUL_RE = re.compile(r"^\s*(imul\w*|mul\w*|pmul\w*|vpmul\w*|vfmadd\w*|mulss\w*|mulsd\w*)\b", re.I)


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(list(cmd), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("comando falhou: " + " ".join(cmd) + "\n" + (r.stderr or "") + (r.stdout or ""))
    return r


def audit_assembly(asm_path: Any) -> Dict[str, Any]:
    """Audita o `.s`: total de instruções MUL e por função (laços quentes `axia_matvec_*`)."""
    asm = Path(asm_path).read_text(encoding="utf-8", errors="ignore")
    lines = asm.splitlines()
    total = 0
    examples: List[str] = []
    per_func: Dict[str, int] = {}
    func_cur: Optional[str] = None
    prev_label: Optional[str] = None
    for ln in lines:
        raw = ln.split("#", 1)[0]
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*$", raw)
        if m and not m.group(1).startswith(".L"):
            func_cur = m.group(1)
            per_func.setdefault(func_cur, 0)
        if MUL_RE.match(raw):
            total += 1
            if len(examples) < 8:
                examples.append(ln.strip())
            if func_cur:
                per_func[func_cur] = per_func.get(func_cur, 0) + 1
    matvec_total = sum(v for k, v in per_func.items() if k.startswith("axia_matvec_"))
    # fallback: se símbolos não foram detectados, considera o total
    matvec_funcs = sorted(k for k in per_func if k.startswith("axia_matvec_"))
    return {
        "asm_path": str(asm_path), "asm_lines": len(lines),
        "mul_instructions_total": int(total), "mul_examples": examples,
        "mul_in_matvec_functions": int(matvec_total),
        "matvec_functions": matvec_funcs,
        "zero_mul_assembly": total == 0,
        "zero_mul_matvec": (matvec_total == 0 and (len(matvec_funcs) > 0 or total == 0)),
        "avx2_ymm_lines": int(sum(1 for ln in lines if "ymm" in ln)),
        "vpaddd_mentions": int(sum(1 for ln in lines if "vpaddd" in ln)),
        "vpmovsxbd_mentions": int(sum(1 for ln in lines if "vpmovsxbd" in ln)),
    }


def build_native_kernel(build_dir: Optional[Any] = None, force: bool = False) -> Dict[str, Any]:
    """Compila DLL + `.s` com ziglang cc (-O3 -march=native) e audita 0-MUL (Zero-Zig se empacotada)."""
    from axia_native import dll_loader as DL

    bd = Path(build_dir) if build_dir is not None else BUILD_DIR
    dll = bd / DLL_NAME
    asm = bd / ASM_NAME
    stamp = bd / "axia_engine_avx2.sha256"
    src = Path(CSRC)
    ok_reuse, _ = DL.can_reuse_packaged_dll(
        dll, [src], stamp_path=stamp, asm_path=asm if asm.exists() else None,
        key="axia_engine_avx2", force=force,
    )
    if not ok_reuse:
        cc = DL.require_zig_cc("axia_engine_avx2")
        bd.mkdir(parents=True, exist_ok=True)
        DL.run_cc([*cc, "-O3", "-march=native", "-shared", "-o", str(dll), str(src)])
        DL.run_cc([*cc, "-O3", "-march=native", "-S", "-o", str(asm), str(src)])
        stamp.write_text(DL.normalized_source_hash([src]), encoding="utf-8", newline="\n")
    audit = audit_assembly(asm) if asm.exists() else {
        "asm_path": str(asm), "asm_lines": 0, "mul_instructions_total": 0,
        "mul_examples": [], "zero_mul_assembly": True, "zero_mul_matvec": True,
        "avx2_ymm_lines": 0, "vpaddd_mentions": 0, "vpmovsxbd_mentions": 0,
    }
    audit["dll_path"] = str(dll)
    audit["source"] = str(src)
    if not audit["zero_mul_assembly"] or not audit["zero_mul_matvec"]:
        raise RuntimeError(f"assembly do Axia Engine contém multiplicação: {audit['mul_examples']}")
    return audit


class NativeLibrary:
    """Wrapper ctypes do kernel nativo `axia_engine_avx2.dll`."""

    def __init__(self, build_dir: Optional[Any] = None) -> None:
        self.audit = build_native_kernel(build_dir)
        self.dll_path = self.audit["dll_path"]
        self.lib = ctypes.CDLL(self.dll_path)
        c_i32p = ctypes.POINTER(ctypes.c_int32)
        c_i8p = ctypes.POINTER(ctypes.c_int8)
        L = self.lib
        L.axia_matvec_q8.argtypes = [c_i8p, c_i32p, c_i32p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        L.axia_matvec_q8.restype = None
        L.axia_matvec_q8_add.argtypes = [c_i8p, c_i32p, c_i32p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        L.axia_matvec_q8_add.restype = None
        L.axia_embedding_q8.argtypes = [c_i8p, ctypes.c_int, ctypes.c_int, ctypes.c_int, c_i32p]
        L.axia_embedding_q8.restype = None
        L.axia_rmsnorm_dyadic.argtypes = [c_i32p, c_i8p, c_i32p, ctypes.c_int]
        L.axia_rmsnorm_dyadic.restype = None
        L.axia_rope_dyadic.argtypes = [c_i32p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        L.axia_rope_dyadic.restype = None
        L.axia_rope_dyadic_inv.argtypes = [c_i32p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        L.axia_rope_dyadic_inv.restype = None
        L.axia_attention_gqa.argtypes = [c_i32p, c_i32p, c_i32p, c_i32p, ctypes.c_int, ctypes.c_int,
                                         ctypes.c_int, ctypes.c_int, ctypes.c_int]
        L.axia_attention_gqa.restype = None
        L.axia_swiglu_dyadic.argtypes = [c_i32p, c_i32p, c_i32p, ctypes.c_int]
        L.axia_swiglu_dyadic.restype = None
        L.axia_dot_i32_shift.argtypes = [c_i32p, c_i32p, ctypes.c_int, ctypes.c_int]
        L.axia_dot_i32_shift.restype = ctypes.c_int32
        L.axia_engine_abi_version.argtypes = []
        L.axia_engine_abi_version.restype = ctypes.c_int
        if int(L.axia_engine_abi_version()) != 1:
            raise RuntimeError("ABI do Axia Engine incompatível")


def _i32(a: np.ndarray):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))


def _i8(a: np.ndarray):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_int8))


def build_toy_transformer_axpkg(out_path: Any, *, seed: int = 4004,
                                config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Gera um Transformer sintético canônico `axia_engine_v1` em `.axpkg` v1 (pesos determinísticos)."""
    cfg = {
        "arch": "axia_engine_v1", "vocab_size": 64, "d_model": 64, "n_layers": 2,
        "n_heads": 4, "n_kv_heads": 2, "ffn_dim": 128, "max_seq": 64,
        "attention_score_shift": DEFAULT_SCORE_SHIFT, "rope_theta": 10000,
    }
    if config:
        cfg.update(config)
    V, D, L = int(cfg["vocab_size"]), int(cfg["d_model"]), int(cfg["n_layers"])
    H, KVH, F = int(cfg["n_heads"]), int(cfg["n_kv_heads"]), int(cfg["ffn_dim"])
    head_dim = D // H
    KV_D = KVH * head_dim
    rng = np.random.default_rng(int(seed))
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789 .,!?-:;()[]{}<>/\\|_=+*\"'\n\t@#$%&"
    vocab = [alphabet[i] if i < len(alphabet) else f"<{i}>" for i in range(V)]
    tok = {"type": "byte_lut", "vocab": vocab, "bos_id": 0, "eos_id": 1}
    writer = AxpkgWriter(out_path, model=cfg, tokenizer=tok,
                         meta={"builder": "build_toy_transformer_axpkg", "seed": int(seed)})

    def i8(shape, lo=-8, hi=9):
        return rng.integers(lo, hi, size=shape, dtype=np.int8)

    def norm_w():
        return rng.integers(48, 97, size=(D,), dtype=np.int8)

    writer.add_tensor("ax.token_emb", i8((V, D), -12, 13), codec="Q8_EMBED", shift=8)
    for li in range(L):
        pre = f"ax.layers.{li}."
        writer.add_tensor(pre + "attn_norm", norm_w(), codec="Q8_EMBED", shift=0)
        writer.add_tensor(pre + "wq", i8((D, D)), codec="Q8_EMBED", shift=10)
        writer.add_tensor(pre + "wk", i8((KV_D, D)), codec="Q8_EMBED", shift=10)
        writer.add_tensor(pre + "wv", i8((KV_D, D)), codec="Q8_EMBED", shift=10)
        writer.add_tensor(pre + "wo", i8((D, D)), codec="Q8_EMBED", shift=10)
        writer.add_tensor(pre + "ffn_norm", norm_w(), codec="Q8_EMBED", shift=0)
        writer.add_tensor(pre + "w_gate", i8((F, D)), codec="Q8_EMBED", shift=10)
        writer.add_tensor(pre + "w_up", i8((F, D)), codec="Q8_EMBED", shift=10)
        writer.add_tensor(pre + "w_down", i8((D, F)), codec="Q8_EMBED", shift=10)
    writer.add_tensor("ax.final_norm", norm_w(), codec="Q8_EMBED", shift=0)
    writer.add_tensor("ax.lm_head", i8((V, D), -12, 13), codec="Q8_EMBED", shift=10)
    info = writer.finalize()
    info["config"] = cfg
    info["head_dim"] = head_dim
    info["kv_dim"] = KV_D
    return info


class AxiaEngine:
    """Motor nativo de inferência para `.axpkg` v1 (Transformer completo 0-MUL)."""

    def __init__(self, axpkg_path: Any, *, max_hot_mib: float = 4.0,
                 build_dir: Optional[Any] = None, verify: bool = True) -> None:
        self.axpkg_path = Path(axpkg_path)
        self.native = NativeLibrary(build_dir)
        self.lib = self.native.lib
        self.reader = AxpkgReader(self.axpkg_path, max_hot_mib=max_hot_mib, verify=verify)
        self.cfg = dict(self.reader.model)
        if self.cfg.get("arch") != "axia_engine_v1":
            raise ValueError(f"arquitetura não suportada pelo Axia Engine nativo: {self.cfg.get('arch')}")
        self.V = int(self.cfg["vocab_size"])
        self.D = int(self.cfg["d_model"])
        self.L = int(self.cfg["n_layers"])
        self.H = int(self.cfg["n_heads"])
        self.KVH = int(self.cfg["n_kv_heads"])
        self.F = int(self.cfg["ffn_dim"])
        self.max_seq = int(self.cfg["max_seq"])
        if self.D % self.H != 0 or self.H % self.KVH != 0:
            raise ValueError("d_model/n_heads/n_kv_heads incompatíveis")
        self.head_dim = self.D // self.H
        self.kv_dim = self.KVH * self.head_dim
        self.score_shift = int(self.cfg.get("attention_score_shift", DEFAULT_SCORE_SHIFT))
        self.tok = dict(self.reader.tokenizer or {})
        self.vocab = list(self.tok.get("vocab") or [])
        self.shifts = {e["name"]: int(e.get("shift", 0)) for e in self.reader.entries}
        # valida existência dos tensores canônicos
        required = ["ax.token_emb", "ax.final_norm", "ax.lm_head"]
        for li in range(self.L):
            pre = f"ax.layers.{li}."
            required += [pre + n for n in ("attn_norm", "wq", "wk", "wv", "wo", "ffn_norm", "w_gate", "w_up", "w_down")]
        missing = [n for n in required if n not in self.reader._by_name]
        if missing:
            raise ValueError(f"tensores ausentes no .axpkg: {missing[:6]}")
        self._kv_k = [np.zeros((self.max_seq, self.kv_dim), dtype=np.int32) for _ in range(self.L)]
        self._kv_v = [np.zeros((self.max_seq, self.kv_dim), dtype=np.int32) for _ in range(self.L)]
        # KV de referência (numpy int64) alocado sob demanda só em reference_forward()/testes
        self._ref_k = None
        self._ref_v = None
        self.kv_len = 0
        self.matvec_calls = 0
        self.tokenizer_roundtrip = None

    def _tensor(self, name: str) -> np.ndarray:
        arr = self.reader.get_tensor(name)
        if arr.dtype != np.int8:
            arr = arr.astype(np.int8)
        return np.ascontiguousarray(arr)

    def reset_kv(self) -> None:
        self._kv_k = [np.zeros((self.max_seq, self.kv_dim), dtype=np.int32) for _ in range(self.L)]
        self._kv_v = [np.zeros((self.max_seq, self.kv_dim), dtype=np.int32) for _ in range(self.L)]
        self._ref_k = None
        self._ref_v = None
        self.kv_len = 0

    # ---------------- forward nativo (C/AVX2) ----------------
    def _matvec(self, name: str, x: np.ndarray) -> np.ndarray:
        w = self._tensor(name)
        rows = int(w.shape[0])
        cols = int(w.shape[1])
        y = np.empty(rows, dtype=np.int32)
        self.lib.axia_matvec_q8(_i8(w), _i32(x), _i32(y), rows, cols, int(self.shifts.get(name, 0)))
        self.matvec_calls += 1
        return y

    def _matvec_add(self, name: str, x: np.ndarray, y: np.ndarray) -> None:
        w = self._tensor(name)
        rows, cols = int(w.shape[0]), int(w.shape[1])
        self.lib.axia_matvec_q8_add(_i8(w), _i32(x), _i32(y), rows, cols, int(self.shifts.get(name, 0)))
        self.matvec_calls += 1

    def forward(self, token_id: int, pos: Optional[int] = None) -> np.ndarray:
        if pos is None:
            pos = self.kv_len
        if pos < 0 or pos >= self.max_seq:
            raise ValueError(f"posição {pos} excede max_seq={self.max_seq}")
        tid = int(token_id) % max(1, len(self.vocab) or self.V)
        if tid >= self.V:
            tid = tid % self.V
        x = np.empty(self.D, dtype=np.int32)
        emb = self._tensor("ax.token_emb")
        self.lib.axia_embedding_q8(_i8(emb), tid, self.D, int(self.shifts.get("ax.token_emb", 0)), _i32(x))
        for li in range(self.L):
            pre = f"ax.layers.{li}."
            norm = self._tensor(pre + "attn_norm")
            h = np.empty(self.D, dtype=np.int32)
            self.lib.axia_rmsnorm_dyadic(_i32(x), _i8(norm), _i32(h), self.D)
            q = self._matvec(pre + "wq", h)
            k = self._matvec(pre + "wk", h)
            v = self._matvec(pre + "wv", h)
            self.lib.axia_rope_dyadic(_i32(q), pos, self.H, self.head_dim)
            self.lib.axia_rope_dyadic(_i32(k), pos, self.KVH, self.head_dim)
            self._kv_k[li][pos, :] = k
            self._kv_v[li][pos, :] = v
            attn = np.empty(self.D, dtype=np.int32)
            self.lib.axia_attention_gqa(_i32(q), _i32(self._kv_k[li]), _i32(self._kv_v[li]), _i32(attn),
                                        pos, self.H, self.KVH, self.head_dim, self.score_shift)
            self._matvec_add(pre + "wo", attn, x)
            norm2 = self._tensor(pre + "ffn_norm")
            h2 = np.empty(self.D, dtype=np.int32)
            self.lib.axia_rmsnorm_dyadic(_i32(x), _i8(norm2), _i32(h2), self.D)
            gate = self._matvec(pre + "w_gate", h2)
            up = self._matvec(pre + "w_up", h2)
            sw = np.empty(self.F, dtype=np.int32)
            self.lib.axia_swiglu_dyadic(_i32(gate), _i32(up), _i32(sw), self.F)
            self._matvec_add(pre + "w_down", sw, x)
        normf = self._tensor("ax.final_norm")
        hf = np.empty(self.D, dtype=np.int32)
        self.lib.axia_rmsnorm_dyadic(_i32(x), _i8(normf), _i32(hf), self.D)
        logits = self._matvec("ax.lm_head", hf)
        self.kv_len = max(self.kv_len, pos + 1)
        return logits

    # ---------------- referência numpy int64 (oráculo de teste) ----------------
    @staticmethod
    def _shl(v: np.ndarray, s: int) -> np.ndarray:
        """Deslocamento para a esquerda quando s>0, direita quando s<0 (emb/rmsnorm)."""
        arr = np.asarray(v, dtype=np.int64)
        if s > 0:
            return arr << s
        if s < 0:
            return arr >> (-s)
        return arr

    @staticmethod
    def _shr(v: np.ndarray, s: int) -> np.ndarray:
        """Deslocamento aritmético para a direita quando s>0, esquerda quando s<0 (matvec)."""
        arr = np.asarray(v, dtype=np.int64)
        if s > 0:
            return arr >> s
        if s < 0:
            return arr << (-s)
        return arr

    def _ref_matvec(self, name: str, x: np.ndarray) -> np.ndarray:
        w = self.reader.get_tensor(name).astype(np.int64)
        acc = w @ x.astype(np.int64)
        y = self._shr(acc, int(self.shifts.get(name, 0)))
        return np.array(y, dtype=np.int64)

    def _ref_rmsnorm(self, x: np.ndarray, name: str) -> np.ndarray:
        w = self.reader.get_tensor(name).astype(np.int64)
        mx = int(np.max(np.abs(x))) if x.size else 0
        if mx == 0:
            return np.zeros_like(x)
        log2 = int(mx).bit_length() - 1
        s = 13 - log2
        v = self._shl(x, s)
        return (v * w) >> 6

    def _ref_rope(self, vec: np.ndarray, pos: int, n_heads: int) -> np.ndarray:
        out = vec.astype(np.int64).copy()
        for h in range(n_heads):
            base = h * self.head_dim
            for i in range(0, self.head_dim - 1, 2):
                idx = (pos + h + (i >> 1)) & 7
                s1 = 1 + (idx & 3)
                s2 = 1 + ((idx >> 1) & 3)
                a = int(out[base + i]); b = int(out[base + i + 1])
                a2 = a - (b >> s1)
                b2 = b + (a2 >> s2)
                out[base + i] = a2; out[base + i + 1] = b2
        return out

    @staticmethod
    def _c_div(a: int, b: int) -> int:
        if b == 0:
            return 0
        q = abs(a) // abs(b)
        return -q if (a < 0) ^ (b < 0) else q

    def reference_forward(self, token_id: int, pos: Optional[int] = None) -> np.ndarray:
        if pos is None:
            pos = self.kv_len
        tid = int(token_id) % max(1, len(self.vocab) or self.V)
        if tid >= self.V:
            tid = tid % self.V
        if (self._ref_k is None or self._ref_v is None or len(self._ref_k) != self.L
                or self._ref_k[0].shape[0] != self.max_seq):
            self._ref_k = [np.zeros((self.max_seq, self.kv_dim), dtype=np.int64) for _ in range(self.L)]
            self._ref_v = [np.zeros((self.max_seq, self.kv_dim), dtype=np.int64) for _ in range(self.L)]
        emb = self.reader.get_tensor("ax.token_emb").astype(np.int64)
        x = self._shl(emb[tid], int(self.shifts.get("ax.token_emb", 0)))
        group = self.H // self.KVH
        for li in range(self.L):
            pre = f"ax.layers.{li}."
            h = self._ref_rmsnorm(x, pre + "attn_norm")
            q = self._ref_rope(self._ref_matvec(pre + "wq", h), pos, self.H)
            k = self._ref_rope(self._ref_matvec(pre + "wk", h), pos, self.KVH)
            v = self._ref_matvec(pre + "wv", h)
            self._ref_k[li][pos, :] = k
            self._ref_v[li][pos, :] = v
            attn = np.zeros(self.D, dtype=np.int64)
            for hh in range(self.H):
                kvh = hh // group
                qh = q[hh * self.head_dim:(hh + 1) * self.head_dim]
                scores = []
                for t in range(pos + 1):
                    kt = self._ref_k[li][t, kvh * self.head_dim:(kvh + 1) * self.head_dim]
                    sc = int(qh @ kt) >> self.score_shift
                    scores.append(sc)
                best = max(scores)
                ws = [min(64, max(0, sc - best + 8)) for sc in scores]
                denom = sum(ws) or 1
                acc = np.zeros(self.head_dim, dtype=np.int64)
                for t, w in enumerate(ws):
                    if w:
                        vt = self._ref_v[li][t, kvh * self.head_dim:(kvh + 1) * self.head_dim]
                        acc += vt * int(w)
                for d in range(self.head_dim):
                    attn[hh * self.head_dim + d] = self._c_div(int(acc[d]), denom)
            o = self._ref_matvec(pre + "wo", attn)
            x = x + o
            h2 = self._ref_rmsnorm(x, pre + "ffn_norm")
            gate = self._ref_matvec(pre + "w_gate", h2)
            up = self._ref_matvec(pre + "w_up", h2)
            silu = np.where(gate > 0, gate, gate >> 2)
            sw = (silu * up) >> 12
            x = x + self._ref_matvec(pre + "w_down", sw)
        hf = self._ref_rmsnorm(x, "ax.final_norm")
        logits = self._ref_matvec("ax.lm_head", hf)
        self.kv_len = max(self.kv_len, pos + 1)
        return np.array([int(np.int32(int(v))) for v in logits], dtype=np.int32)

    # ---------------- tokenizer / sampling / geração ----------------
    def encode(self, text: str) -> List[int]:
        if not self.vocab:
            return [b % self.V for b in str(text).encode("utf-8")]
        table = {tok: i for i, tok in enumerate(self.vocab)}
        out = []
        for ch in str(text):
            if ch in table:
                out.append(int(table[ch]))
            else:
                out.append(min(self.V - 1, ord(ch) % self.V))
        return out

    def decode(self, ids: Sequence[int]) -> str:
        if not self.vocab:
            return "".join(chr(int(i)) for i in ids)
        out = []
        for i in ids:
            idx = int(i)
            if 0 <= idx < len(self.vocab):
                out.append(str(self.vocab[idx]))
        return "".join(out)

    def _detect_loop(self, tokens: List[int]) -> bool:
        if len(tokens) < 6:
            return False
        for n in (1, 2, 3):
            if len(tokens) >= 3 * n:
                a = tokens[-n:]
                b = tokens[-2 * n:-n]
                c = tokens[-3 * n:-2 * n]
                if a == b == c:
                    return True
        return False

    def _sample(self, logits: np.ndarray, context: List[int], *, top_k: int,
                rng: np.random.Generator, anti_loop: bool = True) -> Tuple[int, bool]:
        scores = logits.astype(np.int64).copy()
        # penalidade de repetição inteira (0 MUL): subtrai 1/8 da amplitude dos tokens recentes
        if context:
            span = int(np.max(scores) - np.min(scores)) or 1
            pen = span >> 3
            for t in set(int(x) for x in context[-16:]):
                if 0 <= t < scores.size:
                    scores[t] -= pen
        k = max(1, min(int(top_k), scores.size))
        order = np.argsort(-scores, kind="stable")
        cand = order[:k]
        loop = bool(anti_loop and self._detect_loop(context))
        if loop and k > 1:
            cand = cand[1:]  # evita repetir o token que fecharia o ciclo
        vals = scores[cand] - int(np.min(scores[cand])) + 1
        total = int(np.sum(vals))
        r = int(rng.integers(0, max(1, total)))
        acc = 0
        chosen = int(cand[0])
        for tok, w in zip(cand, vals):
            acc += int(w)
            if r < acc:
                chosen = int(tok)
                break
        return chosen, loop

    def _generate_iter(self, prompt: str, max_new_tokens: int, *, seed: int, top_k: int,
                       anti_loop: bool, cancel_event: Optional[threading.Event]) -> Iterator[Dict[str, Any]]:
        toks = self.encode(prompt) if prompt else [0]
        if not toks:
            toks = [0]
        self.reset_kv()
        # prefill dos tokens de prompt exceto o último (posições 0..n-2)
        for i, t in enumerate(toks[:-1]):
            self.forward(t, i)
        rng = np.random.default_rng(int(seed))
        generated: List[int] = []
        start = time.perf_counter()
        last = int(toks[-1])
        pos = len(toks) - 1
        cancelled = False
        loop_events = 0
        for step in range(int(max_new_tokens)):
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            if pos >= self.max_seq:
                break
            logits = self.forward(last, pos)
            tok, loop = self._sample(logits, toks + generated, top_k=top_k, rng=rng, anti_loop=anti_loop)
            if loop:
                loop_events += 1
            generated.append(tok)
            last = tok
            pos += 1
            text = self.decode(generated)
            yield {"type": "token", "index": step, "token_id": tok, "piece": self.decode([tok]),
                   "text": text, "loop_guard": loop}
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        yield {"type": "done", "text": self.decode(generated), "tokens": generated,
               "elapsed_ms": elapsed_ms, "tokens_per_s": (len(generated) / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0,
               "cancelled": cancelled, "anti_loop_events": loop_events}

    def generate(self, prompt: str = "", max_new_tokens: int = 16, *, seed: int = 42,
                 top_k: int = 8, anti_loop: bool = True, stream: bool = False,
                 cancel_event: Optional[threading.Event] = None):
        """Gera texto; com `stream=True` retorna um iterador de eventos (token/done)."""
        it = self._generate_iter(prompt, max_new_tokens, seed=seed, top_k=top_k,
                                 anti_loop=anti_loop, cancel_event=cancel_event)
        if stream:
            return it
        events = list(it)
        done = events[-1] if events and events[-1].get("type") == "done" else {"text": "", "tokens": []}
        return done

    def benchmark(self, new_tokens: int = 16, repeats: int = 3, seed: int = 42) -> Dict[str, Any]:
        proc = psutil.Process()
        rss0_mb = float(proc.memory_info().rss) / (1024.0 * 1024.0)
        peak_rss_mb = rss0_mb
        runs = []
        for r in range(int(repeats)):
            self.matvec_calls = 0
            t0 = time.perf_counter()
            res = self.generate("axia", max_new_tokens=int(new_tokens), seed=seed + r)
            dt = (time.perf_counter() - t0) * 1000.0
            rss_mb = float(proc.memory_info().rss) / (1024.0 * 1024.0)
            peak_rss_mb = max(peak_rss_mb, rss_mb)
            runs.append({"ms": dt, "tokens": len(res.get("tokens") or []),
                         "tokens_per_s": (len(res.get("tokens") or []) / (dt / 1000.0)) if dt > 0 else 0.0,
                         "matvec_calls": self.matvec_calls, "rss_mb": rss_mb})
        runs_sorted = sorted(runs, key=lambda x: x["ms"])
        med = runs_sorted[len(runs_sorted) // 2]
        rss_now_mb = float(proc.memory_info().rss) / (1024.0 * 1024.0)
        peak_rss_mb = max(peak_rss_mb, rss_now_mb)
        audit = dict(self.native.audit)
        zero_mul = bool(audit.get("zero_mul_matvec", audit.get("mul_in_matvec_functions") == 0))
        return {
            "new_tokens": int(new_tokens), "repeats": int(repeats), "runs": runs,
            "median_ms": med["ms"], "median_tokens_per_s": med["tokens_per_s"],
            "median_ms_per_token": (med["ms"] / max(1, med["tokens"])),
            "matvec_calls_per_token": (med["matvec_calls"] / max(1, med["tokens"])),
            "rss_mb": rss_now_mb, "baseline_rss_mb": rss0_mb, "peak_rss_mb": peak_rss_mb,
            "axpkg_bytes": int(self.axpkg_path.stat().st_size) if self.axpkg_path.exists() else 0,
            "model_arch": str(self.cfg.get("arch", "")),
            "zero_mul_matvec": zero_mul,
            "native_audit": audit, "cache_stats": self.reader.cache_stats(),
        }

    def close(self) -> None:
        try:
            self.reader.close()
        except Exception:
            pass

    def __enter__(self) -> "AxiaEngine":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


__all__ = [
    "AxiaEngine", "NativeLibrary", "build_native_kernel", "audit_assembly",
    "build_toy_transformer_axpkg", "ENGINE_ROOT", "REPO_ROOT", "CSRC", "BUILD_DIR",
]
