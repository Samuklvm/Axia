"""Primitivas de sistema do host Axia (somente leitura/local)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import psutil

REPO_ROOT = Path(__file__).resolve().parents[2]
AXIA_VERSION = "0.7.5"




# ---------------------------------------------------------------------------
# v0.5 — isolamento obrigatório de dados (MAKO_DATA_DIR / MAKO_DB_PATH / MAKO_CONFIG_PATH)
# ---------------------------------------------------------------------------
MAKO_SETTINGS_DEFAULT = "mako_settings.json"
MAKO_CORE_DB_REL = ".mako/desktop/mako_core_db.json"


def _env_mako(nome: str) -> str:
    try:
        return os.environ.get(nome, "").strip()
    except Exception:
        return ""


def _workdir_inside_repo(workdir: Any) -> bool:
    try:
        wd = Path(str(workdir)).resolve() if workdir is not None else Path.cwd().resolve()
        repo = REPO_ROOT.resolve()
        return wd == repo or repo in wd.parents
    except Exception:
        return False


def resolver_dados(caminho: str, workdir: Any = None, *, para_escrita: bool = False) -> Path:
    """Resolve caminho de DADOS do app (.mako/... e mako_settings.json).

    Em testes automatizados (workdir dentro do repo + MAKO_* definidos) os dados
    são redirecionados para fora do repositório. Workdirs temporários explícitos
    fora do repo continuam isolados naturalmente no próprio workdir.
    """
    p = Path(str(caminho))
    if p.is_absolute():
        return p
    rel = p.as_posix()
    wd = Path(str(workdir)).resolve() if workdir is not None else (REPO_ROOT.resolve() if False else Path.cwd().resolve())
    data_like = (rel == MAKO_SETTINGS_DEFAULT or "mako_core_db" in rel
                 or rel == ".mako" or rel.startswith(".mako/"))
    if _workdir_inside_repo(workdir):
        cfg = _env_mako("MAKO_CONFIG_PATH")
        db = _env_mako("MAKO_DB_PATH")
        data = _env_mako("MAKO_DATA_DIR")
        if rel == MAKO_SETTINGS_DEFAULT and cfg:
            return Path(cfg)
        if "mako_core_db" in rel and db:
            return Path(db)
        if (rel == ".mako" or rel.startswith(".mako/")) and data:
            base = Path(data)
            rest = rel[len(".mako/"):] if rel.startswith(".mako/") else ""
            return (base / rest) if rest else base
    if para_escrita or data_like:
        # dados do app (.mako/... e mako_settings.json) nunca caem no fallback do repo real
        base_wd = Path(str(workdir)) if workdir is not None else wd
        return base_wd / p
    return resolver_caminho(str(caminho), workdir)


def arquivo_data_url(caminho: str, workdir: Any = None) -> str:
    """Conector mínimo: lê imagem local (.png/.jpg/.jpeg/.webp) e devolve data URL (até 8 MiB)."""
    try:
        import base64
        p = resolver_caminho(str(caminho), workdir)
        if not p.is_file():
            return ""
        ext = p.suffix.lower()
        mimes = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
        mime = mimes.get(ext)
        if not mime:
            return ""
        if p.stat().st_size > 8 * 1024 * 1024:
            return ""
        raw = p.read_bytes()
        return "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")
    except Exception:
        return ""


def versao() -> str:
    return AXIA_VERSION


def progresso(etapa: Any, detalhe: Any = "", kind: str = "stage") -> bool:
    """Publica etapa em tempo real no stream SSE ativo da thread atual (se houver)."""
    try:
        from .portal_server import emit_stream_progress
        return emit_stream_progress(str(etapa or ""), str(detalhe or ""), kind=str(kind or "stage"))
    except Exception:
        return False


def caminho_absoluto(caminho: str, workdir: Any = None) -> str:
    try:
        p = Path(str(caminho))
        if p.is_absolute():
            return str(p)
        base = Path(workdir) if workdir is not None else REPO_ROOT
        return str((base / p).resolve())
    except Exception:
        return str(caminho)


def data_hoje() -> str:
    from datetime import date
    return date.today().isoformat()


def data_ontem() -> str:
    from datetime import date, timedelta
    return (date.today() - timedelta(days=1)).isoformat()


def apagar_dados(caminho: str, workdir: Any = None) -> bool:
    """Conector minimo: apaga arquivo de dados dentro do workdir/repo."""
    try:
        p = Path(str(caminho))
        if p.is_absolute():
            cand = p
        else:
            cand = resolver_dados(str(caminho), workdir, para_escrita=False)
            if not cand.exists() and not _workdir_inside_repo(workdir):
                cand = (Path(workdir) / p) if workdir is not None and (Path(workdir) / p).exists() else (REPO_ROOT / p)
        if cand.is_file():
            cand.unlink()
            return True
    except Exception:
        pass
    return False


def cortar_loop_repeticao(texto: str) -> str:
    """Guarda anti-loop determinístico pós-geração (n-gramas repetidos >= 4x)."""
    from .llm_driver import _cortar_loop_repeticao
    return _cortar_loop_repeticao(texto)


def _storage_hot_dir() -> Optional[Path]:
    try:
        from axia_engine.storage_layout import StorageLayout
        hot = Path(StorageLayout.load().hot_dir)
        return hot if hot.is_dir() else None
    except Exception:
        return None


def arquivo_existe(caminho: str, workdir: Any = None) -> bool:
    """Conector minimo: existe arquivo/diretorio (workdir, repo ou hot_dir para cartuchos)."""
    try:
        p = Path(str(caminho))
        if p.is_absolute():
            return p.exists()
        cand = resolver_dados(str(caminho), workdir, para_escrita=False)
        if cand.exists():
            return True
        if workdir is not None and (Path(workdir) / p).exists():
            return True
        if (REPO_ROOT / p).exists():
            return True
        rel = p.as_posix()
        if rel.startswith("./"):
            rel = rel[2:]
        if rel.startswith(".cache_models/") and (
            rel.lower().endswith(".axpkg") or rel.lower().endswith(".axpkg.manifest.json")
        ):
            hot = _storage_hot_dir()
            if hot is not None and (hot / p.name).is_file():
                return True
        return False
    except Exception:
        return False


def listar_arquivos(diretorio: str, extensao: str = "", workdir: Any = None) -> List[str]:
    """Conector minimo: lista nomes de arquivos de um diretorio (workdir, repo e hot_dir p/ cartuchos)."""
    try:
        d = Path(str(diretorio))
        bases: List[Path] = []
        if d.is_absolute():
            if d.is_dir():
                bases.append(d)
        else:
            cand = resolver_dados(str(diretorio), workdir, para_escrita=False)
            if cand.is_dir():
                bases.append(cand)
            elif workdir is not None and (Path(workdir) / d).is_dir():
                bases.append(Path(workdir) / d)
            elif (REPO_ROOT / d).is_dir():
                bases.append(REPO_ROOT / d)
            rel_dir = d.as_posix().rstrip("/")
            if rel_dir.startswith("./"):
                rel_dir = rel_dir[2:]
            ext_low = str(extensao or "").lower()
            if rel_dir == ".cache_models" and ext_low in (".axpkg", ".axpkg.manifest.json"):
                hot = _storage_hot_dir()
                if hot is not None and hot not in bases:
                    bases.append(hot)
        if not bases:
            return []
        ext = str(extensao or "").lower()
        seen: set[str] = set()
        out: List[str] = []
        for base in bases:
            for f in sorted(base.iterdir(), key=lambda x: x.name.lower()):
                if not f.is_file():
                    continue
                if ext and not f.name.lower().endswith(ext):
                    continue
                if f.name not in seen:
                    seen.add(f.name)
                    out.append(f.name)
        return out
    except Exception:
        return []


def commit_git() -> str:
    try:
        cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        r = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(REPO_ROOT),
            capture_output=True, text=True, timeout=5, creationflags=cflags,
        )
        return (r.stdout or "").strip() or "unknown"
    except Exception:
        return "unknown"


def resolver_caminho(caminho: str, workdir: Any = None) -> Path:
    p = Path(str(caminho))
    if p.is_absolute():
        return p
    if workdir is not None:
        cand = Path(workdir) / p
        if cand.exists():
            return cand
    cand2 = REPO_ROOT / p
    if cand2.exists():
        return cand2
    return p


def ler_config(caminho: str, workdir: Any = None) -> Dict[str, Any]:
    p = resolver_dados(caminho, workdir, para_escrita=False)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


UPDATE_URL_PREFIX = "https://github.com/Samuklvm/Axia/releases/download/"


def _base_update(workdir: Any = None) -> Path:
    base = Path(workdir).resolve() if workdir is not None else REPO_ROOT.resolve()
    return base


def _dentro(base: Path, alvo: Path) -> bool:
    try:
        alvo.resolve().relative_to(base.resolve())
        return True
    except Exception:
        return False


def modo_instalacao(workdir: Any = None) -> str:
    """Detecta se o app roda de instalador (.exe) ou de checkout do codigo-fonte."""
    base = _base_update(workdir)
    for cand in (REPO_ROOT / "INSTALLER_VERSION.txt", base / "INSTALLER_VERSION.txt"):
        if cand.is_file():
            return "instalado"
    return "codigo-fonte"


def criar_diretorio(caminho: str, workdir: Any = None) -> bool:
    try:
        p = Path(str(caminho))
        if not p.is_absolute() and _workdir_inside_repo(workdir) and (
                p.as_posix() == ".mako" or p.as_posix().startswith(".mako/")):
            alvo = resolver_dados(str(caminho), workdir, para_escrita=True)
            alvo.mkdir(parents=True, exist_ok=True)
            return True
        base = _base_update(workdir)
        alvo = (p if p.is_absolute() else (base / p))
        if not _dentro(base, alvo):
            return False
        alvo.mkdir(parents=True, exist_ok=True)
        return True
    except Exception:
        return False


def baixar_arquivo(url: str, destino: str, timeout: float = 60.0, workdir: Any = None) -> bool:
    """Conector minimo de atualizacao: baixa asset oficial da Release (allowlist estrita)."""
    u = str(url or "").strip()
    if not u.lower().startswith(UPDATE_URL_PREFIX.lower()):
        return False
    if os.environ.get("MAKO_WEB_OFFLINE", "") == "1":
        return False
    base = _base_update(workdir)
    p = Path(str(destino))
    alvo = (p if p.is_absolute() else (base / p))
    if not _dentro(base, alvo):
        return False
    try:
        import requests
        alvo.parent.mkdir(parents=True, exist_ok=True)
        tmp = alvo.with_suffix(alvo.suffix + ".part")
        total = 0
        with requests.get(u, timeout=max(5.0, min(float(timeout), 300.0)), stream=True,
                          headers={"User-Agent": "AxiaUpdater/0.4"}) as r:
            if r.status_code >= 400:
                return False
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=256 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > 256 * 1024 * 1024:
                        break
                    f.write(chunk)
        if total <= 0 or total > 256 * 1024 * 1024:
            try:
                tmp.unlink()
            except Exception:
                pass
            return False
        tmp.replace(alvo)
        return True
    except Exception:
        try:
            tmp.unlink()
        except Exception:
            pass
        return False


def sha256_arquivo(caminho: str, workdir: Any = None) -> str:
    try:
        base = _base_update(workdir)
        p = Path(str(caminho))
        alvo = (p if p.is_absolute() else (base / p))
        if not _dentro(base, alvo) or not alvo.is_file():
            return ""
        h = hashlib.sha256()
        with open(alvo, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return ""


def iniciar_atualizador_instalado(caminho_exe: str, workdir: Any = None) -> bool:
    """Extrai e executa o instalador oficial (SFX) em segundo plano sem janela CMD; reabre o Mako Studio."""
    if modo_instalacao(workdir) != "instalado":
        return False
    try:
        base = _base_update(workdir)
        p = Path(str(caminho_exe))
        exe = (p if p.is_absolute() else (base / p)).resolve()
        if not _dentro(base, exe) or not exe.is_file() or exe.suffix.lower() != ".exe":
            return False
        root_app = REPO_ROOT if (REPO_ROOT / "INSTALLER_VERSION.txt").is_file() else base
        install_dir = root_app.parent
        env = os.environ.copy()
        env["AXIA_INSTALL_DIR"] = str(install_dir)
        env["AXIA_INSTALL_SILENT"] = "1"
        env["AXIA_INSTALL_NO_PATH"] = "1"
        env["AXIA_INSTALL_RELAUNCH"] = "1"
        if os.name == "nt":
            import tempfile
            tmp_root = Path(tempfile.gettempdir())
            ext_dir = tmp_root / f"mako_self_update_{int(time.time())}"
            helper = tmp_root / f"mako_self_update_{int(time.time())}.ps1"
            exe_esc = str(exe).replace("'", "''")
            ext_esc = str(ext_dir).replace("'", "''")
            inst_esc = str(install_dir).replace("'", "''")
            ps_script = "\r\n".join([
                "$ErrorActionPreference = 'SilentlyContinue'",
                "Start-Sleep -Milliseconds 1500",
                f"$inst = '{inst_esc}'",
                f"$exe = '{exe_esc}'",
                f"$ext = '{ext_esc}'",
                "$env:AXIA_INSTALL_DIR = $inst",
                "$env:AXIA_INSTALL_SILENT = '1'",
                "$env:AXIA_INSTALL_NO_PATH = '1'",
                "$env:AXIA_INSTALL_RELAUNCH = '1'",
                "Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.ToLower().StartsWith(($inst.TrimEnd('\\') + '\\').ToLower()) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }",
                "Start-Sleep -Milliseconds 600",
                "New-Item -ItemType Directory -Force -Path $ext | Out-Null",
                "$p = Start-Process -FilePath $exe -ArgumentList '/C','/Q',(\"/T:\" + $ext) -WindowStyle Hidden -Wait -PassThru",
                "if (Test-Path (Join-Path $ext 'install.ps1')) {",
                "  & powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File (Join-Path $ext 'install.ps1')",
                "}",
                "Remove-Item -Recurse -Force $ext",
                "Remove-Item -Force $MyInvocation.MyCommand.Path",
            ])
            helper.write_text(ps_script, encoding="utf-8")
            flags = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            )
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(helper)],
                cwd=str(tmp_root), env=env, creationflags=flags, close_fds=True,
            )
            return True
        subprocess.Popen([str(exe)], cwd=str(install_dir), env=env, close_fds=True)
        return True
    except Exception:
        return False


def ler_texto(caminho: str, workdir: Any = None) -> str:
    p = resolver_dados(caminho, workdir, para_escrita=False)
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return ""


def tempo_ms() -> float:
    return time.perf_counter() * 1000.0


def hora() -> str:
    return datetime.now().strftime("%H:%M:%S")


def ram_processo_mb() -> float:
    try:
        return float(psutil.Process().memory_info().rss) / 1e6
    except Exception:
        return 0.0


def executar_comando(comando: str, timeout_s: float = 15.0) -> Dict[str, Any]:
    """Executa um comando local no workspace do repositorio (<=60 s, saida limitada).

    Ferramenta de host minima para a Mako usar comandos/ferramentas por conta
    propria. O bloqueio de comandos destrutivos e a decisao de executar ficam
    na logica .ax (mako/core/agente_mako.ax).
    """
    cmd = str(comando or "").strip()
    t0 = time.perf_counter()
    out: Dict[str, Any] = {
        "ok": False, "codigo": -1, "comando": cmd, "saida": "", "erro": "",
        "ms": 0.0, "timeout": False,
    }
    if not cmd:
        out["erro"] = "comando vazio"
        return out
    try:
        tmo = max(1.0, min(float(timeout_s or 15.0), 60.0))
    except Exception:
        tmo = 15.0
    py_dir = Path(sys.executable).resolve().parent
    py_exe = py_dir / "python.exe"
    if not py_exe.exists():
        py_exe = Path(sys.executable)
    cmd_exec = cmd
    m = re.match(r"^python3?(\s+.*)?$", cmd, flags=re.I | re.S)
    if m:
        cmd_exec = f'"{py_exe}"' + (m.group(1) or "")
    env = dict(os.environ)
    env["PATH"] = str(py_dir) + os.pathsep + env.get("PATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    try:
        r = subprocess.run(
            cmd_exec, shell=True, cwd=str(REPO_ROOT), env=env,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=tmo, creationflags=cflags,
        )
        out["ok"] = r.returncode == 0
        out["codigo"] = int(r.returncode)
        out["saida"] = (r.stdout or "")[:4000]
        out["erro"] = (r.stderr or "")[:2000]
    except subprocess.TimeoutExpired as exc:
        out["timeout"] = True
        out["codigo"] = -1
        out["erro"] = f"timeout apos {tmo:.0f}s"
        saida = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
        out["saida"] = saida[:1500]
    except Exception as exc:
        out["erro"] = f"{type(exc).__name__}: {exc}"
    out["ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return out


__all__ = [
    "AXIA_VERSION", "REPO_ROOT", "commit_git", "executar_comando", "hora",
    "ler_config", "ler_texto", "ram_processo_mb", "resolver_caminho",
    "tempo_ms", "versao", "modo_instalacao", "criar_diretorio", "baixar_arquivo",
    "sha256_arquivo", "iniciar_atualizador_instalado", "UPDATE_URL_PREFIX",
]
