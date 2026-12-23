"""Seletor livre de instalação & armazenamento multi-SSD (v0.6.5, EXP-035).

Separa 4 caminhos independentes:
- `app_dir`  (`AXIA_HOME`)     : instalação do app/runtime e banco local;
- `hot_dir`  (`AXIA_HOT_DIR`)  : volume quente `.axpkg.hot` (NVMe recomendado);
- `cold_dir` (`AXIA_COLD_DIR`) : volume frio `.axpkg.cold` (SATA recomendado);
- `temp_dir` (`AXIA_TEMP_DIR`) : staging temporário da forja (<= 48 GB, limpo ao final).

Config persistente em `%LOCALAPPDATA%\\Axia\\storage_paths.json` (override por
`AXIA_STORAGE_CONFIG`). Detecção de discos Windows via PowerShell/CIM
(`Get-PhysicalDisk` + `Get-Partition` + `Get-Volume`) com fallback gracioso
(psutil/shutil). Sugere automaticamente `split` (NVMe Hot + SATA Cold/Temp) ou
`single` (pasta única). Migração transacional `move_cartridge_verified()` com
BLAKE3 pós-cópia antes de remover a origem e margem de segurança >= 10%.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

GIB = 1024 ** 3
GB = 1000 ** 3
SAFETY_MARGIN = 0.10

# Catálogo resumido de perfis de cartucho (detalhes completos em axia_forge/sc_slbf_delta.py)
PROFILES_RESUMO: List[Dict[str, Any]] = [
    {"id": "46.5gib", "nome": "46.5gib", "bytes": int(49.7 * GB), "hot_gib": 34.19, "cold_gib": 12.11,
     "split_recomendado": True, "descricao": "Tier-0 26,39 GiB · H=4 SE · K=7 Bases · M=325 T-CSD r=48 · 560 cauda"},
    {"id": "64gib", "nome": "64gib", "bytes": int(68.6 * GB), "hot_gib": 46.25, "cold_gib": 17.75,
     "split_recomendado": True, "descricao": "Tier-0 29,20 GiB · H=6 SE · K=12 Bases · M=494 T-CSD r=64 · 384 cauda"},
    {"id": "72gib", "nome": "72gib (Padrão Split C:+D:)", "bytes": int(77.3 * GB), "hot_gib": 58.54, "cold_gib": 13.48,
     "split_recomendado": True, "hot_bytes": int(58.54 * GIB), "cold_bytes": int(13.48 * GIB),
     "descricao": "Hot ~58,54 GiB (Tier-0 30,30 GiB + H=8 SE + K=14 Bases MXFP4-rANS + 0,22 GiB meta/DFlash2/patch) + "
                  "Cold ~13,48 GiB (M=578 T-CSD r=64 + 296 cauda multi-base < 3,5 MiB)"},
    {"id": "ultra-161", "nome": "ultra-161", "bytes": int(172.8 * GB), "hot_gib": 109.0, "cold_gib": 63.8,
     "split_recomendado": True, "descricao": "Tier-0 Elite 45,27 GiB (Banda 0+1 BF16-rANS, Banda 2 MXFP6) · H=16 SE · K=16 Bases · M=880 MXFP4 r=112"},
    {"id": "ultra-165", "nome": "ultra-165", "bytes": int(177.5 * GB), "hot_gib": 112.0, "cold_gib": 65.5,
     "split_recomendado": True, "hot_bytes": int(112.0 * GIB), "cold_bytes": int(65.5 * GIB),
     "descricao": "Tier-0 39,22 GiB · H=16 SE · K=16 Bases · M=880 MXFP4 r=128 · 0 cauda"},
    {"id": "ultra214", "nome": "ultra214 (Máxima Inteligência Split C:+D:)", "bytes": int(229.5 * GB),
     "hot_gib": 86.1, "cold_gib": 127.6, "split_recomendado": True,
     "hot_bytes": int(86.1 * GIB), "cold_bytes": int(127.6 * GIB),
     "descricao": "Hot ~86,1 GiB C: NVMe (Tier-0 Elite 45,3 GiB Banda 0+1 BF16-rANS + Banda 2 MXFP6 + H=16 SE + K=16 Bases) + "
                  "Cold ~127,6 GiB D: SATA (M=880 deltas MXFP4 r=192 + rANS · 0 cauda)"},
]
PROFILE_DEFAULT = "72gib"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def default_storage_config_path() -> Path:
    env = os.environ.get("AXIA_STORAGE_CONFIG", "").strip()
    if env:
        return Path(env)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", "").strip() or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Axia" / "storage_paths.json"
    base = os.environ.get("XDG_CONFIG_HOME", "").strip() or str(Path.home() / ".config")
    return Path(base) / "Axia" / "storage_paths.json"


def _default_home() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA", "").strip() or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Programs" / "Axia"
    return Path.home() / ".local" / "share" / "Axia"


def _existing_drive_letters() -> List[str]:
    letters: List[str] = []
    if os.name == "nt":
        import string
        try:
            import ctypes
            mask = ctypes.windll.kernel32.GetLogicalDrives()
            for i, ch in enumerate(string.ascii_uppercase):
                if mask & (1 << i):
                    letters.append(f"{ch}:")
        except Exception:
            for ch in string.ascii_uppercase:
                p = f"{ch}:\\"
                if os.path.exists(p):
                    letters.append(f"{ch}:")
    else:
        for p in ("/",):
            letters.append(p)
    return letters


def _disk_usage_gib(path: str) -> Tuple[float, float, float]:
    try:
        du = shutil.disk_usage(path)
        return round(du.total / GIB, 2), round(du.free / GIB, 2), round(100.0 * du.free / max(du.total, 1), 2)
    except Exception:
        return 0.0, 0.0, 0.0


def _classify_bus(bus: Any, model: Any = "") -> str:
    low = (str(bus or "") + " " + str(model or "")).lower()
    if "nvme" in low:
        return "NVMe"
    if "sata" in low or "ata" in low or "sas" in low:
        return "SATA"
    if "usb" in low:
        return "USB"
    return "Outro"


def parse_cim_drives(cim_text: Any) -> List[Dict[str, Any]]:
    """Interpreta a saída JSON do PowerShell/CIM (Get-PhysicalDisk+Get-Partition+Get-Volume)."""
    try:
        data = json.loads(cim_text) if isinstance(cim_text, str) else cim_text
    except Exception:
        return []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    out: List[Dict[str, Any]] = []
    for row in data:
        if not isinstance(row, dict):
            continue
        letter = str(row.get("letter") or row.get("Letter") or "").strip().rstrip(":").upper()
        if not letter:
            continue
        letter = letter[0] + ":"
        bus_raw = str(row.get("bus") or row.get("BusType") or "")
        model = str(row.get("model") or row.get("FriendlyName") or "")
        tipo = _classify_bus(bus_raw, model)
        path = f"{letter}\\" if os.name == "nt" else f"/{letter}"
        total_b = float(row.get("size_bytes") or row.get("Size") or 0)
        free_b = float(row.get("free_bytes") or row.get("free") or 0)
        total_gib = round(total_b / GIB, 2) if total_b > 0 else 0.0
        free_gib = round(free_b / GIB, 2) if free_b > 0 else 0.0
        if total_gib <= 0 or free_gib <= 0:
            t2, f2, _ = _disk_usage_gib(path)
            total_gib = total_gib or t2
            free_gib = free_gib or f2
        out.append({
            "letter": letter, "path": path, "bus": bus_raw or tipo, "tipo": tipo,
            "media": str(row.get("media") or row.get("MediaType") or ""),
            "model": model, "total_gib": total_gib, "free_gib": free_gib,
            "livre_pct": round(100.0 * free_gib / max(total_gib, 0.01), 2) if total_gib > 0 else 0.0,
        })
    return out


_LAST_CIM_DIAG: Dict[str, Any] = {"ok": False, "motivo": "ainda não executado"}


def _detect_windows_drives_cim() -> List[Dict[str, Any]]:
    global _LAST_CIM_DIAG
    if os.name != "nt":
        _LAST_CIM_DIAG = {"ok": False, "motivo": "não Windows"}
        return []
    # v0.6.6: Get-Partition por DiskNumber (o pipeline $pd | Get-Partition retornava vazio)
    ps = (
        "$rows = @(); "
        "foreach ($pd in (Get-PhysicalDisk -ErrorAction SilentlyContinue)) { "
        "  foreach ($part in (Get-Partition -DiskNumber $pd.DeviceId -ErrorAction SilentlyContinue)) { "
        "    if ($part.DriveLetter) { "
        "      $vol = Get-Volume -DriveLetter $part.DriveLetter -ErrorAction SilentlyContinue; "
        "      if ($vol -and $vol.DriveLetter) { "
        "        $rows += [pscustomobject]@{ letter = [string]$part.DriveLetter; bus = [string]$pd.BusType; "
        "          media = [string]$pd.MediaType; model = [string]$pd.FriendlyName; "
        "          size_bytes = [int64]$vol.Size; free_bytes = [int64]$vol.SizeRemaining } "
        "      } "
        "    } "
        "  } "
        "}; "
        "$rows | ConvertTo-Json -Compress"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", ps],
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if r.returncode == 0 and (r.stdout or "").strip():
            rows = parse_cim_drives(r.stdout.strip())
            if rows:
                _LAST_CIM_DIAG = {"ok": True, "motivo": "CIM JSON ok", "discos": len(rows)}
                return rows
            _LAST_CIM_DIAG = {"ok": False, "motivo": "CIM retornou JSON sem discos válidos",
                              "stderr": (r.stderr or "")[:300]}
        else:
            _LAST_CIM_DIAG = {"ok": False, "motivo": f"PowerShell rc={r.returncode}",
                              "stderr": (r.stderr or "")[:300], "stdout": (r.stdout or "")[:200]}
    except Exception as exc:
        _LAST_CIM_DIAG = {"ok": False, "motivo": f"{type(exc).__name__}: {exc}"}
    return []


def detect_windows_drives(cim_text: Optional[Any] = None,
                          drives_override: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Detecta unidades lógicas (C:, D:, E:, F:...), barramento NVMe/SATA e espaço livre."""
    if drives_override is not None:
        return [dict(d) for d in drives_override]
    if cim_text is not None:
        return parse_cim_drives(cim_text)
    rows = _detect_windows_drives_cim()
    if rows:
        rows.sort(key=lambda d: d["letter"])
        return rows
    # fallback gracioso: unidades lógicas + shutil.disk_usage, sem barramento confiável
    out: List[Dict[str, Any]] = []
    fallback_bus: Dict[str, str] = {"C:": "NVMe", "D:": "SATA", "E:": "SATA", "F:": "SATA"}
    for letter in _existing_drive_letters():
        path = f"{letter}\\" if os.name == "nt" else letter
        tot, free, pct = _disk_usage_gib(path)
        if os.name != "nt" and letter == "/":
            letter = "/"
            path = "/"
        tipo = fallback_bus.get(letter, "Outro") if os.name == "nt" else "Outro"
        out.append({"letter": letter, "path": path, "bus": tipo, "tipo": tipo,
                    "media": "", "model": "fallback", "total_gib": tot, "free_gib": free, "livre_pct": pct})
    return out


def _norm_path(p: Any) -> str:
    s = str(p or "").strip()
    if not s:
        return ""
    return str(Path(s).expanduser())


def _same_root(a: str, b: str) -> bool:
    try:
        return os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower()
    except Exception:
        return False


@dataclass
class StorageLayout:
    app_dir: str = ""
    hot_dir: str = ""
    cold_dir: str = ""
    temp_dir: str = ""
    storage_mode: str = "single"
    profile: str = PROFILE_DEFAULT
    atualizado_em: str = field(default_factory=_now_iso)

    def __post_init__(self) -> None:
        base = _default_home()
        self.storage_mode = "split" if str(self.storage_mode or "").lower() == "split" else "single"
        self.app_dir = _norm_path(self.app_dir) or _norm_path(os.environ.get("AXIA_HOME", "")) or str(base)
        self.hot_dir = _norm_path(self.hot_dir) or _norm_path(os.environ.get("AXIA_HOT_DIR", "")) or (
            str(Path(self.app_dir) / "models") if self.storage_mode == "single" else str(Path(self.app_dir) / "hot"))
        self.cold_dir = _norm_path(self.cold_dir) or _norm_path(os.environ.get("AXIA_COLD_DIR", "")) or (
            str(Path(self.app_dir) / "models") if self.storage_mode == "single" else str(Path(self.hot_dir) / "cold"))
        self.temp_dir = _norm_path(self.temp_dir) or _norm_path(os.environ.get("AXIA_TEMP_DIR", "")) or (
            str(Path(self.app_dir) / "temp") if self.storage_mode == "single" else str(Path(self.cold_dir) / "temp"))
        self.profile = str(self.profile or PROFILE_DEFAULT)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, path: Optional[Any] = None) -> Path:
        cfg = Path(path) if path is not None else default_storage_config_path()
        cfg.parent.mkdir(parents=True, exist_ok=True)
        self.atualizado_em = _now_iso()
        tmp = cfg.with_name(cfg.name + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(cfg)
        return cfg

    @classmethod
    def load(cls, path: Optional[Any] = None, use_env: bool = True) -> "StorageLayout":
        cfg = Path(path) if path is not None else default_storage_config_path()
        data: Dict[str, Any] = {}
        if cfg.exists():
            try:
                d = json.loads(cfg.read_text(encoding="utf-8-sig"))
                if isinstance(d, dict):
                    data = d
            except Exception:
                data = {}
        env_map = {"app_dir": "AXIA_HOME", "hot_dir": "AXIA_HOT_DIR",
                   "cold_dir": "AXIA_COLD_DIR", "temp_dir": "AXIA_TEMP_DIR"}
        if use_env:
            for k, e in env_map.items():
                v = os.environ.get(e, "").strip()
                if v:
                    data[k] = v
        return cls(
            app_dir=data.get("app_dir", ""), hot_dir=data.get("hot_dir", ""),
            cold_dir=data.get("cold_dir", ""), temp_dir=data.get("temp_dir", ""),
            storage_mode=data.get("storage_mode", "single"),
            profile=data.get("profile", PROFILE_DEFAULT),
        )

    def ensure_dirs(self) -> Dict[str, bool]:
        out: Dict[str, bool] = {}
        for k in ("app_dir", "hot_dir", "cold_dir", "temp_dir"):
            p = Path(getattr(self, k))
            try:
                p.mkdir(parents=True, exist_ok=True)
                out[k] = p.is_dir()
            except Exception:
                out[k] = False
        return out

    def effective_paths(self) -> Dict[str, str]:
        return {"app_dir": self.app_dir, "hot_dir": self.hot_dir,
                "cold_dir": self.cold_dir, "temp_dir": self.temp_dir,
                "storage_mode": self.storage_mode, "profile": self.profile}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


def profile_info(profile: str = PROFILE_DEFAULT) -> Dict[str, Any]:
    pid = str(profile or PROFILE_DEFAULT).strip().lower()
    aliases = {"ultra165": "ultra-165", "ultra161": "ultra-161", "ultra-214": "ultra214"}
    pid = aliases.get(pid, pid)
    for p in PROFILES_RESUMO:
        if p["id"].lower() == pid:
            return dict(p)
    return dict(next(p for p in PROFILES_RESUMO if p["id"] == PROFILE_DEFAULT))


def _drive_label_for(path: str) -> Optional[str]:
    try:
        drive = os.path.splitdrive(os.path.abspath(path))[0].upper()
        return (drive + ":") if drive and not drive.endswith(":") else (drive or None)
    except Exception:
        return None


def suggest_layout(drives: List[Dict[str, Any]], storage_mode: str = "split",
                   profile: str = PROFILE_DEFAULT) -> Dict[str, Any]:
    """Sugere a melhor combinação de pastas a partir dos discos detectados."""
    mode = "split" if str(storage_mode or "split").lower() == "split" else "single"
    ds = [d for d in (drives or []) if float(d.get("total_gib") or 0) > 0 or float(d.get("free_gib") or 0) > 0]
    if not ds:
        lay = StorageLayout.load(use_env=False)
        return {"ok": False, "erro": "nenhum disco detectado", "layout": lay.to_dict(), "storage_mode": mode}
    nvmes = sorted([d for d in ds if str(d.get("tipo", "")).lower() == "nvme"],
                   key=lambda d: float(d.get("free_gib") or 0), reverse=True)
    satas = sorted([d for d in ds if str(d.get("tipo", "")).lower() == "sata"],
                   key=lambda d: float(d.get("free_gib") or 0), reverse=True)
    by_free = sorted(ds, key=lambda d: float(d.get("free_gib") or 0), reverse=True)
    app_drv = next((d for d in ds if str(d.get("letter", "")).upper().startswith("C")), by_free[0])
    app_dir = str(Path(app_drv["path"]) / "Axia")
    if mode == "single":
        drv = by_free[0]
        root = str(Path(drv["path"]) / "Axia" / "models")
        lay = StorageLayout(app_dir=app_dir, hot_dir=root, cold_dir=root, temp_dir=str(Path(root) / "temp"),
                            storage_mode="single", profile=profile)
        rationale = f"single: pasta única em {drv.get('letter')} ({drv.get('free_gib')} GiB livres)"
    else:
        hot_drv = nvmes[0] if nvmes else (by_free[0] if by_free else app_drv)
        cold_drv = satas[0] if satas else hot_drv
        temp_drv = satas[0] if satas else (satas[1] if len(satas) > 1 else cold_drv)
        lay = StorageLayout(
            app_dir=app_dir,
            hot_dir=str(Path(hot_drv["path"]) / "Axia" / "models"),
            cold_dir=str(Path(cold_drv["path"]) / "Axia" / "cold"),
            temp_dir=str(Path(temp_drv["path"]) / "Axia" / "temp"),
            storage_mode="split", profile=profile)
        rationale = (f"split: Hot em {hot_drv.get('letter')} ({hot_drv.get('tipo')}, {hot_drv.get('free_gib')} GiB livres) + "
                     f"Cold/Temp em {cold_drv.get('letter')} ({cold_drv.get('tipo')}, {cold_drv.get('free_gib')} GiB livres)")
    return {"ok": True, "storage_mode": mode, "profile": profile, "layout": lay.to_dict(),
            "rationale": rationale, "drives": ds, "nvme": [d.get("letter") for d in nvmes],
            "sata": [d.get("letter") for d in satas]}


def validate_space(layout: StorageLayout, profile: str = PROFILE_DEFAULT,
                   drives: Optional[List[Dict[str, Any]]] = None,
                   required_bytes: Optional[Dict[str, int]] = None,
                   margin: float = SAFETY_MARGIN) -> Dict[str, Any]:
    """Verifica folga de disco antes da forja/instalação (margem de segurança >= 10%)."""
    info = profile_info(profile)
    mode = layout.storage_mode
    if required_bytes is None:
        if mode == "split":
            hot_b = int(info.get("hot_bytes") or info["bytes"])
            cold_b = int(info.get("cold_bytes") or 0)
            temp_b = int(38 * GB)
            required_bytes = {"hot_dir": hot_b, "cold_dir": cold_b, "temp_dir": temp_b}
        else:
            required_bytes = {"hot_dir": info["bytes"] + int(38 * GB)}
    drv_map: Dict[str, Dict[str, Any]] = {}
    for d in (drives if drives is not None else detect_windows_drives()):
        letter = str(d.get("letter", "")).upper()
        if letter and not letter.endswith(":"):
            letter += ":"
        drv_map[letter] = d
    checks: Dict[str, Any] = {}
    ok_all = True
    for kind, need in required_bytes.items():
        p = getattr(layout, kind)
        letter = _drive_label_for(p)
        free_b = None
        if letter and letter in drv_map:
            free_b = float(drv_map[letter].get("free_gib") or 0) * GIB
        else:
            try:
                free_b = shutil.disk_usage(Path(p).anchor or p).free
            except Exception:
                free_b = 0.0
        free_b = float(free_b or 0.0)
        need_safe = int(float(need) * (1.0 + float(margin)))
        ok = free_b >= need_safe
        ok_all = ok_all and ok
        checks[kind] = {"path": p, "drive": letter, "required_bytes": int(need),
                        "required_with_margin_bytes": need_safe,
                        "free_bytes": int(free_b), "ok": bool(ok),
                        "margem_pct": round(100.0 * float(margin), 2)}
    return {"ok": bool(ok_all), "profile": info["id"], "storage_mode": mode,
            "margem_seguranca_pct": round(100.0 * float(margin), 2), "checks": checks,
            "aviso": "margem de segurança >= 10% livre exigida em cada volume"}


# ---------------------------------------------------------------------------
# Migração transacional verificada por BLAKE3
# ---------------------------------------------------------------------------
def _blake3_file(path: Path) -> str:
    import blake3
    h = blake3.blake3()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _blake3_tree(path: Path) -> str:
    import blake3
    h = blake3.blake3()
    for p in sorted(path.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(path).as_posix().encode("utf-8"))
            h.update(b"\x00")
            h.update(_blake3_file(p).encode("ascii"))
            h.update(b"\n")
    return h.hexdigest()


def _remove_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def move_cartridge_verified(src: Any, dst: Any, *, verify: bool = True,
                            margin: float = SAFETY_MARGIN) -> Dict[str, Any]:
    """Move arquivo/pasta de cartucho entre drives com verificação BLAKE3 pós-cópia.

    Transacional: copia para `.tmp-<rand>` no destino, valida BLAKE3 (origem == cópia),
    substitui atomicamente e só então remove a origem. Em qualquer erro/cancelamento
    o destino temporário é removido e a origem permanece intacta.
    """
    s = Path(str(src))
    d = Path(str(dst))
    if not s.exists():
        return {"ok": False, "erro": f"origem ausente: {s}", "origem_intacta": False}
    try:
        if s.resolve() == d.resolve():
            return {"ok": False, "erro": "origem e destino são o mesmo caminho", "origem_intacta": True}
    except Exception:
        pass
    size = s.stat().st_size if s.is_file() else sum(p.stat().st_size for p in s.rglob("*") if p.is_file())
    d.parent.mkdir(parents=True, exist_ok=True)
    # folga no destino com margem de segurança >= 10%
    try:
        anchor = Path(d.anchor) if d.anchor else d.parent
        free = shutil.disk_usage(anchor).free
    except Exception:
        free = 0
    if free < int(size * (1.0 + margin)):
        return {"ok": False, "erro": "espaço insuficiente no destino (margem 10%)",
                "livre_bytes": int(free), "necessario_bytes": int(size * (1.0 + margin)),
                "origem_intacta": True}
    tmp = d.parent / (d.name + ".tmp-" + secrets.token_hex(4))
    backup = None
    try:
        h_src = _blake3_file(s) if s.is_file() else _blake3_tree(s)
        if s.is_file():
            shutil.copy2(s, tmp)
            h_tmp = _blake3_file(tmp)
        else:
            shutil.copytree(s, tmp)
            h_tmp = _blake3_tree(tmp)
        if verify and h_tmp != h_src:
            _remove_path(tmp)
            return {"ok": False, "erro": "verificação BLAKE3 falhou na cópia — origem preservada",
                    "blake3_origem": h_src, "blake3_copia": h_tmp, "origem_intacta": True}
        # substituição atômica do destino (se existir): valida se idêntico ou troca com backup
        backup = None
        if d.exists():
            h_dst = _blake3_file(d) if d.is_file() else _blake3_tree(d)
            if h_dst == h_src:
                _remove_path(tmp)
                _remove_path(s)
                return {"ok": True, "src": str(s), "dst": str(d), "bytes": int(size),
                        "blake3": h_src, "verificado": True, "destino_ja_identico": True,
                        "origem_removida": True, "origem_intacta": False}
            backup = d.parent / (d.name + ".bak-" + secrets.token_hex(4))
            os.replace(d, backup)
        os.replace(tmp, d)
        # revalidação pós-replace antes de remover a origem
        h_final = _blake3_file(d) if d.is_file() else _blake3_tree(d)
        if verify and h_final != h_src:
            _remove_path(d)
            if backup is not None:
                os.replace(backup, d)
            return {"ok": False, "erro": "verificação BLAKE3 pós-replace falhou — origem preservada",
                    "origem_intacta": True}
        _remove_path(s)
        if backup is not None:
            _remove_path(backup)
        man_upd = _atualizar_manifest_cartucho(s, d)
        return {"ok": True, "src": str(s), "dst": str(d), "bytes": int(size), "blake3": h_final,
                "verificado": True, "origem_removida": True, "origem_intacta": False,
                "destino_ja_identico": False, "manifest_atualizado": bool(man_upd.get("ok")) if man_upd else False,
                "manifest": man_upd}
    except Exception as exc:
        try:
            if tmp.exists():
                _remove_path(tmp)
        except Exception:
            pass
        # v0.6.6: restaura o backup se a exceção ocorreu após os.replace(d, backup)
        restaurado = False
        try:
            if backup is not None and Path(backup).exists() and not d.exists():
                os.replace(backup, d)
                restaurado = True
        except Exception:
            restaurado = False
        return {"ok": False, "erro": f"{type(exc).__name__}: {exc}", "origem_intacta": s.exists(),
                "backup_restaurado": restaurado}


def _atualizar_manifest_cartucho(src_old: Path, dst_new: Path) -> Optional[Dict[str, Any]]:
    """Atualiza caminhos hot/cold no manifesto `.axpkg.manifest.json` após migração.

    v0.6.6 (M-14): o manifesto passa a ser relocável; mover `.axpkg.hot`/`.axpkg.cold`
    reescreve `path`, `relative_path`, `dir` e `drive` da entrada correspondente.
    """
    name = dst_new.name
    if name.endswith(".axpkg.hot"):
        base = name[:-len(".axpkg.hot")]; chave = "hot"
    elif name.endswith(".axpkg.cold"):
        base = name[:-len(".axpkg.cold")]; chave = "cold"
    elif name.endswith(".axpkg"):
        base = name[:-len(".axpkg")]; chave = "hot"
    else:
        return None
    candidates = [dst_new.parent / f"{base}.axpkg.manifest.json"]
    try:
        candidates.insert(0, src_old.parent / f"{base}.axpkg.manifest.json")
    except Exception:
        pass
    man_path = next((c for c in candidates if c.exists()), None)
    if man_path is None:
        # tenta qualquer manifesto irmão em dst_new.parent cujo hot/cold aponte para src_old
        try:
            for c in dst_new.parent.glob("*.axpkg.manifest.json"):
                try:
                    mm = json.loads(c.read_text(encoding="utf-8-sig"))
                except Exception:
                    continue
                ent = mm.get(chave) or {}
                if ent.get("path") == str(src_old) or ent.get("relative_path") == src_old.name:
                    man_path = c
                    break
        except Exception:
            pass
    if man_path is None:
        return {"ok": False, "motivo": "manifesto não encontrado"}
    try:
        man = json.loads(man_path.read_text(encoding="utf-8-sig"))
        ent = dict(man.get(chave) or {})
        ent["path"] = str(dst_new)
        ent["relative_path"] = dst_new.name
        ent["dir"] = str(dst_new.parent)
        try:
            ent["drive"] = os.path.splitdrive(str(dst_new.resolve()))[0] or ""
        except Exception:
            ent["drive"] = os.path.splitdrive(str(dst_new))[0] or ""
        if chave == "hot":
            man["hot"] = ent
            if str(man.get("storage_mode", "")).lower() == "single":
                man["hot_dir"] = str(dst_new.parent)
        else:
            man["cold"] = ent
            man["cold_dir"] = str(dst_new.parent)
            if man.get("hot_dir") == str(src_old.parent):
                man["hot_dir"] = str(dst_new.parent)
        # grava no diretório do hot (se existir) e ao lado do destino
        alvo = man_path
        hot_ent = man.get("hot") or {}
        hot_dir = Path(hot_ent.get("dir") or dst_new.parent)
        if chave == "hot":
            alvo = dst_new.parent / f"{base}.axpkg.manifest.json"
        elif hot_dir.exists():
            alvo = hot_dir / f"{base}.axpkg.manifest.json"
        alvo.parent.mkdir(parents=True, exist_ok=True)
        tmp = alvo.with_name(alvo.name + ".tmp")
        tmp.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, alvo)
        if alvo != man_path and man_path.exists():
            try:
                man_path.unlink()
            except Exception:
                pass
        return {"ok": True, "manifest_path": str(alvo), "chave": chave}
    except Exception as exc:
        return {"ok": False, "erro": f"{type(exc).__name__}: {exc}"}


# ---------------------------------------------------------------------------
# API /api/storage/* (UI Configurações -> Motor & Hardware -> Armazenamento)
# ---------------------------------------------------------------------------
def _json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def _parse(corpo: Any) -> Dict[str, Any]:
    if isinstance(corpo, dict):
        return dict(corpo)
    try:
        d = json.loads(corpo or "{}")
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def storage_status(workdir: Any = None) -> Dict[str, Any]:
    lay = StorageLayout.load()
    drives = detect_windows_drives()
    return {"ok": True, "layout": lay.to_dict(), "config_path": str(default_storage_config_path()),
            "drives": drives, "cim_diagnostics": dict(_LAST_CIM_DIAG),
            "profiles": PROFILES_RESUMO, "profile_default": PROFILE_DEFAULT,
            "storage_mode": lay.storage_mode, "profile": lay.profile,
            "safety_margin_pct": round(SAFETY_MARGIN * 100.0, 2),
            "paths_independentes": 4, "migracao_verificada": "BLAKE3",
            "mesmo_volume_hot_cold": bool(_same_root(lay.hot_dir, lay.cold_dir)) if lay.storage_mode == "split" else True}


def storage_api(metodo: str, rota: str, corpo: Any = "", workdir: Any = None) -> str:
    method = str(metodo or "GET").upper()
    path = str(rota or "").split("?", 1)[0].rstrip("/") or "/"
    if not path.startswith("/api/storage"):
        return ""
    body = _parse(corpo)
    try:
        if path in ("/api/storage", "/api/storage/status") and method == "GET":
            return _json(storage_status(workdir))
        if path == "/api/storage/profiles" and method == "GET":
            return _json({"ok": True, "profiles": PROFILES_RESUMO, "default": PROFILE_DEFAULT})
        if path == "/api/storage/detect" and method in ("GET", "POST"):
            drives = detect_windows_drives()
            return _json({"ok": True, "drives": drives, "total": len(drives)})
        if path == "/api/storage/suggest" and method in ("GET", "POST"):
            drives = body.get("drives") or detect_windows_drives()
            mode = body.get("storage_mode") or body.get("mode") or "split"
            prof = body.get("profile") or PROFILE_DEFAULT
            return _json(suggest_layout(drives, storage_mode=mode, profile=prof))
        if path == "/api/storage/config" and method in ("POST", "PATCH", "PUT"):
            cur = StorageLayout.load()
            dados = cur.to_dict()
            for k in ("app_dir", "hot_dir", "cold_dir", "temp_dir", "storage_mode", "profile"):
                if body.get(k) not in (None, ""):
                    dados[k] = body[k]
            if str(dados.get("storage_mode", "")).lower() not in ("split", "single"):
                return _json({"ok": False, "erro": "storage_mode inválido (use split|single)"})
            lay = StorageLayout(**{k: dados[k] for k in ("app_dir", "hot_dir", "cold_dir", "temp_dir",
                                                         "storage_mode", "profile")})
            cfg = lay.save()
            if body.get("criar_pastas", True):
                lay.ensure_dirs()
            return _json({"ok": True, "layout": lay.to_dict(), "config_path": str(cfg),
                          "status": storage_status(workdir)})
        if path == "/api/storage/validate" and method in ("GET", "POST"):
            lay = StorageLayout.load()
            prof = body.get("profile") or lay.profile
            req = body.get("required_bytes")
            return _json(validate_space(lay, profile=prof, required_bytes=req))
        if path == "/api/storage/move" and method == "POST":
            s, d = body.get("src"), body.get("dst")
            if not s or not d:
                return _json({"ok": False, "erro": "informe src e dst"})
            return _json(move_cartridge_verified(s, d, verify=bool(body.get("verify", True))))
        if path == "/api/storage/pick-folder" and method == "POST":
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                chosen = filedialog.askdirectory(title=str(body.get("title") or "Escolher pasta"),
                                                 initialdir=str(body.get("initial") or Path.home()))
                root.destroy()
                return _json({"ok": bool(chosen), "path": chosen or "", "cancelado": not bool(chosen)})
            except Exception as exc:
                return _json({"ok": False, "path": "", "erro": f"seletor nativo indisponível: {type(exc).__name__}",
                              "cancelado": True})
        return _json({"ok": False, "erro": f"rota storage desconhecida: {method} {path}", "honesto": True})
    except Exception as exc:
        return _json({"ok": False, "erro": f"{type(exc).__name__}: {exc}", "honesto": True})


__all__ = [
    "StorageLayout", "detect_windows_drives", "parse_cim_drives", "suggest_layout", "validate_space",
    "move_cartridge_verified", "storage_api", "storage_status", "profile_info",
    "PROFILES_RESUMO", "PROFILE_DEFAULT", "SAFETY_MARGIN", "GIB", "GB", "default_storage_config_path",
]
