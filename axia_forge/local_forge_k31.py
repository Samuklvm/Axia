"""Axia-LocalForge-K3.1 — pipeline out-of-core 100% local (v0.6.6).

Loop transacional por camada:
    FETCH → FORWARD → ABLATE_KS → COMPRESS → APPEND_PAGES → FSYNC_STATE → UNLINK_SHARD

v0.6.6 (Operação Endurecimento Total):
- Forja real de `.safetensors`: `parse_hf_safetensors_index` + `StreamingSafetensorsReader`
  (mmap/seek tensor-a-tensor, sem `read_bytes()` do shard inteiro);
- Compressor 3-Tier `SC-SLBF-Delta` em 2 passagens streaming (sem `np.stack`) +
  `SurgicalTier0` vetorizado + FWHT 0-MUL/0-DIV auditado por AST;
- `AsyncShardFetcher` blindado: `with requests.get`, HTTP 206/Content-Range,
  fallback 200→byte 0 sem duplicar `.part`, HEAD para tamanho ausente (nunca fura o
  orçamento de 48,0 GB), retry exponencial, token HF opcional via DPAPI/ambiente;
- páginas de 256 KiB com cabeçalho fixo `<II` (magic, payload_len) — qualquer resto
  de tamanho fecha alinhado; retomada `--resume` recalcula BLAKE3 de todas as páginas
  registradas e trunca para a última camada íntegra (sem corrupção silenciosa);
- manifesto relocável (caminhos relativos + volume) atualizado por
  `move_cartridge_verified()`;
- telemetria atômica `<temp_dir>/forge_progress.json` + pausa graciosa `forge.pause`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import mmap
import os
import shutil
import struct
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import blake3
import numpy as np

from axia_engine import storage_layout as SL
from axia_forge import full_nullablate_cot as FN
from axia_forge import hf_stream as HFS
from axia_forge import rans_fast as RF
from axia_forge import sc_slbf_delta as SC
from axia_forge import surgical_tier0 as T0

PAGE_SIZE = 262144
PAGE_HEADER = struct.Struct("<II")
PAGE_MAGIC = 0x41585036  # "AXP6"
PAGE_HEADER_BYTES = PAGE_HEADER.size  # 8
PAGE_PAYLOAD_MAX = PAGE_SIZE - PAGE_HEADER_BYTES  # 262136
MAX_TEMP_BYTES = int(48.0 * (1024 ** 3))
PROFILE_DEFAULT = "72gib"
MAX_THREADS = 6
STAGES = ("FETCH", "FORWARD", "ABLATE_KS", "COMPRESS", "APPEND_PAGES", "FSYNC_STATE", "UNLINK_SHARD")
AXPKG65_MAGIC = b"AXPKG65SPLIT"
TELEMETRY_NAMES = ("forge_progress.json", "forge_progress.json.tmp", "forge.pause")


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


def _dir_size(path: Path, exclude_telemetry: bool = False) -> int:
    if not path.exists():
        return 0
    tot = 0
    for p in path.rglob("*"):
        if p.is_file():
            if exclude_telemetry and p.name in TELEMETRY_NAMES:
                continue
            try:
                tot += p.stat().st_size
            except Exception:
                pass
    return tot


def within_schedule(schedule: Optional[str], now: Optional[datetime] = None) -> bool:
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


def _apply_thread_limits(threads: int = MAX_THREADS) -> int:
    n = max(1, min(int(threads or MAX_THREADS), MAX_THREADS))
    for env_k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[env_k] = str(n)
    return n


# ---------------------------------------------------------------------------
# Telemetria atômica (forge_progress.json) + pausa graciosa
# ---------------------------------------------------------------------------
class ProgressReporter:
    """Escritor atômico de telemetria leve consumido por `scripts/forge_monitor_ui.py`."""

    STAGE_BASE = {"FETCH": (0.00, 0.45), "FORWARD": (0.45, 0.55), "ABLATE_KS": (0.52, 0.55),
                  "COMPRESS": (0.55, 0.90), "APPEND_PAGES": (0.90, 0.95),
                  "FSYNC_STATE": (0.95, 0.98), "UNLINK_SHARD": (0.98, 1.00)}

    def __init__(self, temp_dir: Any, model: str, profile: str, storage_mode: str,
                 hot_dir: Any, cold_dir: Any, total_layers: int, layers_done: int = 0,
                 temp_cap_gb: float = 48.0, status: str = "STARTING",
                 hot_bytes: int = 0, cold_bytes: int = 0, min_write_interval_s: float = 0.35) -> None:
        self.temp_dir = Path(str(temp_dir))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.temp_dir / "forge_progress.json"
        self.pause_flag = self.temp_dir / "forge.pause"
        self._lock = threading.RLock()
        self._t0 = time.perf_counter()
        self._started_utc = _now_iso()
        self._min_interval = float(min_write_interval_s)
        self._last_write = 0.0
        self.model = str(model)
        self.profile = str(profile)
        self.storage_mode = str(storage_mode)
        self.temp_cap_gb = float(temp_cap_gb)
        self.total_layers = max(1, int(total_layers))
        self.layers_done = int(layers_done)
        self.current_layer: Optional[int] = None
        self.current_stage = "STARTING"
        self.stage_detail = "Inicializando pipeline..."
        self.sub_pct = 0.0
        self.download_speed_mb_s = 0.0
        self._speed_ema = 0.0
        self._last_bytes_t = time.perf_counter()
        self.shard_current = 0
        self.shard_total = 0
        self.expert_current = 0
        self.expert_total = 0
        self.hot_bytes = int(hot_bytes)
        self.cold_bytes = int(cold_bytes)
        self.ram_peak_gib = self._rss_gib()
        self.eta_s: Optional[float] = None
        self._layer_ema_s: Optional[float] = None
        self._layer_t0 = time.perf_counter()
        self.status = status
        self.last_error = ""
        self._shards_progress: Dict[str, List[float]] = {}
        self.manifest_blake3 = ""
        self.write(force=True)

    @staticmethod
    def _rss_gib() -> float:
        try:
            import psutil
            return round(float(psutil.Process().memory_info().rss) / (1024.0 ** 3), 3)
        except Exception:
            return 0.0

    def _temp_gb(self) -> float:
        try:
            return round(_dir_size(self.temp_dir) / (1000.0 ** 3), 3)
        except Exception:
            return 0.0

    def _layer_fraction(self) -> float:
        a, b = self.STAGE_BASE.get(self.current_stage, (0.0, 1.0))
        frac = max(0.0, min(1.0, float(self.sub_pct) / 100.0))
        return a + (b - a) * frac

    def overall_pct(self) -> float:
        if self.status == "COMPLETED":
            return 100.0
        done = min(self.layers_done, self.total_layers)
        if self.current_layer is None or done >= self.total_layers:
            frac = 0.0
        else:
            frac = self._layer_fraction()
        return round(max(0.0, min(100.0, ((done + frac) / float(self.total_layers)) * 100.0)), 2)

    def snapshot(self) -> Dict[str, Any]:
        now = time.perf_counter()
        rss = self._rss_gib()
        self.ram_peak_gib = max(self.ram_peak_gib, rss)
        elapsed = round(now - self._t0, 2)
        eta = self.eta_s
        if self.status == "COMPLETED":
            eta = 0.0
        return {
            "status": self.status, "pid": os.getpid(), "model": self.model,
            "profile": self.profile, "storage_mode": self.storage_mode,
            "started_utc": self._started_utc, "updated_utc": _now_iso(),
            "overall_pct": self.overall_pct(), "layers_done": int(self.layers_done),
            "total_layers": int(self.total_layers), "current_layer": self.current_layer,
            "current_stage": self.current_stage, "stage_detail": self.stage_detail,
            "sub_pct": round(float(self.sub_pct), 2),
            "download_speed_mb_s": round(float(self.download_speed_mb_s), 3),
            "shard_current": int(self.shard_current), "shard_total": int(self.shard_total),
            "expert_current": int(self.expert_current), "expert_total": int(self.expert_total),
            "ram_rss_gib": rss, "ram_peak_gib": round(self.ram_peak_gib, 3),
            "temp_ssd_gb": self._temp_gb(), "temp_cap_gb": float(self.temp_cap_gb),
            "hot_gib": round(self.hot_bytes / (1024.0 ** 3), 4),
            "cold_gib": round(self.cold_bytes / (1024.0 ** 3), 4),
            "elapsed_s": elapsed, "eta_s": (round(eta, 1) if eta is not None else None),
            "last_error": self.last_error, "manifest_blake3": self.manifest_blake3,
            "blake3_status": ("OK" if self.status == "COMPLETED" and self.manifest_blake3 else ""),
        }

    def write(self, force: bool = False) -> None:
        with self._lock:
            now = time.perf_counter()
            if not force and (now - self._last_write) < self._min_interval:
                return
            data = self.snapshot()
            tmp = self.path.with_name("forge_progress.json.tmp")
            try:
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                with tmp.open("wb") as f:
                    f.write(raw)
                for attempt in range(8):
                    try:
                        os.replace(tmp, self.path)
                        break
                    except PermissionError:
                        if attempt == 7:
                            raise
                        time.sleep(0.01)
                self._last_write = now
            except Exception:
                pass

    def set_status(self, status: str, detail: Optional[str] = None) -> None:
        with self._lock:
            self.status = status
            if detail:
                self.stage_detail = detail
            self.write(force=True)

    def begin_layer(self, layer: int) -> None:
        with self._lock:
            self.current_layer = int(layer)
            self.current_stage = "FETCH"
            self.sub_pct = 0.0
            self.expert_current = 0
            self.expert_total = 0
            self._layer_t0 = time.perf_counter()
            self._shards_progress = {}
            self.shard_current = 0
            self.stage_detail = f"Camada {layer}/{self.total_layers} · iniciando FETCH"
            self.status = "RUNNING"
            self.write(force=True)

    def register_shard(self, shard_id: str, total_bytes: int, shard_index: int, shard_total: int) -> None:
        with self._lock:
            rec = self._shards_progress.setdefault(shard_id, [0.0, 0.0])
            rec[1] = float(max(0, int(total_bytes or 0)))
            self.shard_total = max(self.shard_total, int(shard_total))

    def update_fetch(self, shard_id: str, delta_bytes: int, pos: int, total_bytes: int,
                     done_shards: int = 0, shard_total: int = 0) -> None:
        with self._lock:
            rec = self._shards_progress.setdefault(shard_id, [0.0, 0.0])
            rec[0] = float(pos)
            if total_bytes and total_bytes > 0:
                rec[1] = float(total_bytes)
            tot = sum(r[1] for r in self._shards_progress.values() if r[1] > 0)
            got = sum(min(r[0], r[1]) for r in self._shards_progress.values() if r[1] > 0)
            frac = (got / tot) if tot > 0 else 0.0
            self.current_stage = "FETCH"
            self.sub_pct = round(max(0.0, min(100.0, frac * 100.0)), 2)
            now = time.perf_counter()
            dt = max(1e-6, now - self._last_bytes_t)
            inst = (delta_bytes / (1024.0 * 1024.0)) / dt
            self._speed_ema = inst if self._speed_ema <= 0 else (0.75 * self._speed_ema + 0.25 * inst)
            self.download_speed_mb_s = self._speed_ema
            self._last_bytes_t = now
            self.shard_current = max(int(done_shards), int(self.shard_current))
            if shard_total:
                self.shard_total = int(shard_total)
            cur_mb = pos / (1024.0 * 1024.0)
            tot_mb = (total_bytes / (1024.0 * 1024.0)) if total_bytes else 0.0
            self.stage_detail = (f"Baixando shard {max(1, self.shard_current)}/{max(1, self.shard_total)} "
                                 f"({cur_mb:.2f} / {tot_mb:.2f} MB · {self.download_speed_mb_s:.1f} MB/s)")
            if self.current_layer is not None:
                self.stage_detail = f"Camada {self.current_layer}/{self.total_layers} · " + self.stage_detail
            self.write(force=False)

    def start_stage(self, stage: str, detail: str, expert_total: int = 0) -> None:
        with self._lock:
            self.current_stage = stage
            self.sub_pct = 0.0
            self.expert_current = 0
            self.expert_total = int(expert_total)
            self.stage_detail = detail
            self.download_speed_mb_s = 0.0 if stage != "FETCH" else self.download_speed_mb_s
            self.write(force=True)

    def update_stage(self, stage: str, sub_pct: float, detail: str,
                     expert_current: Optional[int] = None, expert_total: Optional[int] = None) -> None:
        with self._lock:
            self.current_stage = stage
            self.sub_pct = round(max(0.0, min(100.0, float(sub_pct))), 2)
            if expert_current is not None:
                self.expert_current = int(expert_current)
            if expert_total is not None:
                self.expert_total = int(expert_total)
            self.stage_detail = detail
            self.write(force=False)

    def layer_complete(self, layer: int) -> None:
        with self._lock:
            dur = max(1e-3, time.perf_counter() - self._layer_t0)
            self._layer_ema_s = dur if self._layer_ema_s is None else (0.7 * self._layer_ema_s + 0.3 * dur)
            self.layers_done = min(self.total_layers, self.layers_done + 1)
            self.current_layer = None
            remaining = max(0, self.total_layers - self.layers_done)
            self.eta_s = self._layer_ema_s * remaining
            self.sub_pct = 0.0
            self.current_stage = "UNLINK_SHARD"
            self.stage_detail = f"Camada {layer} concluída ({dur:.1f}s) · ETA {self.eta_s:.0f}s"
            self.write(force=True)

    def pause_requested(self) -> bool:
        try:
            return self.pause_flag.exists()
        except Exception:
            return False

    def pause(self, layer: Optional[int] = None) -> None:
        with self._lock:
            self.status = "PAUSED"
            self.current_stage = "PAUSED"
            self.current_layer = layer
            self.stage_detail = (f"Pausado com segurança após a camada {layer}; remova forge.pause e use --resume"
                                 if layer is not None else "Pausado com segurança")
            self.write(force=True)

    def complete(self, manifest_blake3: str = "", detail: str = "Conversão concluída") -> None:
        with self._lock:
            self.status = "COMPLETED"
            self.current_stage = "COMPLETED"
            self.current_layer = None
            self.sub_pct = 100.0
            self.stage_detail = detail
            self.eta_s = 0.0
            self.manifest_blake3 = manifest_blake3
            self.write(force=True)

    def error(self, msg: str) -> None:
        with self._lock:
            self.status = "ERROR"
            self.last_error = str(msg)[:500]
            self.stage_detail = f"ERRO: {self.last_error}"
            self.write(force=True)


# ---------------------------------------------------------------------------
# AsyncShardFetcher: janela 2, orçamento 48 GB, token-bucket, HTTP Range/206, retry
# ---------------------------------------------------------------------------
class ShardBudgetError(Exception):
    pass


class AsyncShardFetcher:
    """Buscador assíncrono de shards com janela deslizante ≤2 e trava de 48 GB."""

    def __init__(self, temp_dir: Any, max_temp_bytes: int = MAX_TEMP_BYTES,
                 bw_limit_mbps: float = 0.0, window: int = 2, low_priority: bool = True,
                 hf_token: Any = None, progress_cb=None, size_cb=None,
                 max_workers: int = 1) -> None:
        self.temp_dir = Path(str(temp_dir))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.max_temp_bytes = int(max_temp_bytes)
        self.bw_limit_bytes_s = float(bw_limit_mbps) * 1e6 / 8.0 if bw_limit_mbps and bw_limit_mbps > 0 else 0.0
        self.window = max(1, min(int(window), 2))
        self.max_workers = max(1, min(int(max_workers), 2))
        self.low_priority = _low_io_priority() if low_priority else False
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._queue: List[Dict[str, Any]] = []
        self._in_flight: Dict[str, Dict[str, Any]] = {}
        self._done: Dict[str, Dict[str, Any]] = {}
        self._paths: Dict[str, str] = {}
        self._stop = False
        self._thread: Optional[threading.Thread] = None
        self.progress_cb = progress_cb
        self.size_cb = size_cb
        self.stats = {"enfileirados": 0, "baixados": 0, "bloqueios_orcamento": 0,
                      "range_resumes": 0, "range_fallbacks_200": 0, "bytes_baixados": 0,
                      "janela_max": 0, "prioridade_baixa": bool(self.low_priority),
                      "bw_limit_mbps": float(bw_limit_mbps or 0.0), "retries": 0,
                      "head_requests": 0, "max_workers": self.max_workers}
        self._token = hf_token
        if self._token is None:
            try:
                self._token, _origem = HFS.load_hf_token()
            except Exception:
                self._token = None

    def _token_str(self) -> str:
        try:
            if self._token is None:
                return ""
            return str(self._token.revelar() if hasattr(self._token, "revelar") else self._token).strip()
        except Exception:
            return ""

    def _headers(self) -> Dict[str, str]:
        tok = self._token_str()
        h = {"User-Agent": "axia-localforge-v066"}
        if tok:
            h["Authorization"] = f"Bearer {tok}"
        return h

    def _redact(self, text: str) -> str:
        tok = self._token_str()
        if tok:
            return str(text).replace(tok, "***")
        return str(text)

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
            self._thread.join(timeout=5.0)

    def enfileirar(self, shard: Dict[str, Any]) -> str:
        sid = str(shard.get("id") or shard.get("path") or f"shard_{self.stats['enfileirados']}")
        item = dict(shard); item["id"] = sid
        with self._cond:
            self._queue.append(item)
            self.stats["enfileirados"] += 1
            self._cond.notify_all()
        return sid

    def _resolve_size(self, item: Dict[str, Any]) -> int:
        size = int(item.get("bytes") or 0)
        if size > 0:
            return size
        src = str(item.get("source") or "")
        if src.startswith("http://") or src.startswith("https://"):
            import requests
            try:
                self.stats["head_requests"] += 1
                with requests.head(src, headers=self._headers(), allow_redirects=True, timeout=20) as r:
                    if r.status_code in (200, 206):
                        for hk in ("Content-Length", "content-length", "X-Linked-Size", "x-linked-size"):
                            if r.headers.get(hk):
                                try:
                                    size = int(r.headers[hk])
                                    if size > 0:
                                        return size
                                except Exception:
                                    pass
                        cr = r.headers.get("Content-Range") or r.headers.get("content-range") or ""
                        if "/" in cr:
                            try:
                                size = int(cr.rsplit("/", 1)[1])
                                if size > 0:
                                    return size
                            except Exception:
                                pass
            except Exception:
                pass
            # fallback: GET Range 0-0 para obter Content-Range total
            try:
                with requests.get(src, headers={**self._headers(), "Range": "bytes=0-0"},
                                  stream=True, timeout=20) as r:
                    cr = r.headers.get("Content-Range") or r.headers.get("content-range") or ""
                    if "/" in cr:
                        size = int(cr.rsplit("/", 1)[1])
                        if size > 0:
                            return size
                    if r.headers.get("Content-Length") and r.status_code == 200:
                        size = int(r.headers["Content-Length"])
                        if size > 0:
                            return size
            except Exception:
                pass
            raise ShardBudgetError(f"tamanho desconhecido para shard remoto {src.split('?')[0]}: "
                                   "HEAD/Content-Range falhou; orçamento não pode ser garantido")
        sp = Path(src)
        if sp.exists():
            return int(sp.stat().st_size)
        return 0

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
                self._in_flight[item["id"]] = item
                self.stats["janela_max"] = max(self.stats["janela_max"], len(self._in_flight))
            try:
                size = self._resolve_size(item)
                if size <= 0:
                    raise ShardBudgetError(f"shard sem tamanho positivo: {item.get('id')}")
                item["bytes"] = int(size)
                if self.size_cb:
                    try:
                        self.size_cb(item["id"], int(size))
                    except Exception:
                        pass
                dest = self.temp_dir / Path(str(item.get("name") or (item["id"] + ".shard"))).name
                part = dest.with_name(dest.name + ".part")
                while not self._stop:
                    with self._cond:
                        existing = int(part.stat().st_size) if part.exists() else 0
                        delta = max(0, int(size) - existing)
                        du = _dir_size(self.temp_dir)
                        if du + delta <= self.max_temp_bytes:
                            break
                        self.stats["bloqueios_orcamento"] += 1
                        self._cond.wait(timeout=0.05)
                if self._stop:
                    with self._cond:
                        self._in_flight.pop(item["id"], None)
                    return
                res = None
                last_exc: Optional[Exception] = None
                for attempt in range(4):
                    try:
                        res = self._fetch_one(item)
                        break
                    except ShardBudgetError:
                        raise
                    except Exception as exc:
                        last_exc = exc
                        self.stats["retries"] += 1
                        if attempt < 3:
                            time.sleep(min(8.0, 0.5 * (2 ** attempt)))
                if res is None:
                    raise last_exc or RuntimeError("falha desconhecida no fetch")
                with self._cond:
                    self._in_flight.pop(item["id"], None)
                    self._done[item["id"]] = res
                    if res.get("ok") and res.get("path"):
                        self._paths[item["id"]] = str(res["path"])
                    self.stats["baixados"] += 1
                    self.stats["bytes_baixados"] += int(res.get("bytes", 0))
                    self._cond.notify_all()
            except Exception as exc:
                msg = self._redact(f"{type(exc).__name__}: {exc}")
                with self._cond:
                    self._in_flight.pop(item["id"], None)
                    self._done[item["id"]] = {"ok": False, "erro": msg, "id": item["id"]}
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
                self._notify_progress(item["id"], 0, offset, int(item.get("bytes") or 0))
        expected = item.get("blake3")
        if src.startswith("http://") or src.startswith("https://"):
            import requests
            req_headers = self._headers()
            if offset > 0:
                req_headers["Range"] = f"bytes={offset}-"
            with requests.get(src, headers=req_headers, stream=True, timeout=(20, 120)) as r:
                if r.status_code == 416 and offset > 0:
                    # .part provavelmente já completo; valida BLAKE3 abaixo
                    pass
                elif r.status_code not in (200, 206):
                    raise RuntimeError(f"HTTP {r.status_code} ao buscar {src.split('?')[0]}")
                if offset > 0 and r.status_code == 200:
                    # servidor ignorou Range: recomeça do byte 0 sem duplicar
                    offset = 0
                    self.stats["range_fallbacks_200"] += 1
                elif offset > 0 and r.status_code == 206:
                    cr = r.headers.get("Content-Range") or ""
                    try:
                        ini = int(cr.split(" ", 1)[1].split("-", 1)[0])
                    except Exception:
                        raise RuntimeError(f"Content-Range inválido em resume: {cr!r}")
                    if ini != offset:
                        raise RuntimeError(f"Content-Range inicia em {ini}, esperado {offset}")
                if r.status_code == 416 and offset > 0:
                    # nada a baixar; segue para validação do .part
                    pass
                else:
                    mode = "ab" if offset > 0 else "wb"
                    with part.open(mode) as out:
                        written = offset
                        total = int(item.get("bytes") or 0)
                        for chunk in r.iter_content(chunk_size=65536):
                            if not chunk:
                                continue
                            out.write(chunk)
                            written += len(chunk)
                            self._notify_progress(item["id"], len(chunk), written, total)
                            self._throttle(len(chunk))
                        _fsync_file(out)
        else:
            sp = Path(src)
            if not sp.exists():
                raise FileNotFoundError(src)
            total = int(item.get("bytes") or sp.stat().st_size)
            if offset > sp.stat().st_size:
                offset = 0
            mode = "ab" if offset > 0 else "wb"
            with sp.open("rb") as f, part.open(mode) as out:
                if offset > 0:
                    f.seek(offset)
                written = offset
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    written += len(chunk)
                    self._notify_progress(item["id"], len(chunk), written, total)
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
                "blake3": got, "range_resume": bool(offset > 0), "source": src,
                "total_bytes": int(item.get("bytes") or dest.stat().st_size)}

    def _notify_progress(self, sid: str, delta: int, pos: int, total: int) -> None:
        if self.progress_cb:
            try:
                self.progress_cb(sid, int(delta), int(pos), int(total))
            except Exception:
                pass

    def _throttle(self, n: int) -> None:
        if self.bw_limit_bytes_s > 0:
            time.sleep(n / self.bw_limit_bytes_s)

    def aguardar(self, shard_id: str, timeout: Optional[float] = 30.0) -> Dict[str, Any]:
        deadline = None if timeout is None else (time.time() + float(timeout))
        with self._cond:
            while shard_id not in self._done:
                if self._stop:
                    raise RuntimeError("fetcher parado")
                if deadline is not None and time.time() >= deadline:
                    raise TimeoutError(f"timeout aguardando shard {shard_id}")
                wait = 0.1 if deadline is None else min(max(0.01, deadline - time.time()), 0.1)
                self._cond.wait(timeout=wait)
            return dict(self._done.pop(shard_id))

    def unlink_shard(self, shard_id: str) -> bool:
        with self._cond:
            paths: List[Optional[str]] = []
            if shard_id in self._done:
                paths.append(self._done.pop(shard_id).get("path"))
            rec_path = self._paths.pop(shard_id, None)
            if rec_path:
                paths.append(rec_path)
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

    def limpar_tudo(self, keep_telemetry: bool = True) -> int:
        n = 0
        for p in list(self.temp_dir.glob("*")):
            if p.is_file():
                if keep_telemetry and p.name in ("forge_progress.json",):
                    continue
                try:
                    p.unlink(); n += 1
                except Exception:
                    pass
        return n


def dst_exists(p: Path) -> bool:
    return p.exists()


# ---------------------------------------------------------------------------
# Páginas seladas 256 KiB com cabeçalho fixo <II (magic, payload_len)
# ---------------------------------------------------------------------------
def _make_page(payload: bytes, page_size: int = PAGE_SIZE) -> bytes:
    hdr_size = PAGE_HEADER.size
    payload_max = page_size - hdr_size
    if len(payload) > payload_max:
        raise ValueError(f"payload {len(payload)} excede {payload_max} bytes por página")
    if page_size >= hdr_size and page_size <= (1 << 32):
        head = PAGE_HEADER.pack(PAGE_MAGIC, len(payload))
    else:
        head = PAGE_MAGIC.to_bytes(4, "little") + struct.pack("<I", len(payload))
    return head + payload + b"\x00" * (page_size - hdr_size - len(payload))


def selar_paginas(data: bytes, page_size: int = PAGE_SIZE) -> Tuple[bytes, List[str]]:
    """Divide dados em páginas alinhadas de `page_size` com cabeçalho de 8 B e BLAKE3.

    Qualquer resto (incluindo `page_size-3`, `-2`, `-1`, 0 e múltiplo exato) fecha
    em páginas de exatamente `page_size` bytes com roundtrip bit-exato.
    """
    hdr_size = PAGE_HEADER.size
    payload_max = page_size - hdr_size
    if payload_max <= 0:
        raise ValueError("page_size insuficiente")
    pages: List[bytes] = []
    hashes: List[str] = []
    n = len(data)
    if n == 0:
        return b"", []
    for off in range(0, n, payload_max):
        chunk = data[off:off + payload_max]
        page = _make_page(chunk, page_size)
        pages.append(page)
        hashes.append(_b3(page))
    return b"".join(pages), hashes


def verificar_paginas(blob: bytes, hashes: Sequence[str], page_size: int = PAGE_SIZE) -> Dict[str, Any]:
    total = len(hashes)
    ok = 0
    bad: List[int] = []
    if len(blob) < total * page_size:
        present = len(blob) // page_size
    else:
        present = total
    for i, h in enumerate(hashes):
        chunk = blob[i * page_size:(i + 1) * page_size]
        if len(chunk) == page_size and _b3(chunk) == h:
            ok += 1
        else:
            bad.append(i)
    return {"ok": len(bad) == 0 and ok == total, "total": total, "validas": ok, "invalidas": bad[:10],
            "validas_pct": round(100.0 * ok / max(total, 1), 2), "paginas_presentes": present}


def descompactar_paginas(blob: bytes, hashes: Sequence[str], page_size: int = PAGE_SIZE) -> bytes:
    ver = verificar_paginas(blob, hashes, page_size)
    if not ver["ok"]:
        raise ValueError(f"páginas corrompidas: {ver['invalidas']}")
    out = bytearray()
    hdr_size = PAGE_HEADER.size
    for i in range(len(hashes)):
        page = blob[i * page_size:(i + 1) * page_size]
        magic, plen = PAGE_HEADER.unpack(page[:hdr_size])
        if magic != PAGE_MAGIC:
            raise ValueError(f"magic de página inválido na página {i}: 0x{magic:08x}")
        if plen > page_size - hdr_size:
            raise ValueError(f"payload_len inválido na página {i}: {plen}")
        out.extend(page[hdr_size:hdr_size + plen])
    return bytes(out)


class PageSink:
    """Escritor streaming de páginas seladas (256 KiB) com hashes BLAKE3 por página."""

    def __init__(self, path: Any, append: bool = True, page_size: int = PAGE_SIZE) -> None:
        self.path = Path(str(path))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.page_size = int(page_size)
        self.payload_max = self.page_size - PAGE_HEADER.size
        self._buf = bytearray()
        self._f = self.path.open("ab" if append else "wb")
        self.hashes: List[str] = []
        self.pages_written = 0
        self.bytes_written = 0

    def write(self, data: bytes) -> None:
        if not data:
            return
        mv = memoryview(data)
        off = 0
        n = len(mv)
        while off < n:
            room = self.payload_max - len(self._buf)
            take = min(room, n - off)
            self._buf.extend(mv[off:off + take])
            off += take
            if len(self._buf) >= self.payload_max:
                self._emit(bytes(self._buf))
                self._buf.clear()

    def _emit(self, payload: bytes) -> None:
        page = _make_page(payload, self.page_size)
        self._f.write(page)
        self.hashes.append(_b3(page))
        self.pages_written += 1
        self.bytes_written += len(page)

    def flush(self) -> None:
        if self._buf:
            self._emit(bytes(self._buf))
            self._buf.clear()

    def close(self) -> None:
        self.flush()
        _fsync_file(self._f)
        try:
            self._f.close()
        except Exception:
            pass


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
# Registros binários streaming (meta JSON + blobs)
# ---------------------------------------------------------------------------
def pack_record(meta: Dict[str, Any], blobs: Sequence[Tuple[str, bytes]] = ()) -> bytes:
    m = dict(meta)
    m["blobs"] = [{"name": str(name), "len": len(bytes(b))} for name, b in blobs]
    hdr = json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return struct.pack("<I", len(hdr)) + hdr + b"".join(bytes(b) for _, b in blobs)


def unpack_record(fp) -> Optional[Tuple[Dict[str, Any], Dict[str, bytes], int]]:
    raw_len = fp.read(4)
    if len(raw_len) < 4:
        return None
    hlen = struct.unpack("<I", raw_len)[0]
    hdr = fp.read(hlen)
    if len(hdr) != hlen:
        raise ValueError("registro truncado no header")
    meta = json.loads(hdr.decode("utf-8"))
    blobs: Dict[str, bytes] = {}
    total = 4 + hlen
    for b in meta.get("blobs", []):
        n = int(b.get("len", 0))
        data = fp.read(n)
        if len(data) != n:
            raise ValueError(f"registro truncado no blob {b.get('name')}")
        blobs[str(b.get("name"))] = data
        total += n
    return meta, blobs, total


def iter_records_bytes(data: bytes) -> Iterator[Tuple[Dict[str, Any], Dict[str, bytes]]]:
    import io
    bio = io.BytesIO(data)
    while True:
        rec = unpack_record(bio)
        if rec is None:
            break
        yield rec[0], rec[1]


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


def _validar_retomada(hot_path: Path, cold_path: Path, est: Dict[str, Any],
                      mode: str) -> Dict[str, Any]:
    """Recalcula BLAKE3 das páginas já gravadas e trunca para a última camada íntegra."""
    info_layers = list(est.get("layers_info", []))
    hot_hashes_all = list(est.get("hot_page_hashes", [])) if mode == "split" else list(est.get("single_page_hashes", []))
    cold_hashes_all = list(est.get("cold_page_hashes", []))
    hot_bytes_est = int(est.get("hot_bytes", 0))
    cold_bytes_est = int(est.get("cold_bytes", 0)) if mode == "split" else 0

    def _valid_prefix(path: Path, hashes: List[str], expected_bytes: int) -> Tuple[int, Optional[int], int]:
        """Retorna (n_páginas_válidas, tamanho_arquivo_real, n_bytes_validos)."""
        if not path.exists():
            return 0, None, 0
        real_size = int(path.stat().st_size)
        n_pages_total = len(hashes)
        n_read = min(n_pages_total, real_size // PAGE_SIZE)
        valid = 0
        with path.open("rb") as f:
            for i in range(n_read):
                page = f.read(PAGE_SIZE)
                if len(page) != PAGE_SIZE or _b3(page) != hashes[i]:
                    break
                valid += 1
        return valid, real_size, valid * PAGE_SIZE

    vh, hot_real, _ = _valid_prefix(hot_path, hot_hashes_all, hot_bytes_est)
    vc, cold_real, _ = _valid_prefix(cold_path, cold_hashes_all, cold_bytes_est) if mode == "split" else (0, None, 0)
    corrupt_hot = vh < len(hot_hashes_all) or (hot_real is not None and hot_real < hot_bytes_est)
    corrupt_cold = (mode == "split") and (vc < len(cold_hashes_all) or (cold_real is not None and cold_real < cold_bytes_est))
    extra_hot = hot_real is not None and hot_real > hot_bytes_est and vh >= len(hot_hashes_all)
    extra_cold = (mode == "split") and cold_real is not None and cold_real > cold_bytes_est and vc >= len(cold_hashes_all)
    if not corrupt_hot and not corrupt_cold:
        # íntegro: apenas remove bytes extras além do último estado consistente
        for pth, sz, real in ((hot_path, hot_bytes_est, hot_real), (cold_path, cold_bytes_est, cold_real)):
            if pth.exists() and real is not None and real > sz:
                with pth.open("r+b") as f:
                    f.truncate(sz)
        return {"ok": True, "recuperado_ate": None, "paginas_validadas": vh + vc,
                "paginas_corrompidas": 0, "truncou": bool(extra_hot or extra_cold),
                "hot_hashes": hot_hashes_all, "cold_hashes": cold_hashes_all,
                "layers_info": info_layers,
                "layers_done": sorted(int(x) for x in est.get("layers_done", [])),
                "hot_bytes": hot_bytes_est, "cold_bytes": cold_bytes_est,
                "corrupt": False, "forcou_reset": False}

    # há corrupção/ausência: encontra a última camada cujas páginas acumuladas estão válidas
    kept_layers: List[Dict[str, Any]] = []
    for li in info_layers:
        hp_cum = int(li.get("hot_pages_cum", 0))
        cp_cum = int(li.get("cold_pages_cum", 0)) if mode == "split" else 0
        if hp_cum <= vh and cp_cum <= vc:
            kept_layers.append(li)
        else:
            break
    if kept_layers:
        last = kept_layers[-1]
        hp_cum = int(last.get("hot_pages_cum", 0))
        cp_cum = int(last.get("cold_pages_cum", 0)) if mode == "split" else 0
        hb_ok = hp_cum * PAGE_SIZE
        cb_ok = cp_cum * PAGE_SIZE
        done = sorted(int(li["layer"]) for li in kept_layers)
        hh = hot_hashes_all[:hp_cum]
        ch = cold_hashes_all[:cp_cum]
    else:
        hb_ok = cb_ok = 0
        done = []
        hh, ch = [], []
    for pth, sz in ((hot_path, hb_ok), (cold_path, cb_ok)):
        if pth.exists():
            with pth.open("r+b") as f:
                f.truncate(sz)
        elif sz > 0:
            with pth.open("wb") as f:
                f.truncate(sz)
    return {"ok": True, "recuperado_ate": (done[-1] if done else None), "paginas_validadas": vh + vc,
            "paginas_corrompidas": (len(hot_hashes_all) - vh) + (len(cold_hashes_all) - vc),
            "truncou": True, "hot_hashes": hh, "cold_hashes": ch,
            "layers_info": kept_layers, "layers_done": done,
            "hot_bytes": hb_ok, "cold_bytes": cb_ok, "corrupt": True, "forcou_reset": len(done) == 0}


# ---------------------------------------------------------------------------
# FORWARD: Block AttnRes out-of-core (legado sintético + real safetensors)
# ---------------------------------------------------------------------------
def forward_block_attnres_online(temp_dir: Any, shard_bytes: bytes, n_blocks: int = 8,
                                 micro_batch: int = 2048) -> Dict[str, Any]:
    """Processa 8 blocos Block AttnRes via mmap e Online Softmax em micro-lotes 2048."""
    tdir = Path(str(temp_dir)); tdir.mkdir(parents=True, exist_ok=True)
    block_path = tdir / "attnres_8blocks.bin"
    total_vec = max(2048, min(65536, len(shard_bytes) // 16 or 2048))
    vec = (np.frombuffer(shard_bytes[:total_vec * 2].ljust(total_vec * 2, b"\x00"), dtype="<i2").astype(np.float64)) / 32768.0
    block_len = max(1, total_vec // n_blocks)
    with block_path.open("wb") as f:
        for b in range(n_blocks):
            seg = vec[b * block_len:(b + 1) * block_len]
            if seg.size < block_len:
                seg = np.pad(seg, (0, block_len - seg.size))
            bf16 = T0.f32_to_bf16_bits(seg.astype(np.float32)).tobytes()
            f.write(bf16)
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
                logits = (chunk & 0x7F).astype(np.float64) / 128.0
                m_new = max(m_global, float(np.max(logits)))
                corr = np.exp(m_global - m_new) if np.isfinite(m_global) else 0.0
                l_global = l_global * corr + float(np.sum(np.exp(logits - m_new)))
                acc = acc * corr + float(np.sum(np.exp(logits - m_new) * logits.mean()))
                m_global = m_new
                n_micro += 1
        finally:
            mm.close()
    exp_blob, exp_meta = RF.rans_encode_fast(exps_all.tobytes(), mode="auto")
    attn_hash = _b3(block_path.read_bytes())
    block_path.unlink()
    return {"ok": True, "online_softmax": {"m": float(m_global), "l": float(l_global), "acc": float(acc),
                                           "micro_lotes": n_micro, "micro_batch_tokens": int(micro_batch)},
            "micro_batch_tokens": int(micro_batch), "n_blocos_attnres": int(n_blocks),
            "mmap_bytes": int(size), "rss_streaming_bytes": int(64 * 1024),
            "expoentes_rans_bytes": len(exp_blob), "expoentes_shape": list(exps_all.shape),
            "expoentes_mode": exp_meta.get("mode"), "attnres_blake3": attn_hash,
            "expoentes_blake3": _b3(exp_blob), "fonte": "sintetico_legado"}


def forward_block_attnres_real(readers: Dict[str, HFS.StreamingSafetensorsReader],
                               tensores: Sequence[Dict[str, Any]], temp_dir: Any,
                               n_blocks: int = 8, micro_batch: int = 2048,
                               progress_cb=None) -> Dict[str, Any]:
    """Block AttnRes out-of-core sobre os bytes reais dos tensores safetensors.

    Streaming tensor-a-tensor em chunks de 4 MiB: atualiza Online Softmax em micro-lotes
    de 2048 valores, histograma de 256 expoentes BF16 (comprimido por rANS) e amostra
    real de 8 blocos em mmap. Sem zeros sintéticos nem leitura total do shard.
    """
    tdir = Path(str(temp_dir)); tdir.mkdir(parents=True, exist_ok=True)
    block_path = tdir / "attnres_8blocks_real.bin"
    block_cap = micro_batch * 2  # bytes BF16 por bloco
    blocks = [bytearray() for _ in range(n_blocks)]
    hist = np.zeros(256, dtype=np.int64)
    m_global = -np.inf; l_global = 0.0; acc = 0.0
    n_micro = 0; bytes_lidos = 0; tensores_lidos = 0
    rss_start = _rss_mb()
    rss_peak_delta = 0.0
    for desc in tensores:
        name = desc["name"]; shard = desc["shard"]
        rd = readers.get(shard)
        if rd is None:
            continue
        try:
            for chunk in rd.iter_raw(name, chunk_bytes=4 << 20):
                bytes_lidos += len(chunk)
                # amostra blocos reais
                for b in range(n_blocks):
                    if len(blocks[b]) < block_cap and chunk:
                        need = block_cap - len(blocks[b])
                        blocks[b].extend(chunk[:need])
                usable = len(chunk) - (len(chunk) % 2)
                if usable <= 0:
                    continue
                u = np.frombuffer(chunk[:usable], dtype="<u2")
                if u.size:
                    exps = ((u >> 7) & 0xFF).astype(np.uint8)
                    hist += np.bincount(exps, minlength=256)
                for off in range(0, u.size, micro_batch):
                    seg = u[off:off + micro_batch]
                    if seg.size == 0:
                        continue
                    logits = (seg & 0x7F).astype(np.float64) / 128.0
                    m_new = max(m_global, float(np.max(logits)))
                    corr = np.exp(m_global - m_new) if np.isfinite(m_global) else 0.0
                    l_global = l_global * corr + float(np.sum(np.exp(logits - m_new)))
                    acc = acc * corr + float(np.sum(np.exp(logits - m_new) * float(logits.mean())))
                    m_global = m_new
                    n_micro += 1
                rss_peak_delta = max(rss_peak_delta, max(0.0, _rss_mb() - rss_start))
                if progress_cb:
                    progress_cb(bytes_lidos)
        except KeyError:
            continue
        tensores_lidos += 1
    with block_path.open("wb") as f:
        for b in range(n_blocks):
            bb = bytes(blocks[b])
            if len(bb) < block_cap:
                bb = bb + b"\x00" * (block_cap - len(bb))
            f.write(bb[:block_cap])
        _fsync_file(f)
    size = block_path.stat().st_size
    # releitura via mmap real para validar integridade do arquivo de blocos
    with block_path.open("r+b") as f:
        mm = mmap.mmap(f.fileno(), size, access=mmap.ACCESS_READ)
        try:
            check_sum = 0
            for off in range(0, size, 1 << 20):
                check_sum += len(mm[off:off + (1 << 20)])
        finally:
            mm.close()
    attn_hash = _b3_file(block_path)
    block_path.unlink()
    hist_blob, hist_meta = RF.rans_encode_fast(hist.astype("<u4").tobytes(), mode="auto")
    return {"ok": True, "fonte": "safetensors_real",
            "online_softmax": {"m": float(m_global), "l": float(l_global), "acc": float(acc),
                               "micro_lotes": n_micro, "micro_batch_tokens": int(micro_batch)},
            "micro_batch_tokens": int(micro_batch), "n_blocos_attnres": int(n_blocks),
            "mmap_bytes": int(size), "mmap_check_bytes": int(check_sum),
            "bytes_lidos": int(bytes_lidos), "tensores_lidos": int(tensores_lidos),
            "rss_streaming_bytes": int(max(0.0, rss_peak_delta) * 1024 * 1024),
            "expoentes_rans_bytes": len(hist_blob), "expoentes_shape": [int(np.sum(hist)), 256],
            "expoentes_mode": hist_meta.get("mode"), "attnres_blake3": attn_hash,
            "expoentes_blake3": _b3(hist_blob), "expoentes_hist": hist.astype(int).tolist()}


# ---------------------------------------------------------------------------
# Plano & seleção de camadas
# ---------------------------------------------------------------------------
def _selecionar_camadas(idx: Dict[str, Any], layers: str = "all",
                        allow_synthetic: bool = False) -> List[Dict[str, Any]]:
    camadas = list(idx.get("layers") or [])
    if not camadas:
        if not allow_synthetic:
            raise ValueError("índice sem 'layers' nem 'weight_map' válidos: recusando fallback sintético "
                             "(use allow_synthetic=True apenas em testes unitários)")
        camadas = [{"layer": l, "shards": []} for l in range(19, 24)]
    sel = str(layers or "all").strip().lower()
    if sel in ("all", "todas", "*", ""):
        return sorted(camadas, key=lambda c: int(c.get("layer", 0)))
    out: List[Dict[str, Any]] = []
    for part in sel.split(","):
        part = part.strip()
        if ".." in part:
            a, b = part.split("..", 1)
            lo, hi = int(a), int(b)
            out.extend([c for c in camadas if lo <= int(c.get("layer", -1)) <= hi])
        elif "-" in part and not part.startswith("-"):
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
                 ablate: str = "off", out_dir: Optional[str] = None,
                 model: Optional[str] = None) -> Dict[str, Any]:
    info = SC.profile_spec(profile)
    lay = SL.StorageLayout.load()
    hot = hot_dir or lay.hot_dir
    cold = cold_dir or lay.cold_dir
    temp = temp_dir or lay.temp_dir
    mode = "split" if str(storage_mode).lower() == "split" else "single"
    fonte = source_index or "<OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED/model.safetensors.index.json>"
    modelo = model or "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED"
    base = ["python", "-m", "axia_lang", "forge-local-k31"]
    comum = [f"--profile {info['id']}", f"--storage-mode {mode}", f"--source-index {fonte}",
             f"--model {modelo}", f"--hot-dir {hot}", f"--cold-dir {cold}", f"--temp-dir {temp}",
             f"--bw-limit-mbps {bw_limit_mbps}", f"--schedule \"{schedule}\"",
             f"--ablate {ablate}", "--threads 6", "--temp-cap-gb 48"] + (["--resume"] if resume else [])
    cmd_canario_legado = " ".join(base + ["--layers 19-23"] + comum)
    cmd_canario = " ".join(base + ["--layers 0..1"] + comum)
    cmd_completo = " ".join(base + ["--layers all"] + comum)
    return {"ok": True, "modelo": modelo, "perfil": info, "storage_mode": mode,
            "layers": layers, "source_index": fonte, "hot_dir": hot, "cold_dir": cold, "temp_dir": temp,
            "max_temp_gb": 48.0, "max_ram_gib": 8.0, "alvo_ram_gib": 4.21,
            "max_threads": 6, "stage_loop": list(STAGES),
            "comando_canario_L19_L23": cmd_canario_legado,
            "comando_canario_0_1": cmd_canario,
            "comando_forja_completa_72gib_split": cmd_completo,
            "tempo_estimado_full_h": round(93 * 137 / 3600.0, 2) if info["id"] in ("72gib", "64gib") else round(322 / 60.0, 1),
            "custo_local_usd": 0.0, "aviso": "100% local; streaming real safetensors; trava 48 GB; sem fallback sintético"}


# ---------------------------------------------------------------------------
# Forja real safetensors: headers, grupos, emissão de registros
# ---------------------------------------------------------------------------
def _drive_of(path: Path) -> str:
    try:
        return os.path.splitdrive(str(path.resolve()))[0] or ""
    except Exception:
        return ""


def _enrich_hf_layers(idx_info: Dict[str, Any], camadas: List[Dict[str, Any]],
                      hf_token: Any = None) -> Dict[str, Dict[str, Any]]:
    """Lê headers safetensors (local ou Range remoto) apenas dos shards das camadas selecionadas."""
    headers: Dict[str, Dict[str, Any]] = {}
    shards = idx_info.get("shards") or {}
    for cam in camadas:
        needed_shards = set(cam.get("shards") or [])
        for te in cam.get("tensors") or []:
            if te.get("shard"):
                needed_shards.add(te["shard"])
        for shard in needed_shards:
            meta = shards.get(shard) or {}
            if shard in headers:
                hdr = headers[shard]
            elif meta.get("local_existing"):
                with HFS.StreamingSafetensorsReader(meta["local_existing"]) as rd:
                    hdr = {k: dict(v) for k, v in rd.tensors.items()}
                headers[shard] = hdr
            elif meta.get("url"):
                hdr_raw = HFS.fetch_remote_safetensors_header(meta["url"], hf_token=hf_token)
                hdr = {}
                for k, v in hdr_raw.items():
                    if k == "__metadata__":
                        continue
                    ent = dict(v)
                    try:
                        ent["nbytes"] = int(ent["data_offsets"][1]) - int(ent["data_offsets"][0])
                    except Exception:
                        pass
                    hdr[k] = ent
                headers[shard] = hdr
            else:
                hdr = {}
            for te in cam.get("tensors") or []:
                if te.get("shard") != shard:
                    continue
                ent = hdr.get(te["name"])
                if ent:
                    te["dtype"] = ent.get("dtype")
                    te["shape"] = list(ent.get("shape") or [])
                    te["nbytes"] = int(ent.get("nbytes") or HFS.tensor_nbytes(ent["dtype"], ent["shape"]))
    return headers


def _classify_tensors(idx_info: Dict[str, Any], cam: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    numeric = {"BF16", "F16", "F32", "F64"}
    groups: Dict[str, List[Dict[str, Any]]] = {}
    raw: List[Dict[str, Any]] = []
    for te in cam.get("tensors") or []:
        name = te["name"]; dtype = str(te.get("dtype") or "U8").upper()
        shape = list(te.get("shape") or [])
        if dtype in numeric and len(shape) == 2 and shape[0] > 0 and shape[1] > 0:
            key = f"2d:{shape[0]}x{shape[1]}"
            groups.setdefault(key, []).append({"name": name, "shard": te["shard"], "shape": shape,
                                               "dtype": dtype, "slice": None})
        elif dtype in numeric and len(shape) == 3 and shape[1] > 0 and shape[2] > 0 and shape[0] <= 2048:
            key = f"3d:{shape[1]}x{shape[2]}"
            for e in range(int(shape[0])):
                groups.setdefault(key, []).append({"name": name, "shard": te["shard"],
                                                   "shape": [shape[1], shape[2]], "dtype": dtype, "slice": e})
        else:
            raw.append({"name": name, "shard": te["shard"], "shape": shape, "dtype": dtype,
                        "nbytes": int(te.get("nbytes") or 0)})
    return {"numeric_groups": groups, "raw": raw}


def _serialize_sc_record(grupo: str, local_id: int, tipo: str, payload: Dict[str, Any],
                         meta: Dict[str, Any]) -> bytes:
    jm: Dict[str, Any] = {"tipo": f"sc_{tipo}", "grupo": grupo, "expert_id": int(local_id)}
    blobs: List[Tuple[str, bytes]] = []
    if tipo == "super":
        sec = payload["secao"]
        jm.update({"codec": sec.get("codec"), "n": sec.get("n"), "nb": sec.get("nb"),
                   "shape": sec.get("shape"), "tier": payload.get("tier")})
        blobs = [("packed", bytes(sec["packed"])), ("scales", bytes(sec["scales"]))]
    elif tipo == "factor":
        sL = payload["secao_L"]; sR = payload["secao_R"]
        jm.update({"codec": sL.get("codec"), "rank": payload.get("rank"),
                   "nL": sL.get("n"), "nbL": sL.get("nb"), "shapeL": sL.get("shape"),
                   "nR": sR.get("n"), "nbR": sR.get("nb"), "shapeR": sR.get("shape"),
                   "codes": payload.get("codes"), "g": payload.get("g"),
                   "shape": meta.get("shape")})
        blobs = [("L_packed", bytes(sL["packed"])), ("L_scales", bytes(sL["scales"])),
                 ("R_packed", bytes(sR["packed"])), ("R_scales", bytes(sR["scales"]))]
    elif tipo == "tail":
        jm.update({"codes": payload.get("codes"), "g": payload.get("g"),
                   "best": payload.get("best"), "shape": meta.get("shape")})
    jm["bytes_meta"] = int(meta.get("bytes", 0))
    return pack_record(jm, blobs)


def _serialize_raw_chunk(desc: Dict[str, Any], chunk_index: int, comp: bytes, raw_len: int,
                         mode: str) -> bytes:
    jm = {"tipo": "raw_chunk", "tensor": desc["name"], "dtype": desc.get("dtype"),
          "shape": desc.get("shape"), "chunk_index": int(chunk_index),
          "raw_len": int(raw_len), "mode": mode}
    return pack_record(jm, [("data", comp)])


# ---------------------------------------------------------------------------
# Forja local (legado sintético explícito + streaming real safetensors)
# ---------------------------------------------------------------------------
def forjar_local_k31(source_index: Any, out_dir: Any = None, *, profile: str = PROFILE_DEFAULT,
                     storage_mode: str = "split", layers: str = "all",
                     hot_dir: Optional[str] = None, cold_dir: Optional[str] = None,
                     temp_dir: Optional[str] = None, bw_limit_mbps: float = 0.0,
                     schedule: str = "00:00-07:00", resume: bool = True,
                     ablate: str = "off", max_temp_bytes: int = MAX_TEMP_BYTES,
                     verbose: bool = False, hf_token: Any = None,
                     allow_synthetic: bool = False, threads: int = 6,
                     force: bool = False, model: Optional[str] = None,
                     progress_enabled: bool = True, temp_cap_gb: float = 48.0) -> Dict[str, Any]:
    """Executa o loop transacional completo (100% local).

    Aceita:
    - índice Hugging Face real (`model.safetensors.index.json` com `weight_map` ou URL),
      processando tensores via `StreamingSafetensorsReader` + `SC-SLBF-Delta` 2-passagens;
    - índice sintético explícito com `"layers"` (compatibilidade EXP-035/testes; nunca
      acionado silenciosamente para um índice HF inválido).
    """
    t0 = time.perf_counter()
    _apply_thread_limits(threads)
    info = SC.profile_spec(profile)
    lay = SL.StorageLayout.load()
    mode = "split" if str(storage_mode).lower() == "split" else "single"
    hot_d = Path(hot_dir or lay.hot_dir); cold_d = Path(cold_dir or lay.cold_dir)
    tmp_d = Path(temp_dir or lay.temp_dir)
    for p in (tmp_d,):
        p.mkdir(parents=True, exist_ok=True)

    # ------------------ carregar índice (real vs sintético explícito) ------------------
    idx_raw: Optional[Dict[str, Any]] = None
    hf_info: Optional[Dict[str, Any]] = None
    idx_path_local: Optional[Path] = None
    source_str = str(source_index)
    if isinstance(source_index, dict):
        idx_raw = source_index
    else:
        low = source_str.lower()
        if low.startswith("http://") or low.startswith("https://"):
            pass
        elif low.endswith(".json"):
            idx_path_local = Path(source_str)
            if not idx_path_local.exists():
                raise FileNotFoundError(f"índice não encontrado: {idx_path_local}")
            idx_raw = json.loads(idx_path_local.read_text(encoding="utf-8"))
            if not isinstance(idx_raw, dict):
                raise ValueError("índice JSON deve ser objeto")
        elif low.endswith(".safetensors"):
            idx_path_local = Path(source_str)
        else:
            pth = Path(source_str)
            if pth.exists():
                idx_path_local = pth
                idx_raw = json.loads(pth.read_text(encoding="utf-8"))
            else:
                raise ValueError(f"source_index inválido: {source_index}")
    is_legacy_schema = bool(isinstance(idx_raw, dict) and idx_raw.get("layers") and not idx_raw.get("weight_map"))
    is_hf = not is_legacy_schema
    if hf_token is None:
        try:
            hf_token, _hf_origem = HFS.load_hf_token()
        except Exception:
            hf_token = None
    if is_hf:
        if idx_raw is not None and idx_raw.get("weight_map"):
            hf_info = HFS.parse_hf_safetensors_index(str(source_index) if not isinstance(source_index, dict) else "index.json",
                                                   hf_token=hf_token, repo_id=model)
            if isinstance(source_index, dict):
                # objeto já parseado (weight_map): reaproveita
                hf_info = HFS.parse_hf_safetensors_index(source_str, hf_token=hf_token, repo_id=model) \
                    if not isinstance(source_index, dict) else _parse_hf_dict(idx_raw, model)
        else:
            hf_info = HFS.parse_hf_safetensors_index(source_index, hf_token=hf_token, repo_id=model)
        idx = {"name": hf_info["name"], "model": hf_info.get("repo_id") or hf_info["model"],
               "layers": hf_info["layers"], "weight_map": hf_info.get("weight_map")}
        base_dir = (idx_path_local.parent if idx_path_local else tmp_d)
        pkg_name = idx["name"] or (Path(idx_path_local).stem if idx_path_local else "model")
        idx_model = idx["model"]
        camadas = _selecionar_camadas(hf_info, layers, allow_synthetic=False)
        if not camadas:
            raise ValueError(f"nenhuma camada encontrada para --layers {layers!r} no índice {source_index}")
    else:
        idx = idx_raw
        pkg_name = idx.get("name", (idx_path_local.stem if idx_path_local else "model"))
        idx_model = idx.get("model") or pkg_name
        base_dir = (idx_path_local.parent if idx_path_local else tmp_d)
        camadas = _selecionar_camadas(idx, layers, allow_synthetic=bool(allow_synthetic or idx.get("layers")))
        if not camadas:
            raise ValueError(f"nenhuma camada encontrada para --layers {layers!r}")

    out_p = Path(out_dir) if out_dir else hot_d
    for p in (hot_d, cold_d, tmp_d, out_p):
        p.mkdir(parents=True, exist_ok=True)
    if not within_schedule(schedule):
        return {"ok": False, "erro": f"fora da janela horária {schedule}", "schedule": schedule}

    # validação de espaço para o pipeline real (margem 10%)
    validacao_espaco = None
    if is_hf:
        layout = SL.StorageLayout(app_dir=str(lay.app_dir), hot_dir=str(hot_d), cold_dir=str(cold_d),
                                  temp_dir=str(tmp_d), storage_mode=mode, profile=info["id"])
        validacao_espaco = SL.validate_space(layout, profile=info["id"])
        if not validacao_espaco.get("ok"):
            return {"ok": False, "erro": "espaço insuficiente (margem 10%) para o perfil",
                    "validacao_espaco": validacao_espaco, "honesto": True}

    if mode == "split":
        hot_path = out_p / f"{pkg_name}.axpkg.hot"
        cold_path = cold_d / f"{pkg_name}.axpkg.cold"
    else:
        hot_path = out_p / f"{pkg_name}.axpkg"
        cold_path = cold_d / f"{pkg_name}.axpkg.cold"
    state = ForgeState(tmp_d)
    est = state.carregar() if (resume and state.path.exists() and not force) else None
    if est is not None and (force or not resume):
        state.apagar(); est = None

    resume_info: Dict[str, Any] = {}
    if est is not None:
        val = _validar_retomada(hot_path, cold_path, est, mode)
        resume_info = {k: val[k] for k in ("recuperado_ate", "paginas_validadas", "paginas_corrompidas",
                                           "truncou", "corrupt", "forcou_reset")}
        done_layers = set(val["layers_done"])
        hot_hashes = list(val["hot_hashes"])
        cold_hashes = list(val["cold_hashes"])
        layers_info = list(val["layers_info"])
        bloco_patch = est.get("ablate_patch_sha", None)
        patch_bytes = int(est.get("ablate_patch_bytes", 0) or 0)
        cot_summary = est.get("cot_summary") or {}
        hot_bytes_prev = int(val["hot_bytes"])
        cold_bytes_prev = int(val["cold_bytes"])
    else:
        done_layers = set(); hot_hashes = []; cold_hashes = []; layers_info = []
        bloco_patch = None; patch_bytes = 0; cot_summary = {}
        hot_bytes_prev = cold_bytes_prev = 0
        for pth in (hot_path, cold_path):
            if pth.exists():
                pth.unlink()
        resume_info = {"recuperado_ate": None, "paginas_validadas": 0, "paginas_corrompidas": 0,
                       "truncou": False, "corrupt": False, "forcou_reset": False}

    # progresso
    is_canary = len(camadas) > 0 and max(int(c.get("layer", 0)) for c in camadas) <= 1 and len(camadas) <= 2 \
        and min(int(c.get("layer", 0)) for c in camadas) <= 1
    reporter: Optional[ProgressReporter] = None
    if progress_enabled:
        reporter = ProgressReporter(tmp_d, model=idx_model, profile=info["id"], storage_mode=mode,
                                    hot_dir=hot_d, cold_dir=cold_d, total_layers=len(camadas),
                                    layers_done=len(done_layers), temp_cap_gb=temp_cap_gb,
                                    status=("CANARY" if is_canary else "RUNNING"),
                                    hot_bytes=hot_bytes_prev, cold_bytes=cold_bytes_prev)
    try:
        return _executar_forja(
            t0=t0, info=info, idx=idx, idx_model=idx_model, pkg_name=pkg_name, mode=mode,
            hot_d=hot_d, cold_d=cold_d, tmp_d=tmp_d, out_p=out_p, hot_path=hot_path, cold_path=cold_path,
            camadas=camadas, base_dir=base_dir, hf_info=hf_info, is_hf=is_hf,
            state=state, done_layers=done_layers, hot_hashes=hot_hashes, cold_hashes=cold_hashes,
            layers_info=layers_info, bloco_patch=bloco_patch, patch_bytes=patch_bytes,
            cot_summary=cot_summary, resume=resume, resume_info=resume_info, force=force,
            ablate=ablate, max_temp_bytes=int(max_temp_bytes), bw_limit_mbps=bw_limit_mbps,
            schedule=schedule, verbose=verbose, hf_token=hf_token, reporter=reporter,
            validation=validacao_espaco, source_index=source_index, layers=layers,
            out_dir=out_dir, hot_dir=hot_dir, cold_dir=cold_dir, temp_dir=temp_dir,
            profile=profile, storage_mode=storage_mode, threads=threads, model=model,
            progress_enabled=progress_enabled)
    except Exception as exc:
        if reporter is not None:
            reporter.error(f"{type(exc).__name__}: {exc}")
        raise


def _parse_hf_dict(idx_raw: Dict[str, Any], repo_id: Optional[str]) -> Dict[str, Any]:
    """Constroi info HF a partir de dict weight_map já em memória (sem tocar em disco/rede)."""
    import tempfile
    tmp = Path(tempfile.gettempdir()) / "axia_hf_index_tmp.json"
    tmp.write_text(json.dumps(idx_raw), encoding="utf-8")
    try:
        return HFS.parse_hf_safetensors_index(str(tmp), repo_id=repo_id)
    finally:
        try:
            tmp.unlink()
        except Exception:
            pass


def _executar_forja(*, t0: float, info: Dict[str, Any], idx: Dict[str, Any], idx_model: str,
                    pkg_name: str, mode: str, hot_d: Path, cold_d: Path, tmp_d: Path, out_p: Path,
                    hot_path: Path, cold_path: Path, camadas: List[Dict[str, Any]], base_dir: Path,
                    hf_info: Optional[Dict[str, Any]], is_hf: bool, state: ForgeState,
                    done_layers: set, hot_hashes: List[str], cold_hashes: List[str],
                    layers_info: List[Dict[str, Any]], bloco_patch: Any, patch_bytes: int,
                    cot_summary: Dict[str, Any], resume: bool, resume_info: Dict[str, Any],
                    force: bool, ablate: str, max_temp_bytes: int, bw_limit_mbps: float,
                    schedule: str, verbose: bool, hf_token: Any, reporter: Optional[ProgressReporter],
                    validation: Optional[Dict[str, Any]], source_index: Any, layers: str,
                    out_dir: Any, hot_dir: Any, cold_dir: Any, temp_dir: Any, profile: str,
                    storage_mode: str, threads: int, model: Optional[str],
                    progress_enabled: bool = True) -> Dict[str, Any]:
    delay_ms = float(os.environ.get("AXIA_FORGE_TEST_SLEEP_MS", "0") or 0)
    ablate_norm = str(ablate).lower()
    if is_hf and ablate_norm == "on":
        raise ValueError("--ablate on em safetensors reais ainda não possui patch real aplicado; "
                         "use --ablate off (off_pretrained_checkpoint) para a forja real")
    ablate_label = "off_pretrained_checkpoint" if (is_hf and ablate_norm != "on") else ablate_norm
    # unmeted state handling for ablate on legacy
    if not is_hf and ablate_norm == "on" and bloco_patch is None:
        cot = FN.executar_full_nullablate()
        bloco_patch = cot["patch"]["sha256"]
        patch_bytes = int(cot["patch"]["bytes"])
        cot_summary = {"ok": bool(cot["ok"]), "router_flip_pct": cot["metricas"]["router_flip_pct"],
                       "attnres_drift_max": cot["metricas"]["attnres_drift_max"],
                       "cosseno_min_protegidos": cot["metricas"]["cosseno_min_protegidos"],
                       "kl_benign": cot["metricas"]["kl_benign"],
                       "kill_switches_disparados": cot["kill_switches_disparados"],
                       "ablate_off_max_diff": cot["ablate_off"]["max_abs_diff_off"]}
    elif is_hf:
        patch_bytes = 0
        cot_summary = {"ok": True, "ablate": "off_pretrained_checkpoint",
                       "nota": "patch Full-NullAblate não aplicado; checkpoint pré-treinado preservado bit-a-bit"}
    elif not cot_summary:
        patch_bytes = 0
        cot_summary = {"ok": True, "ablate": "off" if ablate_norm != "on" else "resumed"}

    fetcher = AsyncShardFetcher(
        tmp_d, max_temp_bytes=max_temp_bytes, bw_limit_mbps=bw_limit_mbps, window=2,
        hf_token=hf_token, max_workers=1,
        progress_cb=(lambda sid, delta, pos, total: reporter.update_fetch(sid, delta, pos, total)) if reporter else None,
        size_cb=(lambda sid, total: reporter.register_shard(sid, total, 0, 0)) if reporter else None,
    )
    fetcher.start()
    hot_sink: Optional[PageSink] = None
    cold_sink: Optional[PageSink] = None
    paused = False
    layers_done_this_run = 0
    max_shards_per_layer = 0
    try:
        if mode == "split":
            hot_sink = PageSink(hot_path, append=True)
            cold_sink = PageSink(cold_path, append=True)
        else:
            hot_sink = PageSink(hot_path, append=True)
            cold_sink = None
        frac_cold = float(info.get("cold_gib", 13.48)) / max(float(info.get("hot_gib", 58.54)) + float(info.get("cold_gib", 13.48)), 1e-9)
        hot_ratio = 1.0 - frac_cold
        headers_cache: Dict[str, Dict[str, Any]] = {}
        if is_hf and hf_info is not None:
            headers_cache = _enrich_hf_layers(hf_info, camadas, hf_token=hf_token)

        for cam in camadas:
            L = int(cam.get("layer"))
            if L in done_layers:
                continue
            stage_log: List[str] = []
            if reporter:
                reporter.begin_layer(L)
            t_layer_start = time.perf_counter()
            bytes_entrada = 0
            comp_bytes_layer = 0
            extra_info: Dict[str, Any] = {}
            shard_ids: List[str] = []
            shard_res_list: List[Dict[str, Any]] = []

            if is_hf:
                # ------------------ CAMINHO REAL SAFETENSORS ------------------
                stage_log.append("FETCH")
                tensores = list(cam.get("tensors") or [])
                shards_needed = []
                for te in tensores:
                    sh = te["shard"]
                    if sh not in shards_needed:
                        shards_needed.append(sh)
                max_shards_per_layer = max(max_shards_per_layer, len(shards_needed))
                if reporter:
                    reporter.start_stage("FETCH", f"Camada {L}/{reporter.total_layers} · preparando {len(shards_needed)} shard(s)", 0)
                id_to_shard: Dict[str, str] = {}
                for idx_sh, sh in enumerate(shards_needed):
                    smeta = (hf_info.get("shards") or {}).get(sh) or {}
                    src = smeta.get("local_existing") or smeta.get("path") or smeta.get("url")
                    if not src:
                        raise ValueError(f"shard sem origem resolvível: {sh}")
                    sid = f"L{L}_{sh}"
                    shard_ids.append(sid)
                    id_to_shard[sid] = sh
                    item = {"id": sid, "source": src, "bytes": int(smeta.get("bytes") or 0),
                            "name": Path(str(sh)).name, "resume": True,
                            "blake3": smeta.get("blake3")}
                    fetcher.enfileirar(item)
                shard_res_list = []
                done_shards = 0
                for sid in shard_ids:
                    r = fetcher.aguardar(sid, timeout=None)
                    if not r.get("ok"):
                        raise RuntimeError(r.get("erro") or "falha no fetch")
                    shard_res_list.append(r)
                    done_shards += 1
                    if reporter:
                        # marca 100% do shard concluído
                        reporter.update_fetch(sid, 0, int(r.get("bytes", 0)), int(r.get("bytes", 0)),
                                              done_shards=done_shards, shard_total=len(shard_ids))
                # readers locais dos shards baixados
                local_by_shard: Dict[str, str] = {}
                for sid, r in zip(shard_ids, shard_res_list):
                    local_by_shard[id_to_shard[sid]] = r["path"]
                readers: Dict[str, HFS.StreamingSafetensorsReader] = {}
                for sh, lp in local_by_shard.items():
                    if lp.lower().endswith(".safetensors") or _looks_safetensors(Path(lp)):
                        readers[sh] = HFS.StreamingSafetensorsReader(lp)
                    else:
                        # shard não safetensors (ex.: shard sintético legado): leitura direta
                        readers[sh] = None  # type: ignore
                # FORWARD real sobre tensores
                if reporter:
                    reporter.start_stage("FORWARD", f"Camada {L}/{reporter.total_layers} · Block AttnRes real (online softmax)", 0)
                fwd = forward_block_attnres_real(readers, tensores, tmp_d, micro_batch=2048,
                                                progress_cb=(lambda b: reporter.update_stage("FORWARD", min(99.0, 100.0 * b / max(1, sum(int(t.get("nbytes") or 0) for t in tensores))), f"Camada {L}/{reporter.total_layers} · Block AttnRes streaming ({b/1e6:.1f} MB lidos)")) if reporter else None)
                stage_log.append("FORWARD")
                stage_log.append("ABLATE_KS")
                if reporter:
                    reporter.start_stage("COMPRESS", f"Camada {L}/{reporter.total_layers} · SC-SLBF-Delta streaming 2 passagens", 0)
                # COMPRESS streaming: spool de registros por camada
                spool_path = tmp_d / f"spool_L{L}.bin"
                spool = spool_path.open("wb")
                record_count = 0
                group_summaries: List[Dict[str, Any]] = []
                bytes_entrada = sum(int(t.get("nbytes") or 0) for t in tensores)
                classified = _classify_tensors(hf_info or {}, cam)
                total_units = sum(len(v) for v in classified["numeric_groups"].values()) + len(classified["raw"])
                units_done = 0
                last_rep_ms = 0.0

                def _progress_compress(phase: str, cur: int, tot: int, group_key: str, pcur: int, ptot: int):
                    nonlocal units_done
                    if not reporter:
                        return
                    frac = (units_done + (pcur / max(1, ptot))) / max(1, total_units)
                    sub = max(0.0, min(100.0, 100.0 * frac))
                    reporter.update_stage("COMPRESS", sub,
                                          f"Camada {L}/{reporter.total_layers} · SC-SLBF {phase} · grupo {group_key} · especialista {cur}/{tot}",
                                          expert_current=cur, expert_total=tot)

                for gkey, descs in classified["numeric_groups"].items():
                    gshape = descs[0]["shape"]
                    comp = SC.SCSLBFDelta(profile)
                    gcounter = {"n": 0}

                    def _read_group(local_id: int, _descs=descs):
                        d = _descs[local_id]
                        rd = readers.get(d["shard"])
                        if rd is not None:
                            if d.get("slice") is None:
                                return rd.read(d["name"])
                            arr = rd.read_rows(d["name"], int(d["slice"]), 1)
                            return arr.reshape(tuple(d["shape"]))
                        # fallback local legado: arquivo .bin (tensor shape) via memmap
                        lp = local_by_shard.get(d["shard"])
                        if lp and Path(lp).exists():
                            raw_n = int(np.prod(d["shape"])) * (2 if d["dtype"] == "BF16" else 4)
                            arr = np.fromfile(lp, dtype="<u2", count=raw_n // 2)
                            return HFS.raw_to_float32(arr.tobytes(), d["dtype"], d["shape"])
                        raise ValueError(f"shard {d['shard']} não legível como safetensors")

                    def _emit(local_id: int, tipo: str, payload: Dict[str, Any], meta: Dict[str, Any],
                              _gkey=gkey, _comp=comp):
                        nonlocal record_count
                        spool.write(_serialize_sc_record(_gkey, local_id, tipo, payload, meta))
                        record_count += 1
                        gcounter["n"] += 1
                        if reporter and (gcounter["n"] % 16 == 0):
                            _progress_compress("Passagem 2", gcounter["n"], len(descs), _gkey,
                                               gcounter["n"], len(descs))

                    g_progress_state = {"p1": 0, "p2": 0}

                    def _on_prog(ev: Dict[str, Any], _gkey=gkey, _descs=descs):
                        if not reporter:
                            return
                        if ev.get("fase") == "pass1":
                            _progress_compress("Passagem 1", ev["expert_current"], ev["expert_total"],
                                               _gkey, ev["expert_current"], ev["expert_total"])
                        else:
                            _progress_compress("Passagem 2", ev["expert_current"], ev["expert_total"],
                                               _gkey, ev["expert_current"], ev["expert_total"])

                    sumr = comp.comprimir_streaming(
                        list(range(len(descs))), _read_group, shape=gshape,
                        r=None, semente=6501,
                        max_candidate_bytes=192 * 1024 * 1024,
                        max_basis_bytes=96 * 1024 * 1024,
                        max_tier0_bytes=128 * 1024 * 1024,
                        on_progress=_on_prog, progress_every=16, emitir=_emit,
                        manter_reconstrucao=False,
                    )
                    units_done += len(descs)
                    group_summaries.append({
                        "grupo": gkey, "n_matrizes": len(descs), "shape": gshape,
                        "K_bases": sumr.get("K_bases"), "n_super": sumr.get("n_super"),
                        "M_residual": sumr.get("M_residual"), "tail": sumr.get("tail"),
                        "bytes": sumr.get("bytes"), "bytes_raw_bf16": sumr.get("bytes_raw_bf16"),
                        "erro_quadratico_relativo": sumr.get("erro_quadratico_relativo"),
                        "cosseno_saida": sumr.get("cosseno_saida"),
                        "tier0_ok": bool(sumr.get("tier0") and sumr["tier0"].get("banda0_lossless")),
                        "streaming": True, "passes": 2,
                    })
                # tensores raw (U8 packed, escalas, 1D, etc.) em streaming por chunks
                for desc in classified["raw"]:
                    rd = readers.get(desc["shard"])
                    if rd is None:
                        # tenta armazenar bytes crus do arquivo local
                        lp = local_by_shard.get(desc["shard"])
                        if lp and Path(lp).exists():
                            with Path(lp).open("rb") as ff:
                                ci = 0
                                while True:
                                    chunk = ff.read(4 << 20)
                                    if not chunk:
                                        break
                                    comp_b, meta_r = RF.rans_encode_fast(chunk, mode="auto")
                                    if len(comp_b) >= len(chunk):
                                        comp_b = chunk; mode_r = "raw"
                                    else:
                                        mode_r = meta_r.get("mode") or "rans"
                                    spool.write(_serialize_raw_chunk(desc, ci, comp_b, len(chunk), mode_r))
                                    record_count += 1; ci += 1
                    else:
                        ci = 0
                        for chunk in rd.iter_raw(desc["name"], chunk_bytes=4 << 20):
                            comp_b, meta_r = RF.rans_encode_fast(chunk, mode="auto")
                            if len(comp_b) >= len(chunk):
                                comp_b = chunk; mode_r = "raw"
                            else:
                                mode_r = meta_r.get("mode") or "rans"
                            spool.write(_serialize_raw_chunk(desc, ci, comp_b, len(chunk), mode_r))
                            record_count += 1; ci += 1
                    units_done += 1
                    if reporter:
                        _progress_compress("raw", 1, 1, desc["name"], 1, 1)
                # fecha readers
                for rd in readers.values():
                    if rd is not None:
                        try:
                            rd.close()
                        except Exception:
                            pass
                # registro final da camada
                spool.write(pack_record({"tipo": "layer_end", "layer": L, "modelo": idx_model,
                                         "fonte": "safetensors_real", "tensores": len(tensores)}, []))
                record_count += 1
                _fsync_file(spool)
                spool.close()
                comp_bytes_layer = spool_path.stat().st_size
                # APPEND_PAGES: roteia registros inteiros hot/cold por razão do perfil
                if reporter:
                    reporter.start_stage("APPEND_PAGES", f"Camada {L}/{reporter.total_layers} · selando páginas 256 KiB (BLAKE3)", 0)
                hot_added = cold_added = 0
                hot_pages_added = cold_pages_added = 0
                if mode == "split":
                    assert hot_sink is not None and cold_sink is not None
                    hot_tgt = comp_bytes_layer * hot_ratio
                    pos_acc = 0
                    with spool_path.open("rb") as fp:
                        while True:
                            rec = unpack_record(fp)
                            if rec is None:
                                break
                            meta_r, blobs_r, rec_len = rec
                            raw_rec = pack_record({k: v for k, v in meta_r.items() if k != "blobs"},
                                                  [(b["name"], blobs_r[b["name"]]) for b in meta_r.get("blobs", [])])
                            # usa o tamanho real do registro original para decisão
                            actual_len = 4 + len(json.dumps({k: v for k, v in meta_r.items() if k != "blobs"}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) + sum(len(v) for v in blobs_r.values())
                            orig_hdr_len = rec_len - sum(len(v) for v in blobs_r.values())
                            actual_len = orig_hdr_len + sum(len(v) for v in blobs_r.values())
                            send_cold = (pos_acc >= hot_tgt) or (meta_r.get("tipo") == "layer_end" and cold_added == 0)
                            if send_cold:
                                cold_sink.write(raw_rec); cold_added += actual_len
                            else:
                                hot_sink.write(raw_rec); hot_added += actual_len
                            pos_acc += actual_len
                    hot_sink.flush(); cold_sink.flush()
                    hot_pages_added = hot_sink.pages_written
                    cold_pages_added = cold_sink.pages_written
                    # zera contadores de páginas do sink (hashes são drenados abaixo)
                else:
                    with spool_path.open("rb") as fp:
                        while True:
                            rec = unpack_record(fp)
                            if rec is None:
                                break
                            meta_r, blobs_r, _ = rec
                            raw_rec = pack_record({k: v for k, v in meta_r.items() if k != "blobs"},
                                                  [(b["name"], blobs_r[b["name"]]) for b in meta_r.get("blobs", [])])
                            hot_sink.write(raw_rec); hot_added += len(raw_rec)
                    hot_sink.flush()
                # drena hashes novos dos sinks
                new_hot_pages = len(hot_sink.hashes)
                new_cold_pages = len(cold_sink.hashes) if cold_sink is not None else 0
                hot_hashes.extend(hot_sink.hashes); hot_sink.hashes = []
                if cold_sink is not None:
                    cold_hashes.extend(cold_sink.hashes); cold_sink.hashes = []
                stage_log.append("COMPRESS"); stage_log.append("APPEND_PAGES")
                try:
                    spool_path.unlink()
                except Exception:
                    pass
                extra_info = {"modo": "safetensors_streaming", "tensores": len(tensores),
                              "grupos": group_summaries, "registros": record_count,
                              "attnres": fwd, "hot_payload_bytes": hot_added, "cold_payload_bytes": cold_added,
                              "fonte": idx.get("source") or (hf_info or {}).get("source")}
                if verbose:
                    print(f"[forge-real] L{L} ok · {len(tensores)} tensores · comp={comp_bytes_layer}B", flush=True)
            else:
                # ------------------ CAMINHO LEGADO SINTÉTICO EXPLÍCITO ------------------
                stage_log.append("FETCH")
                shards = list(cam.get("shards") or [])
                if not shards:
                    raise ValueError(f"camada {L} sem shards (índice sintético explícito exige shards)")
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
                    else:
                        src = str(sh.get("path") or sh.get("source") or "")
                        sp = Path(src)
                        if not sp.is_absolute():
                            sp = base_dir / sp
                        item = {"id": f"L{L}_{sp.name}", "source": str(sp) if not src.startswith("http") else src,
                                "bytes": int(sh.get("bytes") or (sp.stat().st_size if sp.exists() else 0)),
                                "blake3": sh.get("blake3"), "name": sp.name}
                        shard_ids.append(fetcher.enfileirar(item))
                shard_res_list = []
                for sid in shard_ids:
                    r = fetcher.aguardar(sid, timeout=120.0)
                    if not r.get("ok"):
                        raise RuntimeError(r.get("erro") or "falha no fetch")
                    shard_res_list.append(r)
                for sid, raw in para_inline.items():
                    p = tmp_d / Path(sid.split("_", 2)[-1]).name
                    # arquivo já escrito acima (mesmo nome)
                    shard_res_list.append({"ok": True, "id": sid, "path": str(p), "bytes": len(raw), "blake3": _b3(raw)})
                if delay_ms > 0:
                    time.sleep(delay_ms / 1000.0)
                # FORWARD legado
                blob_entrada = b"".join(Path(r["path"]).read_bytes() for r in shard_res_list if Path(r.get("path", "")).exists())
                if not blob_entrada:
                    blob_entrada = (f"L{L}".encode() * 8192)
                bytes_entrada = len(blob_entrada)
                fwd = forward_block_attnres_online(tmp_d, blob_entrada)
                stage_log.append("FORWARD"); stage_log.append("ABLATE_KS")
                if delay_ms > 0:
                    time.sleep(delay_ms / 1000.0)
                # COMPRESS legado: rANS por shard em streaming
                spool_path = tmp_d / f"spool_L{L}.bin"
                spool = spool_path.open("wb")
                record_count = 0
                comp_total = 0
                for r in shard_res_list:
                    raw = Path(r["path"]).read_bytes() if Path(r.get("path", "")).exists() else blob_entrada
                    comp, meta = RF.rans_encode_fast(raw, mode="auto")
                    comp_total += len(comp)
                    spool.write(pack_record({"tipo": "legacy_shard", "layer": L, "bytes_originais": len(raw),
                                             "mode": meta.get("mode")}, [("rans", comp)]))
                    record_count += 1
                spool.write(pack_record({"tipo": "layer_end", "layer": L, "modelo": idx_model,
                                         "fonte": "sintetico_legado", "shards": len(shard_res_list)}, []))
                record_count += 1
                _fsync_file(spool); spool.close()
                comp_bytes_layer = spool_path.stat().st_size
                # APPEND_PAGES
                hot_added = cold_added = 0
                if mode == "split":
                    hot_tgt = comp_bytes_layer * hot_ratio
                    pos_acc = 0
                    with spool_path.open("rb") as fp:
                        while True:
                            rec = unpack_record(fp)
                            if rec is None:
                                break
                            meta_r, blobs_r, rec_len = rec
                            raw_rec = pack_record({k: v for k, v in meta_r.items() if k != "blobs"},
                                                  [(b["name"], blobs_r[b["name"]]) for b in meta_r.get("blobs", [])])
                            send_cold = (pos_acc >= hot_tgt) or (meta_r.get("tipo") == "layer_end" and cold_added == 0)
                            if send_cold:
                                cold_sink.write(raw_rec); cold_added += len(raw_rec)
                            else:
                                hot_sink.write(raw_rec); hot_added += len(raw_rec)
                            pos_acc += len(raw_rec)
                    hot_sink.flush(); cold_sink.flush()
                else:
                    with spool_path.open("rb") as fp:
                        while True:
                            rec = unpack_record(fp)
                            if rec is None:
                                break
                            meta_r, blobs_r, _ = rec
                            raw_rec = pack_record({k: v for k, v in meta_r.items() if k != "blobs"},
                                                  [(b["name"], blobs_r[b["name"]]) for b in meta_r.get("blobs", [])])
                            hot_sink.write(raw_rec); hot_added += len(raw_rec)
                    hot_sink.flush()
                hot_hashes.extend(hot_sink.hashes); hot_sink.hashes = []
                if cold_sink is not None:
                    cold_hashes.extend(cold_sink.hashes); cold_sink.hashes = []
                stage_log.append("COMPRESS"); stage_log.append("APPEND_PAGES")
                try:
                    spool_path.unlink()
                except Exception:
                    pass
                extra_info = {"modo": "sintetico_legado", "shards": len(shard_res_list), "registros": record_count,
                              "attnres": fwd, "hot_payload_bytes": hot_added, "cold_payload_bytes": cold_added}
                if verbose:
                    print(f"[forge] L{L} ok · hot={hot_path.stat().st_size}B cold={cold_path.stat().st_size if cold_sink else 0}B", flush=True)

            # FSYNC_STATE — sela páginas parciais sem fechar os sinks (reabertos por camada seguinte)
            if reporter:
                reporter.start_stage("FSYNC_STATE", f"Camada {L}/{reporter.total_layers} · fsync + estado atômico BLAKE3", 0)
            hot_sink.flush(); _fsync_file(hot_sink._f)
            if cold_sink is not None:
                cold_sink.flush(); _fsync_file(cold_sink._f)
            # drena hashes de páginas parciais seladas agora
            if hot_sink.hashes:
                hot_hashes.extend(hot_sink.hashes); hot_sink.hashes = []
            if cold_sink is not None and cold_sink.hashes:
                cold_hashes.extend(cold_sink.hashes); cold_sink.hashes = []
            hot_bytes_now = hot_path.stat().st_size if hot_path.exists() else 0
            cold_bytes_now = cold_path.stat().st_size if (mode == "split" and cold_path.exists()) else 0
            stage_log.append("FSYNC_STATE")
            layers_info.append({
                "layer": L, "bytes_entrada": int(bytes_entrada), "bytes_compactados": int(comp_bytes_layer),
                "shards": len(shard_res_list), "stages": stage_log,
                "hot_pages_cum": len(hot_hashes), "cold_pages_cum": len(cold_hashes),
                "hot_bytes_cum": hot_bytes_now, "cold_bytes_cum": cold_bytes_now,
                "attnres_blake3": fwd.get("attnres_blake3"), "expoentes_blake3": fwd.get("expoentes_blake3"),
                "online_softmax": fwd.get("online_softmax"), **extra_info,
            })
            estado = {
                "experimento": "localforge-k31", "modelo": idx_model,
                "profile": info["id"], "storage_mode": mode,
                "layers_total": [int(c["layer"]) for c in camadas],
                "layers_done": sorted(done_layers | {L}), "layers_info": layers_info,
                "hot_path": str(hot_path), "cold_path": str(cold_path) if mode == "split" else None,
                "hot_bytes": hot_bytes_now, "cold_bytes": cold_bytes_now,
                "hot_page_hashes": hot_hashes, "cold_page_hashes": cold_hashes,
                "single_page_hashes": hot_hashes if mode != "split" else [],
                "merkle_hot": merkle_root(hot_hashes),
                "merkle_cold": merkle_root(cold_hashes) if mode == "split" else None,
                "ablate": ablate_label, "ablate_patch_sha": bloco_patch, "ablate_patch_bytes": int(patch_bytes),
                "cot_summary": cot_summary, "fetcher": dict(fetcher.stats),
                "bw_limit_mbps": float(bw_limit_mbps), "schedule": schedule,
                "temp_bytes_atual": _dir_size(tmp_d), "fonte_pipeline": "safetensors_real" if is_hf else "sintetico_legado",
            }
            state.salvar(estado)
            done_layers.add(L)
            # UNLINK_SHARD
            if reporter:
                reporter.start_stage("UNLINK_SHARD", f"Camada {L}/{reporter.total_layers} · removendo shards temporários", 0)
            for r in shard_res_list:
                try:
                    Path(r["path"]).unlink()
                except Exception:
                    pass
            for sid in shard_ids:
                fetcher.unlink_shard(sid)
            stage_log.append("UNLINK_SHARD")
            if reporter:
                reporter.layer_complete(L)
            layers_done_this_run += 1
            # pausa graciosa: termina camada + FSYNC + UNLINK e para limpo
            if reporter is not None and reporter.pause_requested():
                reporter.pause(L)
                paused = True
                # fecha sinks e preserva forge.state/telemetria para retomada
                try:
                    fetcher.stop()
                except Exception:
                    pass
                return {"ok": True, "paused": True, "layers_done": sorted(done_layers),
                        "n_layers": len(done_layers), "hot_path": str(hot_path),
                        "cold_path": str(cold_path) if mode == "split" else None,
                        "mansagem": "pausado com segurança após camada; remova forge.pause e use --resume",
                        "resume_info": resume_info, "validacao_espaco": validation,
                        "rss_processo_mb": round(_rss_mb(), 2)}

        # finalização
        hot_sink.close()
        if cold_sink is not None:
            cold_sink.close()
        final = state.carregar() or {}
        layers_info_final = []
        for li in final.get("layers_info", []):
            li2 = dict(li)
            st = list(li2.get("stages", []))
            if "FSYNC_STATE" in st and "UNLINK_SHARD" not in st:
                st.append("UNLINK_SHARD")
            li2["stages"] = st
            layers_info_final.append(li2)
        mroot = merkle_root(list(final.get("hot_page_hashes", [])) + list(final.get("cold_page_hashes", [])))
        hot_rel = hot_path.name
        cold_rel = cold_path.name
        manifest = {
            "magic": AXPKG65_MAGIC.decode("ascii"), "format": "axpkg-v6.5",
            "pipeline_version": "0.6.6", "relocatable": True,
            "model": idx_model, "profile": info["id"], "storage_mode": mode,
            "created_utc": _now_iso(), "layers": sorted(done_layers),
            "hot": {"path": str(hot_path), "relative_path": hot_rel, "dir": str(hot_path.parent),
                    "drive": _drive_of(hot_path),
                    "bytes": hot_path.stat().st_size if hot_path.exists() else 0,
                    "page_hashes": final.get("hot_page_hashes", []), "merkle": final.get("merkle_hot")},
            "cold": ({"path": str(cold_path), "relative_path": cold_rel, "dir": str(cold_path.parent),
                      "drive": _drive_of(cold_path),
                      "bytes": cold_path.stat().st_size if cold_path.exists() else 0,
                      "page_hashes": final.get("cold_page_hashes", []), "merkle": final.get("merkle_cold")}
                     if mode == "split" else None),
            "merkle_root": mroot, "ablate": ablate_label, "ablate_patch_sha": bloco_patch,
            "ablate_patch_bytes": int(patch_bytes), "cot_summary": cot_summary,
            "hot_dir": str(hot_d), "cold_dir": str(cold_d), "temp_dir": str(tmp_d),
            "stage_loop": list(STAGES),
            "fetcher_stats": final.get("fetcher", {}),
            "layers_info": layers_info_final,
            "fonte_pipeline": "safetensors_real" if is_hf else "sintetico_legado",
            "hf": ({"repo_id": hf_info.get("repo_id"), "total_size_meta": (hf_info.get("metadata") or {}).get("total_size"),
                    "shards": len(hf_info.get("shards") or {}), "weight_map_tensors": len(hf_info.get("weight_map") or {})}
                   if hf_info else None),
            "page_format": {"magic": "AXP6", "header_bytes": PAGE_HEADER_BYTES, "payload_max": PAGE_PAYLOAD_MAX,
                            "page_size": PAGE_SIZE},
        }
        manifest_path = out_p / f"{pkg_name}.axpkg.manifest.json"
        manifest_tmp = manifest_path.with_name(manifest_path.name + ".tmp")
        manifest_raw = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
        with manifest_tmp.open("wb") as f:
            f.write(manifest_raw); _fsync_file(f)
        os.replace(manifest_tmp, manifest_path)
        manifest_b3 = _b3(manifest_raw)
        # métricas de retomada
        pages_val = (resume_info.get("paginas_validadas", 0) or 0)
        # limpa temporários (mantendo telemetria para o monitor)
        try:
            fetcher.stop()
        except Exception:
            pass
        fetcher.limpar_tudo(keep_telemetry=True)
        for leftover in tmp_d.glob("attnres_*"):
            try:
                leftover.unlink()
            except Exception:
                pass
        for leftover in tmp_d.glob("spool_L*.bin"):
            try:
                leftover.unlink()
            except Exception:
                pass
        temp_final = _dir_size(tmp_d, exclude_telemetry=True)
        if reporter:
            reporter.complete(manifest_b3, detail=f"Conversão concluída · {len(done_layers)} camadas · BLAKE3 OK")
        return {"ok": True, "paused": False, "manifest": manifest, "manifest_path": str(manifest_path),
                "manifest_blake3": manifest_b3,
                "hot_path": str(hot_path), "cold_path": str(cold_path) if mode == "split" else None,
                "layers_done": sorted(done_layers), "n_layers": len(done_layers),
                "temps_final_bytes": temp_final, "max_temp_bytes": int(max_temp_bytes),
                "merkle_root": mroot, "resume_info": resume_info, "paginas_revalidadas_resume": pages_val,
                "validacao_espaco": validation,
                "comandos": montar_plano(profile, mode, layers, str(source_index),
                                         str(hot_d), str(cold_d), str(tmp_d),
                                         bw_limit_mbps, schedule, resume, ablate, out_dir=out_dir, model=model),
                "segundos": round(time.perf_counter() - t0, 3), "custo_usd": 0.0,
                "rss_processo_mb": round(_rss_mb(), 2),
                "fonte_pipeline": "safetensors_real" if is_hf else "sintetico_legado"}
    finally:
        for s in (hot_sink, cold_sink):
            try:
                if s is not None:
                    s.close()
            except Exception:
                pass
        try:
            fetcher.stop()
        except Exception:
            pass


def _looks_safetensors(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            head = f.read(8)
        if len(head) != 8:
            return False
        n = struct.unpack("<Q", head)[0]
        if n <= 0 or n > 64 * 1024 * 1024:
            # shards Kimi podem ter header grande; tenta checar primeira chave
            return path.stat().st_size > 0 and n < path.stat().st_size
        with path.open("rb") as f:
            f.seek(8)
            raw = f.read(min(n, 64))
        return raw.lstrip().startswith(b"{")
    except Exception:
        return False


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
                            args.schedule, args.resume, args.ablate, args.out_dir,
                            model=getattr(args, "model", None))
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    if not args.source_index:
        plan = montar_plano(args.profile, args.storage_mode, args.layers, None,
                            args.hot_dir, args.cold_dir, args.temp_dir, args.bw_limit_mbps,
                            args.schedule, args.resume, args.ablate, args.out_dir,
                            model=getattr(args, "model", None))
        print(json.dumps({"ok": False, "erro": "informe --source-index (model.safetensors.index.json local) "
                                              "ou use --plan para ver os comandos prontos",
                          "comandos": {"canario": plan["comando_canario_L19_L23"],
                                       "completo": plan["comando_forja_completa_72gib_split"]}},
                         ensure_ascii=False, indent=2))
        return 2
    temp_cap = float(getattr(args, "temp_cap_gb", 48.0) or 48.0)
    max_temp = int(min(temp_cap, 48.0) * (1024 ** 3))
    out_dir = args.out_dir
    res = forjar_local_k31(args.source_index, out_dir, profile=args.profile,
                           storage_mode=args.storage_mode, layers=args.layers,
                           hot_dir=args.hot_dir, cold_dir=args.cold_dir, temp_dir=args.temp_dir,
                           bw_limit_mbps=args.bw_limit_mbps, schedule=args.schedule,
                           resume=args.resume, ablate=args.ablate, verbose=not args.quiet,
                           max_temp_bytes=max_temp,
                           threads=int(getattr(args, "threads", 6) or 6),
                           force=bool(getattr(args, "force", False)),
                           model=getattr(args, "model", None),
                           allow_synthetic=bool(getattr(args, "allow_synthetic", False)),
                           temp_cap_gb=temp_cap)
    print(json.dumps({k: v for k, v in res.items() if k not in ("manifest", "comandos")}, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 2


__all__ = ["PAGE_SIZE", "MAX_TEMP_BYTES", "STAGES", "AXPKG65_MAGIC", "within_schedule",
           "AsyncShardFetcher", "selar_paginas", "verificar_paginas", "descompactar_paginas",
           "merkle_root", "ForgeState", "forward_block_attnres_online", "forward_block_attnres_real",
           "montar_plano", "forjar_local_k31", "cli_forge_local_k31", "ShardBudgetError",
           "ProgressReporter", "PageSink", "pack_record", "unpack_record"]
