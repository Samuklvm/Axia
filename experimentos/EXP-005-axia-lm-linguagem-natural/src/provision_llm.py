"""Provisionamento automático do motor LLM local leve para a EXP-005.

Estratégia (16 GB RAM, CPU-only, cache fora do git em .cache_models/):
  1. Se `ollama` existir e já tiver um modelo compacto da lista de prioridade,
     retorna modo='ollama' com o modelo. (Nesta máquina ollama não está instalado.)
  2. Caso contrário, baixa um GGUF Q4_K_M compacto (~1 GB) do Hugging Face
     para `<repo>/.cache_models/` usando Range requests em paralelo (o CDN
     limita cada conexão a ~0.4 MB/s; 12 conexões dão ~3-4 MB/s), valida
     tamanho + SHA-256 e grava `model_meta.json`. O arquivo nunca entra no git
     (.cache_models/ e *.gguf estão no .gitignore).

Modelo padrão: Dolphin3.0-Qwen2.5-1.5B Q4_K_M (dolphin3 uncensored/compliant,
0.986 GB, Português razoável para 1.5B, llama.cpp CPU).
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
CACHE_DIR = REPO_ROOT / ".cache_models"
DEFAULT_REPO = "bartowski/Dolphin3.0-Qwen2.5-1.5B-GGUF"
DEFAULT_FILE = "Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf"
DEFAULT_URL = f"https://huggingface.co/{DEFAULT_REPO}/resolve/main/{DEFAULT_FILE}?download=true"
OLLAMA_PRIORITY = [
    "dolphin3", "dolphin-llama3", "dolphin-phi", "qwen2.5:3b", "qwen2.5:1.5b",
    "llama3.2:3b", "llama3.2:1b",
]


def detect_ollama() -> Optional[Dict[str, Any]]:
    exe = shutil.which("ollama")
    if not exe:
        return None
    try:
        res = subprocess.run([exe, "list"], capture_output=True, text=True, timeout=15)
        if res.returncode != 0:
            return None
        lines = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()]
        models = [ln.split()[0] for ln in lines[1:] if ln.split()]
        if not models:
            return {"exe": exe, "models": [], "selected": None}
        selected = None
        low = [m.lower() for m in models]
        for pref in OLLAMA_PRIORITY:
            for m, lm in zip(models, low):
                if pref in lm:
                    selected = m
                    break
            if selected:
                break
        return {"exe": exe, "models": models, "selected": selected or models[0]}
    except Exception:
        return None


def _head_info(url: str) -> Tuple[int, str]:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        size = int(r.headers.get("Content-Length", "0"))
        etag = (r.headers.get("X-Linked-Etag") or r.headers.get("ETag") or "").strip('"')
    return size, etag


def _official_lfs_sha256(repo_id: str, filename: str) -> str:
    """SHA-256 oficial do LFS via API do Hugging Face (o header X-Linked-Etag é hash Xet)."""
    import requests
    try:
        r = requests.get(f"https://huggingface.co/api/models/{repo_id}?blobs=true", timeout=30)
        r.raise_for_status()
        for s in r.json().get("siblings", []):
            if s.get("rfilename") == filename and isinstance(s.get("lfs"), dict):
                return str(s["lfs"].get("sha256", "")).lower()
    except Exception:
        return ""
    return ""


def _download_chunk(url: str, start: int, end: int, retries: int = 8) -> bytes:
    import requests
    last_err = None
    for attempt in range(retries):
        try:
            r = requests.get(
                url, stream=True, timeout=(20, 90),
                headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={start}-{end}"},
            )
            if r.status_code not in (200, 206):
                raise RuntimeError(f"HTTP {r.status_code}")
            got = 0
            buf = bytearray()
            for c in r.iter_content(1024 * 512):
                if c:
                    buf.extend(c)
                    got += len(c)
            r.close()
            if got != (end - start + 1):
                raise RuntimeError(f"tamanho parcial {got} != {end - start + 1}")
            return bytes(buf)
        except Exception as exc:  # retry
            last_err = exc
            time.sleep(min(2.0 * (attempt + 1), 10.0))
    raise RuntimeError(f"falha no chunk {start}-{end}: {last_err}")


def download_gguf(url: str = DEFAULT_URL, dest: Optional[Path] = None,
                  chunk_mb: int = 4, workers: int = 12) -> Dict[str, Any]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dest = Path(dest) if dest else (CACHE_DIR / DEFAULT_FILE)
    meta_path = CACHE_DIR / "model_meta.json"
    if dest.exists():
        size_head, etag = 0, ""
        try:
            size_head, etag = _head_info(url)
        except Exception:
            pass
        if size_head == 0 or dest.stat().st_size == size_head:
            h = hashlib.sha256(dest.read_bytes()).hexdigest() if dest.stat().st_size <= 1_200_000_000 else ""
            meta = {
                "repo": DEFAULT_REPO, "filename": dest.name, "path": str(dest),
                "size_bytes": dest.stat().st_size, "sha256": h, "etag": etag,
                "url": url, "reused_existing": True,
            }
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            return meta
    total, etag = _head_info(url)
    if total <= 0:
        raise RuntimeError("Content-Length desconhecido no HEAD")
    chunk = chunk_mb * 1024 * 1024
    ranges: List[Tuple[int, int]] = []
    pos = 0
    while pos < total:
        end = min(pos + chunk - 1, total - 1)
        ranges.append((pos, end))
        pos = end + 1
    tmp = dest.with_suffix(dest.suffix + ".part")
    t0 = time.time()
    done_bytes = 0
    next_report = 50 * 1024 * 1024
    with open(tmp, "wb") as fh:
        fh.truncate(total)
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(workers)) as ex:
        futs = {ex.submit(_download_chunk, url, a, b): (a, b) for a, b in ranges}
        pending = set(futs.keys())
        while pending:
            done, pending = concurrent.futures.wait(pending, return_when=concurrent.futures.FIRST_COMPLETED)
            for fut in done:
                a, b = futs[fut]
                data = fut.result()
                with open(tmp, "r+b") as fh:
                    fh.seek(a)
                    fh.write(data)
                done_bytes += len(data)
                if done_bytes >= next_report:
                    dt = max(time.time() - t0, 1e-6)
                    print(f"[download] {done_bytes/1e6:.1f}/{total/1e6:.1f} MB "
                          f"({done_bytes/1e6/dt:.2f} MB/s)", flush=True)
                    next_report += 50 * 1024 * 1024
    if tmp.stat().st_size != total:
        raise RuntimeError("tamanho final divergente")
    h = hashlib.sha256()
    with open(tmp, "rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    sha = h.hexdigest()
    expected_sha = _official_lfs_sha256(DEFAULT_REPO, dest.name)
    if expected_sha and sha.lower() != expected_sha:
        raise RuntimeError(f"SHA-256 divergente: {sha} != {expected_sha}")
    os.replace(tmp, dest)
    meta = {
        "repo": DEFAULT_REPO, "filename": dest.name, "path": str(dest),
        "size_bytes": total, "sha256": sha, "expected_lfs_sha256": expected_sha,
        "etag": etag, "url": url,
        "download_seconds": round(time.time() - t0, 2), "reused_existing": False,
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


LLAMA_BUILD = "b13435"
LLAMA_ZIP_URL = (
    f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_BUILD}/"
    f"llama-{LLAMA_BUILD}-bin-win-cpu-x64.zip"
)


def ensure_llama_server(force: bool = False) -> Dict[str, Any]:
    """Garante o llama-server.exe oficial (build CPU x64 com backends AVX2 por runtime).

    O wheel pré-compilado de llama-cpp-python 0.3.38 desta máquina falhou com
    STATUS_ILLEGAL_INSTRUCTION (0xc000001d) ao carregar a DLL (incompatibilidade
    de instrução no Ryzen 5 5600GT); o binário oficial CPU do llama.cpp usa
    dispatch runtime (haswell/AVX2 etc.) e funciona. Fica em .cache_models/.
    """
    dest_dir = CACHE_DIR / "llama_cpp_bin"
    server = dest_dir / "llama-server.exe"
    if server.exists() and not force:
        return {"exe": str(server), "dir": str(dest_dir), "reused_existing": True}
    import io
    import zipfile
    import requests
    dest_dir.mkdir(parents=True, exist_ok=True)
    r = requests.get(LLAMA_ZIP_URL, timeout=180)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    z.extractall(dest_dir)
    if not server.exists():
        raise RuntimeError("llama-server.exe ausente no zip oficial")
    return {"exe": str(server), "dir": str(dest_dir), "reused_existing": False,
            "url": LLAMA_ZIP_URL, "build": LLAMA_BUILD}


def provision_model(prefer_ollama: bool = True) -> Dict[str, Any]:
    if prefer_ollama:
        ol = detect_ollama()
        if ol and ol.get("selected"):
            return {"backend": "ollama", "model": ol["selected"], "ollama": ol}
    meta = download_gguf()
    srv = ensure_llama_server()
    return {
        "backend": "llama_server", "model": meta["filename"], "model_path": meta["path"],
        "server_exe": srv["exe"], "meta": meta, "server": srv,
        "nota_backend": "llama-cpp-python 0.3.38 (wheel) falhou com 0xc000001d nesta CPU; usado llama-server oficial CPU b13435 com dispatch AVX2.",
    }


if __name__ == "__main__":
    info = provision_model()
    print(json.dumps(info, ensure_ascii=False, indent=2))
