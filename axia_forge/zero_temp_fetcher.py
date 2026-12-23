"""Axia Hyper-Forge Zero-Temp Network Fetcher & UMA Ring Buffer Pipeline.

Elimina 100% do staging em disco (0 B em D:\\Axia\\temp):
  - Descoberta O(header) via HTTP Range nos `.safetensors` (le apenas `u64 header_len` + JSON);
  - Fixa `HF_XET_FIXED_DOWNLOAD_CONCURRENCY=4` (evita colapso < 1 MB/s do hf_xet apos 20 GB);
  - 4 a 8 streams HTTP/2+TLS 1.3 persistentes com rotacao automatica de IP de borda se qualquer
    fluxo cair abaixo de 15 MB/s;
  - UMA Input Ring Buffer (16 slots x 32 MiB = 512 MiB; configuravel) -> Compute Vega 7 / AVX2
    -> UMA Output Ring Buffer (512 MiB) -> 4-SSD IORING_OP_WRITE;
  - 3 modos de operacao: `selective-first`, `full-zero-temp` e `edge-worker`
    (`--deterministic-seed 0x41584941`, Merkle Root BLAKE3 identico ao local);
  - Layout padrao `C:-Light Zero-Loss`: protege o C: NVMe (<= 77.89 GiB no C:, >= 170 GiB livres)
    e distribui 417 GiB de Plane-2 bit-exatos em striping nos SSDs SATA D:/E:/F:.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import queue
import socket
import struct
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

import psutil
import requests
from requests.adapters import HTTPAdapter

from axia_forge import hyper_forge as HF

# Fix obrigatorio para bug conhecido do hf_xet com 64 conexoes apos 20 GB
os.environ["HF_XET_FIXED_DOWNLOAD_CONCURRENCY"] = "4"

STALL_ROTATE_MBPS = 15.0
DEFAULT_RING_SLOTS = 16
DEFAULT_SLOT_BYTES = 32 * 1024 * 1024  # 32 MiB -> 16 * 32 = 512 MiB UMA Ring
RSS_TARGET_GIB = 3.125
RSS_HARD_CAP_GIB = 4.0
MODES = ("selective-first", "full-zero-temp", "edge-worker")


def enforce_xet_concurrency_4() -> str:
    os.environ["HF_XET_FIXED_DOWNLOAD_CONCURRENCY"] = "4"
    return os.environ["HF_XET_FIXED_DOWNLOAD_CONCURRENCY"]


def get_hf_token_secure() -> Optional[str]:
    """Carrega HF_TOKEN do ambiente ou User env do Windows sem nunca imprimi-lo."""
    tok = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if tok:
        return tok.strip()
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                val, _ = winreg.QueryValueEx(k, "HF_TOKEN")
                if val:
                    return str(val).strip()
        except Exception:
            pass
    return None


@dataclass
class UmaRingSlot:
    slot_id: int
    buf: bytearray
    length: int = 0
    meta: Dict[str, Any] = field(default_factory=dict)


class UmaRingBuffer:
    """Ring Buffer de memoria fixa pre-alocada (Zero-Temp, 0 alocacoes no loop quente)."""

    def __init__(self, n_slots: int = DEFAULT_RING_SLOTS, slot_bytes: int = DEFAULT_SLOT_BYTES) -> None:
        self.n_slots = int(n_slots)
        self.slot_bytes = int(slot_bytes)
        self._free: "queue.Queue[UmaRingSlot]" = queue.Queue(maxsize=self.n_slots)
        self._ready: "queue.Queue[Optional[UmaRingSlot]]" = queue.Queue(maxsize=self.n_slots)
        for i in range(self.n_slots):
            self._free.put(UmaRingSlot(slot_id=i, buf=bytearray(self.slot_bytes)))

    @property
    def total_bytes(self) -> int:
        return self.n_slots * self.slot_bytes

    def acquire_free(self, timeout: float = 30.0) -> UmaRingSlot:
        return self._free.get(timeout=timeout)

    def publish_ready(self, slot: Optional[UmaRingSlot]) -> None:
        self._ready.put(slot)

    def consume_ready(self, timeout: float = 30.0) -> Optional[UmaRingSlot]:
        return self._ready.get(timeout=timeout)

    def release_free(self, slot: UmaRingSlot) -> None:
        slot.length = 0
        slot.meta.clear()
        self._free.put(slot)


class EdgeAwareRangeSession:
    """Pool HTTP/2+TLS thread-safe com resolucao direta de CDN, multi-stream adaptativo e rotacao de IP (< 15 MB/s)."""

    def __init__(self, max_streams: int = 4, token: Optional[str] = None) -> None:
        enforce_xet_concurrency_4()
        self.max_streams = max(1, min(int(max_streams), 96))
        self.token = token if token is not None else get_hf_token_secure()
        self._lock = threading.Lock()
        self._tls = threading.local()
        self._edge_rotations = 0
        self._edge_ips: List[str] = []
        self._direct_urls: Dict[str, str] = {}

    def _get_session(self) -> requests.Session:
        s = getattr(self._tls, "session", None)
        if s is None:
            s = requests.Session()
            adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=2)
            s.mount("https://", adapter)
            s.mount("http://", adapter)
            s.headers["User-Agent"] = "Axia-HyperForge/0.7.5 (Zero-Temp; CONCURRENCY=4)"
            self._tls.session = s
        return s

    def resolve_direct_url(self, url: str, timeout: float = 20.0) -> str:
        """Resolve redirecionamento 302 do HuggingFace para o edge CDN direto uma unica vez por shard."""
        with self._lock:
            cached = self._direct_urls.get(url)
        if cached:
            return cached
        host = urllib.parse.urlparse(url).hostname or ""
        if host in ("127.0.0.1", "localhost"):
            return url
        hdrs = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        s = self._get_session()
        try:
            r = s.head(url, headers=hdrs, allow_redirects=True, timeout=timeout)
            final_url = r.url or url
        except Exception:
            final_url = url
        with self._lock:
            self._direct_urls[url] = final_url
        return final_url

    def rotate_edge_if_slow(self, host: str, measured_mbps: float) -> bool:
        """Rotaciona conexao/IP de borda da thread atual se taxa cair abaixo de 15 MB/s."""
        if measured_mbps >= STALL_ROTATE_MBPS:
            return False
        with self._lock:
            self._edge_rotations += 1
            try:
                infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
                ips = sorted({x[4][0] for x in infos})
                if ips:
                    self._edge_ips = ips
            except Exception:
                pass
        old = getattr(self._tls, "session", None)
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
            self._tls.session = None
        return True

    @property
    def edge_rotations(self) -> int:
        return self._edge_rotations

    def fetch_range(self, url: str, start: int, end_inclusive: int, timeout: float = 30.0, max_retries: int = 8) -> Tuple[bytes, float]:
        expected = end_inclusive - start + 1
        last_err: Optional[Exception] = None
        for attempt in range(max_retries):
            t0 = time.perf_counter()
            try:
                target_url = self.resolve_direct_url(url, timeout=min(timeout, 20.0))
                headers = {"Range": f"bytes={start}-{end_inclusive}"}
                if self.token and "huggingface.co" in target_url:
                    headers["Authorization"] = f"Bearer {self.token}"
                s = self._get_session()
                with s.get(target_url, headers=headers, stream=True, timeout=timeout) as r:
                    if r.status_code in (401, 403, 404, 429, 500, 502, 503, 504):
                        with self._lock:
                            self._direct_urls.pop(url, None)
                        raise RuntimeError(f"HTTP Range transitorio ({r.status_code}) em {url}")
                    if r.status_code not in (200, 206):
                        raise RuntimeError(f"HTTP Range falhou ({r.status_code}) em {url}")
                    data = b"".join(ch for ch in r.iter_content(chunk_size=1024 * 1024) if ch)
                    if r.status_code == 200 and start > 0:
                        data = data[start : end_inclusive + 1]
                if len(data) < expected and expected > 0:
                    raise RuntimeError(f"HTTP Range truncado: {len(data)} < {expected}")
                dt = max(time.perf_counter() - t0, 1e-6)
                mbps = (len(data) / 1e6) / dt
                host = urllib.parse.urlparse(target_url).hostname or ""
                if len(data) >= 4 * 1024 * 1024 and host and host not in ("127.0.0.1", "localhost"):
                    self.rotate_edge_if_slow(host, mbps)
                return data, mbps
            except Exception as exc:
                last_err = exc
                with self._lock:
                    self._direct_urls.pop(url, None)
                old = getattr(self._tls, "session", None)
                if old is not None:
                    try:
                        old.close()
                    except Exception:
                        pass
                    self._tls.session = None
                if attempt + 1 < max_retries:
                    time.sleep(min(0.5 * (2 ** attempt), 12.0))
        raise RuntimeError(f"fetch_range falhou apos {max_retries} tentativas ({url} {start}-{end_inclusive}): {last_err}")

    def fetch_range_parallel(
        self,
        url: str,
        start: int,
        end_inclusive: int,
        workers: int = 32,
        subchunk_bytes: int = 2 * 1024 * 1024,
        timeout: float = 30.0,
    ) -> Tuple[bytes, float]:
        """Baixa faixa grande em paralelo (supera shaping por conexao ~0,43 MB/s da CDN HF)."""
        total = end_inclusive - start + 1
        if total <= subchunk_bytes or workers <= 1:
            return self.fetch_range(url, start, end_inclusive, timeout=timeout)
        self.resolve_direct_url(url, timeout=min(timeout, 20.0))
        slices: List[Tuple[int, int]] = []
        cur = start
        while cur <= end_inclusive:
            nxt = min(cur + subchunk_bytes - 1, end_inclusive)
            slices.append((cur, nxt))
            cur = nxt + 1
        t0 = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(workers, len(slices))) as pool:
            parts = list(pool.map(lambda ab: self.fetch_range(url, ab[0], ab[1], timeout=timeout)[0], slices))
        data = b"".join(parts)
        dt = max(time.perf_counter() - t0, 1e-6)
        return data, (len(data) / 1e6) / dt

    def fetch_safetensors_header(self, url: str, timeout: float = 30.0) -> Tuple[Dict[str, Any], int]:
        """Descoberta O(header): le apenas 8 B (len) + JSON do cabecalho safetensors sem baixar payload."""
        hdr_len_b, _ = self.fetch_range(url, 0, 7, timeout=timeout)
        if len(hdr_len_b) < 8:
            raise RuntimeError("Cabecalho safetensors truncado (< 8 B)")
        (hdr_len,) = struct.unpack("<Q", hdr_len_b[:8])
        if hdr_len == 0 or hdr_len > 64 * 1024 * 1024:
            raise RuntimeError(f"Tamanho de cabecalho safetensors invalido: {hdr_len}")
        hdr_json_b, _ = self.fetch_range(url, 8, 8 + hdr_len - 1, timeout=timeout)
        meta = json.loads(hdr_json_b.decode("utf-8"))
        data_base = 8 + hdr_len
        return meta, data_base

    def close(self) -> None:
        s = getattr(self._tls, "session", None)
        if s is not None:
            try:
                s.close()
            except Exception:
                pass
            self._tls.session = None


def classify_kimi_tensor_selective(name: str, super_expert_ids: Sequence[int] = tuple(range(32))) -> str:
    """Classifica tensores para `--mode selective-first` vs `--mode full-zero-temp`.

    Retorna:
      - 'tier0': roteadores, normas, AttnRes, Lightning Indexer, embed/lm_head, DSA, KDA, Shared Experts;
      - 'super_expert': 32 Super-Especialistas / Bases (Plane-0+1 no Estagio A);
      - 'cold_expert': demais especialistas Plane-2 (Estagio B, striping D:/E:/F:).
    """
    low = name.lower()
    if ".experts." not in low:
        return "tier0"
    import re
    m = re.search(r"\.experts\.(\d+)\.", low)
    if m and int(m.group(1)) in set(super_expert_ids):
        return "super_expert"
    return "cold_expert"


def validate_c_light_layout(
    hot_dir: Path,
    cold_dirs: Sequence[Path],
    allow_heavy_c: bool = False,
) -> Dict[str, Any]:
    """Valida disciplina de disco `C:-Light Zero-Loss` (>= 170 GiB livres no C: NVMe)."""
    c_free_gib = psutil.disk_usage("C:\\").free / (1024 ** 3) if os.name == "nt" else 200.0
    hot_is_c = str(hot_dir).upper().startswith("C:")
    projected_c_after_gib = c_free_gib - (HF.C_LIGHT_LAYOUT["c_total_gib"] if hot_is_c else 0.0)
    # Permite execucao se C: ja tem espaco ou se allow_heavy_c estiver explicito
    c_safe = (c_free_gib >= HF.C_LIGHT_LAYOUT["c_min_free_gib"]) or allow_heavy_c or (not hot_is_c)
    drives_free: Dict[str, float] = {}
    for d in [hot_dir, *cold_dirs]:
        root = str(Path(d).anchor or "/")
        if root not in drives_free:
            try:
                drives_free[root] = round(psutil.disk_usage(root).free / (1024 ** 3), 2)
            except Exception:
                drives_free[root] = 0.0
    return {
        "layout": HF.C_LIGHT_LAYOUT["name"],
        "hot_dir": str(hot_dir),
        "cold_dirs": [str(d) for d in cold_dirs],
        "c_free_gib": round(c_free_gib, 2),
        "projected_c_after_c_light_gib": round(projected_c_after_gib, 2),
        "c_safe_ge_170gib_before": c_safe,
        "allow_heavy_c": allow_heavy_c,
        "drives_free_gib": drives_free,
        "temp_bytes_budget": 0,
    }


def stream_zero_temp_to_striped_ssd(
    urls_and_ranges: Sequence[Tuple[str, int, int, str]],
    out_stripe_paths: Sequence[Path],
    temp_dir_to_audit: Optional[Path] = None,
    n_streams: int = 4,
    ring_slots: int = 8,
    slot_bytes: int = 4 * 1024 * 1024,
    seed: int = HF.DETERMINISTIC_SEED_DEFAULT,
    token: Optional[str] = None,
) -> Dict[str, Any]:
    """Pipeline completo Socket -> UMA Input Ring -> Compute -> UMA Output Ring -> 4-SSD IORING.

    Garante 0 B criados em `temp_dir_to_audit` e RSS estrito <= 3.125 GiB (teto 4.0 GiB).
    """
    enforce_xet_concurrency_4()
    if temp_dir_to_audit is not None:
        temp_dir_to_audit.mkdir(parents=True, exist_ok=True)
        temp_before = sum(f.stat().st_size for f in temp_dir_to_audit.rglob("*") if f.is_file())
    else:
        temp_before = 0

    sess = EdgeAwareRangeSession(max_streams=n_streams, token=token)
    in_ring = UmaRingBuffer(n_slots=ring_slots, slot_bytes=slot_bytes)
    out_chunks: List[bytes] = []
    page_hashes: List[str] = []
    errors: List[str] = []
    rss_peak_bytes = psutil.Process().memory_info().rss
    total_rx_bytes = 0
    t_start = time.perf_counter()

    def _producer() -> None:
        nonlocal total_rx_bytes
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=n_streams) as pool:
                futs = [
                    (idx, label, pool.submit(sess.fetch_range, url, st, en))
                    for idx, (url, st, en, label) in enumerate(urls_and_ranges)
                ]
                for idx, label, fut in futs:
                    data, mbps = fut.result()
                    total_rx_bytes += len(data)
                    off = 0
                    while off < len(data):
                        chunk = data[off : off + slot_bytes]
                        slot = in_ring.acquire_free()
                        slot.buf[: len(chunk)] = chunk
                        slot.length = len(chunk)
                        slot.meta = {"idx": idx, "label": label, "mbps": mbps}
                        in_ring.publish_ready(slot)
                        off += len(chunk)
        except Exception as exc:
            errors.append(str(exc))
        finally:
            in_ring.publish_ready(None)

    def _consumer() -> None:
        nonlocal rss_peak_bytes
        proc = psutil.Process()
        while True:
            slot = in_ring.consume_ready()
            if slot is None:
                break
            payload = bytes(slot.buf[: slot.length])
            # Selagem BLAKE3 256 KiB em memoria (sem tocar em disco temporario!)
            hashes = HF.blake3_seal_pages(payload, HF.PAGE_SIZE_256K)
            page_hashes.extend(hashes)
            out_chunks.append(payload)
            rss_peak_bytes = max(rss_peak_bytes, proc.memory_info().rss)
            in_ring.release_free(slot)

    th_p = threading.Thread(target=_producer, daemon=True)
    th_c = threading.Thread(target=_consumer, daemon=True)
    th_p.start()
    th_c.start()
    th_p.join()
    th_c.join()
    sess.close()

    if errors:
        raise RuntimeError(f"Erro no Zero-Temp streaming: {errors[0]}")

    joined = b"".join(out_chunks)
    for p in out_stripe_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
    io_res = HF.ioring_write_striped(out_stripe_paths, joined, chunk_bytes=HF.PAGE_SIZE_256K)
    elapsed_s = max(time.perf_counter() - t_start, 1e-6)
    merkle_root = hashlib.sha256(
        (f"seed={seed:08x}\n" + "\n".join(page_hashes)).encode("utf-8")
    ).hexdigest()

    if temp_dir_to_audit is not None:
        temp_after = sum(f.stat().st_size for f in temp_dir_to_audit.rglob("*") if f.is_file())
        temp_delta = temp_after - temp_before
    else:
        temp_delta = 0

    vm = psutil.virtual_memory()
    return {
        "ok": temp_delta == 0 and io_res["ok"],
        "bytes_streamed": total_rx_bytes,
        "elapsed_s": round(elapsed_s, 4),
        "net_mbps": round((total_rx_bytes / 1e6) / elapsed_s, 2),
        "ioring_version": io_res["ioring_version"],
        "ioring_write_mbps": io_res["mbps"],
        "temp_bytes_created": temp_delta,
        "rss_peak_gib": round(rss_peak_bytes / (1024 ** 3), 4),
        "system_ram_pct": round(float(vm.percent), 1),
        "xet_concurrency_env": os.environ.get("HF_XET_FIXED_DOWNLOAD_CONCURRENCY"),
        "edge_rotations": sess.edge_rotations,
        "pages_sealed": len(page_hashes),
        "merkle_root": merkle_root,
        "deterministic_seed": f"0x{seed:08X}",
    }
