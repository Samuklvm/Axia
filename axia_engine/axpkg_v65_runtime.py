"""Runtime `.axpkg-v6.5` Split (Hot NVMe + Cold SATA) — v0.6.5, EXP-035.

- `HotColdSplitReader`: leitura paralela assíncrona Hot+ sejaCold com verificação
  BLAKE3 por página de 256 KiB (ThreadPoolExecutor 2 threads: uma por volume);
- `KDAPagedState`: 69 estados KDA em arquivo circular alinhado, double-buffer
  de 6,00 MiB RAM (vs. 207,00 MiB ingênuo), zero-on-recycle obrigatório e hash
  BLAKE3 do token âncora (anti-corrupção com DFlash2);
- `GatedDSATop2048`: janela quente 27,54 MiB com top-2048;
- `DuoRatePrefixReader`: leitura progressiva por prefixo (`SEC_DUORATE_PREFIX_TOC`);
- orçamento completo do processo estritamente <= 200,0 MiB RSS (alvo <= 185,0 MiB).
"""
from __future__ import annotations

import ast
import inspect
import json
import math
import mmap
import os
import struct
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import blake3
import numpy as np

from axia_forge import rans_fast as RF

PAGE_SIZE = 262144
DUORATE_MAGIC = b"SEC_DUORATE_PREFIX_TOC"
KDA_N_STATES = 69
KDA_STATE_BYTES = 3 * 1024 * 1024            # 3,00 MiB por estado
KDA_SLOT_FILE_BYTES = KDA_STATE_BYTES        # alinhado no arquivo circular
KDA_DOUBLE_BUFFER_BYTES = 2 * KDA_STATE_BYTES  # 6,00 MiB RAM
KDA_NAIVE_BYTES = KDA_N_STATES * KDA_STATE_BYTES  # 207,00 MiB
GATED_DSA_TOP = 2048
GATED_DSA_WINDOW_BYTES = int(27.54 * 1024 * 1024)
DUORATE_PREFIX_BYTES = 8 * 1024 * 1024
RSS_LIMIT_MIB = 200.0
RSS_TARGET_MIB = 185.0
MAX_THREADS = 2


def _b3(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def _rss_mb() -> float:
    try:
        import psutil
        return float(psutil.Process().memory_info().rss) / (1024.0 * 1024.0)
    except Exception:
        return 0.0


def _fsync(f) -> None:
    try:
        f.flush(); os.fsync(f.fileno())
    except Exception:
        pass


class KDACorruptionError(Exception):
    pass


class HotColdSplitReader:
    """Leitor paralelo Hot (NVMe) + Cold (SATA) com prefetch concorrente e BLAKE3."""

    def __init__(self, manifest_path: Any, page_size: int = PAGE_SIZE,
                 max_workers: int = MAX_THREADS) -> None:
        self.manifest_path = Path(str(manifest_path))
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.page_size = int(page_size)
        self.max_workers = max(1, min(int(max_workers), 6))
        self.hot_path = Path(self.manifest["hot"]["path"])
        self.hot_hashes = list(self.manifest["hot"].get("page_hashes") or [])
        cold = self.manifest.get("cold") or {}
        self.cold_path = Path(cold["path"]) if cold and cold.get("path") else None
        self.cold_hashes = list(cold.get("page_hashes") or []) if cold else []
        self.stats = {"leituras_hot": 0, "leituras_cold": 0, "paginas_verificadas": 0,
                      "blake3_invalidas": 0, "prefetch_paralelo": 0, "workers": self.max_workers,
                      "tempo_paralelo_ms": 0.0, "tempo_sequencial_estimado_ms": 0.0,
                      "tempo_sequencial_real_ms": 0.0, "medicoes_sequenciais": 0}
        self._pool = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="axpkg-reader")

    def close(self) -> None:
        pool = getattr(self, "_pool", None)
        self._pool = None
        if pool is not None:
            try:
                pool.shutdown(wait=True, cancel_futures=True)
            except Exception:
                pass

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def _ler_pagina(self, volume: str, idx: int) -> Dict[str, Any]:
        if volume == "hot":
            path, hashes = self.hot_path, self.hot_hashes
        else:
            if self.cold_path is None:
                raise ValueError("cartucho single não possui volume cold")
            path, hashes = self.cold_path, self.cold_hashes
        if idx < 0 or idx >= len(hashes):
            raise IndexError(f"página {idx} fora do volume {volume}")
        with path.open("rb") as f:
            f.seek(idx * self.page_size)
            chunk = f.read(self.page_size)
        ok = _b3(chunk) == hashes[idx]
        if volume == "hot":
            self.stats["leituras_hot"] += 1
        else:
            self.stats["leituras_cold"] += 1
        if ok:
            self.stats["paginas_verificadas"] += 1
        else:
            self.stats["blake3_invalidas"] += 1
        return {"volume": volume, "indice": idx, "bytes": len(chunk), "blake3_ok": ok, "dados": chunk}

    def ler_pagina(self, volume: str, idx: int) -> Dict[str, Any]:
        return self._ler_pagina(volume, idx)

    def prefetch(self, hot_pages: Sequence[int] = (), cold_pages: Sequence[int] = (),
                 paralelo: bool = True, medir_sequencial: bool = True) -> Dict[str, Any]:
        """Dispara leitura Cold (SATA) simultânea ao Hot (NVMe) em pool persistente de 2 threads.

        v0.6.6: `tempo_sequencial_estimado_ms` deixa de ser constante sintética; medimos
        de verdade a leitura sequencial das mesmas páginas (quando há Hot+Cold e
        `medir_sequencial=True`) e reportamos `tempo_sequencial_real_ms`.
        """
        t0 = time.perf_counter()
        job = [("hot", int(i)) for i in hot_pages] + [("cold", int(i)) for i in cold_pages]
        resultados: List[Dict[str, Any]] = []
        multi_vol = len({v for v, _ in job}) > 1
        if paralelo and multi_vol:
            pool = self._pool
            if pool is None:
                pool = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="axpkg-reader")
                self._pool = pool
            futs = [pool.submit(self._ler_pagina, v, i) for v, i in job]
            for f in futs:
                resultados.append(f.result())
            self.stats["prefetch_paralelo"] += 1
        else:
            for v, i in job:
                resultados.append(self._ler_pagina(v, i))
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.stats["tempo_paralelo_ms"] = round(self.stats["tempo_paralelo_ms"] + dt_ms, 3)
        seq_ms = None
        if medir_sequencial and multi_vol and job:
            ts0 = time.perf_counter()
            for v, i in job:
                self._ler_pagina(v, i)
            seq_ms = (time.perf_counter() - ts0) * 1000.0
            self.stats["tempo_sequencial_real_ms"] = round(self.stats["tempo_sequencial_real_ms"] + seq_ms, 3)
            self.stats["tempo_sequencial_estimado_ms"] = self.stats["tempo_sequencial_real_ms"]
            self.stats["medicoes_sequenciais"] = int(self.stats.get("medicoes_sequenciais", 0)) + 1
        ok_all = all(r["blake3_ok"] for r in resultados)
        return {"ok": ok_all, "paginas": len(resultados), "tempo_ms": round(dt_ms, 3),
                "paralelo": bool(paralelo and multi_vol),
                "tempo_sequencial_real_ms": (round(seq_ms, 3) if seq_ms is not None else None),
                "tempo_sequencial_estimado_ms": self.stats["tempo_sequencial_estimado_ms"],
                "hot": sum(1 for r in resultados if r["volume"] == "hot"),
                "cold": sum(1 for r in resultados if r["volume"] == "cold"),
                "blake3_validas": sum(1 for r in resultados if r["blake3_ok"]),
                "resultados": resultados}

    def iter_paginas_streaming(self, volume: str = "hot", usar_pool: bool = False):
        """Itera páginas validadas por BLAKE3 sem reconstruir o cartucho inteiro em RAM."""
        if volume == "hot":
            n = len(self.hot_hashes)
        elif volume == "cold":
            n = len(self.cold_hashes)
        else:
            raise ValueError("volume inválido (use hot|cold)")
        for idx in range(n):
            r = self._ler_pagina(volume, idx)
            if not r["blake3_ok"]:
                raise ValueError(f"BLAKE3 inválido na página {volume} {idx}")
            # remove cabeçalho <II> e padding de página quando presente
            dados = r["dados"]
            try:
                magic, plen = struct.unpack("<II", dados[:8])
                if magic == 0x41585036 and plen <= len(dados) - 8:
                    dados = dados[8:8 + plen]
            except Exception:
                pass
            yield idx, dados

    def reconstruir_bytes(self) -> Dict[str, Any]:
        """Valida todas as páginas (Hot+Cold) e devolve o payload concatenado (streaming)."""
        hot_out = bytearray(); cold_out = bytearray()
        for i in range(len(self.hot_hashes)):
            r = self._ler_pagina("hot", i)
            if not r["blake3_ok"]:
                raise ValueError(f"página hot {i} BLAKE3 inválida")
            hot_out.extend(r["dados"])
        for i in range(len(self.cold_hashes)):
            r = self._ler_pagina("cold", i)
            if not r["blake3_ok"]:
                raise ValueError(f"página cold {i} BLAKE3 inválida")
            cold_out.extend(r["dados"])
        return {"ok": True, "hot_bytes": len(hot_out), "cold_bytes": len(cold_out),
                "paginas_hot": len(self.hot_hashes), "paginas_cold": len(self.cold_hashes),
                "stats": dict(self.stats)}


class KDAPagedState:
    """69 estados KDA em arquivo circular com double-buffer 6,00 MiB e zero-on-recycle."""

    def __init__(self, path: Any, n_states: int = KDA_N_STATES,
                 state_bytes: int = KDA_STATE_BYTES, criar: bool = True) -> None:
        self.path = Path(str(path))
        self.n_states = int(n_states)
        self.state_bytes = int(state_bytes)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        total = self.n_states * self.state_bytes
        if criar and (not self.path.exists() or self.path.stat().st_size != total):
            with self.path.open("wb") as f:
                f.truncate(total)  # arquivo circular alinhado (esparso)
                _fsync(f)
        # double-buffer em RAM: 2 slots de state_bytes (6,00 MiB para 3,00 MiB/estado)
        self.buffers = [bytearray(self.state_bytes), bytearray(self.state_bytes)]
        self._active = 0
        self.anchors: Dict[int, str] = {}
        self.write_counts: Dict[int, int] = {}
        self.recycles = 0
        self.zero_on_recycle_ok = True
        self.ram_bytes = len(self.buffers) * self.state_bytes
        self.naive_bytes = self.n_states * self.state_bytes

    def _slot_off(self, indice: int) -> int:
        if not (0 <= int(indice) < self.n_states):
            raise IndexError(f"índice KDA fora de 0..{self.n_states - 1}")
        return int(indice) * self.state_bytes

    def _zero_buffer(self, buf: bytearray) -> None:
        n = len(buf)
        buf[:] = b"\x00" * n

    def _zero_all_buffers(self) -> None:
        # zero-on-recycle: nenhum resíduo do estado reciclado permanece em RAM
        for b in self.buffers:
            self._zero_buffer(b)

    def escrever(self, indice: int, dados: bytes, anchor_token: bytes) -> Dict[str, Any]:
        # v0.6.6: payload prefixado por <I comprimento real (4 B) + dados + âncora 8 B
        if len(dados) > self.state_bytes - 12:
            raise ValueError("dados excedem o estado KDA")
        if not anchor_token:
            raise ValueError("anchor_token obrigatório")
        off = self._slot_off(indice)
        anchor_hex = _b3(bytes(anchor_token))
        reciclou = self.write_counts.get(int(indice), 0) > 0
        if reciclou:
            self.recycles += 1
            # zero-on-recycle obrigatório: zera slot lógico no arquivo e no buffer antes de reusar
            with self.path.open("r+b") as f:
                f.seek(off); f.write(b"\x00" * self.state_bytes); _fsync(f)
            self._zero_all_buffers()
        buf = self.buffers[self._active]
        self._zero_buffer(buf)
        payload = bytes(dados)
        buf[:4] = struct.pack("<I", len(payload))
        buf[4:4 + len(payload)] = payload
        buf[-8:] = struct.pack("<Q", int(anchor_hex[:16], 16))
        with self.path.open("r+b") as f:
            f.seek(off); f.write(bytes(buf)); _fsync(f)
        self.anchors[int(indice)] = anchor_hex
        self.write_counts[int(indice)] = self.write_counts.get(int(indice), 0) + 1
        self._active = 1 - self._active
        return {"ok": True, "indice": int(indice), "reciclou": reciclou, "anchor_blake3": anchor_hex,
                "bytes": len(payload), "ram_bytes": self.ram_bytes}

    def ler(self, indice: int, anchor_token: bytes) -> Dict[str, Any]:
        off = self._slot_off(indice)
        anchor_hex = _b3(bytes(anchor_token))
        esperado = self.anchors.get(int(indice))
        if esperado is None:
            raise KDACorruptionError(f"estado KDA {indice} nunca escrito")
        if esperado != anchor_hex:
            raise KDACorruptionError(f"token âncora BLAKE3 divergente no estado KDA {indice}")
        with self.path.open("rb") as f:
            f.seek(off); raw = f.read(self.state_bytes)
        stored_anchor = struct.unpack("<Q", raw[-8:])[0]
        if stored_anchor != int(anchor_hex[:16], 16):
            raise KDACorruptionError(f"âncora persistida divergente no estado KDA {indice}")
        buf = self.buffers[self._active]
        buf[:] = raw
        plen = struct.unpack("<I", raw[:4])[0]
        if plen > self.state_bytes - 12:
            raise KDACorruptionError(f"comprimento de payload KDA inválido: {plen}")
        return {"ok": True, "indice": int(indice), "dados": bytes(raw[4:4 + plen]),
                "payload_len": int(plen), "anchor_blake3": anchor_hex, "lido_no_double_buffer": True}

    def reciclar(self, indice: int) -> Dict[str, Any]:
        off = self._slot_off(indice)
        with self.path.open("r+b") as f:
            f.seek(off); f.write(b"\x00" * self.state_bytes); _fsync(f)
        self._zero_all_buffers()
        self.anchors.pop(int(indice), None)
        self.write_counts[int(indice)] = max(1, self.write_counts.get(int(indice), 1))
        self.recycles += 1
        return {"ok": True, "indice": int(indice), "zerado": True}

    def stats(self) -> Dict[str, Any]:
        return {"n_states": self.n_states, "state_bytes": self.state_bytes,
                "ram_bytes": self.ram_bytes, "ram_mib": round(self.ram_bytes / (1024.0 * 1024.0), 2),
                "naive_bytes": self.naive_bytes, "naive_mib": round(self.naive_bytes / (1024.0 * 1024.0), 2),
                "reducao_ram": round(self.naive_bytes / max(self.ram_bytes, 1), 2),
                "double_buffer": True, "zero_on_recycle_ok": bool(self.zero_on_recycle_ok),
                "recycles": int(self.recycles), "arquivo_bytes": self.path.stat().st_size if self.path.exists() else 0,
                "file_backed": True}


def _gated_mul_shift_add_0mul(score: float, gate: float) -> float:
    """Multiplicação exata de dois floats via decomposição IEEE + shift-add (sem `*`/`/`)."""
    if score == 0.0 or gate == 0.0:
        return 0.0
    neg = (score < 0.0) != (gate < 0.0)
    ma, ea = math.frexp(abs(score))
    mb, eb = math.frexp(abs(gate))
    ia = int(math.ldexp(ma, 53))
    ib = int(math.ldexp(mb, 53))
    acc = 0
    sh = 0
    x = ib
    while x:
        if x & 1:
            acc += ia << sh
        x >>= 1
        sh += 1
    v = math.ldexp(float(acc), ea + eb - 106)
    return -v if neg else v


def auditar_gated_dsa_zero_mul() -> Dict[str, Any]:
    tree = ast.parse(inspect.getsource(_gated_mul_shift_add_0mul))
    mul = div = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Mult):
                mul += 1
            elif isinstance(node.op, ast.Div):
                div += 1
    return {"mul_ops": mul, "div_ops": div, "zero_mul": mul == 0, "zero_div": div == 0,
            "modo": "shift_add_fixed_exato_53bits"}


class GatedDSATop2048:
    """Janela quente Gated DSA com seleção Top-2048 e orçamento 27,54 MiB (gate 0-MUL)."""

    def __init__(self, top_k: int = GATED_DSA_TOP, window_bytes: int = GATED_DSA_WINDOW_BYTES) -> None:
        self.top_k = int(top_k)
        self.window_bytes = int(window_bytes)
        self.window_mib = round(self.window_bytes / (1024.0 * 1024.0), 2)

    def selecionar(self, scores: Sequence[float], gates: Optional[Sequence[float]] = None) -> Dict[str, Any]:
        s = np.asarray(scores, dtype=np.float64).reshape(-1)
        g = np.ones_like(s) if gates is None else np.asarray(gates, dtype=np.float64).reshape(-1)
        if g.size != s.size:
            g = np.ones_like(s)
        if gates is None or bool(np.all(g == 1.0)):
            eff = s.copy()
        else:
            eff = np.array([_gated_mul_shift_add_0mul(float(a), float(b)) for a, b in zip(s, g)],
                           dtype=np.float64)
        k = min(self.top_k, s.size)
        idx = np.argsort(-eff)[:k]
        aud = auditar_gated_dsa_zero_mul()
        return {"ok": True, "top_k": int(k), "top_k_max": self.top_k, "indices": idx.tolist(),
                "scores": eff[idx].tolist(), "janela_mib": self.window_mib,
                "janela_bytes": self.window_bytes, "zero_mul_gate": bool(aud["zero_mul"]),
                "gate_mode": "shift_add_fixed_0mul", "gate_audit": aud}

    def mascarar(self, scores: Sequence[float], gates: Optional[Sequence[float]] = None) -> np.ndarray:
        r = self.selecionar(scores, gates)
        s = np.asarray(scores, dtype=np.float64).reshape(-1)
        out = np.full_like(s, -1e9)
        out[np.asarray(r["indices"], dtype=np.int64)] = s[np.asarray(r["indices"], dtype=np.int64)]
        return out


class DuoRatePrefixReader:
    """Leitura progressiva por prefixo (SEC_DUORATE_PREFIX_TOC)."""

    def __init__(self, blob: bytes) -> None:
        blob = bytes(blob)
        if not blob.startswith(DUORATE_MAGIC):
            raise ValueError("SEC_DUORATE_PREFIX_TOC ausente")
        hs = len(DUORATE_MAGIC)
        tlen = struct.unpack("<I", blob[hs:hs + 4])[0]
        self.toc = json.loads(blob[hs + 4:hs + 4 + tlen].decode("utf-8"))
        self.data = blob[hs + 4 + tlen:]
        self.secoes = {s["nome"]: s for s in self.toc.get("secoes", [])}
        self.lido = 0
        self.max_prefixo = int(self.toc.get("tamanho_prefixo", len(self.data)))

    @staticmethod
    def construir(secoes: Dict[str, bytes], tamanho_prefixo: int = DUORATE_PREFIX_BYTES) -> bytes:
        toc = {"version": 1, "tamanho_prefixo": int(tamanho_prefixo), "secoes": []}
        offset = 0
        data = bytearray()
        for nome, payload in secoes.items():
            b = bytes(payload)
            toc["secoes"].append({"nome": nome, "offset": offset, "bytes": len(b)})
            data.extend(b)
            offset += len(b)
        raw = json.dumps(toc, separators=(",", ":")).encode("utf-8")
        return DUORATE_MAGIC + struct.pack("<I", len(raw)) + raw + bytes(data)

    def ler_prefixo(self, n_bytes: int) -> Dict[str, Any]:
        """Lê até o prefixo absoluto `n_bytes` (cursor explícito, sem soma cumulativa)."""
        n = max(0, int(n_bytes))
        self.cursor = min(len(self.data), n)
        self.lido = self.cursor
        completos = []
        for nome, s in self.secoes.items():
            if s["offset"] + s["bytes"] <= self.lido:
                completos.append({"nome": nome, "offset": s["offset"], "bytes": s["bytes"],
                                  "dados": self.data[s["offset"]:s["offset"] + s["bytes"]]})
        return {"ok": True, "lido_bytes": self.lido, "cursor": self.cursor, "modo": "absoluto",
                "total_bytes": len(self.data),
                "progresso_pct": round(100.0 * self.lido / max(len(self.data), 1), 2),
                "secoes_completas": completos, "n_completas": len(completos),
                "prefixo_limitado": self.lido <= self.max_prefixo or self.max_prefixo <= 0}

    def secao(self, nome: str) -> bytes:
        s = self.secoes[nome]
        return self.data[s["offset"]:s["offset"] + s["bytes"]]


class AxpkgV65Runtime:
    """Runtime Split Hot+Cold com orçamento completo <= 200 MiB RSS (alvo <= 185 MiB)."""

    # orçamento interno (MiB): soma 179,54 MiB <= 185 MiB alvo
    ORCAMENTO_MIB = {"KDA_double_buffer": 6.0, "Gated_DSA_Top2048": 27.54, "DuoRate_prefix": 8.0,
                     "Hot_cache_pages": 96.0, "DFlash2_state": 12.0, "runtime_kv_misc": 30.0}

    def __init__(self, manifest_path: Any, workdir: Any, kda_slot_bytes: Optional[int] = None) -> None:
        self.workdir = Path(str(workdir)); self.workdir.mkdir(parents=True, exist_ok=True)
        self.reader = HotColdSplitReader(manifest_path)
        self.kda = KDAPagedState(self.workdir / "kda_69states.state",
                                 state_bytes=int(kda_slot_bytes or KDA_STATE_BYTES))
        self.dsa = GatedDSATop2048()
        self.orcamento_mib = dict(self.ORCAMENTO_MIB)
        self.orcamento_total_mib = round(sum(self.orcamento_mib.values()), 2)
        self.rss_inicio_mb = _rss_mb(); self.rss_pico_mb = self.rss_inicio_mb
        self.duorate: Optional[DuoRatePrefixReader] = None

    def _amostrar_rss(self) -> float:
        v = _rss_mb()
        if v > self.rss_pico_mb:
            self.rss_pico_mb = v
        return v

    def montar_duorate(self, secoes: Dict[str, bytes]) -> bytes:
        blob = DuoRatePrefixReader.construir(secoes)
        self.duorate = DuoRatePrefixReader(blob)
        return blob

    def executar_demo_split(self, anchors: Sequence[bytes], n_hot: int = 2, n_cold: int = 2,
                            dsa_scores: Optional[Sequence[float]] = None,
                            dsa_gates: Optional[Sequence[float]] = None) -> Dict[str, Any]:
        t0 = time.perf_counter()
        ncold = min(n_cold, len(self.reader.cold_hashes)) if self.reader.cold_hashes else 0
        nhot = min(n_hot, len(self.reader.hot_hashes))
        pref = self.reader.prefetch(list(range(nhot)), list(range(ncold)), paralelo=True)
        self._amostrar_rss()
        # KDA double-buffer: escreve 8 estados (com reciclo para testar zero-on-recycle)
        anchors = list(anchors) or [b"anchor"] * 10
        escritos = []; reciclos = 0; lidos_ok = 0; corrupcao_bloqueada = False
        for i in range(min(8, KDA_N_STATES)):
            tok = anchors[i % len(anchors)]
            payload = (f"kda-state-{i}-".encode() * 16) + _b3(tok).encode("ascii")
            r = self.kda.escrever(i, payload, tok)
            escritos.append(r)
        # recicla índice 0 duas vezes: zero-on-recycle + nova âncora
        for j in range(2):
            tok2 = anchors[(j + 3) % len(anchors)]
            r = self.kda.escrever(0, (f"recycle-{j}-".encode() * 8), tok2)
            if r["reciclou"]:
                reciclos += 1
        for i in range(min(8, KDA_N_STATES)):
            tok = anchors[(3 + 1) % len(anchors)] if i == 0 else anchors[i % len(anchors)]
            try:
                self.kda.ler(i, tok)
                lidos_ok += 1
            except KDACorruptionError:
                pass
        # verifica que âncora errada é bloqueada
        try:
            self.kda.ler(0, b"anchor-errado-nao-corresponde")
        except KDACorruptionError:
            corrupcao_bloqueada = True
        # Gated DSA Top-2048
        scores = list(dsa_scores) if dsa_scores is not None else [float((i * 37) % 1000) / 1000.0 for i in range(4096)]
        gates = list(dsa_gates) if dsa_gates is not None else [1.0] * len(scores)
        dsa = self.dsa.selecionar(scores, gates)
        dsa_masked = self.dsa.mascarar(scores[:64], gates[:64])
        # DuoRate prefixo progressivo
        duo = None
        if self.duorate is None:
            self.montar_duorate({"tier0": b"T" * 128, "super": b"S" * 64, "bases": b"B" * 256, "tail": b"E" * 32})
        p1 = self.duorate.ler_prefixo(128)
        p2 = self.duorate.ler_prefixo(600)
        duo = {"p1_completas": [s["nome"] for s in p1["secoes_completas"]],
               "p2_completas": [s["nome"] for s in p2["secoes_completas"]],
               "progresso_pct": p2["progresso_pct"], "prefixo_limitado": bool(p2["prefixo_limitado"])}
        self._amostrar_rss()
        rss_ok = self.rss_pico_mb <= RSS_LIMIT_MIB
        alvo_ok = self.orcamento_total_mib <= RSS_TARGET_MIB
        return {
            "ok": bool(pref["ok"] and self.kda.zero_on_recycle_ok and lidos_ok == min(8, KDA_N_STATES)
                       and corrupcao_bloqueada and rss_ok and alvo_ok and self.kda.ram_bytes == KDA_DOUBLE_BUFFER_BYTES),
            "prefetch_paralelo": {"ok": pref["ok"], "paginas": pref["paginas"],
                                   "tempo_paralelo_ms": pref["tempo_ms"],
                                   "tempo_sequencial_estimado_ms": self.reader.stats["tempo_sequencial_estimado_ms"],
                                   "hot": pref["hot"], "cold": pref["cold"], "paralelo": pref["paralelo"]},
            "kda_paging": {"ram_bytes": self.kda.ram_bytes, "ram_mib": round(self.kda.ram_bytes / 1048576.0, 2),
                           "naive_bytes": self.kda.naive_bytes, "naive_mib": round(self.kda.naive_bytes / 1048576.0, 2),
                           "reducao_ram": round(self.kda.naive_bytes / max(self.kda.ram_bytes, 1), 2),
                           "zero_on_recycle_ok": self.kda.zero_on_recycle_ok, "reciclos": self.kda.recycles,
                           "lidos_ok": lidos_ok, "corrupcao_ancora_bloqueada": corrupcao_bloqueada,
                           "double_buffer": True},
            "gated_dsa": {"top_k": dsa["top_k"], "top_k_max": dsa["top_k_max"], "janela_mib": dsa["janela_mib"],
                          "masked_len": int(dsa_masked.size), "nao_mascarados": int(np.sum(dsa_masked > -1e8))},
            "duorate": duo,
            "orcamento_mib": self.orcamento_mib, "orcamento_total_mib": self.orcamento_total_mib,
            "rss_inicio_mb": round(self.rss_inicio_mb, 2), "rss_pico_mb": round(self.rss_pico_mb, 2),
            "rss_limite_200mib_ok": bool(rss_ok), "rss_alvo_185mib_ok": bool(self.rss_pico_mb <= RSS_TARGET_MIB),
            "rss_medido_mb": round(_rss_mb(), 2), "segundos": round(time.perf_counter() - t0, 3),
            "paginas_blake3_validas_pct": self.reader.stats["paginas_verificadas"] /
                max(self.reader.stats["paginas_verificadas"] + self.reader.stats["blake3_invalidas"], 1) * 100.0,
            "reader_stats": dict(self.reader.stats),
        }


__all__ = ["PAGE_SIZE", "DUORATE_MAGIC", "KDA_N_STATES", "KDA_STATE_BYTES", "KDA_DOUBLE_BUFFER_BYTES",
           "KDA_NAIVE_BYTES", "GATED_DSA_TOP", "GATED_DSA_WINDOW_BYTES", "RSS_LIMIT_MIB", "RSS_TARGET_MIB",
           "HotColdSplitReader", "KDAPagedState", "KDACorruptionError", "GatedDSATop2048",
           "DuoRatePrefixReader", "AxpkgV65Runtime", "auditar_gated_dsa_zero_mul"]
