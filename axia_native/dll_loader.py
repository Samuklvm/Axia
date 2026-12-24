"""Carregador unificado de DLLs nativas pre-compiladas da Axia (Zero-Zig em runtime).

Resolve definitivamente C01, C05 e M08:
1. Normaliza quebras de linha (CRLF -> LF) ao calcular hashes de fontes C/H,
   impedindo que divergencias de line-ending invalidem estampas `.sha256`;
2. Quando uma DLL oficial pre-compilada existe e passa na verificacao de estampa
   ou `axia_native/native_dll_manifest.json` (ou quando `zig` nao esta disponivel
   no runtime empacotado do app instalado), carrega diretamente sem invocar
   `python -m ziglang cc`;
3. Nunca cria diretorios `build/` no app instalado antes de confirmar que o
   compilador `zig` realmente existe e a compilacao sera executada.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "axia_native" / "native_dll_manifest.json"
SUBPROC_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def normalized_source_hash(paths: Sequence[Path]) -> str:
    """SHA-256 deterministico sobre fontes C/H normalizados em LF."""
    h = hashlib.sha256()
    for p in paths:
        raw = Path(p).read_bytes().replace(b"\r\n", b"\n")
        h.update(raw)
    return h.hexdigest()


def raw_source_hash(paths: Sequence[Path]) -> str:
    """SHA-256 bruto (compatibilidade retroativa com estampas antigas)."""
    h = hashlib.sha256()
    for p in paths:
        h.update(Path(p).read_bytes())
    return h.hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def has_zig_compiler() -> Optional[List[str]]:
    """Retorna comando base `[..., 'cc']` se zig/ziglang existir, ou None sem lancar excecao."""
    env_zig = os.environ.get("AXIA_ZIG", "").strip()
    if env_zig and Path(env_zig).exists():
        return [env_zig, "cc"]
    try:
        spec = importlib.util.find_spec("ziglang")
        if spec is not None and spec.origin:
            cand = Path(spec.origin).resolve().parent / ("zig.exe" if os.name == "nt" else "zig")
            if cand.exists():
                return [str(cand), "cc"]
            return [sys.executable, "-m", "ziglang", "cc"]
    except Exception:
        pass
    for name in ("zig", "zig.exe"):
        found = shutil.which(name)
        if found:
            return [found, "cc"]
    return None


def load_manifest() -> Dict[str, Any]:
    if not MANIFEST_PATH.exists():
        return {"version": 1, "entries": {}}
    try:
        data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), dict):
            return data
    except Exception:
        pass
    return {"version": 1, "entries": {}}


def save_manifest(entries: Dict[str, Dict[str, Any]]) -> Path:
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "schema": "axia.native_dll_manifest.v1",
        "entries": entries,
    }
    MANIFEST_PATH.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return MANIFEST_PATH


def _manifest_matches_dll(dll_path: Path, key: Optional[str] = None) -> bool:
    manifest = load_manifest()
    entries = manifest.get("entries", {})
    if not entries or not dll_path.exists():
        return False
    try:
        rel = dll_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except Exception:
        rel = dll_path.name
    actual_sha = file_sha256(dll_path)
    if key and key in entries:
        ent = entries[key]
        if isinstance(ent, dict) and ent.get("dll_sha256") == actual_sha:
            return True
    for ent in entries.values():
        if not isinstance(ent, dict):
            continue
        if ent.get("dll_sha256") == actual_sha:
            ent_rel = str(ent.get("dll_rel", "")).replace("\\", "/")
            if ent_rel == rel or Path(ent_rel).name == dll_path.name:
                return True
    return False


def can_reuse_packaged_dll(
    dll_path: Path,
    src_paths: Sequence[Path],
    *,
    stamp_path: Optional[Path] = None,
    asm_path: Optional[Path] = None,
    key: Optional[str] = None,
    force: bool = False,
) -> Tuple[bool, str]:
    """Decide se uma DLL pre-compilada pode ser reutilizada com seguranca sem `zig`."""
    if force:
        return False, "force"
    dll = Path(dll_path)
    if not dll.exists() or dll.stat().st_size < 4096:
        return False, "missing_dll"

    existing_srcs = [Path(p) for p in src_paths if Path(p).exists()]
    norm_h = normalized_source_hash(existing_srcs) if existing_srcs else ""
    raw_h = raw_source_hash(existing_srcs) if existing_srcs else ""
    asm_ok = (asm_path is None) or Path(asm_path).exists()

    # 1. Estampa .sha256 bate (normalizada LF ou bruta)
    if stamp_path is not None and Path(stamp_path).exists():
        st = Path(stamp_path).read_text(encoding="utf-8", errors="ignore").strip()
        if st and (st == norm_h or st == raw_h) and asm_ok:
            return True, "stamp_match"

    # 2. Manifesto oficial de build verifica SHA-256 binario da DLL
    if _manifest_matches_dll(dll, key=key) and asm_ok:
        return True, "manifest_verified"

    # 3. Runtime empacotado sem zig: nunca falhar se a DLL ja esta presente!
    if has_zig_compiler() is None:
        return True, "packaged_prebuilt_no_zig"

    # 4. Fallback mtime quando nao ha stamp_path explicito
    if stamp_path is None and asm_ok and existing_srcs:
        newest_src = max(p.stat().st_mtime for p in existing_srcs)
        if dll.stat().st_mtime >= newest_src:
            if asm_path is None or Path(asm_path).stat().st_mtime >= newest_src:
                return True, "mtime_fresh"

    return False, "rebuild_needed"


def require_zig_cc(component: str) -> List[str]:
    """Retorna comando zig cc ou lanca erro limpo (sem criar pastas) se ausente."""
    cc = has_zig_compiler()
    if cc is None:
        raise RuntimeError(
            f"Compilador nativo indisponivel para '{component}' e nenhuma DLL pre-compilada foi encontrada. "
            "Reinstale o pacote oficial do Mako Studio com DLLs pre-compiladas ou instale 'ziglang'."
        )
    return cc


def run_cc(cmd: Sequence[str], *, timeout: int = 180) -> subprocess.CompletedProcess:
    r = subprocess.run(
        list(cmd),
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=SUBPROC_NO_WINDOW,
    )
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "").strip()[-800:]
        raise RuntimeError(f"Falha na compilacao nativa ({cmd[0]}): {err}")
    return r
