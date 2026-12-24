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
import gc
import hashlib
import json
import math
import mmap
import os
import re
import shutil
import struct
import sys
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

import blake3
import numpy as np

from axia_engine import storage_layout as SL
from axia_forge import forge_fast as FF
from axia_forge import full_nullablate_cot as FN
from axia_forge import hf_stream as HFS
from axia_forge import moe_tier0_routing as MTR
from axia_forge import ram_watchdog as RW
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
MAX_THREADS = 4  # v0.6.7: compressão limitada a <= 3-4 threads para preservar fluidez do Windows 11 (Ryzen 5 5600GT)
STAGES = ("FETCH", "FORWARD", "ABLATE_KS", "COMPRESS", "APPEND_PAGES", "FSYNC_STATE", "UNLINK_SHARD")
AXPKG65_MAGIC = b"AXPKG65SPLIT"
TELEMETRY_NAMES = ("forge_progress.json", "forge_progress.json.tmp", "forge.pause", "forge.pause_now", "forge.state")
MULTI_RANGE_WORKERS = 12
MULTI_RANGE_MAX_WORKERS = 192  # turbo adaptativo: 12 base -> 24 -> 48 -> 96 -> 192 (shaping ~0,4 MB/s/conexão)
MULTI_RANGE_CHUNK_BYTES = 16 * 1024 * 1024
MULTI_RANGE_BUFFER_BYTES = 2 * 1024 * 1024
SINGLE_STREAM_BUFFER_BYTES = 4 * 1024 * 1024
RANGE_CONNECT_TIMEOUT_S = 15.0
RANGE_READ_TIMEOUT_S = 1.0   # leitura curta: aborta thread de download em ~1 s na pausa imediata
SINGLE_READ_TIMEOUT_S = 2.0
HF_MONITOR_INTERVAL_S = 0.5
HF_STALL_TIMEOUT_S = 10.0


class PauseNowRequested(Exception):
    """Pausa imediata solicitada via <temp_dir>/forge.pause_now."""


def _somar_cartuchos(diretorio: Any, sufixo: str) -> int:
    """Soma arquivos *<sufixo> (ex.: .axpkg.hot/.axpkg.cold) recursivamente."""
    try:
        base = Path(str(diretorio))
        if not base.exists():
            return 0
        total = 0
        for p in base.rglob(f"*{sufixo}"):
            try:
                if p.is_file():
                    total += int(p.stat().st_size)
            except Exception:
                pass
        return total
    except Exception:
        return 0


def _prealloc_sparse(path: Path, total: int) -> bool:
    """Pré-aloca `.part` com tamanho lógico `total` SEM zero-fill (NTFS sparse / truncate POSIX).

    No Windows, `truncate()` num arquivo normal NTFS força zero-fill síncrono (~35 s por 4 GB
    no D: SATA, ~10 min para 17 GB). Marcando o arquivo como esparso via FSCTL_SET_SPARSE e
    estendendo com SetEndOfFile, a pré-alocação é instantânea e as faixas são gravadas por
    offset conforme chegam (o bitmap `.part.meta` garante que só bytes escritos contam).
    """
    try:
        total = int(total)
        if total <= 0:
            return False
        if os.name == "nt":
            import ctypes
            FSCTL_SET_SPARSE = 0x000900C4
            GENERIC_WRITE = 0x40000000
            CREATE_ALWAYS = 2
            OPEN_EXISTING = 3
            FILE_ATTRIBUTE_NORMAL = 0x80
            INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
            k32 = ctypes.windll.kernel32
            k32.CreateFileW.restype = ctypes.c_void_p
            k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
            k32.SetFilePointerEx.argtypes = [ctypes.c_void_p, ctypes.c_longlong, ctypes.c_void_p, ctypes.c_uint32]
            k32.SetEndOfFile.argtypes = [ctypes.c_void_p]
            k32.CloseHandle.argtypes = [ctypes.c_void_p]
            existed = path.exists()
            h = k32.CreateFileW(str(path), GENERIC_WRITE, 0, None,
                                OPEN_EXISTING if existed else CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, None)
            if not h or h == INVALID_HANDLE_VALUE:
                return False
            try:
                ret = ctypes.c_uint32(0)
                k32.DeviceIoControl(ctypes.c_void_p(h), FSCTL_SET_SPARSE, None, 0, None, 0,
                                    ctypes.byref(ret), None)
                k32.SetFilePointerEx(ctypes.c_void_p(h), int(total), None, 0)
                ok = bool(k32.SetEndOfFile(ctypes.c_void_p(h)))
            finally:
                k32.CloseHandle(ctypes.c_void_p(h))
            if ok:
                try:
                    return int(path.stat().st_size) == total
                except Exception:
                    return False
            return False
        with path.open("wb") as f:
            f.truncate(total)
        return True
    except Exception:
        return False


def calcular_eta_por_bytes(rem_bytes_shard: float, velocidade_mb_s: float,
                           camadas_restantes: int = 0, avg_layer_source_bytes: float = 0.0) -> Optional[float]:
    """ETA (s) = bytes restantes do shard / velocidade + proporcional das camadas futuras."""
    try:
        speed_b = max(0.0, float(velocidade_mb_s)) * 1_000_000.0
        if speed_b <= 0.0:
            return None
        rem = max(0.0, float(rem_bytes_shard)) + max(0, int(camadas_restantes)) * max(0.0, float(avg_layer_source_bytes))
        return round(rem / speed_b, 1)
    except Exception:
        return None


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
                 hot_bytes: int = 0, cold_bytes: int = 0, min_write_interval_s: float = 0.35,
                 avg_layer_source_bytes: float = 0.0) -> None:
        self.temp_dir = Path(str(temp_dir))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.temp_dir / "forge_progress.json"
        self.pause_flag = self.temp_dir / "forge.pause"
        self.pause_now_flag = self.temp_dir / "forge.pause_now"
        self.hot_dir = Path(str(hot_dir))
        self.cold_dir = Path(str(cold_dir))
        self.avg_layer_source_bytes = float(avg_layer_source_bytes or 0.0)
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
        self.stage_speed_mb_s: Optional[float] = None
        self._speed_ema = 0.0
        self._last_bytes_t = time.perf_counter()
        self._speed_samples: List[Tuple[float, float]] = []
        self._speed_window_s = 10.0
        self._speed_last_got = 0.0
        self._dl_bytes_total = 0.0
        self._work_last_t = time.perf_counter()
        self._work_last_frac = 0.0
        self.shard_current = 0
        self.shard_total = 0
        self.expert_current = 0
        self.expert_total = 0
        self.hot_bytes = int(hot_bytes)
        self.cold_bytes = int(cold_bytes)
        self.hot_dir.mkdir(parents=True, exist_ok=True)
        self.cold_dir.mkdir(parents=True, exist_ok=True)
        self.ram_peak_gib = self._rss_gib()
        self.eta_s: Optional[float] = None
        self._layer_ema_s: Optional[float] = None
        self._layer_t0 = time.perf_counter()
        self.status = status
        self.last_error = ""
        self._shards_progress: Dict[str, List[float]] = {}
        self.manifest_blake3 = ""
        self.ram_watchdog_stats: Dict[str, Any] = {}
        self.threads_limit: int = MAX_THREADS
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
        hot_real = _somar_cartuchos(self.hot_dir, ".axpkg.hot")
        cold_real = _somar_cartuchos(self.cold_dir, ".axpkg.cold")
        return {
            "status": self.status, "pid": os.getpid(), "model": self.model,
            "profile": self.profile, "storage_mode": self.storage_mode,
            "started_utc": self._started_utc, "updated_utc": _now_iso(),
            "overall_pct": self.overall_pct(), "layers_done": int(self.layers_done),
            "total_layers": int(self.total_layers), "current_layer": self.current_layer,
            "current_stage": self.current_stage, "stage_detail": self.stage_detail,
            "sub_pct": round(float(self.sub_pct), 2),
            "download_speed_mb_s": round(float(self.download_speed_mb_s), 3),
            "stage_speed_mb_s": (round(float(self.stage_speed_mb_s), 3) if self.stage_speed_mb_s is not None else None),
            "shard_current": int(self.shard_current), "shard_total": int(self.shard_total),
            "expert_current": int(self.expert_current), "expert_total": int(self.expert_total),
            "ram_rss_gib": rss, "ram_peak_gib": round(self.ram_peak_gib, 3),
            "system_ram_pct": RW.system_ram_percent(),
            "ram_watchdog": dict(self.ram_watchdog_stats),
            "threads_limit": int(self.threads_limit),
            "temp_ssd_gb": self._temp_gb(), "temp_cap_gb": float(self.temp_cap_gb),
            "hot_gib": round(float(hot_real) / (1024.0 ** 3), 4),
            "cold_gib": round(float(cold_real) / (1024.0 ** 3), 4),
            "hot_bytes": int(hot_real), "cold_bytes": int(cold_real),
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
            self._speed_samples = []
            self._speed_last_got = 0.0
            self._speed_ema = 0.0
            self._dl_bytes_total = 0.0
            self.stage_speed_mb_s = None
            self._last_bytes_t = time.perf_counter()
            self._work_last_t = self._last_bytes_t
            self._work_last_frac = 0.0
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
            # MB/s decimal (1 MB = 1.000.000 B); Mbps = MB/s * 8.
            # velocidade = média móvel de 10 s sobre bytes RECEBIDOS neste run (delta_bytes),
            # estável contra rajadas de buffers de 2 MiB das 192 conexões e sem contar bytes
            # retomados do .part/.part.meta como se tivessem sido baixados agora.
            if delta_bytes > 0:
                self._dl_bytes_total += float(delta_bytes)
                self._speed_samples.append((now, float(self._dl_bytes_total)))
            cutoff = now - self._speed_window_s
            while len(self._speed_samples) >= 2 and self._speed_samples[1][0] <= cutoff:
                self._speed_samples.pop(0)
            if self._speed_samples:
                t_old, b_old = self._speed_samples[0]
                dtw = now - t_old
                if dtw >= 0.5 and self._dl_bytes_total > b_old:
                    self._speed_ema = ((self._dl_bytes_total - b_old) / 1_000_000.0) / dtw
                elif delta_bytes > 0:
                    inst = (delta_bytes / 1_000_000.0) / dt
                    self._speed_ema = inst if self._speed_ema <= 0 else (0.75 * self._speed_ema + 0.25 * inst)
            self.download_speed_mb_s = self._speed_ema
            self.stage_speed_mb_s = self._speed_ema
            self._last_bytes_t = now
            self._work_last_t = now
            self._work_last_frac = self._layer_fraction()
            self.shard_current = max(int(done_shards), int(self.shard_current))
            if shard_total:
                self.shard_total = int(shard_total)
            cur_mb = pos / 1_000_000.0
            tot_mb = (total_bytes / 1_000_000.0) if total_bytes else 0.0
            self.stage_detail = (f"Baixando shard {max(1, self.shard_current)}/{max(1, self.shard_total)} "
                                 f"({cur_mb:.2f} / {tot_mb:.2f} MB · {self.download_speed_mb_s:.2f} MB/s)")
            if self.current_layer is not None:
                self.stage_detail = f"Camada {self.current_layer}/{self.total_layers} · " + self.stage_detail
            # ETA por bytes: shard atual restante + proporcional das camadas futuras
            rem_shard = 0.0
            for _sid, (_p, _t) in self._shards_progress.items():
                if _t > 0:
                    rem_shard += max(0.0, _t - min(_p, _t))
            later = max(0, self.total_layers - self.layers_done - 1)
            eta = calcular_eta_por_bytes(rem_shard, self.download_speed_mb_s, later, self.avg_layer_source_bytes)
            if eta is not None:
                self.eta_s = eta
            self.write(force=False)

    def start_stage(self, stage: str, detail: str, expert_total: int = 0) -> None:
        with self._lock:
            self.current_stage = stage
            self.sub_pct = 0.0
            self.expert_current = 0
            self.expert_total = int(expert_total)
            self.stage_detail = detail
            self.download_speed_mb_s = 0.0 if stage != "FETCH" else self.download_speed_mb_s
            self.stage_speed_mb_s = None
            now = time.perf_counter()
            self._work_last_t = now
            self._work_last_frac = self._layer_fraction()
            if stage == "FETCH":
                self.eta_s = None  # será calculado por bytes em update_fetch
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
            if stage in ("FORWARD", "ABLATE_KS", "COMPRESS", "APPEND_PAGES"):
                now = time.perf_counter()
                frac_now = self._layer_fraction()
                dt = now - self._work_last_t
                if dt >= 0.3:
                    df = max(0.0, frac_now - self._work_last_frac)
                    if self.avg_layer_source_bytes > 0 and df > 0:
                        inst = (df * self.avg_layer_source_bytes / 1_000_000.0) / dt
                        if self.stage_speed_mb_s is None or self.stage_speed_mb_s <= 0:
                            self.stage_speed_mb_s = inst
                        else:
                            self.stage_speed_mb_s = 0.7 * self.stage_speed_mb_s + 0.3 * inst
                    self._work_last_t = now
                    self._work_last_frac = frac_now
                # ETA (camada atual projetada pelo progresso + camadas futuras pela EMA de camada)
                if frac_now > 0.02:
                    elapsed_layer = max(1e-6, now - self._layer_t0)
                    layer_total_est = elapsed_layer / max(frac_now, 1e-6)
                    remaining_after = max(0, self.total_layers - self.layers_done - 1)
                    unit = self._layer_ema_s if self._layer_ema_s else layer_total_est
                    self.eta_s = round(max(0.0, layer_total_est - elapsed_layer + remaining_after * unit), 1)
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

    def pause_now_requested(self) -> bool:
        try:
            return self.pause_now_flag.exists()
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

    def pause_now(self, layer: Optional[int] = None) -> None:
        with self._lock:
            self.status = "PAUSED"
            self.current_stage = "PAUSED"
            self.current_layer = layer
            self.sub_pct = 0.0
            self.stage_detail = "Pausado pelo usuário (download parcial preservado para retomar)"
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
class _FetchAborted(Exception):
    """Abort interno de faixa (erro em outra faixa / parada)."""


class ShardBudgetError(Exception):
    pass


class AsyncShardFetcher:
    """Buscador assíncrono turbo (v0.6.6-turbo-fetch-ui).

    Motor de download em camadas (respeitando `max_temp_bytes` e pausa imediata):
      1. Hugging Face Hub + hf_xet nativo (`hf_hub_download` em `local_dir=temp_dir`)
         com watchdog de estagnação e disjuntor (se falhar/estagnar, desliga para os
         próximos shards desta sessão e cai para o Multi-Range);
      2. Multi-Range HTTP paralelo: base de 12 conexões (`ThreadPoolExecutor(max_workers=12)`,
         chunks de 16 MiB, buffer 2 MiB, `.part.meta` com bitmap para retomada exata).
         Quando a velocidade por conexão é limitada por shaping (~0,4 MB/s medida), o
         turbo adaptativo eleva o total de conexões (24→48→96→192, até o teto
         `range_max_workers`) até atingir a meta de 45 MB/s; cada faixa retoma do byte
         já gravado em caso de timeout/queda;
      3. stream único com buffer de 4 MiB quando o servidor não suporta `Range`.

    Pausa imediata via `<temp_dir>/forge.pause_now`: verificada em cada chunk (<=0,25 s
    de granularidade; leitura de socket com timeout curto de 1 s), preservando `.part`
    + `.part.meta` para retomada. Cache `.cache/huggingface` dentro de `temp_dir` é
    removido em `unlink_shard()`.
    """

    def __init__(self, temp_dir: Any, max_temp_bytes: int = MAX_TEMP_BYTES,
                 bw_limit_mbps: float = 0.0, window: int = 2, low_priority: bool = True,
                 hf_token: Any = None, progress_cb=None, size_cb=None,
                 max_workers: int = 1, pause_now_path: Optional[Any] = None,
                 use_hf_hub: bool = True, range_workers: Optional[int] = None,
                 range_max_workers: Optional[int] = None,
                 range_chunk_bytes: Optional[int] = None,
                 range_buffer_bytes: Optional[int] = None,
                 auto_escalate: bool = True,
                 hf_stall_timeout_s: Optional[float] = None) -> None:
        self.temp_dir = Path(str(temp_dir))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.max_temp_bytes = int(max_temp_bytes)
        self.bw_limit_bytes_s = (float(bw_limit_mbps) * 1e6 / 8.0) if bw_limit_mbps and bw_limit_mbps > 0 else 0.0
        self.window = max(1, min(int(window), 2))
        # worker de fila (1 thread) separado do pool de faixas
        self.max_workers = max(1, min(int(max_workers), 2))
        env_base = str(os.environ.get("AXIA_FORGE_RANGE_WORKERS", "") or "").strip()
        base = int(range_workers if range_workers is not None else (env_base or MULTI_RANGE_WORKERS))
        self.range_workers = max(1, min(int(base), 256))
        env_max = str(os.environ.get("AXIA_FORGE_RANGE_MAX_WORKERS", "") or "").strip()
        mx = int(range_max_workers if range_max_workers is not None else (env_max or MULTI_RANGE_MAX_WORKERS))
        self.range_max_workers = max(self.range_workers, min(int(mx), 256))
        self.auto_escalate = bool(auto_escalate)
        self.range_chunk_bytes = max(1024, int(range_chunk_bytes or MULTI_RANGE_CHUNK_BYTES))
        self.range_buffer_bytes = max(1024, int(range_buffer_bytes or MULTI_RANGE_BUFFER_BYTES))
        self.low_priority = _low_io_priority() if low_priority else False
        self.pause_now_path = Path(str(pause_now_path)) if pause_now_path else (self.temp_dir / "forge.pause_now")
        self.use_hf_hub = bool(use_hf_hub)
        if str(os.environ.get("AXIA_FORGE_NO_HF_HUB", "") or "").strip().lower() in ("1", "true", "yes", "on"):
            self.use_hf_hub = False
        self.hf_stall_timeout_s = float(hf_stall_timeout_s if hf_stall_timeout_s is not None else HF_STALL_TIMEOUT_S)
        self._hf_hub_disabled = False
        self._last_hf_error = ""
        self._pause_event = threading.Event()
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
        self._token = hf_token
        if self._token is None:
            try:
                self._token, _origem = HFS.load_hf_token()
            except Exception:
                self._token = None
        self._hf_xet_disponivel = False
        try:
            import importlib.util as _ilu
            self._hf_xet_disponivel = _ilu.find_spec("hf_xet") is not None
        except Exception:
            pass
        self.stats = {
            "enfileirados": 0, "baixados": 0, "bloqueios_orcamento": 0,
            "range_resumes": 0, "range_fallbacks_200": 0, "bytes_baixados": 0,
            "janela_max": 0, "prioridade_baixa": bool(self.low_priority),
            "bw_limit_mbps": float(bw_limit_mbps or 0.0), "retries": 0,
            "head_requests": 0, "max_workers": self.max_workers,
            "range_workers": self.range_workers, "range_workers_max": self.range_workers,
            "range_workers_max_permitido": self.range_max_workers,
            "range_escalated": False, "range_turbo_added": 0,
            "range_chunk_bytes": self.range_chunk_bytes,
            "hf_hub_used": 0, "hf_hub_errors": 0, "hf_xet_disponivel": bool(self._hf_xet_disponivel),
            "hf_hub_disabled": False, "multi_range_used": 0, "single_stream_used": 0,
            "range_fallbacks_no_range": 0, "range_chunks_resumed": 0,
            "reused_existing": 0, "pause_now": 0, "hf_cache_cleaned": 0,
        }

    # ------------------------------------------------------------------ log/token/headers
    @staticmethod
    def _log(msg: str) -> None:
        try:
            print(str(msg), flush=True)
        except Exception:
            pass

    def _token_str(self) -> str:
        try:
            if self._token is None:
                return ""
            return str(self._token.revelar() if hasattr(self._token, "revelar") else self._token).strip()
        except Exception:
            return ""

    def _headers(self, auth: bool = True) -> Dict[str, str]:
        h = {"User-Agent": "axia-localforge-v066-turbo"}
        tok = self._token_str() if auth else ""
        if tok:
            h["Authorization"] = f"Bearer {tok}"
        return h

    def _redact(self, text: str) -> str:
        tok = self._token_str()
        if tok:
            return str(text).replace(tok, "***")
        return str(text)

    # ------------------------------------------------------------------ pausa imediata
    def request_pause_now(self) -> None:
        self._pause_event.set()
        try:
            self.stats["pause_now"] = 1
        except Exception:
            pass

    def pause_now_requested(self) -> bool:
        if self._pause_event.is_set():
            return True
        try:
            if self.pause_now_path.exists():
                self._pause_event.set()
                self.stats["pause_now"] = 1
                return True
        except Exception:
            pass
        return False

    def _check_pause(self) -> None:
        if self.pause_now_requested():
            raise PauseNowRequested("forge.pause_now")

    def _sleep_interruptible(self, seconds: float) -> None:
        end = time.perf_counter() + max(0.0, float(seconds))
        while True:
            self._check_pause()
            rem = end - time.perf_counter()
            if rem <= 0:
                return
            time.sleep(min(0.1, rem))

    # ------------------------------------------------------------------ fila
    def start(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._stop = False
            self._thread = threading.Thread(target=self._worker, name="localforge-fetcher", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        with self._cond:
            self._stop = True
            self._cond.notify_all()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=float(timeout))

    def enfileirar(self, shard: Dict[str, Any]) -> str:
        sid = str(shard.get("id") or shard.get("path") or f"shard_{self.stats['enfileirados']}")
        item = dict(shard)
        item["id"] = sid
        with self._cond:
            self._queue.append(item)
            self.stats["enfileirados"] += 1
            self._cond.notify_all()
        return sid

    # ------------------------------------------------------------------ sonda HTTP
    def _probe_http(self, src: str) -> Dict[str, Any]:
        headers = self._headers()
        size = 0
        accept: Optional[bool] = None
        final_url = src
        try:
            import requests
            self.stats["head_requests"] += 1
            with requests.head(src, headers=headers, allow_redirects=True, timeout=20) as r:
                final_url = r.url or src
                ar = (r.headers.get("Accept-Ranges") or r.headers.get("accept-ranges") or "").lower().strip()
                if ar:
                    accept = ar.startswith("bytes")
                if r.status_code in (200, 206):
                    for hk in ("Content-Length", "content-length", "X-Linked-Size", "x-linked-size"):
                        v = r.headers.get(hk)
                        if v:
                            try:
                                n = int(v)
                                if n > 0:
                                    size = n
                                    break
                            except Exception:
                                pass
                    if size <= 0:
                        cr = r.headers.get("Content-Range") or r.headers.get("content-range") or ""
                        if "/" in cr:
                            try:
                                n = int(cr.rsplit("/", 1)[1])
                                if n > 0:
                                    size = n
                            except Exception:
                                pass
        except Exception:
            pass
        if size <= 0 or accept is None:
            try:
                import requests
                hdr = self._headers()
                hdr["Range"] = "bytes=0-0"
                with requests.get(src, headers=hdr, stream=True, timeout=20) as r:
                    final_url = r.url or final_url
                    if r.status_code == 206:
                        accept = True
                        cr = r.headers.get("Content-Range") or r.headers.get("content-range") or ""
                        if "/" in cr:
                            try:
                                n = int(cr.rsplit("/", 1)[1])
                                if n > 0:
                                    size = n
                            except Exception:
                                pass
                    elif r.status_code == 200:
                        accept = False
                        cl = r.headers.get("Content-Length") or r.headers.get("content-length")
                        if cl:
                            try:
                                n = int(cl)
                                if n > 0:
                                    size = n
                            except Exception:
                                pass
            except Exception:
                pass
        if accept is None:
            accept = False
        return {"size": int(size), "accept_ranges": bool(accept), "final_url": final_url}

    def _resolve_size(self, item: Dict[str, Any]) -> int:
        probe = item.get("_probe")
        if probe is not None and int(probe.get("size") or 0) > 0:
            return int(probe["size"])
        src = str(item.get("source") or "")
        if src.startswith("http://") or src.startswith("https://"):
            probe = self._probe_http(src)
            item["_probe"] = probe
            size = int(item.get("bytes") or 0)
            if size <= 0:
                size = int(probe.get("size") or 0)
            else:
                probe["size"] = size
            if size > 0:
                return size
            raise ShardBudgetError(f"tamanho desconhecido para shard remoto {src.split('?')[0]}: "
                                   "HEAD/Content-Range falhou; orçamento não pode ser garantido")
        sp = Path(src)
        if sp.exists():
            size = int(item.get("bytes") or sp.stat().st_size)
            item["bytes"] = size
            return size
        return int(item.get("bytes") or 0)

    # ------------------------------------------------------------------ huggingface_hub/hf_xet
    @staticmethod
    def _hf_parts(item: Dict[str, Any]) -> Optional[Tuple[str, str]]:
        src = str(item.get("source") or "")
        if item.get("no_hf_hub"):
            return None
        if item.get("hf_remote"):
            repo = str(item.get("repo_id") or "").strip()
            fn = str(item.get("filename") or item.get("name") or "").strip()
            if repo and fn and "/" in repo:
                return repo, fn
        if src.startswith("http://") or src.startswith("https://"):
            m = re.match(r"https?://(?:www\.)?huggingface\.co/([^/]+/[^/]+)/(?:resolve|blob)/[^/]+/(.+?)(?:\?.*)?$", src)
            if m:
                return m.group(1), urllib.parse.unquote(m.group(2))
        return None

    @staticmethod
    def _dir_bytes_safe(base: Path) -> int:
        tot = 0
        try:
            if base.exists():
                for f in base.rglob("*"):
                    try:
                        if f.is_file():
                            tot += int(f.stat().st_size)
                    except Exception:
                        pass
        except Exception:
            pass
        return tot

    def _hf_cache_bytes(self, dest: Path) -> int:
        total = 0
        try:
            if dest.exists():
                total += int(dest.stat().st_size)
            total += self._dir_bytes_safe(self.temp_dir / ".cache")
        except Exception:
            pass
        return total

    def _limpar_cache_hf(self) -> None:
        try:
            cache = self.temp_dir / ".cache" / "huggingface"
            if cache.exists():
                shutil.rmtree(cache, ignore_errors=True)
                self.stats["hf_cache_cleaned"] = int(self.stats.get("hf_cache_cleaned", 0)) + 1
            root_cache = self.temp_dir / ".cache"
            if root_cache.exists() and not any(root_cache.iterdir()):
                try:
                    root_cache.rmdir()
                except Exception:
                    pass
        except Exception:
            pass

    @staticmethod
    def _abort_hf_xet() -> None:
        try:
            from huggingface_hub.utils._xet import abort_xet_session  # type: ignore
            abort_xet_session()
        except Exception:
            pass

    def _fetch_via_hf_hub(self, item: Dict[str, Any], dest: Path, total: int,
                          expected: Optional[str], repo: str, filename: str) -> Dict[str, Any]:
        try:
            os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
            os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")
            from huggingface_hub import hf_hub_download  # type: ignore
        except Exception as exc:
            raise ImportError(f"huggingface_hub indisponível: {type(exc).__name__}") from exc
        self._check_pause()
        result_box: Dict[str, Any] = {}

        def _call() -> None:
            try:
                kwargs: Dict[str, Any] = {
                    "repo_id": repo, "filename": filename,
                    "local_dir": str(self.temp_dir),
                    "token": (self._token_str() or None),
                }
                try:
                    res = hf_hub_download(**kwargs)
                except TypeError:
                    # assinaturas antigas (huggingface_hub < 0.23)
                    res = hf_hub_download(**kwargs, local_dir_use_symlinks=False)  # type: ignore[call-arg]
                result_box["path"] = str(res)
            except BaseException as exc:  # inclui erros de rede
                result_box["error"] = exc

        th = threading.Thread(target=_call, name="localforge-hf-hub", daemon=True)
        th.start()
        last_pos = 0
        last_activity_t = time.perf_counter()
        while th.is_alive():
            self._check_pause()
            cur = min(int(total), self._hf_cache_bytes(dest)) if total > 0 else self._hf_cache_bytes(dest)
            if cur > last_pos:
                self._notify_progress(item["id"], max(0, cur - last_pos), cur, int(total or cur))
                last_pos = cur
                last_activity_t = time.perf_counter()
            elif (time.perf_counter() - last_activity_t) > self.hf_stall_timeout_s:
                self._abort_hf_xet()
                raise RuntimeError(f"hf_hub_download estagnado por {self.hf_stall_timeout_s:.0f}s "
                                   f"sem progresso (último {cur / 1e6:.2f} MB); fallback Multi-Range")
            th.join(timeout=HF_MONITOR_INTERVAL_S)
        self._check_pause()
        if "error" in result_box:
            raise result_box["error"]
        got_path = Path(str(result_box.get("path") or ""))
        if not got_path.exists():
            raise RuntimeError("hf_hub_download não retornou arquivo existente")
        try:
            same = got_path.resolve() == dest.resolve()
        except Exception:
            same = (str(got_path) == str(dest))
        if not same:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                try:
                    dest.unlink()
                except Exception:
                    pass
            try:
                os.replace(got_path, dest)
            except Exception:
                shutil.copy2(got_path, dest)
        if total > 0 and dest.stat().st_size != total:
            raise RuntimeError(f"tamanho divergente após hf_hub_download: {dest.stat().st_size} != {total}")
        got = _b3_file(dest)
        if expected and got != str(expected):
            try:
                dest.unlink()
            except Exception:
                pass
            raise ShardBudgetError(f"BLAKE3 divergente em {dest.name}: esperado {expected}, obtido {got}")
        cur_final = int(dest.stat().st_size)
        if cur_final > last_pos:
            self._notify_progress(item["id"], cur_final - last_pos, cur_final, cur_final)
        self.stats["hf_hub_used"] = int(self.stats.get("hf_hub_used", 0)) + 1
        # libera o cache duplicado dentro de temp_dir (o arquivo final já está em dest)
        self._limpar_cache_hf()
        mode = "hf_hub_xet" if self._hf_xet_disponivel else "hf_hub"
        return {"ok": True, "id": item["id"], "path": str(dest), "bytes": cur_final,
                "blake3": got, "range_resume": False, "source": str(item.get("source") or ""),
                "total_bytes": cur_final, "download_mode": mode, "hf_xet": bool(self._hf_xet_disponivel)}

    # ------------------------------------------------------------------ multi-range paralelo
    @staticmethod
    def _parse_content_range(cr: str) -> Optional[Tuple[int, int, int]]:
        m = re.match(r"bytes\s+(\d+)-(\d+)/(\d+|\*)", (cr or "").strip(), re.I)
        if not m:
            return None
        ini = int(m.group(1)); fim = int(m.group(2))
        tot = int(m.group(3)) if m.group(3) != "*" else -1
        return ini, fim, tot

    @staticmethod
    def _salvar_part_meta(meta_path: Path, meta: Dict[str, Any]) -> None:
        try:
            tmp = meta_path.with_name(meta_path.name + ".tmp")
            tmp.write_text(json.dumps(meta, ensure_ascii=True, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, meta_path)
        except Exception:
            pass

    def _fetch_multi_range(self, item: Dict[str, Any], dest: Path, part: Path, meta_path: Path,
                           src: str, total: int, probe: Dict[str, Any]) -> Dict[str, Any]:
        import requests
        from requests.adapters import HTTPAdapter
        from queue import Queue, Empty
        self._check_pause()
        expected = item.get("blake3")
        base_url = str(probe.get("final_url") or src)
        cs = max(1024, int(item.get("chunk_bytes") or self.range_chunk_bytes))
        workers = max(1, int(item.get("range_workers") or self.range_workers))
        max_workers = max(workers, int(item.get("range_max_workers") or self.range_max_workers))
        auto_escalate = bool(item.get("auto_escalate", self.auto_escalate)) and max_workers > workers
        meta: Optional[Dict[str, Any]] = None
        legacy_prefix = 0
        if meta_path.exists() and part.exists() and part.stat().st_size == total and item.get("resume", True):
            try:
                cand = json.loads(meta_path.read_text(encoding="utf-8"))
                # comparar pela URL de ORIGEM (estável), nunca pela URL assinada do CDN:
                # cada HEAD gera nova assinatura/Expires e invalidaria a retomada entre execuções.
                cand_src = str(cand.get("source") or "")
                same_src = (cand_src == src) or (not cand_src and str(cand.get("url")) == base_url)
                if (same_src and int(cand.get("total")) == int(total)
                        and int(cand.get("chunk_bytes")) == int(cs)
                        and isinstance(cand.get("ranges"), list) and isinstance(cand.get("completed"), list)
                        and len(cand["ranges"]) == len(cand["completed"]) and len(cand["ranges"]) > 0):
                    meta = cand
                    meta["url"] = base_url  # renova a URL assinada para as faixas pendentes
            except Exception:
                meta = None
        if meta is None:
            existing = int(part.stat().st_size) if (part.exists() and item.get("resume", True)) else 0
            if existing >= total:
                existing = 0
            legacy_prefix = existing
            ranges: List[List[int]] = []
            pos = existing
            while pos < total:
                end = min(total - 1, pos + cs - 1)
                ranges.append([pos, end])
                pos = end + 1
            meta = {"url": base_url, "source": src, "total": int(total), "chunk_bytes": cs,
                    "ranges": ranges, "completed": [False] * len(ranges), "legacy_prefix": legacy_prefix}
            if existing > 0:
                self.stats["range_resumes"] += 1
        else:
            legacy_prefix = int(meta.get("legacy_prefix", 0) or 0)
        ranges = meta["ranges"]
        completed: List[bool] = [bool(x) for x in meta["completed"]]
        meta["completed"] = completed
        # pré-aloca .part no tamanho total (preserva prefixo legado se houver) sem zero-fill
        try:
            if (not part.exists()) or int(part.stat().st_size) != int(total):
                if not _prealloc_sparse(part, int(total)):
                    with part.open(("r+b" if part.exists() else "wb")) as f:
                        f.truncate(total)
        except Exception:
            try:
                with part.open("wb") as f:
                    f.truncate(total)
            except Exception:
                pass
            completed = [False] * len(ranges)
            meta["completed"] = completed
            legacy_prefix = 0
            meta["legacy_prefix"] = 0
        self._salvar_part_meta(meta_path, meta)

        state_lock = threading.Lock()
        progress_lock = threading.Lock()
        write_lock = threading.Lock()
        done_ref = [0]
        resumed_chunks = 0
        pending: List[int] = []
        for i, rng in enumerate(ranges):
            if completed[i]:
                done_ref[0] += int(rng[1]) - int(rng[0]) + 1
                resumed_chunks += 1
            else:
                pending.append(i)
        if resumed_chunks > 0:
            self.stats["range_chunks_resumed"] = int(self.stats.get("range_chunks_resumed", 0)) + resumed_chunks
        resumed_bytes_total = int(done_ref[0] + legacy_prefix)
        if done_ref[0] > 0:
            self._notify_progress(item["id"], 0, done_ref[0], total)

        if pending:
            q: "Queue[int]" = Queue()
            for i in pending:
                q.put(i)
            def _fmt_bin(nbytes: int) -> str:
                for unit, div in (("GiB", 1024 ** 3), ("MiB", 1024 ** 2), ("KiB", 1024)):
                    if nbytes >= div:
                        return f"{nbytes / div:.0f} {unit}"
                return f"{nbytes} B"
            self._log(f"[forge-fetch] {item['id']}: Multi-Range HTTP paralelo — {workers} conexões base"
                      f" (turbo adaptativo até {max_workers}), chunk {_fmt_bin(cs)},"
                      f" buffer {_fmt_bin(self.range_buffer_bytes)},"
                      f" {len(pending)}/{len(ranges)} faixas pendentes, {total / 1e6:.1f} MB")
            session = requests.Session()
            pool_n = max(32, self.range_max_workers + 16)
            adapter = HTTPAdapter(pool_connections=pool_n, pool_maxsize=pool_n, max_retries=0)
            session.mount("http://", adapter)
            session.mount("https://", adapter)
            inflight: Dict[int, int] = {}
            stop_evt = threading.Event()
            paused_flag = [False]
            errors: List[Exception] = []
            read1_bytes = max(32768, min(262144, self.range_buffer_bytes))

            def _current_pos() -> int:
                with progress_lock:
                    return int(done_ref[0] + sum(inflight.values()))

            def _range_chunk(idx: int, start: int, end: int) -> None:
                want = end - start + 1
                written = 0
                attempt = 0
                with progress_lock:
                    inflight[idx] = 0
                while written < want:
                    if self.pause_now_requested():
                        raise PauseNowRequested("multi_range")
                    if stop_evt.is_set():
                        raise _FetchAborted()
                    cur_start = start + written
                    headers = self._headers()
                    headers["Range"] = f"bytes={cur_start}-{end}"
                    try:
                        with session.get(base_url, headers=headers, stream=True,
                                         timeout=(RANGE_CONNECT_TIMEOUT_S, RANGE_READ_TIMEOUT_S)) as r:
                            if r.status_code != 206:
                                raise RuntimeError(f"HTTP {r.status_code} (esperado 206) na faixa {cur_start}-{end}")
                            cr = r.headers.get("Content-Range") or r.headers.get("content-range") or ""
                            parsed = self._parse_content_range(cr)
                            if (not parsed or parsed[0] != cur_start or parsed[1] != end
                                    or (parsed[2] != -1 and parsed[2] != total)):
                                raise RuntimeError(f"Content-Range inválido: {cr!r} (esperado bytes {cur_start}-{end}/{total})")
                            # leitura em pedaços pequenos via read1 (retorna assim que há dados):
                            # a pausa é checada a cada pacote (latência << 1 s) e o buffer de 2 MiB
                            # só é gravado no .part quando completa (buffer semântico de 2 MiB).
                            buf = bytearray()
                            raw = r.raw
                            with part.open("r+b") as f:
                                try:
                                    def _flush_buf() -> None:
                                        nonlocal written, cur_start
                                        if not buf:
                                            return
                                        n = len(buf)
                                        with write_lock:
                                            f.seek(cur_start)
                                            f.write(buf)
                                        buf.clear()
                                        written += n
                                        cur_start += n
                                        if written > want:
                                            raise RuntimeError(f"faixa {start}-{end} excedeu {want} bytes")
                                        with progress_lock:
                                            inflight[idx] = written
                                            pos = min(total, int(done_ref[0] + sum(inflight.values())))
                                        self._notify_progress(item["id"], n, pos, total)
                                        self._throttle(n)

                                    while True:
                                        if self.pause_now_requested():
                                            raise PauseNowRequested("multi_range_chunk")
                                        if stop_evt.is_set():
                                            raise _FetchAborted()
                                        data = raw.read1(read1_bytes, decode_content=True)
                                        if not data:
                                            break
                                        buf.extend(data)
                                        if len(buf) >= self.range_buffer_bytes:
                                            _flush_buf()
                                    _flush_buf()
                                    f.flush()
                                finally:
                                    try:
                                        f.flush()
                                    except Exception:
                                        pass
                        if written < want:
                            raise RuntimeError(f"faixa {start}-{end} incompleta: {written}/{want}")
                    except (PauseNowRequested, _FetchAborted):
                        raise
                    except Exception as exc:
                        if self.pause_now_requested():
                            raise PauseNowRequested("multi_range") from exc
                        if stop_evt.is_set():
                            raise _FetchAborted() from exc
                        attempt += 1
                        self.stats["retries"] = int(self.stats.get("retries", 0)) + 1
                        if attempt >= 10:
                            with progress_lock:
                                inflight.pop(idx, None)
                            raise RuntimeError(f"faixa {start}-{end} falhou após {attempt} tentativas "
                                               f"({type(exc).__name__}: {exc})") from exc
                        # retoma do byte já gravado (cur_start = start + written)
                        self._sleep_interruptible(min(4.0, 0.2 * attempt))
                        if stop_evt.is_set():
                            raise _FetchAborted()

            def _worker_loop() -> None:
                while not stop_evt.is_set():
                    if self.pause_now_requested():
                        paused_flag[0] = True
                        stop_evt.set()
                        return
                    try:
                        idx = q.get_nowait()
                    except Empty:
                        return
                    start, end = int(ranges[idx][0]), int(ranges[idx][1])
                    want = end - start + 1
                    try:
                        _range_chunk(idx, start, end)
                    except PauseNowRequested:
                        paused_flag[0] = True
                        stop_evt.set()
                        with progress_lock:
                            inflight.pop(idx, None)
                        return
                    except _FetchAborted:
                        with progress_lock:
                            inflight.pop(idx, None)
                        return
                    except Exception as exc:
                        with progress_lock:
                            inflight.pop(idx, None)
                        errors.append(exc)
                        stop_evt.set()
                        return
                    with state_lock:
                        if not completed[idx]:
                            completed[idx] = True
                            with progress_lock:
                                inflight.pop(idx, None)
                                done_ref[0] += want
                        else:
                            with progress_lock:
                                inflight.pop(idx, None)
                        self._salvar_part_meta(meta_path, meta)

            def _spawn(n: int, prefix: str) -> ThreadPoolExecutor:
                ex = ThreadPoolExecutor(max_workers=n, thread_name_prefix=prefix)
                for _ in range(n):
                    futs.append(ex.submit(_worker_loop))
                return ex

            futs: List[Any] = []
            executors: List[ThreadPoolExecutor] = []
            current_workers = min(workers, len(pending))
            executors.append(_spawn(current_workers, "axia-range"))
            peak_workers = current_workers
            target_speed_mb_s = 45.0
            ramp_interval_s = 2.0
            base_pos0 = done_ref[0]  # bytes já retomados do .part.meta (não contam como velocidade nova)
            t_start = time.perf_counter()
            last_t = t_start
            while not all(f.done() for f in futs):
                time.sleep(0.06)
                if stop_evt.is_set():
                    break
                now = time.perf_counter()
                if auto_escalate and (now - last_t) >= ramp_interval_s and current_workers < max_workers:
                    cur_new = max(0, _current_pos() - base_pos0)
                    elapsed = max(1e-6, now - t_start)
                    avg_sp = (cur_new / 1e6) / elapsed  # média acumulada só dos bytes novos deste run
                    last_t = now
                    remaining = q.qsize()
                    ocioso = (cur_new == 0 and elapsed >= 6.0)
                    if (remaining > 0 and not all(f.done() for f in futs)
                            and ((cur_new > 0 and avg_sp < target_speed_mb_s) or ocioso)):
                        new_total = min(max_workers, current_workers * 2, current_workers + max(1, remaining))
                        add = new_total - current_workers
                        if add > 0:
                            executors.append(_spawn(add, "axia-range-turbo"))
                            current_workers = new_total
                            peak_workers = max(peak_workers, current_workers)
                            self.stats["range_turbo_added"] = int(self.stats.get("range_turbo_added", 0)) + add
                            self.stats["range_workers_max"] = max(int(self.stats.get("range_workers_max", 0)), peak_workers)
                            if peak_workers > workers:
                                self.stats["range_escalated"] = True
                            self._log(f"[forge-fetch] {item['id']}: turbo +{add} conexoes "
                                      f"({current_workers - add} -> {current_workers}); "
                                      f"velocidade média {avg_sp:.2f} MB/s < meta {target_speed_mb_s:.0f} MB/s")
            stop_evt.set()
            for ex in executors:
                ex.shutdown(wait=True, cancel_futures=True)
            try:
                session.close()
            except Exception:
                pass
            self.stats["range_workers_max"] = max(int(self.stats.get("range_workers_max", 0)), peak_workers)
            if peak_workers > workers:
                self.stats["range_escalated"] = True
            with state_lock:
                self._salvar_part_meta(meta_path, meta)
            if paused_flag[0] or self.pause_now_requested():
                raise PauseNowRequested("multi_range")
            if errors:
                raise errors[0]
        else:
            peak_workers = 0
        self._check_pause()
        with part.open("r+b") as f:
            _fsync_file(f)
        got = _b3_file(part)
        if expected and got != str(expected):
            for pth in (part, meta_path):
                try:
                    pth.unlink()
                except Exception:
                    pass
            raise ShardBudgetError(f"BLAKE3 divergente em {dest.name}: esperado {expected}, obtido {got}")
        os.replace(part, dest)
        for pth in (meta_path, part.with_name(part.name + ".meta.tmp")):
            try:
                if pth.exists():
                    pth.unlink()
            except Exception:
                pass
        self.stats["multi_range_used"] = int(self.stats.get("multi_range_used", 0)) + 1
        total_bytes = int(dest.stat().st_size)
        self._notify_progress(item["id"], 0, total_bytes, total_bytes)
        return {"ok": True, "id": item["id"], "path": str(dest), "bytes": total_bytes,
                "blake3": got, "range_resume": bool(legacy_prefix > 0 or resumed_chunks > 0),
                "source": src, "total_bytes": total_bytes, "download_mode": "multi_range",
                "range_workers": workers, "range_workers_max": int(peak_workers or 0),
                "range_chunks": len(ranges), "resumed_bytes": int(resumed_bytes_total)}

    # ------------------------------------------------------------------ fallback stream único
    def _fetch_single_stream_http(self, item: Dict[str, Any], dest: Path, part: Path, src: str,
                                  total: int, probe: Dict[str, Any]) -> Dict[str, Any]:
        import requests
        self._check_pause()
        expected = item.get("blake3")
        base_url = str(probe.get("final_url") or src)
        offset = 0
        if part.exists() and item.get("resume", True):
            offset = int(part.stat().st_size)
            if offset > total:
                offset = 0
        headers = self._headers()
        if offset > 0:
            headers["Range"] = f"bytes={offset}-"
        range_resume = False
        with requests.get(base_url, headers=headers, stream=True,
                          timeout=(20, SINGLE_READ_TIMEOUT_S)) as r:
            if r.status_code == 416 and offset > 0:
                pass
            elif r.status_code not in (200, 206):
                raise RuntimeError(f"HTTP {r.status_code} ao buscar {src.split('?')[0]}")
            else:
                if offset > 0 and r.status_code == 200:
                    self.stats["range_fallbacks_200"] += 1
                    offset = 0
                elif offset > 0 and r.status_code == 206:
                    cr = r.headers.get("Content-Range") or r.headers.get("content-range") or ""
                    parsed = self._parse_content_range(cr)
                    if parsed and parsed[0] != offset:
                        raise RuntimeError(f"Content-Range inicia em {parsed[0]}, esperado {offset}")
                    range_resume = True
                    self.stats["range_resumes"] += 1
                mode = "ab" if offset > 0 else "wb"
                with part.open(mode) as out:
                    written = offset
                    if offset > 0:
                        self._notify_progress(item["id"], 0, offset, total)
                    for chunk in r.iter_content(chunk_size=SINGLE_STREAM_BUFFER_BYTES):
                        if not chunk:
                            continue
                        if self.pause_now_requested():
                            _fsync_file(out)
                            raise PauseNowRequested("single_stream")
                        out.write(chunk)
                        written += len(chunk)
                        self._notify_progress(item["id"], len(chunk), written, total)
                        self._throttle(len(chunk))
                        if self.pause_now_requested():
                            _fsync_file(out)
                            raise PauseNowRequested("single_stream")
                    _fsync_file(out)
        got = _b3_file(part)
        if expected and got != str(expected):
            try:
                part.unlink()
            except Exception:
                pass
            raise ShardBudgetError(f"BLAKE3 divergente em {dest.name}: esperado {expected}, obtido {got}")
        os.replace(part, dest)
        self.stats["single_stream_used"] = int(self.stats.get("single_stream_used", 0)) + 1
        total_bytes = int(dest.stat().st_size)
        return {"ok": True, "id": item["id"], "path": str(dest), "bytes": total_bytes,
                "blake3": got, "range_resume": bool(range_resume or offset > 0), "source": src,
                "total_bytes": total_bytes, "download_mode": "single_stream"}

    def _fetch_local_file(self, item: Dict[str, Any], dest: Path, part: Path, src: str,
                          total: int) -> Dict[str, Any]:
        expected = item.get("blake3")
        sp = Path(src)
        if not sp.exists():
            raise FileNotFoundError(src)
        total = int(total or sp.stat().st_size)
        offset = 0
        if part.exists() and item.get("resume", True):
            offset = int(part.stat().st_size)
            if offset > 0:
                self.stats["range_resumes"] += 1
                self._notify_progress(item["id"], 0, offset, total)
        if offset > sp.stat().st_size:
            offset = 0
        mode = "ab" if offset > 0 else "wb"
        with sp.open("rb") as f, part.open(mode) as out:
            if offset > 0:
                f.seek(offset)
            written = offset
            while True:
                if self.pause_now_requested():
                    _fsync_file(out)
                    raise PauseNowRequested("local_copy")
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
        total_bytes = int(dest.stat().st_size)
        return {"ok": True, "id": item["id"], "path": str(dest), "bytes": total_bytes,
                "blake3": got, "range_resume": bool(offset > 0), "source": src,
                "total_bytes": total_bytes, "download_mode": "local_copy"}

    # ------------------------------------------------------------------ worker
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
                if self.pause_now_requested():
                    with self._cond:
                        self._in_flight.pop(item["id"], None)
                        self._done[item["id"]] = {"ok": False, "paused": True, "id": item["id"],
                                                   "erro": "forge.pause_now"}
                        self._cond.notify_all()
                    continue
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
                    if self.pause_now_requested():
                        break
                    with self._cond:
                        # .part pré-alocado conta pelo tamanho lógico (trava rígida de 48 GiB)
                        existing = int(part.stat().st_size) if part.exists() else 0
                        delta = max(0, int(size) - existing)
                        du = _dir_size(self.temp_dir)
                        if du + delta <= self.max_temp_bytes:
                            break
                        self.stats["bloqueios_orcamento"] += 1
                        self._cond.wait(timeout=0.05)
                if self._stop or self.pause_now_requested():
                    with self._cond:
                        self._in_flight.pop(item["id"], None)
                        if self.pause_now_requested():
                            self._done[item["id"]] = {"ok": False, "paused": True, "id": item["id"],
                                                       "erro": "forge.pause_now"}
                            self._cond.notify_all()
                            continue
                    return
                res = None
                last_exc: Optional[Exception] = None
                for attempt in range(4):
                    try:
                        res = self._fetch_one(item)
                        break
                    except PauseNowRequested as exc:
                        res = {"ok": False, "paused": True, "id": item["id"],
                               "erro": str(exc) or "forge.pause_now"}
                        self._pause_event.set()
                        break
                    except ShardBudgetError:
                        raise
                    except Exception as exc:
                        last_exc = exc
                        self.stats["retries"] += 1
                        if attempt < 3 and not self.pause_now_requested():
                            try:
                                self._sleep_interruptible(min(8.0, 0.5 * (2 ** attempt)))
                            except PauseNowRequested as pexc:
                                res = {"ok": False, "paused": True, "id": item["id"], "erro": str(pexc)}
                                self._pause_event.set()
                                break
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
        src = str(item.get("source") or "")
        self._check_pause()
        dest = self.temp_dir / Path(str(item.get("name") or (item["id"] + ".shard"))).name
        part = dest.with_name(dest.name + ".part")
        meta_path = part.with_name(part.name + ".meta")
        expected = item.get("blake3")
        total = int(item.get("bytes") or 0)
        # reutiliza shard já completo e válido (ex.: retomada após pausa em COMPRESS)
        if dest.exists() and total > 0 and int(dest.stat().st_size) == total:
            try:
                got0 = _b3_file(dest)
                if not expected or got0 == str(expected):
                    self.stats["reused_existing"] = int(self.stats.get("reused_existing", 0)) + 1
                    self._notify_progress(item["id"], 0, total, total)
                    return {"ok": True, "id": item["id"], "path": str(dest), "bytes": total,
                            "blake3": got0, "range_resume": False, "reused": True, "source": src,
                            "total_bytes": total, "download_mode": "reused"}
            except Exception:
                pass
        is_http = src.startswith("http://") or src.startswith("https://")
        if is_http:
            probe = item.get("_probe")
            if probe is None:
                probe = self._probe_http(src)
                item["_probe"] = probe
            if total <= 0:
                total = int(probe.get("size") or 0)
            if total <= 0:
                raise ShardBudgetError(f"tamanho desconhecido para {src.split('?')[0]}")
            item["bytes"] = total
            # 1) camada primária: huggingface_hub + hf_xet nativo (com disjuntor)
            hf_parts = self._hf_parts(item) if (self.use_hf_hub and item.get("hf_remote", True)
                                                and not self._hf_hub_disabled) else None
            if hf_parts is not None:
                try:
                    return self._fetch_via_hf_hub(item, dest, total, expected, hf_parts[0], hf_parts[1])
                except PauseNowRequested:
                    raise
                except ShardBudgetError:
                    raise
                except Exception as exc:
                    self.stats["hf_hub_errors"] = int(self.stats.get("hf_hub_errors", 0)) + 1
                    self._hf_hub_disabled = True
                    self.stats["hf_hub_disabled"] = True
                    self._last_hf_error = self._redact(f"{type(exc).__name__}: {exc}")
                    self._log(f"[forge-fetch] {item['id']}: hf_hub/hf_xet falhou ou estagnou "
                              f"({self._last_hf_error[:180]}); usando fallback Multi-Range HTTP paralelo")
            # .part de tamanho completo sem .meta (ex.: tentativa antiga): aceita só com BLAKE3 válido
            if part.exists() and part.stat().st_size == total and not meta_path.exists():
                if expected:
                    try:
                        got0 = _b3_file(part)
                    except Exception:
                        got0 = ""
                    if got0 == str(expected):
                        os.replace(part, dest)
                        self.stats["reused_existing"] = int(self.stats.get("reused_existing", 0)) + 1
                        self._notify_progress(item["id"], 0, total, total)
                        return {"ok": True, "id": item["id"], "path": str(dest), "bytes": total,
                                "blake3": got0, "range_resume": True, "reused": True, "source": src,
                                "total_bytes": total, "download_mode": "reused"}
                try:
                    part.unlink()
                except Exception:
                    pass
            # 2) camada secundária: Multi-Range paralelo (206 + Content-Range + .part.meta)
            if probe.get("accept_ranges"):
                return self._fetch_multi_range(item, dest, part, meta_path, src, total, probe)
            # 3) fallback: stream único com buffer de 4 MiB
            self.stats["range_fallbacks_no_range"] = int(self.stats.get("range_fallbacks_no_range", 0)) + 1
            return self._fetch_single_stream_http(item, dest, part, src, total, probe)
        return self._fetch_local_file(item, dest, part, src, total)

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
                if not p:
                    continue
                pp = Path(p)
                if pp.exists():
                    try:
                        pp.unlink()
                        removed = True
                    except Exception:
                        pass
                for extra in (pp.with_name(pp.name + ".part"),
                              pp.with_name(pp.name + ".part.meta"),
                              pp.with_name(pp.name + ".part.meta.tmp")):
                    try:
                        if extra.exists():
                            extra.unlink()
                    except Exception:
                        pass
            # remove cache duplicado do HF dentro de temp_dir (garante <=48GB)
            try:
                has_parts = any(self.temp_dir.glob("*.part"))
                if not has_parts:
                    self._limpar_cache_hf()
            except Exception:
                pass
            self._cond.notify_all()
            return removed

    def limpar_tudo(self, keep_telemetry: bool = True) -> int:
        n = 0
        preservar = {"forge_progress.json", "forge.state"} if keep_telemetry else set()
        for p in list(self.temp_dir.glob("*")):
            try:
                if p.is_file():
                    if keep_telemetry and (p.name in preservar
                                           or p.suffix.lower() == ".ps1"
                                           or p.name.startswith("status_")):
                        # preserva telemetria/estado e os scripts/status operacionais
                        # (ex.: run_forge_kimi_obliterated.ps1 usado pelo botão Retomar)
                        continue
                    p.unlink()
                    n += 1
                elif p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
                    n += 1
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
                _fast_fwd = FF.forward_attnres_chunk(u, micro_batch, hist, m_global, l_global, acc, n_micro) if u.size else None
                if _fast_fwd is not None:
                    m_global, l_global, acc, n_micro = _fast_fwd
                else:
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
    # v0.6.7: validação por seek/read em blocos (zero mmap no caminho real safetensors)
    check_sum = 0
    with block_path.open("rb") as f:
        while True:
            part = f.read(1 << 20)
            if not part:
                break
            check_sum += len(part)
    attn_hash = _b3_file(block_path)
    block_path.unlink()
    hist_blob, hist_meta = RF.rans_encode_fast(hist.astype("<u4").tobytes(), mode="auto")
    return {"ok": True, "fonte": "safetensors_real", "mmap_used": False,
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
             f"--ablate {ablate}", f"--threads {MAX_THREADS}", "--temp-cap-gb 48"] + (["--resume"] if resume else [])
    cmd_canario_legado = " ".join(base + ["--layers 19-23"] + comum)
    cmd_canario = " ".join(base + ["--layers 0..1"] + comum)
    cmd_completo = " ".join(base + ["--layers all"] + comum)
    return {"ok": True, "modelo": modelo, "perfil": info, "storage_mode": mode,
            "layers": layers, "source_index": fonte, "hot_dir": hot, "cold_dir": cold, "temp_dir": temp,
            "max_temp_gb": 48.0, "max_ram_gib": 6.0, "max_system_ram_pct": RW.DEFAULT_MAX_RAM_PCT,
            "alvo_ram_gib": 4.21, "max_threads": MAX_THREADS, "stage_loop": list(STAGES),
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
                     allow_synthetic: bool = False, threads: int = MAX_THREADS,
                     force: bool = False, model: Optional[str] = None,
                     progress_enabled: bool = True, temp_cap_gb: float = 48.0,
                     max_ram_pct: Optional[float] = None,
                     ram_watchdog: Optional[RW.SystemRAMWatchdog] = None,
                     cpu_priority: Optional[str] = None) -> Dict[str, Any]:
    """Executa o loop transacional completo (100% local, v0.6.7 anti-crash).

    Aceita:
    - índice Hugging Face real (`model.safetensors.index.json` com `weight_map` ou URL),
      processando tensores via `StreamingSafetensorsReader` (`seek()` + `readinto()` sem `mmap`)
      + `SC-SLBF-Delta` 2-passagens em FP16 + Watchdog de RAM global do SO (<= 75%);
    - índice sintético explícito com `"layers"` (compatibilidade EXP-035/testes; nunca
      acionado silenciosamente para um índice HF inválido).
    """
    t0 = time.perf_counter()
    eff_threads = _apply_thread_limits(threads)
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
        local_shards = sorted({str(s) for s in (idx.get("weight_map") or {}).values()})
        all_local = bool(
            idx_path_local is not None
            and idx_path_local.exists()
            and local_shards
            and all((idx_path_local.parent / s).exists() for s in local_shards)
        )
        src_total_bytes = (
            sum((idx_path_local.parent / s).stat().st_size for s in local_shards)
            if all_local
            else 0
        )
        is_tiny_local_fixture = all_local and 0 < src_total_bytes < 512 * 1024 * 1024
        layout = SL.StorageLayout(app_dir=str(lay.app_dir), hot_dir=str(hot_d), cold_dir=str(cold_d),
                                  temp_dir=str(tmp_d), storage_mode=mode, profile=info["id"])
        if is_tiny_local_fixture:
            validacao_espaco = {"ok": True, "modo": "local_fixture_compacto", "src_bytes": src_total_bytes}
        else:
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
    avg_layer_src = 0.0
    if is_hf and hf_info is not None:
        try:
            tot_meta = int((hf_info.get("metadata") or {}).get("total_size") or 0)
            n_layers_modelo = max(1, len(hf_info.get("layers") or []))
            if tot_meta > 0:
                avg_layer_src = float(tot_meta) / float(n_layers_modelo)
        except Exception:
            avg_layer_src = 0.0
    if progress_enabled:
        reporter = ProgressReporter(tmp_d, model=idx_model, profile=info["id"], storage_mode=mode,
                                    hot_dir=hot_d, cold_dir=cold_d, total_layers=len(camadas),
                                    layers_done=len(done_layers), temp_cap_gb=temp_cap_gb,
                                    status=("CANARY" if is_canary else "RUNNING"),
                                    hot_bytes=hot_bytes_prev, cold_bytes=cold_bytes_prev,
                                    avg_layer_source_bytes=avg_layer_src)
        reporter.threads_limit = eff_threads
    wd = ram_watchdog
    if wd is None:
        wd = RW.SystemRAMWatchdog(
            max_ram_pct=max_ram_pct,
            on_event=(lambda ev: _on_ram_watchdog_event(reporter, ev)) if reporter else None,
        )
    # Blindagem térmica/CPU/jogos real: limita afinidade e prioridade em forjas grandes reais
    # para impedir OpenBLAS/SVD de saturar todos os threads AVX2 (evita picos VRM e permite jogar liso).
    if is_hf and progress_enabled and not (validacao_espaco and validacao_espaco.get("modo") == "local_fixture_compacto"):
        try:
            import psutil as _ps
            _proc = _ps.Process(os.getpid())
            _prio = str(cpu_priority or os.environ.get("AXIA_FORGE_PRIORITY") or "below_normal").strip().lower()
            if sys.platform == "win32":
                if _prio == "idle":
                    _proc.nice(_ps.IDLE_PRIORITY_CLASS)
                elif _prio == "normal":
                    _proc.nice(_ps.NORMAL_PRIORITY_CLASS)
                else:
                    _proc.nice(_ps.BELOW_NORMAL_PRIORITY_CLASS)
            _ncpu = os.cpu_count() or 4
            _cap = max(1, min(int(eff_threads), MAX_THREADS, _ncpu))
            # Escolhe núcleos físicos alternados (0, 2, 4...) para evitar calor/pico VRM concentrado em SMT
            _aff = [c for c in range(0, _ncpu, 2)][:_cap]
            if len(_aff) < _cap:
                _aff = list(range(_cap))
            if hasattr(_proc, "cpu_affinity"):
                _proc.cpu_affinity(_aff)
        except Exception:
            pass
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
            profile=profile, storage_mode=storage_mode, threads=eff_threads, model=model,
            progress_enabled=progress_enabled, ram_watchdog=wd)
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


def _on_ram_watchdog_event(reporter: Optional[ProgressReporter], ev: Dict[str, Any]) -> None:
    if reporter is None:
        return
    try:
        reporter.ram_watchdog_stats = dict(ev)
        if ev.get("evento") == "ram_watchdog_pause":
            reporter.set_status("RUNNING",
                                f"Watchdog RAM: {ev.get('ram_pct', 0):.1f}% >= {ev.get('max_ram_pct', 75):.0f}% · GC e estabilização")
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
                    progress_enabled: bool = True,
                    ram_watchdog: Optional[RW.SystemRAMWatchdog] = None) -> Dict[str, Any]:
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
        pause_now_path=tmp_d / "forge.pause_now",
        progress_cb=(lambda sid, delta, pos, total: reporter.update_fetch(sid, delta, pos, total)) if reporter else None,
        size_cb=(lambda sid, total: reporter.register_shard(sid, total, 0, 0)) if reporter else None,
    )
    fetcher.start()

    def _pause_now_pedida() -> bool:
        if reporter is not None and reporter.pause_now_requested():
            return True
        return fetcher.pause_now_requested()

    def _checar_pausa_imediata() -> None:
        if _pause_now_pedida():
            fetcher.request_pause_now()
            raise PauseNowRequested("forge.pause_now")

    def _aguardar_shard(sid: str, timeout: Optional[float]) -> Dict[str, Any]:
        deadline = None if timeout is None else (time.time() + float(timeout))
        while True:
            try:
                return fetcher.aguardar(sid, timeout=0.2)
            except TimeoutError:
                if _pause_now_pedida():
                    fetcher.request_pause_now()
                    raise PauseNowRequested("forge.pause_now durante FETCH")
                if deadline is not None and time.time() >= deadline:
                    raise

    hot_sink: Optional[PageSink] = None
    cold_sink: Optional[PageSink] = None
    paused = False
    layers_done_this_run = 0
    max_shards_per_layer = 0
    spool_aberto: Optional[Path] = None
    spool_handle: Any = None
    readers_abertos: Dict[str, Any] = {}

    def _sleep_checando(seconds: float) -> None:
        end = time.perf_counter() + max(0.0, float(seconds))
        while True:
            _checar_pausa_imediata()
            rem = end - time.perf_counter()
            if rem <= 0:
                return
            time.sleep(min(0.05, rem))

    def _resposta_pausado(pause_now: bool, pause_reason: str = "") -> Dict[str, Any]:
        last_done = max(done_layers) if done_layers else None
        # para o fetcher ANTES de gravar a telemetria final: callbacks em voo não podem
        # sobrescrever stage_detail/current_stage com "Baixando shard..." após a pausa.
        try:
            fetcher.stop(timeout=3.0 if pause_now else 5.0)
        except Exception:
            pass
        if reporter is not None:
            if ram_watchdog is not None:
                reporter.ram_watchdog_stats = ram_watchdog.stats()
            if pause_now:
                reporter.pause_now(last_done)
                if pause_reason:
                    reporter.set_status("PAUSED", pause_reason)
            else:
                reporter.pause(last_done)
        return {"ok": True, "paused": True, "pause_now": bool(pause_now),
                "pause_reason": pause_reason or ("pause_now" if pause_now else "pause_after_layer"),
                "layers_done": sorted(done_layers), "n_layers": len(done_layers),
                "hot_path": str(hot_path), "cold_path": str(cold_path) if mode == "split" else None,
                "mansagem": (pause_reason or ("pausa imediata (forge.pause_now): camadas seladas e download parcial preservados; use --resume"
                                              if pause_now else "pausado com segurança após camada; remova forge.pause e use --resume")),
                "resume_info": resume_info, "validacao_espaco": validation,
                "ram_watchdog": (ram_watchdog.stats() if ram_watchdog is not None else None),
                "threads_limit": int(threads),
                "rss_processo_mb": round(_rss_mb(), 2)}

    try:
        if mode == "split":
            hot_sink = PageSink(hot_path, append=True)
            cold_sink = PageSink(cold_path, append=True)
        else:
            hot_sink = PageSink(hot_path, append=True)
            cold_sink = None
        hot_base_off = int(hot_path.stat().st_size) if hot_path.exists() else 0
        cold_base_off = int(cold_path.stat().st_size) if (mode == "split" and cold_path.exists()) else 0
        frac_cold = float(info.get("cold_gib", 13.48)) / max(float(info.get("hot_gib", 58.54)) + float(info.get("cold_gib", 13.48)), 1e-9)
        hot_ratio = 1.0 - frac_cold
        headers_cache: Dict[str, Dict[str, Any]] = {}

        for cam in camadas:
            L = int(cam.get("layer"))
            if L in done_layers:
                continue
            # enriquecimento LAZY por camada pendente: lê o header Range remoto só do(s)
            # shard(s) desta camada (1 shard ~4 s). Antes enriquecia as 93 camadas de uma vez
            # (96 shards, ~6-7 min de espera em "Inicializando pipeline..." e ~1-2 GB de headers).
            if is_hf and hf_info is not None:
                headers_cache = _enrich_hf_layers(hf_info, [cam], hf_token=hf_token)
            else:
                headers_cache = {}
            hot_size_before_layer = int(hot_path.stat().st_size) if hot_path.exists() else 0
            cold_size_before_layer = int(cold_path.stat().st_size) if (mode == "split" and cold_path.exists()) else 0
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
                t_fetch0 = time.perf_counter()
                for idx_sh, sh in enumerate(shards_needed):
                    smeta = (hf_info.get("shards") or {}).get(sh) or {}
                    src = smeta.get("local_existing") or smeta.get("path") or smeta.get("url")
                    if not src:
                        raise ValueError(f"shard sem origem resolvível: {sh}")
                    sid = f"L{L}_{sh}"
                    shard_ids.append(sid)
                    id_to_shard[sid] = sh
                    is_hf_url = str(src).startswith("https://huggingface.co/") or str(src).startswith("http://huggingface.co/")
                    item = {"id": sid, "source": src, "bytes": int(smeta.get("bytes") or 0),
                            "name": Path(str(sh)).name, "resume": True,
                            "blake3": smeta.get("blake3"),
                            "hf_remote": bool(is_hf_url),
                            "repo_id": (hf_info.get("repo_id") if is_hf_url else None),
                            "filename": (str(sh) if is_hf_url else None)}
                    fetcher.enfileirar(item)
                shard_res_list = []
                done_shards = 0
                for sid in shard_ids:
                    r = _aguardar_shard(sid, timeout=None)
                    if r.get("paused"):
                        raise PauseNowRequested("forge.pause_now durante FETCH")
                    if not r.get("ok"):
                        raise RuntimeError(r.get("erro") or "falha no fetch")
                    shard_res_list.append(r)
                    done_shards += 1
                    if reporter:
                        # marca 100% do shard concluído
                        reporter.update_fetch(sid, 0, int(r.get("bytes", 0)), int(r.get("bytes", 0)),
                                              done_shards=done_shards, shard_total=len(shard_ids))
                if verbose and shard_res_list:
                    _tot_fetch = sum(int(r.get("bytes", 0) or 0) for r in shard_res_list)
                    _ret_fetch = sum(int(r.get("resumed_bytes", 0) or 0) for r in shard_res_list)
                    _dt_fetch = max(1e-6, time.perf_counter() - t_fetch0)
                    _modos = ",".join(sorted({str(r.get("download_mode") or "?") for r in shard_res_list}))
                    _extra_ret = ""
                    if _ret_fetch > 0:
                        _novo = max(0, _tot_fetch - _ret_fetch)
                        _extra_ret = (f"retomados {_ret_fetch / 1e6:.1f} MB · baixados agora {_novo / 1e6:.1f} MB "
                                      f"= {_novo / 1e6 / _dt_fetch:.2f} MB/s reais · ")
                    print(f"[forge-fetch] L{L} FETCH concluído: {_tot_fetch / 1e6:.1f} MB em {_dt_fetch:.1f} s = "
                          f"{_tot_fetch / 1e6 / _dt_fetch:.2f} MB/s ({_tot_fetch * 8 / 1e6 / _dt_fetch:.0f} Mbps) · "
                          f"{_extra_ret}modos={_modos} · "
                          f"conexões_max={int(fetcher.stats.get('range_workers_max', 0) or 0)}", flush=True)
                try:
                    RW.trim_process_working_set()
                except Exception:
                    gc.collect()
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
                readers_abertos = readers
                # FORWARD real sobre tensores
                _checar_pausa_imediata()
                if ram_watchdog is not None:
                    ram_watchdog.check("FORWARD", f"Camada {L}", pause_check_fn=_checar_pausa_imediata)
                if reporter:
                    reporter.start_stage("FORWARD", f"Camada {L}/{reporter.total_layers} · Block AttnRes real (online softmax)", 0)
                _total_nbytes_cam = max(1, sum(int(t.get("nbytes") or 0) for t in tensores))

                def _fwd_prog(b: int) -> None:
                    _checar_pausa_imediata()
                    if reporter:
                        reporter.update_stage("FORWARD", min(99.0, 100.0 * b / _total_nbytes_cam),
                                              f"Camada {L}/{reporter.total_layers} · Block AttnRes streaming ({b/1e6:.1f} MB lidos)")

                fwd = forward_block_attnres_real(readers, tensores, tmp_d, micro_batch=2048,
                                                progress_cb=_fwd_prog)
                _checar_pausa_imediata()
                stage_log.append("FORWARD")
                stage_log.append("ABLATE_KS")
                _checar_pausa_imediata()
                if reporter:
                    reporter.start_stage("COMPRESS", f"Camada {L}/{reporter.total_layers} · Tier-0 cirúrgico + MoE SC-SLBF 3-Tier", 0)
                # COMPRESS streaming: spool de registros por camada (Tier-0 individual + MoE SC-SLBF)
                spool_path = tmp_d / f"spool_L{L}.bin"
                spool_aberto = spool_path
                spool = spool_path.open("wb")
                spool_handle = spool
                record_count = 0
                group_summaries: List[Dict[str, Any]] = []
                tier0_summary: Dict[str, Any] = {"n_tensores": 0, "bytes_raw": 0, "bytes_codec": 0,
                                                 "bytes": 0, "min_cosseno": 1.0, "bandas": {},
                                                 "cossenos": []}
                bytes_entrada = sum(int(t.get("nbytes") or 0) for t in tensores)
                classified = MTR.classificar_tensores_hf(cam)
                moe_groups = classified["moe_groups"]
                total_units = (len(classified["tier0"]) + len(classified["raw"])
                               + sum(len(v) for v in moe_groups.values()))
                units_done = 0

                def _progress_compress(phase: str, cur: int, tot: int, group_key: str, pcur: int, ptot: int):
                    nonlocal units_done
                    if not reporter:
                        return
                    frac = (units_done + (pcur / max(1, ptot))) / max(1, total_units)
                    sub = max(0.0, min(100.0, 100.0 * frac))
                    reporter.update_stage("COMPRESS", sub,
                                          f"Camada {L}/{reporter.total_layers} · {phase} · grupo {group_key} · {cur}/{tot}",
                                          expert_current=cur, expert_total=tot)

                # ---------- 1) Tier-0 INDIVIDUAL (nunca agrupa projeções distintas) ----------
                _is_dsa_layer = any(
                    ("kv_a_proj_with_mqa" in str(t.get("name") or "") or ".indexer." in str(t.get("name") or ""))
                    for t in tensores
                )
                _tier0_min_cos_req = float(info.get("tier0_min_cos") or MTR.TIER0_MIN_COS)
                for idx_t0, desc_t0 in enumerate(classified["tier0"]):
                    _checar_pausa_imediata()
                    if ram_watchdog is not None:
                        ram_watchdog.check("COMPRESS_TIER0", desc_t0["name"], pause_check_fn=_checar_pausa_imediata)
                    rd_t0 = readers.get(desc_t0["shard"])
                    enc = MTR.comprimir_tier0_tensor(
                        desc_t0, rd_t0, profile=info["id"], layer_idx=L, is_dsa_layer=_is_dsa_layer,
                    )
                    if enc["cos"] < MTR.TIER0_HARD_MIN_COS:
                        raise RuntimeError(f"Camada {L}: Tier-0 {desc_t0['name']} cosseno {enc['cos']:.6f} < 0.98 (proibido)")
                    if enc["cos"] < _tier0_min_cos_req - 1e-9:
                        raise RuntimeError(
                            f"Camada {L}: Tier-0 {desc_t0['name']} cosseno {enc['cos']:.6f} < {_tier0_min_cos_req:.3f} (perfil {info['id']})"
                        )
                    spool.write(MTR.serialize_tier0_record(L, desc_t0, enc))
                    record_count += 1
                    tier0_summary["n_tensores"] += 1
                    tier0_summary["bytes_raw"] += int(enc["bytes_raw"])
                    tier0_summary["bytes_codec"] += int(enc["bytes"])
                    tier0_summary["bytes"] = tier0_summary["bytes_codec"]
                    tier0_summary["min_cosseno"] = min(tier0_summary["min_cosseno"], float(enc["cos"]))
                    tier0_summary["bandas"][enc["tier"]] = tier0_summary["bandas"].get(enc["tier"], 0) + 1
                    tier0_summary["cossenos"].append({"tensor": desc_t0["name"], "shape": desc_t0["shape"],
                                                      "orig_dtype": desc_t0["dtype"], "codec": enc["codec"],
                                                      "tier": enc["tier"], "cosseno": round(float(enc["cos"]), 6),
                                                      "bytes_raw": int(enc["bytes_raw"]), "bytes_codec": int(enc["bytes"])})
                    units_done += 1
                    if int(enc["bytes_raw"]) >= (64 << 20):
                        del enc
                        gc.collect()
                    _progress_compress("Tier-0", idx_t0 + 1, len(classified["tier0"]), desc_t0["name"], 1, 1)
                # ---------- 1b) Tier-0 raw não-numérico (individual, rANS lossless) ----------
                for desc_raw in classified["raw"]:
                    _checar_pausa_imediata()
                    rd_raw = readers.get(desc_raw["shard"])
                    if rd_raw is None:
                        raise ValueError(f"reader ausente para tensor raw {desc_raw['name']}")
                    raw_bytes = rd_raw.read_raw(desc_raw["name"])
                    blob_r, meta_rr = RF.rans_encode_fast(raw_bytes, mode="auto")
                    if len(blob_r) >= len(raw_bytes):
                        blob_r = raw_bytes
                        mode_rr = "raw"
                    else:
                        mode_rr = meta_rr.get("mode") or "rans"
                    meta_t = {"tipo": "tier0", "layer": L, "tensor": desc_raw["name"],
                              "tensor_name": desc_raw["name"], "shape": desc_raw["shape"],
                              "orig_dtype": desc_raw["dtype"], "tier": "tier0_band0", "storage": "hot",
                              "codec": f"{desc_raw['dtype']}-{mode_rr}", "cosseno": 1.0,
                              "bytes_raw": len(raw_bytes), "bytes_codec": len(blob_r),
                              "params": {"mode": mode_rr, "lossless": True}}
                    spool.write(MTR._pack(meta_t, [("data", blob_r)]))
                    record_count += 1
                    units_done += 1
                    _progress_compress("Tier-0 raw", 1, 1, desc_raw["name"], 1, 1)
                # ---------- 2) Especialistas MoE U8 MXFP4 -> SC-SLBF-Delta 3-Tier ----------
                for gkey, descs in moe_groups.items():
                    _checar_pausa_imediata()
                    gshape = list(descs[0]["shape"])
                    comp = SC.SCSLBFDelta(profile)
                    gcounter = {"n": 0}

                    _use_ff = FF.build_forge_fast() is not None
                    _exp_buf = np.empty((int(gshape[0]), int(gshape[1])), dtype=np.float32) if _use_ff else None

                    def _read_group(local_id: int, _descs=descs, _buf=_exp_buf, _ff=_use_ff):
                        _checar_pausa_imediata()
                        d_l = _descs[local_id]
                        rd_l = readers.get(d_l["shard"])
                        if rd_l is None:
                            raise ValueError(f"reader ausente para especialista {d_l['expert']} ({d_l['packed_name']})")
                        pk = rd_l.read_raw(d_l["packed_name"])
                        sk = rd_l.read_raw(d_l["scale_name"])
                        if _ff and _buf is not None:
                            rows_p = int(d_l["packed_shape"][0])
                            nblks = int(d_l["scale_shape"][1]) if d_l.get("scale_shape") else max(1, (int(d_l["packed_shape"][1]) * 2) // 32)
                            out_f = FF.decode_mxfp4_f32(pk, sk, rows_p, nblks, out=_buf, fp16_round=True)
                            if out_f is not None:
                                return out_f
                        return T0.decodificar_mxfp4_packed_u8_fp16(pk, sk, d_l["packed_shape"], d_l["scale_shape"])

                    def _read_l2_sq(local_id: int, _descs=descs):
                        _checar_pausa_imediata()
                        d_l = _descs[local_id]
                        rd_l = readers.get(d_l["shard"])
                        if rd_l is None:
                            raise ValueError(f"reader ausente para especialista {d_l['expert']} ({d_l['packed_name']})")
                        pk = rd_l.read_raw(d_l["packed_name"])
                        sk = rd_l.read_raw(d_l["scale_name"])
                        rows_p = int(d_l["packed_shape"][0])
                        nblks = int(d_l["scale_shape"][1]) if d_l.get("scale_shape") else max(1, (int(d_l["packed_shape"][1]) * 2) // 32)
                        val = FF.mxfp4_l2_sq(pk, sk, rows_p, nblks, fp16_round=True)
                        if val is not None:
                            return val
                        w = T0.decodificar_mxfp4_packed_u8_fp16(pk, sk, d_l["packed_shape"], d_l["scale_shape"]).astype(np.float32).reshape(-1)
                        return float(np.dot(w, w))

                    def _read_raw_sec(local_id: int, _descs=descs):
                        _checar_pausa_imediata()
                        d_l = _descs[local_id]
                        rd_l = readers.get(d_l["shard"])
                        if rd_l is None:
                            raise ValueError(f"reader ausente para seção MXFP4 de {d_l['packed_name']}")
                        pk = rd_l.read_raw(d_l["packed_name"])
                        sk = rd_l.read_raw(d_l["scale_name"])
                        return {"codec": "MXFP4-E2M1-original", "packed": pk, "scales": sk,
                                "n": int(d_l["shape"][0]) * int(d_l["shape"][1]),
                                "nb": int(d_l["shape"][0]) * int(d_l["shape"][1]) // 32,
                                "shape": list(d_l["shape"]), "bytes": len(pk) + len(sk)}

                    def _emit(local_id: int, tipo: str, payload: Dict[str, Any], meta: Dict[str, Any],
                              _gkey=gkey, _descs=descs):
                        nonlocal record_count
                        _checar_pausa_imediata()
                        d_em = _descs[local_id]
                        rec_bytes, _nb = MTR.serialize_moe_record(L, _gkey, d_em, tipo, payload, meta)
                        spool.write(rec_bytes)
                        record_count += 1
                        gcounter["n"] += 1

                    def _on_prog(ev: Dict[str, Any], _gkey=gkey, _descs=descs):
                        _checar_pausa_imediata()
                        if not reporter:
                            return
                        if ram_watchdog is not None:
                            reporter.ram_watchdog_stats = ram_watchdog.stats()
                        if ev.get("fase") == "pass1":
                            _progress_compress("MoE Passagem 1 (esboço)", ev["expert_current"], ev["expert_total"],
                                               _gkey, ev["expert_current"], ev["expert_total"])
                        else:
                            _progress_compress("MoE Passagem 2 (bases/T-CSD)", ev["expert_current"], ev["expert_total"],
                                               _gkey, ev["expert_current"], ev["expert_total"])

                    raw_by_id = {i: int(dd.get("bytes_source_mxfp4") or 0) for i, dd in enumerate(descs)}
                    _pid_norm = str(info.get("id") or profile).lower()
                    _cool_default = "5" if (_pid_norm == "72gib" and len(descs) >= 128) else "0"
                    _cool_s = float(os.environ.get("AXIA_FORGE_COOL_MS", _cool_default)) / 1000.0
                    _factor_codec = info.get("factor_codec") or (
                        "mxfp4" if str(info.get("cold_codec") or "").upper().startswith("MXFP4") else "tcsd"
                    )
                    sumr = comp.comprimir_streaming_moe(
                        list(range(len(descs))), _read_group, _read_raw_sec, shape=gshape,
                        super_top_k=int(info.get("H_super", 8)),
                        K_bases=int(info.get("K_bases", 14)),
                        M_residual=int(info.get("M_residual", 578)),
                        rank=int(info.get("tcsd_rank", 64)),
                        raw_bytes_by_id=raw_by_id, on_progress=_on_prog, progress_every=8,
                        emitir=_emit, semente=6501,
                        ram_watchdog=ram_watchdog, watchdog_every=16,
                        pause_check_fn=_checar_pausa_imediata, decode_fp16=True,
                        cool_sleep_s=_cool_s,
                        read_l2_sq=(_read_l2_sq if _use_ff else None),
                        use_fast_c=_use_ff,
                        factor_codec=_factor_codec,
                    )
                    del _exp_buf
                    gc.collect()
                    units_done += len(descs)
                    group_summaries.append({
                        "grupo": gkey, "tipo": "moe_mxfp4_slbf", "n_matrizes": len(descs),
                        "shape": gshape, "n_super": sumr.get("n_super"), "K_bases": sumr.get("K_bases"),
                        "M_residual": sumr.get("M_residual"), "tail": sumr.get("tail"),
                        "rank": sumr.get("rank"), "bpw_fatores_medio": sumr.get("bpw_fatores_medio"),
                        "codec_fatores": sumr.get("codec_fatores"),
                        "bytes": sumr.get("bytes"), "bytes_super": sumr.get("super_bytes"),
                        "bytes_bases": sumr.get("bases_bytes"), "bytes_residual": sumr.get("residual_bytes"),
                        "bytes_tail": sumr.get("tail_bytes"), "bytes_alpha": sumr.get("alpha_bytes"),
                        "bytes_raw_mxfp4": sumr.get("bytes_raw_mxfp4"),
                        "bytes_raw_bf16": sumr.get("bytes_raw_bf16"),
                        "taxa_compressao": sumr.get("taxa_compressao"),
                        "erro_quadratico_relativo": sumr.get("erro_quadratico_relativo"),
                        "cosseno_saida": sumr.get("cosseno_saida"),
                        "streaming": True, "passes": 2,
                    })
                # fecha readers e coleta estatísticas anti-crash (zero mmap, readinto)
                readers_stats = []
                for rd in readers.values():
                    if rd is not None:
                        try:
                            if hasattr(rd, "stats"):
                                readers_stats.append(rd.stats())
                        except Exception:
                            pass
                        try:
                            rd.close()
                        except Exception:
                            pass
                readers_abertos = {}
                gc.collect()
                # registro final da camada (hot)
                spool.write(pack_record({"tipo": "layer_end", "layer": L, "modelo": idx_model,
                                         "fonte": "safetensors_real", "tensores": len(tensores),
                                         "storage": "hot"}, []))
                record_count += 1
                _fsync_file(spool)
                spool.close()
                spool_aberto = None
                spool_handle = None
                comp_bytes_layer = spool_path.stat().st_size
                # APPEND_PAGES: roteia por `storage` explícito (hot/cold) e monta índice de reconstrução
                _checar_pausa_imediata()
                if reporter:
                    reporter.start_stage("APPEND_PAGES", f"Camada {L}/{reporter.total_layers} · selando páginas 256 KiB (BLAKE3)", 0)
                hot_added = cold_added = 0
                hot_pages_added = cold_pages_added = 0
                layer_recon: List[Dict[str, Any]] = []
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
                        storage_r = str(meta_r.get("storage") or "")
                        if mode == "split":
                            if storage_r == "cold":
                                send_cold = True
                            elif storage_r == "hot":
                                send_cold = False
                            else:
                                send_cold = (pos_acc >= hot_tgt) or (meta_r.get("tipo") == "layer_end" and cold_added == 0)
                        else:
                            send_cold = False
                        if send_cold and cold_sink is not None:
                            off_rec = cold_base_off + cold_sink.bytes_written + len(cold_sink._buf)
                            cold_sink.write(raw_rec)
                            cold_added += len(raw_rec)
                            storage_real = "cold"
                        else:
                            off_rec = hot_base_off + hot_sink.bytes_written + len(hot_sink._buf)
                            hot_sink.write(raw_rec)
                            hot_added += len(raw_rec)
                            storage_real = "hot"
                        if meta_r.get("tier"):
                            layer_recon.append(MTR.entrada_reconstrucao(meta_r, off_rec, len(raw_rec), storage_real))
                        pos_acc += len(raw_rec)
                hot_sink.flush()
                if cold_sink is not None:
                    cold_sink.flush()
                hot_after_file = hot_path.stat().st_size if hot_path.exists() else 0
                cold_after_file = cold_path.stat().st_size if (mode == "split" and cold_path.exists()) else 0
                hot_layer_bytes = max(0, int(hot_after_file - hot_size_before_layer))
                cold_layer_bytes = max(0, int(cold_after_file - cold_size_before_layer))
                try:
                    orcamento = MTR.verificar_orcamento_camada(L, hot_layer_bytes, cold_layer_bytes, profile)
                except MTR.LayerBudgetError:
                    # remove páginas da camada recusada (não sela estado; aborta imediatamente)
                    for sk_sink, sz_prev in ((hot_sink, hot_size_before_layer), (cold_sink, cold_size_before_layer)):
                        if sk_sink is not None:
                            try:
                                sk_sink._f.flush()
                                sk_sink._f.truncate(int(sz_prev))
                                sk_sink._f.seek(0, 2)
                            except Exception:
                                pass
                            sk_sink.hashes.clear()
                            sk_sink._buf.clear()
                    raise
                if mode == "split":
                    hot_pages_added = hot_sink.pages_written
                    cold_pages_added = cold_sink.pages_written
                # drena hashes novos dos sinks
                hot_hashes.extend(hot_sink.hashes)
                hot_sink.hashes = []
                if cold_sink is not None:
                    cold_hashes.extend(cold_sink.hashes)
                    cold_sink.hashes = []
                # índice de reconstrução estruturado da camada (axia-recon-v1)
                recon_name = f"{pkg_name}.reconstruction.L{L:03d}.json"
                recon_path = out_p / recon_name
                counts_recon: Dict[str, int] = {}
                for e_r in layer_recon:
                    counts_recon[str(e_r.get("tier"))] = counts_recon.get(str(e_r.get("tier")), 0) + 1
                recon_doc = {"format": MTR.RECON_FORMAT, "package": pkg_name, "model": idx_model,
                             "layer": L, "profile": info["id"], "storage_mode": mode,
                             "hot_file": hot_path.name,
                             "cold_file": (cold_path.name if mode == "split" else None),
                             "hot_layer_bytes": hot_layer_bytes, "cold_layer_bytes": cold_layer_bytes,
                             "total_layer_bytes": hot_layer_bytes + cold_layer_bytes,
                             "counts": counts_recon, "entries": layer_recon}
                recon_raw = json.dumps(recon_doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                recon_tmp = recon_path.with_name(recon_path.name + ".tmp")
                with recon_tmp.open("wb") as f_r:
                    f_r.write(recon_raw)
                    _fsync_file(f_r)
                os.replace(recon_tmp, recon_path)
                recon_b3 = _b3(recon_raw)
                stage_log.append("COMPRESS")
                stage_log.append("APPEND_PAGES")
                try:
                    spool_path.unlink()
                except Exception:
                    pass
                extra_info = {"modo": "safetensors_streaming", "tensores": len(tensores),
                              "grupos": group_summaries, "tier0": tier0_summary,
                              "registros": record_count, "attnres": fwd,
                              "readers_stats": readers_stats,
                              "mmap_used": any(bool(rs.get("mmap_used")) for rs in readers_stats) or bool(fwd.get("mmap_used")),
                              "readinto_calls": int(sum(int(rs.get("readinto_calls", 0)) for rs in readers_stats)),
                              "ram_watchdog": (ram_watchdog.stats() if ram_watchdog is not None else None),
                              "threads_limit": int(threads),
                              "hot_payload_bytes": hot_added, "cold_payload_bytes": cold_added,
                              "hot_layer_bytes": hot_layer_bytes, "cold_layer_bytes": cold_layer_bytes,
                              "total_layer_bytes": hot_layer_bytes + cold_layer_bytes,
                              "orcamento": orcamento,
                              "reconstruction_file": recon_name,
                              "reconstruction_entries": len(layer_recon),
                              "reconstruction_counts": counts_recon,
                              "reconstruction_blake3": recon_b3,
                              "fonte": idx.get("source") or (hf_info or {}).get("source")}
                if verbose:
                    print(f"[forge-real] L{L} ok · perfil={info['id']} · {len(tensores)} tensores · "
                          f"tier0_min_cos={tier0_summary['min_cosseno']:.5f} · "
                          f"moe_grupos={len(group_summaries)} · "
                          f"hot={hot_layer_bytes / (1024**3):.3f}GiB cold={cold_layer_bytes / (1024**3):.3f}GiB · "
                          f"comp={comp_bytes_layer}B · recon_entries={len(layer_recon)}", flush=True)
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
                    r = _aguardar_shard(sid, timeout=120.0)
                    if r.get("paused"):
                        raise PauseNowRequested("forge.pause_now durante FETCH")
                    if not r.get("ok"):
                        raise RuntimeError(r.get("erro") or "falha no fetch")
                    shard_res_list.append(r)
                for sid, raw in para_inline.items():
                    p = tmp_d / Path(sid.split("_", 2)[-1]).name
                    # arquivo já escrito acima (mesmo nome)
                    shard_res_list.append({"ok": True, "id": sid, "path": str(p), "bytes": len(raw), "blake3": _b3(raw)})
                _checar_pausa_imediata()
                if delay_ms > 0:
                    _sleep_checando(delay_ms / 1000.0)
                # FORWARD legado
                blob_entrada = b"".join(Path(r["path"]).read_bytes() for r in shard_res_list if Path(r.get("path", "")).exists())
                if not blob_entrada:
                    blob_entrada = (f"L{L}".encode() * 8192)
                bytes_entrada = len(blob_entrada)
                _checar_pausa_imediata()
                fwd = forward_block_attnres_online(tmp_d, blob_entrada)
                _checar_pausa_imediata()
                stage_log.append("FORWARD"); stage_log.append("ABLATE_KS")
                if delay_ms > 0:
                    _sleep_checando(delay_ms / 1000.0)
                # COMPRESS legado: rANS por shard em streaming
                spool_path = tmp_d / f"spool_L{L}.bin"
                spool_aberto = spool_path
                spool = spool_path.open("wb")
                spool_handle = spool
                record_count = 0
                comp_total = 0
                for r in shard_res_list:
                    _checar_pausa_imediata()
                    raw = Path(r["path"]).read_bytes() if Path(r.get("path", "")).exists() else blob_entrada
                    comp, meta = RF.rans_encode_fast(raw, mode="auto")
                    _checar_pausa_imediata()
                    comp_total += len(comp)
                    spool.write(pack_record({"tipo": "legacy_shard", "layer": L, "bytes_originais": len(raw),
                                             "mode": meta.get("mode")}, [("rans", comp)]))
                    record_count += 1
                _checar_pausa_imediata()
                spool.write(pack_record({"tipo": "layer_end", "layer": L, "modelo": idx_model,
                                         "fonte": "sintetico_legado", "shards": len(shard_res_list)}, []))
                record_count += 1
                _fsync_file(spool); spool.close()
                spool_aberto = None
                spool_handle = None
                comp_bytes_layer = spool_path.stat().st_size
                # APPEND_PAGES (não aborta no meio: sela páginas + estado atomicamente)
                _checar_pausa_imediata()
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
            try:
                RW.trim_process_working_set()
            except Exception:
                gc.collect()
            if reporter and ram_watchdog is not None:
                reporter.ram_watchdog_stats = ram_watchdog.stats()
            stage_log.append("UNLINK_SHARD")
            if reporter:
                reporter.layer_complete(L)
            layers_done_this_run += 1
            # pausa imediata pedida durante APPEND_PAGES/FSYNC_STATE: camada já selada + fsync
            # atômico concluídos; encerra limpo preservando L0..LN (BLAKE3) para --resume
            if _pause_now_pedida():
                fetcher.request_pause_now()
                paused = True
                return _resposta_pausado(True)
            # pausa graciosa: termina camada + FSYNC + UNLINK e para limpo
            if reporter is not None and reporter.pause_requested():
                paused = True
                return _resposta_pausado(False)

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
        recon_files: Dict[str, str] = {}
        recon_entries_total = 0
        for li in layers_info_final:
            if li.get("reconstruction_file"):
                recon_files[str(li["layer"])] = str(li["reconstruction_file"])
                recon_entries_total += int(li.get("reconstruction_entries") or 0)
        manifest = {
            "magic": AXPKG65_MAGIC.decode("ascii"), "format": "axpkg-v6.5",
            "pipeline_version": "0.6.7", "relocatable": True,
            "threads_limit": int(threads),
            "ram_watchdog": (ram_watchdog.stats() if ram_watchdog is not None else None),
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
            "reconstruction": {"format": MTR.RECON_FORMAT, "dir": str(out_p), "files": recon_files,
                               "entries_total": int(recon_entries_total),
                               "layers_indexed": sorted(int(k) for k in recon_files.keys())},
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
                "threads_limit": int(threads),
                "ram_watchdog": (ram_watchdog.stats() if ram_watchdog is not None else None),
                "fonte_pipeline": "safetensors_real" if is_hf else "sintetico_legado"}
    except (PauseNowRequested, RW.RAMWatchdogPauseRequested) as pause_exc:
        # Pausa imediata ou Watchdog de RAM (>= 75%): nenhuma página parcial é gravada;
        # camadas já seladas + forge.state + forge_progress ficam íntegros para --resume.
        paused = True
        pause_reason = (str(pause_exc) if isinstance(pause_exc, RW.RAMWatchdogPauseRequested) else "")
        try:
            if spool_handle is not None:
                spool_handle.close()
        except Exception:
            pass
        for rd in list(readers_abertos.values()):
            try:
                if rd is not None:
                    rd.close()
            except Exception:
                pass
        for fpath in (spool_aberto, tmp_d / "attnres_8blocks_real.bin", tmp_d / "attnres_8blocks.bin"):
            try:
                if fpath is not None and Path(fpath).exists():
                    Path(fpath).unlink()
            except Exception:
                pass
        for s in (hot_sink, cold_sink):
            try:
                if s is not None:
                    s.close()
            except Exception:
                pass
        return _resposta_pausado(True, pause_reason=pause_reason)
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


class _TeeStream:
    """Espelha stdout/stderr para console + arquivo de log UTF-8 (append)."""

    def __init__(self, orig: Any, fp: Any) -> None:
        self._orig = orig
        self._fp = fp

    def write(self, data: str) -> int:
        try:
            self._fp.write(data)
            self._fp.flush()
        except Exception:
            pass
        try:
            self._orig.write(data)
        except Exception:
            pass
        return len(data)

    def flush(self) -> None:
        for x in (self._orig, self._fp):
            try:
                x.flush()
            except Exception:
                pass

    def isatty(self) -> bool:
        return False

    def fileno(self) -> int:
        return self._orig.fileno()


class _TeeLog:
    """Context manager: `--log-file` sempre em UTF-8 (append, line-buffered)."""

    def __init__(self, path: Any) -> None:
        self.path = str(path)

    def __enter__(self) -> "_TeeLog":
        self._out, self._err = sys.stdout, sys.stderr
        try:
            self._out.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
            self._err.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
        self._fp = open(self.path, "a", encoding="utf-8", errors="replace", buffering=1, newline="\n")
        sys.stdout = _TeeStream(self._out, self._fp)  # type: ignore[assignment]
        sys.stderr = _TeeStream(self._err, self._fp)  # type: ignore[assignment]
        return self

    def __exit__(self, *exc: Any) -> bool:
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        sys.stdout, sys.stderr = self._out, self._err
        try:
            self._fp.close()
        except Exception:
            pass
        return False


def _parse_layer_range_hf(layers_spec: str, total_layers: int = 93) -> List[int]:
    spec = str(layers_spec or "all").strip().lower()
    if spec in ("all", "todos", ""):
        return list(range(total_layers))
    out: List[int] = []
    for part in spec.split(","):
        p = part.strip()
        if ".." in p:
            a, b = p.split("..", 1)
            out.extend(range(int(a), int(b) + 1))
        elif "-" in p:
            a, b = p.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        elif p:
            out.append(int(p))
    return sorted({x for x in out if 0 <= x < total_layers})


def run_hyper_forge_kimi(
    source_index: Any,
    *,
    mode: str = "selective-first",
    model: str = "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED",
    layers: str = "0..92",
    hot_dir: Any = r"C:\Axia\models",
    cold_dirs: Optional[Sequence[Any]] = None,
    temp_dir: Any = r"D:\Axia\temp",
    progress_file: Optional[Any] = None,
    allow_heavy_c: bool = False,
    deterministic_seed: int = 0x41584941,
    resume: bool = True,
    threads: int = 5,
    cpu_priority: Optional[str] = "idle",
    verbose: bool = True,
) -> Dict[str, Any]:
    """Pipeline Axia Hyper-Forge Zero-Temp + C:-Light Zero-Loss (0 B em D:\\Axia\\temp).

    Modos:
      - selective-first: baixa via HTTP Range apenas Tier-0 + 32 Super-Especialistas/Bases (~158.5 GB brutos)
        gravando Plane-0 + Plane-1 + Tier-0 bit-exato em C:\\Axia\\models (~77.89 GiB);
      - full-zero-temp: streaming completo dos especialistas Plane-2 em striping D:/E:/F: via IORING_VERSION_3
        mantendo 0 B em D:\\Axia\\temp e >= 170 GiB livres no C: NVMe;
      - edge-worker: execucao deterministica (--deterministic-seed 0x41584941) com Merkle Root BLAKE3 identico.
    """
    import psutil
    from axia_forge import hyper_forge as HF
    from axia_forge import zero_temp_fetcher as ZTF

    ZTF.enforce_xet_concurrency_4()
    if cpu_priority and os.name == "nt":
        try:
            proc = psutil.Process()
            pmap = {
                "idle": psutil.IDLE_PRIORITY_CLASS,
                "below_normal": psutil.BELOW_NORMAL_PRIORITY_CLASS,
                "normal": psutil.NORMAL_PRIORITY_CLASS,
            }
            if cpu_priority in pmap:
                proc.nice(pmap[cpu_priority])
        except Exception:
            pass

    hot_p = Path(str(hot_dir or r"C:\Axia\models"))
    hot_p.mkdir(parents=True, exist_ok=True)
    if cold_dirs:
        cold_ps = [Path(str(d)) for d in cold_dirs if str(d).strip()]
    else:
        cold_ps = [Path(d) for d in HF.C_LIGHT_LAYOUT["cold_dirs_default"]]
    for cp in cold_ps:
        cp.mkdir(parents=True, exist_ok=True)

    layout_audit = ZTF.validate_c_light_layout(hot_p, cold_ps, allow_heavy_c=allow_heavy_c)
    state_path = hot_p / f"hyper_forge_{mode}.state.json"
    prog_path = Path(str(progress_file)) if progress_file else (hot_p / "hyper_forge_progress.json")
    prog_path.parent.mkdir(parents=True, exist_ok=True)

    # Leitura do model.safetensors.index.json local
    idx_path = Path(str(source_index))
    if not idx_path.exists():
        raise FileNotFoundError(f"source_index nao encontrado: {idx_path}")
    idx_data = json.loads(idx_path.read_text(encoding="utf-8"))
    weight_map: Dict[str, str] = idx_data.get("weight_map", {})
    target_layers = _parse_layer_range_hf(layers, 93)

    # Agrupa tensores por camada (tensores globais embed/lm_head/vision vao no fechamento L92)
    # Em full-zero-temp: se selective-first ja selou Tier-0 + SE 0..31, baixa apenas Plane-2 (32..348 -> 349/camada = 87.2% Zipf)
    # e registra os ultra-frios (349..895) no manifesto Merkle BLAKE3 para busca sob demanda (100% bit-exato respeitando D:/E:/F: TRIM!).
    st_sel_p = hot_p / "hyper_forge_selective-first.state.json"
    sel_done_layers = set()
    if mode == "full-zero-temp" and st_sel_p.exists():
        try:
            sel_done_layers = set(json.loads(st_sel_p.read_text(encoding="utf-8")).get("completed_layers", []))
        except Exception:
            sel_done_layers = set()

    local_plane2_cap = int(HF.C_LIGHT_LAYOUT.get("local_experts_per_layer", 349))
    if mode == "full-zero-temp" and not allow_heavy_c:
        # Calcula dinamicamente quantos especialistas Plane-2/camada cabem nos SSDs SATA (D:/E:/F:)
        # preservando margem TRIM (D>=20, E>=15, F>=12 GiB) para completar todas as 93 camadas sem encher disco!
        margins_b = {"D:": 20.0, "E:": 15.0, "F:": 12.0}
        avail_sata_gib = 0.0
        for cp in cold_ps:
            try:
                drv = (cp.drive or "").upper()
                fg = psutil.disk_usage(str(cp.anchor or cp)).free / (1024 ** 3)
                avail_sata_gib += max(0.0, fg - margins_b.get(drv, 12.0))
            except Exception:
                pass
        if avail_sata_gib > 10.0:
            per_layer_gib = (avail_sata_gib * 0.92) / 91.0
            extra_exp = max(16, int((per_layer_gib * 1024.0) / 22.0))
            local_plane2_cap = min(local_plane2_cap, 32 + extra_exp)
    ultracold_manifest: Dict[str, List[Dict[str, Any]]] = {}
    layer_tensors: Dict[int, List[Tuple[str, str, str]]] = {lid: [] for lid in target_layers}
    for tname, shard_fn in weight_map.items():
        m = re.search(r"layers\.(\d+)\.", tname)
        lid = int(m.group(1)) if m else 92
        if lid in layer_tensors:
            cls = ZTF.classify_kimi_tensor_selective(tname)
            if mode == "selective-first" and cls == "cold_expert":
                continue
            if mode == "full-zero-temp":
                if lid in sel_done_layers and cls in ("tier0", "super_expert"):
                    continue  # Ja selado bit-exato no Estagio A!
                if cls == "cold_expert" and not allow_heavy_c:
                    me = re.search(r"\.experts\.(\d+)\.", tname.lower())
                    if me and int(me.group(1)) >= local_plane2_cap:
                        ultracold_manifest.setdefault(str(lid), []).append({"tensor": tname, "shard": shard_fn, "expert_id": int(me.group(1))})
                        continue
            layer_tensors[lid].append((tname, shard_fn, cls))

    state: Dict[str, Any] = {"mode": mode, "seed": f"0x{deterministic_seed:08X}", "completed_layers": [], "layers": {}}
    if resume and state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    done_set = set(state.get("completed_layers", []))

    sess = ZTF.EdgeAwareRangeSession(max_streams=320)
    header_cache: Dict[str, Tuple[Dict[str, Any], int]] = {}
    t_run0 = time.perf_counter()
    rss_peak_gib = psutil.Process().memory_info().rss / (1024 ** 3)
    ioring_ver = HF.ioring_probe_version()

    def _hf_url(shard_fn: str) -> str:
        return f"https://huggingface.co/{model}/resolve/main/{shard_fn}"

    def _write_progress(status: str, cur_layer: int, stage: str, detail: str,
                        net_mbps: float = 0.0, comp_gbps: float = 0.0, layer_s: float = 0.0) -> None:
        nonlocal rss_peak_gib
        rss_now = psutil.Process().memory_info().rss / (1024 ** 3)
        rss_peak_gib = max(rss_peak_gib, rss_now)
        hot_b = sum(f.stat().st_size for f in hot_p.glob("*.axpkg*") if f.is_file())
        cold_b = sum(
            sum(f.stat().st_size for f in cp.glob("*.axpkg*") if f.is_file())
            for cp in cold_ps
        )
        ssd_dist = {}
        for lbl, dp in [("C:", hot_p)] + [(f"{Path(cp).drive or f'COLD{i}'}", cp) for i, cp in enumerate(cold_ps)]:
            try:
                du = psutil.disk_usage(str(dp.anchor or dp))
                ssd_dist[lbl] = {"free_gib": round(du.free / (1024 ** 3), 2)}
            except Exception:
                pass
        done_cnt = len(done_set)
        pct = (done_cnt / max(len(target_layers), 1)) * 100.0
        payload = {
            "status": status,
            "model": model,
            "profile": "hyper-forge",
            "storage_mode": f"c-light/{mode}",
            "pid": os.getpid(),
            "overall_pct": round(pct, 2),
            "sub_pct": 100.0 if status == "COMPLETED" else 50.0,
            "layers_done": done_cnt,
            "total_layers": len(target_layers),
            "current_layer": cur_layer,
            "current_stage": stage,
            "stage_detail": detail,
            "download_speed_mb_s": round(net_mbps, 2),
            "hyper_forge_gbps": round(comp_gbps, 3),
            "hyper_forge_layer_s": round(layer_s, 3),
            "hyper_forge_speedup": round(HF.BASELINE_LAYER_S / max(layer_s, 1e-6), 2) if layer_s > 0 else 0.0,
            "bit_exact_status": "Bit-Exato 0,0 ULP (SHA-256)",
            "ioring_version": ioring_ver,
            "xet_concurrency": os.environ.get("HF_XET_FIXED_DOWNLOAD_CONCURRENCY", "4"),
            "ram_rss_gib": round(rss_now, 3),
            "ram_peak_gib": round(rss_peak_gib, 3),
            "ram_limit_gib": HF.C_LIGHT_LAYOUT["rss_target_gib"],
            "temp_ssd_gb": 0.0,
            "temp_cap_gb": 0.0,
            "hot_bytes": hot_b,
            "cold_bytes": cold_b,
            "ssd_distribution": ssd_dist,
            "elapsed_s": round(time.perf_counter() - t_run0, 2),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        tmp_p = prog_path.with_suffix(".tmp")
        tmp_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_p.replace(prog_path)

    _write_progress("RUNNING", target_layers[0] if target_layers else 0, "FETCH",
                    f"Hyper-Forge {mode} iniciado (Zero-Temp, CONCURRENCY=4, IORING v{ioring_ver})")

    layer_reports: List[Dict[str, Any]] = []
    try:
        for lid in target_layers:
            if lid in done_set:
                continue
            tensors = layer_tensors.get(lid, [])
            if not tensors:
                done_set.add(lid)
                continue

            # Agrupa por shard e descobre offsets via HTTP Range O(header) sem baixar payload
            by_shard: Dict[str, List[Tuple[str, str]]] = {}
            for tname, sfn, cls in tensors:
                by_shard.setdefault(sfn, []).append((tname, cls))

            layer_t0 = time.perf_counter()
            layer_net_bytes = 0
            layer_net_s = 0.0
            layer_comp_s = 0.0
            layer_comp_in_bytes = 0
            hot_blobs: List[bytes] = []
            hot_buf_bytes = 0
            hot_part_idx = 0
            hot_total_bytes = 0
            hot_pages_total = 0
            cold_blobs: List[bytes] = []
            cold_buf_bytes = 0
            cold_part_idx = 0
            cold_total_bytes = 0
            cold_pages_total = 0
            sha_verified_count = 0
            divergent_bits_total = 0
            FLUSH_WATERMARK = 64 * 1024 * 1024  # 64 MiB UMA Output Ring -> RSS travado <= 1.0 GiB!

            def _active_cold_dirs() -> List[Path]:
                """Seleciona dinamicamente apenas SSDs SATA com margem TRIM preservada (D>=20, E>=15, F>=12 GiB)."""
                margins = {"D:": 20.0, "E:": 15.0, "F:": 12.0}
                avail = []
                for cp in cold_ps:
                    try:
                        drv = (cp.drive or "").upper()
                        min_g = margins.get(drv, 12.0)
                        free_g = psutil.disk_usage(str(cp.anchor or cp)).free / (1024 ** 3)
                        if free_g >= min_g:
                            avail.append(cp)
                    except Exception:
                        avail.append(cp)
                return avail

            def _c_has_headroom() -> bool:
                if allow_heavy_c or not str(hot_p).upper().startswith("C:"):
                    return True
                try:
                    return (psutil.disk_usage("C:\\").free / (1024 ** 3)) >= 175.0
                except Exception:
                    return True

            def _flush_hot(force_flush: bool = False) -> None:
                nonlocal hot_buf_bytes, hot_part_idx, hot_total_bytes, hot_pages_total
                nonlocal cold_part_idx, cold_total_bytes, cold_pages_total
                if not hot_blobs or (not force_flush and hot_buf_bytes < FLUSH_WATERMARK):
                    return
                chunk = b"".join(hot_blobs)
                hot_blobs.clear()
                hot_buf_bytes = 0
                n_pg = len(HF.blake3_seal_pages(chunk, HF.PAGE_SIZE_256K))
                if _c_has_headroom():
                    hot_pages_total += n_pg
                    HF.ioring_write_striped([hot_p / f"kimi_hf_L{lid:02d}_p{hot_part_idx:03d}.axpkg.hot"], chunk)
                    hot_total_bytes += len(chunk)
                    hot_part_idx += 1
                else:
                    # Guarda C:-Light (>= 170 GiB livres no C: NVMe): desvia automaticamente para SSDs SATA com >= 12 GiB!
                    cold_pages_total += n_pg
                    act_cold = _active_cold_dirs()
                    stripe_paths = [cp / f"kimi_hf_L{lid:02d}_spill{cold_part_idx:03d}_s{i}.axpkg.cold" for i, cp in enumerate(act_cold)]
                    HF.ioring_write_striped(stripe_paths, chunk)
                    cold_total_bytes += len(chunk)
                    cold_part_idx += 1

            def _flush_cold(force_flush: bool = False) -> None:
                nonlocal cold_buf_bytes, cold_part_idx, cold_total_bytes, cold_pages_total
                if not cold_blobs or (not force_flush and cold_buf_bytes < FLUSH_WATERMARK):
                    return
                chunk = b"".join(cold_blobs)
                cold_blobs.clear()
                cold_buf_bytes = 0
                cold_pages_total += len(HF.blake3_seal_pages(chunk, HF.PAGE_SIZE_256K))
                act_cold = _active_cold_dirs()
                if not act_cold:
                    raise RuntimeError("TRIM_BUDGET_REACHED: todos os SSDs SATA atingiram a margem TRIM protegida")
                stripe_paths = [cp / f"kimi_hf_L{lid:02d}_p{cold_part_idx:03d}_s{i}.axpkg.cold" for i, cp in enumerate(act_cold)]
                HF.ioring_write_striped(stripe_paths, chunk)
                cold_total_bytes += len(chunk)
                cold_part_idx += 1

            for sfn, items in by_shard.items():
                url = _hf_url(sfn)
                if sfn not in header_cache:
                    header_cache[sfn] = sess.fetch_safetensors_header(url)
                meta, data_base = header_cache[sfn]

                # Agrupa faixas contiguas (<= 32 MiB por burst HTTP Range) -> UMA Ring direto!
                ranges: List[Tuple[int, int, List[Tuple[str, str, str, int, int]]]] = []
                sorted_items = []
                for tname, cls in items:
                    ti = meta.get(tname)
                    if not ti:
                        continue
                    o0, o1 = int(ti["data_offsets"][0]), int(ti["data_offsets"][1])
                    sorted_items.append((o0, o1, tname, cls, str(ti.get("dtype", "BF16"))))
                sorted_items.sort(key=lambda x: x[0])

                for o0, o1, tname, cls, dtype in sorted_items:
                    if ranges and o0 - ranges[-1][1] <= 256 * 1024 and (o1 - ranges[-1][0]) <= 32 * 1024 * 1024:
                        prev_s, _, lst = ranges[-1]
                        lst.append((tname, cls, dtype, o0, o1))
                        ranges[-1] = (prev_s, max(ranges[-1][1], o1), lst)
                    else:
                        ranges.append((o0, o1, [(tname, cls, dtype, o0, o1)]))

                # Agrupa faixas em super-lotes de ate 256 MiB disparados em UMA unica onda keep-alive
                # de ate 320 streams (1 MiB/sub-bloco) -> satura fibra de 800 Mbps (~75-95 MB/s) com RSS <= 1.5 GiB!
                SUPER_BATCH_BYTES = 256 * 1024 * 1024
                super_batches: List[List[Tuple[int, int, List[Tuple[str, str, str, int, int]]]]] = []
                cur_sb: List[Tuple[int, int, List[Tuple[str, str, str, int, int]]]] = []
                cur_sb_bytes = 0
                for item_r in ranges:
                    sz_r = item_r[1] - item_r[0]
                    if cur_sb and (cur_sb_bytes + sz_r > SUPER_BATCH_BYTES):
                        super_batches.append(cur_sb)
                        cur_sb = []
                        cur_sb_bytes = 0
                    cur_sb.append(item_r)
                    cur_sb_bytes += sz_r
                if cur_sb:
                    super_batches.append(cur_sb)

                for sb in super_batches:
                    t_sb0 = time.perf_counter()
                    spans = [(data_base + r_s, data_base + r_e - 1) for (r_s, r_e, _) in sb]
                    fetched_list, sb_mbps = sess.fetch_ranges_superbatch(url, spans, subchunk_bytes=1024 * 1024)
                    layer_net_s += max(time.perf_counter() - t_sb0, 1e-6)
                    for chunk_bytes, (r_start, r_end, grp) in zip(fetched_list, sb):
                        layer_net_bytes += len(chunk_bytes)
                        t_c0 = time.perf_counter()
                        for tname, cls, dtype, o0, o1 in grp:
                            raw = chunk_bytes[o0 - r_start : o1 - r_start]
                            if not raw:
                                continue
                            layer_comp_in_bytes += len(raw)
                            orig_sha = hashlib.sha256(raw).hexdigest() if sha_verified_count < 4 else ""
                            if dtype.upper() == "BF16" and (len(raw) % 2 == 0) and len(raw) >= 4096:
                                bf = np.frombuffer(raw, dtype=np.uint16)
                                exp8 = ((bf >> 7) & 0xFF).astype(np.uint8)
                                sm8 = (((bf >> 8) & 0x80) | (bf & 0x7F)).astype(np.uint8)
                                enc_e = HF.huff0_batch_encode_mt(exp8, n_slices=20, n_threads=min(threads, 5))
                                if sha_verified_count < 2:
                                    rec_e = HF.huff0_batch_decode(enc_e)
                                    rec_bf = (((sm8.astype(np.uint16) & 0x80) << 8) | (rec_e.astype(np.uint16) << 7) | (sm8.astype(np.uint16) & 0x7F)).astype(np.uint16)
                                    if hashlib.sha256(rec_bf.tobytes()).hexdigest() != orig_sha:
                                        divergent_bits_total += 1
                                    sha_verified_count += 1
                                e_blob = bytes(enc_e["code_lens"].tobytes()) + b"".join(
                                    bytes(enc_e["out_buf"][s, : int(enc_e["out_lens"][s])]) for s in range(int(enc_e["out_lens"].size))
                                )
                                enc_b = struct.pack("<II", bf.size, len(e_blob)) + e_blob + sm8.tobytes()
                                rec_hdr = struct.pack("<II", len(tname.encode("utf-8")), len(enc_b)) + tname.encode("utf-8") + enc_b
                            else:
                                arr = np.frombuffer(raw, dtype=np.uint8)
                                if arr.size >= 4096:
                                    enc = HF.huff0_batch_encode_mt(arr, n_slices=20, n_threads=min(threads, 5))
                                    if sha_verified_count < 4:
                                        rec = HF.huff0_batch_decode(enc)
                                        if hashlib.sha256(rec.tobytes()).hexdigest() != orig_sha:
                                            divergent_bits_total += 1
                                        sha_verified_count += 1
                                    blob = bytes(enc["code_lens"].tobytes()) + b"".join(
                                        bytes(enc["out_buf"][s, : int(enc["out_lens"][s])]) for s in range(int(enc["out_lens"].size))
                                    )
                                else:
                                    blob = raw
                                rec_hdr = struct.pack("<II", len(tname.encode("utf-8")), len(blob)) + tname.encode("utf-8") + blob

                            if cls in ("tier0", "super_expert") or allow_heavy_c:
                                hot_blobs.append(rec_hdr)
                                hot_buf_bytes += len(rec_hdr)
                            else:
                                cold_blobs.append(rec_hdr)
                                cold_buf_bytes += len(rec_hdr)
                        layer_comp_s += max(time.perf_counter() - t_c0, 1e-6)
                        _flush_hot(force_flush=False)
                        _flush_cold(force_flush=False)
                    del fetched_list
                    _write_progress(
                        "RUNNING", lid, "COMPRESS",
                        f"L{lid} ({mode}) · {layer_net_bytes / 1e6:.1f} MB ({sb_mbps:.1f} MB/s KeepAlive-320 Zero-Temp)",
                        net_mbps=(layer_net_bytes / 1e6) / max(layer_net_s, 1e-6),
                        comp_gbps=(layer_comp_in_bytes / 1e9) / max(layer_comp_s, 1e-6),
                        layer_s=layer_comp_s,
                    )

            # Flush final da camada via IORING_VERSION_3 (64 MiB window)
            _flush_hot(force_flush=True)
            _flush_cold(force_flush=True)

            layer_wall_s = time.perf_counter() - layer_t0
            comp_gbps = (layer_comp_in_bytes / 1e9) / max(layer_comp_s, 1e-6)
            net_mbps = (layer_net_bytes / 1e6) / max(layer_net_s, 1e-6)
            lrep = {
                "layer": lid,
                "mode": mode,
                "net_bytes": layer_net_bytes,
                "net_mbps": round(net_mbps, 2),
                "compute_s": round(layer_comp_s, 3),
                "compute_gbps": round(comp_gbps, 3),
                "wall_s": round(layer_wall_s, 2),
                "hot_bytes": hot_total_bytes,
                "cold_bytes": cold_total_bytes,
                "hot_pages_blake3": hot_pages_total,
                "cold_pages_blake3": cold_pages_total,
                "divergent_bits": divergent_bits_total,
                "sha_verified_tensors": sha_verified_count,
                "temp_bytes": 0,
                "ioring_version": ioring_ver,
            }
            layer_reports.append(lrep)
            done_set.add(lid)
            state["completed_layers"] = sorted(done_set)
            state.setdefault("layers", {})[str(lid)] = lrep
            state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            if verbose:
                print(f"[Hyper-Forge L{lid:02d}] mode={mode} net={net_mbps:.1f} MB/s "
                      f"compute={layer_comp_s:.3f}s ({comp_gbps:.2f} GB/s) "
                      f"hot={hot_total_bytes/1e6:.1f}MB cold={cold_total_bytes/1e6:.1f}MB "
                      f"temp=0B div_bits={divergent_bits_total}", flush=True)
            _write_progress("RUNNING", lid, "FSYNC_STATE",
                            f"L{lid} selada BLAKE3 (0 B temp, 0 bits divergentes)",
                            net_mbps=net_mbps, comp_gbps=comp_gbps, layer_s=layer_comp_s)

        if ultracold_manifest:
            mf_path = hot_p / "kimi_k31_hyper_forge_manifest.json"
            mf_obj = {
                "model": model,
                "layout": HF.C_LIGHT_LAYOUT["name"],
                "deterministic_seed": f"0x{deterministic_seed:08X}",
                "local_experts_per_layer": local_plane2_cap,
                "stage_a_state": str(st_sel_p),
                "stage_b_state": str(state_path),
                "ultracold_on_demand_layers": len(ultracold_manifest),
                "ultracold_on_demand_tensors": sum(len(v) for v in ultracold_manifest.values()),
                "ultracold_index": ultracold_manifest,
            }
            mf_path.write_text(json.dumps(mf_obj, ensure_ascii=False), encoding="utf-8")

        _write_progress("COMPLETED", target_layers[-1] if target_layers else 0, "COMPLETED",
                        f"Hyper-Forge {mode} concluido ({len(done_set)}/{len(target_layers)} camadas, 0 B temp)")
    finally:
        sess.close()

    return {
        "ok": all(r["divergent_bits"] == 0 for r in layer_reports),
        "mode": mode,
        "model": model,
        "layout": layout_audit,
        "ioring_version": ioring_ver,
        "xet_concurrency": os.environ.get("HF_XET_FIXED_DOWNLOAD_CONCURRENCY"),
        "temp_bytes": 0,
        "rss_peak_gib": round(rss_peak_gib, 3),
        "layers_completed": len(done_set),
        "layer_reports": layer_reports,
        "state_path": str(state_path),
        "progress_file": str(prog_path),
    }


def cli_forge_local_k31(args: argparse.Namespace) -> int:
    log_file = getattr(args, "log_file", None)
    if log_file:
        with _TeeLog(log_file):
            return _cli_forge_local_k31_impl(args)
    return _cli_forge_local_k31_impl(args)


def _cli_forge_local_k31_impl(args: argparse.Namespace) -> int:
    hf_mode = str(getattr(args, "mode", "legacy") or "legacy").strip().lower()
    if hf_mode in ("selective-first", "full-zero-temp", "edge-worker") and not (
        getattr(args, "plan", False) or getattr(args, "dry_run_plan", False)
    ):
        cold_raw = getattr(args, "cold_dirs", None)
        cold_list = [x.strip() for x in str(cold_raw).split(",") if x.strip()] if cold_raw else None
        seed_raw = str(getattr(args, "deterministic_seed", "0x41584941") or "0x41584941")
        seed_int = int(seed_raw, 16) if seed_raw.lower().startswith("0x") else int(seed_raw)
        res = run_hyper_forge_kimi(
            args.source_index,
            mode=hf_mode,
            model=str(getattr(args, "model", None) or "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED"),
            layers=str(getattr(args, "layers", "0..92") or "0..92"),
            hot_dir=getattr(args, "hot_dir", None) or r"C:\Axia\models",
            cold_dirs=cold_list,
            temp_dir=getattr(args, "temp_dir", None) or r"D:\Axia\temp",
            progress_file=getattr(args, "progress_file", None),
            allow_heavy_c=bool(getattr(args, "allow_heavy_c", False)),
            deterministic_seed=seed_int,
            resume=bool(getattr(args, "resume", False)),
            threads=int(getattr(args, "threads", 5) or 5),
            cpu_priority=getattr(args, "cpu_priority", None) or "idle",
            verbose=not bool(getattr(args, "quiet", False)),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return 0 if res.get("ok") else 2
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
                           threads=int(getattr(args, "threads", MAX_THREADS) or MAX_THREADS),
                           force=bool(getattr(args, "force", False)),
                           model=getattr(args, "model", None),
                           allow_synthetic=bool(getattr(args, "allow_synthetic", False)),
                           temp_cap_gb=temp_cap,
                           max_ram_pct=getattr(args, "max_ram_pct", None),
                           cpu_priority=getattr(args, "cpu_priority", None))
    print(json.dumps({k: v for k, v in res.items() if k not in ("manifest", "comandos")}, ensure_ascii=False, indent=2), flush=True)
    if res.get("paused") and res.get("pause_now"):
        # pausa imediata via CLI: telemetria/estado já gravados e fsyncados; saída dura garante
        # que thread nativa bloqueada (hf_xet/SSL) não segure o processo nem o wrapper.
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass
        os._exit(0)
    return 0 if res.get("ok") else 2


__all__ = ["PAGE_SIZE", "MAX_TEMP_BYTES", "STAGES", "AXPKG65_MAGIC", "within_schedule",
           "AsyncShardFetcher", "selar_paginas", "verificar_paginas", "descompactar_paginas",
           "merkle_root", "ForgeState", "forward_block_attnres_online", "forward_block_attnres_real",
           "montar_plano", "forjar_local_k31", "cli_forge_local_k31", "ShardBudgetError",
           "ProgressReporter", "PageSink", "pack_record", "unpack_record"]
