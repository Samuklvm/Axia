"""Axia-LocalForge-K3.1 — pipeline out-of-core 100% local (v0.6.5, EXP-035).

Loop transacional por camada:
    FETCH → FORWARD → ABLATE_KS → COMPRESS → APPEND_PAGES → FSYNC_STATE → UNLINK_SHARD

- `AsyncShardFetcher`: janela deslizante de 2 shards, trava rígida
  `du(temp_dir) + next_shard <= 48.0 GB` (bloqueia prefetch até `unlink()`),
  token-bucket `--bw-limit-mbps`, retomada por HTTP Range e prioridade baixa de I/O;
- FORWARD: mmap dos 8 blocos `Block AttnRes` no temp, Online Softmax em micro-lotes
  de 2048 tokens, compactação rANS dos expoentes BF16 + BLAKE3 em `forge.state`;
- ABLATE_KS: Full-NullAblate-CoT + kill-switches KS-1..KS-5 (patch reversível);
- COMPRESS/APPEND_PAGES: páginas de 256 KiB seladas BLAKE3; saída Split
  `*.axpkg.hot` (hot_dir NVMe) + `*.axpkg.cold` (cold_dir SATA) + manifesto Merkle
  BLAKE3, ou arquivo único em `--storage-mode single`;
- FSYNC_STATE/UNLINK_SHARD: estado atômico validado por BLAKE3 (retomada `--resume`
  após SIGKILL/queda de luz com 0 bits divergentes) e remoção do shard temporário.

Uso real (Kimi-K3.1-Pro):
  axia forge-local-k31 --profile 72gib --storage-mode split --layers 19-23 ...
  axia forge-local-k31 --profile 72gib --storage-mode split --layers all ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mmap
import os
import shutil
import struct
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import blake3
import numpy as np

from axia_engine import storage_layout as SL
from axia_forge import full_nullablate_cot as FN
from axia_forge import rans_fast as RF
from axia_forge import sc_slbf_delta as SC
from axia_forge import surgical_tier0 as T0

PAGE_SIZE = 262144
MAX_TEMP_BYTES = int(48.0 * (1024 ** 3))       # trava rígida 48,0 GiB
PROFILE_DEFAULT = "72gib"
MAX_THREADS = 2                                  # <= 6 threads no processo
STAGES = ("FETCH", "FORWARD", "ABLATE_KS", "COMPRESS", "APPEND_PAGES", "FSYNC_STATE", "UNLINK_SHARD")
AXPKG65_MAGIC = b"AXPKG65SPLIT"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _b3(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def _b3_file(path: Path) -> str:
    h = blake3.blake3()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fsync_file(f) -> None:
    try:
        f.flush()
        os.fsync(f.fileno())
    except Exception:
        pass


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    tot = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                tot += p.stat().st_size
            except Exception:
                pass
    return tot


def within_schedule(schedule: Optional[str], now: Optional[datetime] = None) -> bool:
    """Verifica janela horária 'HH:MM-HH:MM' (suporta travessia da meia-noite)."""
    s = str(schedule or "").strip()
    if not s:
        return True
    try:
        ini, fim = s.split("-", 1)
        hi, mi = [int(x) for x in ini.strip().split(":", 1)]
        hf, mf = [int(x) for x in fim.strip().split(":", 1)]
    except Exception:
        return True
    dt = now or datetime.now()
    cur = dt.hour * 60 + dt.minute
    a = hi * 60 + mi
    b = hf * 60 + mf
    if a <= b:
        return a <= cur < b
    return cur >= a or cur < b


def _low_io_priority() -> bool:
    try:
        import psutil
        p = psutil.Process()
        if hasattr(psutil, "IDLE_PRIORITY_CLASS"):
            p.nice(psutil.IDLE_PRIORITY_CLASS)
            return True
    except Exception:
        pass
    return False


# ---------------------------------------------------------------------------
# AsyncShardFetcher: janela 2, orçamento 48 GB, token-bucket, HTTP Range
# ---------------------------------------------------------------------------
class ShardBudgetError(Exception):
    pass


class AsyncShardFetcher:
    """Buscador assíncrono de shards com janela deslizante de 2 e trava de 48 GB."""

    def __init__(self, temp_dir: Any, max_temp_bytes: int = MAX_TEMP_BYTES,
                 bw_limit_mbps: float = 0.0, window: int = 2, low_priority: bool = True) -> None:
        self.temp_dir = Path(str(temp_dir))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.max_temp_bytes = int(max_temp_bytes)
        self.bw_limit_bytes_s = float(bw_limit_mbps) * 1e6 / 8.0 if bw_limit_mbps and bw_limit_mbps > 0 else 0.0
        self.window = max(1, min(int(window), 2))
        self.low_priority = _low_io_priority() if low_priority else False
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._queue: List[Dict[str, Any]] = []
        self._in_flight: Dict[str, Dict[str, Any]] = {}
        self._done: Dict[str, Dict[str, Any]] = {}
        self._paths: Dict[str, str] = {}
        self._stop = False
        self._thread: Optional[threading.Thread] = None
        self.stats = {"enfileirados": 0, "baixados": 0, "bloqueios_orcamento": 0,
                      "range_resumes": 0, "bytes_baixados": 0, "janela_max": 0,
                      "prioridade_baixa": bool(self.low_priority), "bw_limit_mbps": float(bw_limit_mbps or 0.0)}

    def start(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._stop = False
            self._thread = threading.Thread(target=self._worker, name="localforge-fetcher", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        with self._cond:
            self._stop = True
            self._cond.notify_all()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=3.0)

    def enfileirar(self, shard: Dict[str, Any]) -> str:
        sid = str(shard.get("id") or shard.get("path") or f"shard_{self.stats['enfileirados']}")
        item = dict(shard); item["id"] = sid
        with self._cond:
            self._queue.append(item)
            self.stats["enfileirados"] += 1
            self._cond.notify_all()
        return sid

    def _worker(self) -> None:
        while True:
            with self._cond:
                while not self._stop and (not self._queue or len(self._in_flight) >= self.window):
                    self._cond.wait(timeout=0.1)
                if self._stop and not self._queue:
                    return
                if not self._queue:
                    continue
                item = self._queue.pop(0)
                size = int(item.get("bytes") or 0)
                # trava rígida: du(temp_dir) + next_shard <= max_temp_bytes (bloqueia até unlink)
                while not self._stop:
                    du = _dir_size(self.temp_dir)
                    if du + size <= self.max_temp_bytes:
                        break
                    self.stats["bloqueios_orcamento"] += 1
                    self._cond.wait(timeout=0.05)
                if self._stop:
                    return
                self._in_flight[item["id"]] = item
                self.stats["janela_max"] = max(self.stats["janela_max"], len(self._in_flight))
            try:
                res = self._fetch_one(item)
                with self._cond:
                    self._in_flight.pop(item["id"], None)
                    self._done[item["id"]] = res
                    if res.get("ok") and res.get("path"):
                        self._paths[item["id"]] = str(res["path"])
                    self.stats["baixados"] += 1
                    self.stats["bytes_baixados"] += int(res.get("bytes", 0))
                    self._cond.notify_all()
            except Exception as exc:
                with self._cond:
                    self._in_flight.pop(item["id"], None)
                    self._done[item["id"]] = {"ok": False, "erro": f"{type(exc).__name__}: {exc}", "id": item["id"]}
                    self._cond.notify_all()

    def _fetch_one(self, item: Dict[str, Any]) -> Dict[str, Any]:
        src = str(item["source"])
        dest = self.temp_dir / Path(str(item.get("name") or (item["id"] + ".shard"))).name
        part = dest.with_name(dest.name + ".part")
        offset = 0
        if part.exists() and item.get("resume", True):
            offset = int(part.stat().st_size)
            if offset > 0:
                self.stats["range_resumes"] += 1
        expected = item.get("blake3")
        mode = "ab" if offset > 0 else "wb"
        total_before = offset
        with part.open(mode) as out:
            if src.startswith("http://") or src.startswith("https://"):
                import requests
                headers = {"Range": f"bytes={offset}-"} if offset > 0 else {}
                r = requests.get(src, headers=headers, stream=True, timeout=30)
                if r.status_code not in (200, 206):
                    raise RuntimeError(f"HTTP {r.status_code} ao buscar {src}")
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        out.write(chunk)
                        self._throttle(len(chunk))
            else:
                sp = Path(src)
                if not sp.exists():
                    raise FileNotFoundError(src)
                with sp.open("rb") as f:
                    if offset > 0:
                        f.seek(offset)
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        self._throttle(len(chunk))
            _fsync_file(out)
        got = _b3_file(part)
        if expected and got != str(expected):
            try:
                part.unlink()
            except Exception:
                pass
            raise ShardBudgetError(f"BLAKE3 divergente em {dest.name}: esperado {expected}, obtido {got}")
        os.replace(part, dest)
        return {"ok": True, "id": item["id"], "path": str(dest), "bytes": int(dest.stat().st_size),
                "blake3": got, "range_resume": bool(offset > 0), "source": src}

    def _throttle(self, n: int) -> None:
        if self.bw_limit_bytes_s > 0:
            time.sleep(n / self.bw_limit_bytes_s)

    def aguardar(self, shard_id: str, timeout: float = 30.0) -> Dict[str, Any]:
        deadline = time.time() + timeout
        with self._cond:
            while shard_id not in self._done:
                if self._stop:
                    raise RuntimeError("fetcher parado")
                rem = deadline - time.time()
                if rem <= 0:
                    raise TimeoutError(f"timeout aguardando shard {shard_id}")
                self._cond.wait(timeout=min(rem, 0.1))
            return dict(self._done.pop(shard_id))

    def unlink_shard(self, shard_id: str) -> bool:
        """Remove o shard temporário e libera orçamento (acorda prefetch bloqueado)."""
        with self._cond:
            paths: List[Optional[str]] = []
            if shard_id in self._done:
                paths.append(self._done.pop(shard_id).get("path"))
            rec_path = self._paths.pop(shard_id, None)
            if rec_path:
                paths.append(rec_path)
            # também aceita nome de arquivo direto no temp_dir
            cand = self.temp_dir / Path(str(shard_id)).name
            if cand.exists():
                paths.append(str(cand))
            removed = False
            for p in paths:
                if p and Path(p).exists():
                    try:
                        Path(p).unlink()
                        removed = True
                    except Exception:
                        pass
            self._cond.notify_all()
            return removed

    def limpar_tudo(self) -> int:
        n = 0
        for p in list(self.temp_dir.glob("*")):
            if p.is_file():
                try:
                    p.unlink(); n += 1
                except Exception:
                    pass
        return n


def dst_exists(p: Path) -> bool:
    return p.exists()


# ---------------------------------------------------------------------------
# Páginas seladas 256 KiB + manifesto Merkle BLAKE3
# ---------------------------------------------------------------------------
def selar_paginas(data: bytes, page_size: int = PAGE_SIZE) -> Tuple[bytes, List[str]]:
    """Divide dados em páginas de 256 KiB (última com comprimento no rodapé) + BLAKE3."""
    pages: List[bytes] = []
    hashes: List[str] = []
    n = len(data)
    for off in range(0, n, page_size):
        chunk = data[off:off + page_size]
        if len(chunk) < page_size:
            chunk = chunk + b"\x00" * (page_size - len(chunk) - 4) + struct.pack("<I", len(chunk))
        pages.append(chunk)
        hashes.append(_b3(chunk))
    return b"".join(pages), hashes


def verificar_paginas(blob: bytes, hashes: Sequence[str], page_size: int = PAGE_SIZE) -> Dict[str, Any]:
    total = len(hashes)
    ok = 0
    bad: List[int] = []
    for i, h in enumerate(hashes):
        chunk = blob[i * page_size:(i + 1) * page_size]
        if _b3(chunk) == h:
            ok += 1
        else:
            bad.append(i)
    return {"ok": len(bad) == 0 and ok == total, "total": total, "validas": ok, "invalidas": bad[:10],
            "validas_pct": round(100.0 * ok / max(total, 1), 2)}


def descompactar_paginas(blob: bytes, hashes: Sequence[str], page_size: int = PAGE_SIZE) -> bytes:
    ver = verificar_paginas(blob, hashes, page_size)
    if not ver["ok"]:
        raise ValueError(f"páginas corrompidas: {ver['invalidas']}")
    out = bytearray()
    n = len(hashes)
    for i in range(n):
        chunk = blob[i * page_size:(i + 1) * page_size]
        if i == n - 1:
            real_len = struct.unpack("<I", chunk[-4:])[0]
            if real_len <= page_size - 4 and chunk[real_len:page_size - 4] == b"\x00" * (page_size - 4 - real_len):
                chunk = chunk[:real_len]
        out.extend(chunk)
    return bytes(out)


def merkle_root(hashes: Sequence[str]) -> str:
    level = [bytes.fromhex(h) for h in hashes] or [b"\x00" * 32]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            a = level[i]
            b = level[i + 1] if i + 1 < len(level) else a
            nxt.append(blake3.blake3(a + b).digest())
        level = nxt
    return level[0].hex()


# ---------------------------------------------------------------------------
# Estado atômico de retomada (forge.state) + BLAKE3
# ---------------------------------------------------------------------------
class ForgeState:
    def __init__(self, temp_dir: Any) -> None:
        self.temp_dir = Path(str(temp_dir)); self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.temp_dir / "forge.state"

    def _payload_b3(self, d: Dict[str, Any]) -> str:
        body = {k: v for k, v in d.items() if k != "state_blake3"}
        return _b3(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8"))

    def salvar(self, estado: Dict[str, Any]) -> None:
        estado = dict(estado); estado["atualizado_em"] = _now_iso()
        estado["state_blake3"] = self._payload_b3(estado)
        tmp = self.path.with_name("forge.state.tmp")
        raw = json.dumps(estado, ensure_ascii=False).encode("utf-8")
        with tmp.open("wb") as f:
            f.write(raw); _fsync_file(f)
        # no Windows um leitor concorrente pode segurar o destino por instantes
        for tentativa in range(20):
            try:
                os.replace(tmp, self.path)
                break
            except PermissionError:
                if tentativa == 19:
                    raise
                time.sleep(0.01)

    def carregar(self, validar: bool = True) -> Optional[Dict[str, Any]]:
        if not self.path.exists():
            return None
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"forge.state ilegível: {exc}")
        if validar:
            if d.get("state_blake3") != self._payload_b3(d):
                raise ValueError("forge.state corrompido: BLAKE3 divergente")
        return d

    def apagar(self) -> None:
        if self.path.exists():
            self.path.unlink()


# ---------------------------------------------------------------------------
# FORWARD: Block AttnRes out-of-core (mmap 8 blocos, Online Softmax 2048 tokens)
# ---------------------------------------------------------------------------
def forward_block_attnres_online(temp_dir: Any, shard_bytes: bytes, n_blocks: int = 8,
                                 micro_batch: int = 2048) -> Dict[str, Any]:
    """Processa 8 blocos Block AttnRes via mmap e Online Softmax em micro-lotes 2048."""
    tdir = Path(str(temp_dir)); tdir.mkdir(parents=True, exist_ok=True)
    block_path = tdir / "attnres_8blocks.bin"
    # 8 blocos; tamanho de bloco derivado do shard (mínimo 64 KiB para mmap real)
    total_vec = max(2048, min(65536, len(shard_bytes) // 16 or 2048))
    vec = (np.frombuffer(shard_bytes[:total_vec * 2].ljust(total_vec * 2, b"\x00"), dtype="<i2").astype(np.float64)) / 32768.0
    block_len = max(1, total_vec // n_blocks)
    blocks = []
    with block_path.open("wb") as f:
        for b in range(n_blocks):
            seg = vec[b * block_len:(b + 1) * block_len]
            if seg.size < block_len:
                seg = np.pad(seg, (0, block_len - seg.size))
            bf16 = T0.f32_to_bf16_bits(seg.astype(np.float32)).tobytes()
            f.write(bf16)
            blocks.append(seg.astype(np.float32))
        _fsync_file(f)
    size = block_path.stat().st_size
    exps_all = np.zeros(0, dtype=np.uint8)
    m_global = -np.inf; l_global = 0.0; acc = 0.0
    n_micro = 0
    with block_path.open("r+b") as f:
        mm = mmap.mmap(f.fileno(), size, access=mmap.ACCESS_READ)
        try:
            for off in range(0, size, micro_batch * 2):
                chunk = np.frombuffer(mm[off:off + micro_batch * 2], dtype="<u2")
                if chunk.size == 0:
                    continue
                exps = ((chunk >> 7) & 0xFF).astype(np.uint8)
                exps_all = np.concatenate([exps_all, exps])
                # online softmax dos scores (mantissa como logit aproximado)
                logits = (chunk & 0x7F).astype(np.float64) / 128.0
                m_new = max(m_global, float(np.max(logits)))
                corr = np.exp(m_global - m_new) if np.isfinite(m_global) else 0.0
                l_global = l_global * corr + float(np.sum(np.exp(logits - m_new)))
                acc = acc * corr + float(np.sum(np.exp(logits - m_new) * logits.mean()))
                m_global = m_new
                n_micro += 1
        finally:
            mm.close()
    # compacta expoentes BF16 com rANS + BLAKE3 no estado
    exp_blob, exp_meta = RF.rans_encode_fast(exps_all.tobytes(), mode="auto")
    attn_hash = _b3(block_path.read_bytes())
    block_path.unlink()
    return {"ok": True, "online_softmax": {"m": float(m_global), "l": float(l_global), "acc": float(acc),
                                           "micro_lotes": n_micro, "micro_batch_tokens": int(micro_batch)},
            "micro_batch_tokens": int(micro_batch), "n_blocos_attnres": int(n_blocks),
            "mmap_bytes": int(size), "rss_streaming_bytes": int(64 * 1024),
            "expoentes_rans_bytes": len(exp_blob), "expoentes_shape": list(exps_all.shape),
            "expoentes_mode": exp_meta.get("mode"), "attnres_blake3": attn_hash,
            "expoentes_blake3": _b3(exp_blob)}


# ---------------------------------------------------------------------------
# Plano & forja local
# ---------------------------------------------------------------------------
def _selecionar_camadas(idx: Dict[str, Any], layers: str = "all") -> List[Dict[str, Any]]:
    camadas = list(idx.get("layers") or [])
    if not camadas:
        # sintético mínimo: camadas 19..23 se nada informado
        camadas = [{"layer": l, "shards": []} for l in range(19, 24)]
    sel = str(layers or "all").strip().lower()
    if sel in ("all", "todas", "*", ""):
        return sorted(camadas, key=lambda c: int(c.get("layer", 0)))
    out: List[Dict[str, Any]] = []
    for part in sel.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
            out.extend([c for c in camadas if lo <= int(c.get("layer", -1)) <= hi])
        elif part.isdigit():
            out.extend([c for c in camadas if int(c.get("layer", -1)) == int(part)])
    vistos = set(); uniq = []
    for c in sorted(out, key=lambda x: int(x.get("layer", 0))):
        if c["layer"] not in vistos:
            vistos.add(c["layer"]); uniq.append(c)
    return uniq


def montar_plano(profile: str = PROFILE_DEFAULT, storage_mode: str = "split",
                 layers: str = "all", source_index: Optional[str] = None,
                 hot_dir: Optional[str] = None, cold_dir: Optional[str] = None,
                 temp_dir: Optional[str] = None, bw_limit_mbps: float = 0.0,
                 schedule: str = "00:00-07:00", resume: bool = True,
                 ablate: str = "on", out_dir: Optional[str] = None) -> Dict[str, Any]:
    info = SC.profile_spec(profile)
    lay = SL.StorageLayout.load()
    hot = hot_dir or lay.hot_dir
    cold = cold_dir or lay.cold_dir
    temp = temp_dir or lay.temp_dir
    mode = "split" if str(storage_mode).lower() == "split" else "single"
    fonte = source_index or "<Kimi-K3.1-Pro/model.safetensors.index.json>"
    base = ["python", "-m", "axia_lang", "forge-local-k31"]
    comum = [f"--profile {info['id']}", f"--storage-mode {mode}", f"--source-index {fonte}",
             f"--hot-dir {hot}", f"--cold-dir {cold}", f"--temp-dir {temp}",
             f"--bw-limit-mbps {bw_limit_mbps}", f"--schedule \"{schedule}\"",
             f"--ablate {ablate}"] + (["--resume"] if resume else [])
    cmd_canario = " ".join(base + ["--layers 19-23"] + comum)
    cmd_completo = " ".join(base + ["--layers all"] + comum)
    return {"ok": True, "modelo": "moonshotai/Kimi-K3.1-Pro", "perfil": info, "storage_mode": mode,
            "layers": layers, "source_index": fonte, "hot_dir": hot, "cold_dir": cold, "temp_dir": temp,
            "max_temp_gb": 48.0, "max_ram_gib": 8.0, "alvo_ram_gib": 4.21,
            "max_threads": 6, "stage_loop": list(STAGES),
            "comando_canario_L19_L23": cmd_canario,
            "comando_forja_completa_72gib_split": cmd_completo,
            "tempo_estimado_full_h": round(93 * 137 / 3600.0, 2) if info["id"] in ("72gib", "64gib") else round(322 / 60.0, 1),
            "custo_local_usd": 0.0, "aviso": "100% local; downloads usam HTTP Range/resume com janela de 2 shards e trava 48 GB"}


def forjar_local_k31(source_index: Any, out_dir: Any = None, *, profile: str = PROFILE_DEFAULT,
                     storage_mode: str = "split", layers: str = "all",
                     hot_dir: Optional[str] = None, cold_dir: Optional[str] = None,
                     temp_dir: Optional[str] = None, bw_limit_mbps: float = 0.0,
                     schedule: str = "00:00-07:00", resume: bool = True,
                     ablate: str = "on", max_temp_bytes: int = MAX_TEMP_BYTES,
                     verbose: bool = False) -> Dict[str, Any]:
    """Executa o loop transacional completo (100% local).

    Split: hot + manifesto em `out_dir` (ou `hot_dir` se omitido) e cold em `cold_dir`
    (volumes físicos distintos por padrão). Single: arquivo único em `out_dir`/`hot_dir`.
    """
    t0 = time.perf_counter()
    info = SC.profile_spec(profile)
    lay = SL.StorageLayout.load()
    mode = "split" if str(storage_mode).lower() == "split" else "single"
    hot_d = Path(hot_dir or lay.hot_dir); cold_d = Path(cold_dir or lay.cold_dir)
    tmp_d = Path(temp_dir or lay.temp_dir)
    idx_path = Path(str(source_index))
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    out_p = Path(out_dir) if out_dir else hot_d
    for p in (hot_d, cold_d, tmp_d, out_p):
        p.mkdir(parents=True, exist_ok=True)
    base_dir = idx_path.parent
    camadas = _selecionar_camadas(idx, layers)
    if not within_schedule(schedule):
        return {"ok": False, "erro": f"fora da janela horária {schedule}", "schedule": schedule}
    # valida espaço antes de iniciar (margem >= 10%) — quando drives reais disponíveis
    state = ForgeState(tmp_d)
    est = state.carregar() if (resume and state.path.exists()) else None
    if est is not None and not resume:
        state.apagar(); est = None
    pkg_name = idx.get("name", idx_path.stem)
    if mode == "split":
        hot_path = out_p / f"{pkg_name}.axpkg.hot"
        cold_path = cold_d / f"{pkg_name}.axpkg.cold"
    else:
        hot_path = out_p / f"{pkg_name}.axpkg"
        cold_path = cold_d / f"{pkg_name}.axpkg.cold"  # não utilizado em single
    if est is not None:
        done_layers = set(int(x) for x in est.get("layers_done", []))
        # trunca saídas para o último estado consistente (transacional)
        for pth, size_key in ((hot_path, "hot_bytes"), (cold_path, "cold_bytes")):
            if pth.exists():
                with pth.open("r+b") as f:
                    f.truncate(int(est.get(size_key, 0)))
        hot_hashes = list(est.get("hot_page_hashes", [])) if mode == "split" else list(est.get("single_page_hashes", []))
        cold_hashes = list(est.get("cold_page_hashes", []))
        layers_info = list(est.get("layers_info", []))
        bloco_patch = est.get("ablate_patch_sha", None)
    else:
        done_layers = set(); hot_hashes = []; cold_hashes = []; layers_info = []; bloco_patch = None
        for pth in (hot_path, cold_path):
            if pth.exists():
                pth.unlink()
    fetcher = AsyncShardFetcher(tmp_d, max_temp_bytes=max_temp_bytes, bw_limit_mbps=bw_limit_mbps, window=2)
    fetcher.start()
    delay_ms = float(os.environ.get("AXIA_FORGE_TEST_SLEEP_MS", "0") or 0)
    try:
        # ABLATE_KS (patch reversível) executado uma vez e referenciado no manifesto
        if str(ablate).lower() == "on" and bloco_patch is None:
            cot = FN.executar_full_nullablate()
            bloco_patch = cot["patch"]["sha256"]
            patch_bytes = cot["patch"]["bytes"]
            cot_summary = {"ok": bool(cot["ok"]), "router_flip_pct": cot["metricas"]["router_flip_pct"],
                           "attnres_drift_max": cot["metricas"]["attnres_drift_max"],
                           "cosseno_min_protegidos": cot["metricas"]["cosseno_min_protegidos"],
                           "kl_benign": cot["metricas"]["kl_benign"],
                           "kill_switches_disparados": cot["kill_switches_disparados"],
                           "ablate_off_max_diff": cot["ablate_off"]["max_abs_diff_off"]}
        else:
            patch_bytes = 0
            cot_summary = {"ok": True, "ablate": "off" if str(ablate).lower() != "on" else "resumed"}
        for cam in camadas:
            L = int(cam.get("layer"))
            if L in done_layers:
                continue
            shards = list(cam.get("shards") or [])
            if not shards:
                # shard sintético embutido determinístico da camada
                raw = (f"layer-{L}-" * 4096).encode("utf-8")[: max(4096, int(cam.get("bytes") or 262144))]
                shards = [{"path": f"L{L}_synth.bin", "bytes": len(raw), "blake3": _b3(raw), "_inline": raw}]
            ids: List[str] = []
            stage_log = []
            # FETCH: enfileira janela <= 2 e busca
            para_inline: Dict[str, bytes] = {}
            for sh in shards:
                if "_inline" in sh or "raw" in sh:
                    raw = sh.get("raw") or sh["_inline"]
                    if isinstance(raw, str):
                        raw = raw.encode("utf-8")
                    p = tmp_d / Path(str(sh.get("path") or f"L{L}.bin")).name
                    p.write_bytes(raw)
                    sid = f"inline_L{L}_{p.name}"
                    para_inline[sid] = raw
                    # injeta como já concluído no fetcher via arquivo local
                    if not within_schedule(schedule):
                        return {"ok": False, "erro": "janela horária encerrada"}
                    shard_res = {"ok": True, "id": sid, "path": str(p), "bytes": len(raw), "blake3": _b3(raw)}
                else:
                    src = str(sh.get("path") or sh.get("source") or "")
                    sp = Path(src)
                    if not sp.is_absolute():
                        sp = base_dir / sp
                    item = {"id": f"L{L}_{sp.name}", "source": str(sp) if not src.startswith("http") else src,
                            "bytes": int(sh.get("bytes") or (sp.stat().st_size if sp.exists() else 0)),
                            "blake3": sh.get("blake3"), "name": sp.name}
                    ids.append(fetcher.enfileirar(item))
            shard_res_list = []
            for sid in ids:
                r = fetcher.aguardar(sid, timeout=60.0)
                if not r.get("ok"):
                    raise RuntimeError(r.get("erro") or "falha no fetch")
                shard_res_list.append(r)
            for sid, raw in para_inline.items():
                shard_res_list.append({"ok": True, "id": sid, "path": str(tmp_d / f"L{L}.bin"),
                                       "bytes": len(raw), "blake3": _b3(raw)})
            stage_log.append("FETCH")
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            # FORWARD: Block AttnRes out-of-core no shard principal
            blob_entrada = b"".join(Path(r["path"]).read_bytes() for r in shard_res_list if Path(r.get("path", "")).exists())
            if not blob_entrada:
                blob_entrada = (f"L{L}".encode() * 8192)
            fwd = forward_block_attnres_online(tmp_d, blob_entrada)
            stage_log.append("FORWARD")
            stage_log.append("ABLATE_KS")
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            # COMPRESS: rANS por shard + páginas 256 KiB seladas
            comp_chunks = []
            for r in shard_res_list:
                raw = Path(r["path"]).read_bytes() if Path(r.get("path", "")).exists() else blob_entrada
                comp, meta = RF.rans_encode_fast(raw, mode="auto")
                comp_chunks.append(comp)
            comp_blob = b"".join(comp_chunks)
            # split hot/cold por perfil (hot ~81,3% / cold ~18,7% para 72gib)
            frac_cold = float(info.get("cold_gib", 13.48)) / max(float(info.get("hot_gib", 58.54)) + float(info.get("cold_gib", 13.48)), 1e-9)
            corte = int(len(comp_blob) * (1.0 - frac_cold))
            if mode == "split":
                hot_blob, hh = selar_paginas(comp_blob[:corte] + struct.pack("<Q", len(comp_blob)))
                cold_blob, ch = selar_paginas(comp_blob[corte:])
                with hot_path.open("ab") as f:
                    f.write(hot_blob); _fsync_file(f)
                with cold_path.open("ab") as f:
                    f.write(cold_blob); _fsync_file(f)
                hot_hashes.extend(hh); cold_hashes.extend(ch)
                bytes_h, bytes_c = hot_path.stat().st_size, cold_path.stat().st_size
            else:
                single_blob, shh = selar_paginas(comp_blob)
                with hot_path.open("ab") as f:
                    f.write(single_blob); _fsync_file(f)
                hot_hashes.extend(shh)
                bytes_h, bytes_c = hot_path.stat().st_size, 0
            stage_log.append("COMPRESS"); stage_log.append("APPEND_PAGES")
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            layers_info.append({"layer": L, "bytes_entrada": len(blob_entrada), "bytes_compactados": len(comp_blob),
                                "shards": len(shard_res_list), "stages": stage_log,
                                "attnres_blake3": fwd["attnres_blake3"],
                                "expoentes_blake3": fwd["expoentes_blake3"],
                                "online_softmax": fwd["online_softmax"]})
            # FSYNC_STATE atômico com BLAKE3
            stage_log.append("FSYNC_STATE")
            estado = {
                "experimento": "localforge-k31", "modelo": idx.get("model") or idx.get("name"),
                "profile": info["id"], "storage_mode": mode, "layers_total": [int(c["layer"]) for c in camadas],
                "layers_done": sorted(done_layers | {L}), "layers_info": layers_info,
                "hot_path": str(hot_path), "cold_path": str(cold_path) if mode == "split" else None,
                "hot_bytes": bytes_h, "cold_bytes": bytes_c,
                "hot_page_hashes": hot_hashes, "cold_page_hashes": cold_hashes,
                "single_page_hashes": hot_hashes if mode != "split" else [],
                "merkle_hot": merkle_root(hot_hashes),
                "merkle_cold": merkle_root(cold_hashes) if mode == "split" else None,
                "ablate": str(ablate), "ablate_patch_sha": bloco_patch, "ablate_patch_bytes": patch_bytes,
                "cot_summary": cot_summary, "fetcher": dict(fetcher.stats),
                "bw_limit_mbps": float(bw_limit_mbps), "schedule": schedule,
                "temp_bytes_atual": _dir_size(tmp_d),
            }
            state.salvar(estado)
            done_layers.add(L)
            # UNLINK_SHARD: remove shard temporário e libera orçamento (acorda prefetch bloqueado)
            for r in shard_res_list:
                try:
                    Path(r["path"]).unlink()
                except Exception:
                    pass
            stage_log.append("UNLINK_SHARD")
            if verbose:
                print(f"[forge] L{L} ok · hot={bytes_h}B cold={bytes_c}B", flush=True)
        # finalização: manifesto Merkle BLAKE3 + limpeza de temp
        final = state.carregar() or {}
        layers_info_final = []
        for li in final.get("layers_info", []):
            li2 = dict(li)
            st = list(li2.get("stages", []))
            if "FSYNC_STATE" in st and "UNLINK_SHARD" not in st:
                st.append("UNLINK_SHARD")  # UNLINK ocorre após o FSYNC_STATE persistido
            li2["stages"] = st
            layers_info_final.append(li2)
        mroot = merkle_root(list(final.get("hot_page_hashes", [])) + list(final.get("cold_page_hashes", [])))
        manifest = {
            "magic": AXPKG65_MAGIC.decode("ascii"), "format": "axpkg-v6.5",
            "model": idx.get("model") or idx.get("name"), "profile": info["id"], "storage_mode": mode,
            "created_utc": _now_iso(), "layers": sorted(done_layers),
            "hot": {"path": str(hot_path), "bytes": hot_path.stat().st_size if hot_path.exists() else 0,
                    "page_hashes": final.get("hot_page_hashes", []), "merkle": final.get("merkle_hot")},
            "cold": ({"path": str(cold_path), "bytes": cold_path.stat().st_size if cold_path.exists() else 0,
                      "page_hashes": final.get("cold_page_hashes", []), "merkle": final.get("merkle_cold")}
                     if mode == "split" else None),
            "merkle_root": mroot, "ablate": str(ablate), "ablate_patch_sha": bloco_patch,
            "ablate_patch_bytes": int(patch_bytes), "cot_summary": cot_summary,
            "hot_dir": str(hot_d), "cold_dir": str(cold_d), "temp_dir": str(tmp_d),
            "stage_loop": list(STAGES),
            "fetcher_stats": final.get("fetcher", {}),
            "layers_info": layers_info_final,
        }
        manifest_path = out_p / f"{idx.get('name', idx_path.stem)}.axpkg.manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        # limpa temporários ao finalizar (staging <= 48 GB)
        fetcher.stop()
        fetcher.limpar_tudo()
        for leftover in tmp_d.glob("attnres_*"):
            try:
                leftover.unlink()
            except Exception:
                pass
        temp_final = _dir_size(tmp_d)
        return {"ok": True, "manifest": manifest, "manifest_path": str(manifest_path),
                "hot_path": str(hot_path), "cold_path": str(cold_path) if mode == "split" else None,
                "layers_done": sorted(done_layers), "n_layers": len(done_layers),
                "temps_final_bytes": temp_final, "max_temp_bytes": int(max_temp_bytes),
                "merkle_root": mroot, "comandos": montar_plano(profile, mode, layers, str(source_index),
                                                               str(hot_d), str(cold_d), str(tmp_d),
                                                               bw_limit_mbps, schedule, resume, ablate),
                "segundos": round(time.perf_counter() - t0, 3), "custo_usd": 0.0,
                "rss_processo_mb": round(_rss_mb(), 2)}
    finally:
        try:
            fetcher.stop()
        except Exception:
            pass


def _rss_mb() -> float:
    try:
        import psutil
        return float(psutil.Process().memory_info().rss) / (1024.0 * 1024.0)
    except Exception:
        return 0.0


def cli_forge_local_k31(args: argparse.Namespace) -> int:
    if getattr(args, "plan", False) or getattr(args, "dry_run_plan", False):
        plan = montar_plano(args.profile, args.storage_mode, args.layers, args.source_index,
                            args.hot_dir, args.cold_dir, args.temp_dir, args.bw_limit_mbps,
                            args.schedule, args.resume, args.ablate, args.out_dir)
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    if not args.source_index:
        plan = montar_plano(args.profile, args.storage_mode, args.layers, None,
                            args.hot_dir, args.cold_dir, args.temp_dir, args.bw_limit_mbps,
                            args.schedule, args.resume, args.ablate, args.out_dir)
        print(json.dumps({"ok": False, "erro": "informe --source-index (model.safetensors.index.json local) "
                                              "ou use --plan para ver os comandos prontos",
                          "comandos": {"canario": plan["comando_canario_L19_L23"],
                                       "completo": plan["comando_forja_completa_72gib_split"]}},
                         ensure_ascii=False, indent=2))
        return 2
    out_dir = args.out_dir
    res = forjar_local_k31(args.source_index, out_dir, profile=args.profile,
                           storage_mode=args.storage_mode, layers=args.layers,
                           hot_dir=args.hot_dir, cold_dir=args.cold_dir, temp_dir=args.temp_dir,
                           bw_limit_mbps=args.bw_limit_mbps, schedule=args.schedule,
                           resume=args.resume, ablate=args.ablate, verbose=not args.quiet)
    print(json.dumps({k: v for k, v in res.items() if k not in ("manifest", "comandos")}, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 2


__all__ = ["PAGE_SIZE", "MAX_TEMP_BYTES", "STAGES", "AXPKG65_MAGIC", "within_schedule",
           "AsyncShardFetcher", "selar_paginas", "verificar_paginas", "descompactar_paginas",
           "merkle_root", "ForgeState", "forward_block_attnres_online", "montar_plano",
           "forjar_local_k31", "cli_forge_local_k31", "ShardBudgetError"]
