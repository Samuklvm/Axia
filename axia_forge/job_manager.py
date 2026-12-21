"""Gerenciador do job assíncrono real de forja LocalForge (v0.6.6).

Substitui o stub `/api/forge/trigger` (`executado=True` sem executar nada) por um
worker real em thread daemon que roda `forjar_local_k31` com telemetria atômica
(`forge_progress.json`), pausa graciosa (`forge.pause`) e estado consultável em
`/api/forge/job`.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

_LOCK = threading.RLock()
_JOB: Dict[str, Any] = {"status": "idle", "job_id": None}
_CANCEL = threading.Event()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_state(workdir: Any, state: Dict[str, Any]) -> None:
    try:
        from axia_lang.stdlib.sistema import resolver_dados
        p = resolver_dados(".aria/desktop/forge_job.json", workdir, para_escrita=True)
    except Exception:
        p = Path(str(workdir or ".")) / ".aria" / "desktop" / "forge_job.json"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)
    except Exception:
        pass


def _snapshot(workdir: Any = None) -> Dict[str, Any]:
    with _LOCK:
        st = dict(_JOB)
    prog_path = None
    try:
        td = st.get("params", {}).get("temp_dir") or st.get("temp_dir")
        if td:
            prog_path = Path(str(td)) / "forge_progress.json"
    except Exception:
        prog_path = None
    if prog_path is not None:
        try:
            if prog_path.exists():
                st["progress"] = json.loads(prog_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return st


def forge_job_status(workdir: Any = None) -> Dict[str, Any]:
    st = _snapshot(workdir)
    return {"ok": True, **st}


def cancel_forge_job(workdir: Any = None) -> Dict[str, Any]:
    with _LOCK:
        st = dict(_JOB)
    started = bool(st.get("job_id")) and st.get("status") in ("running", "queued")
    td = None
    try:
        td = (st.get("params") or {}).get("temp_dir")
    except Exception:
        td = None
    if td:
        try:
            Path(str(td)).mkdir(parents=True, exist_ok=True)
            (Path(str(td)) / "forge.pause").write_text("cancelado via /api/forge/job\n", encoding="utf-8")
        except Exception:
            pass
    _CANCEL.set()
    if started:
        with _LOCK:
            _JOB["cancel_requested"] = True
            _JOB["status"] = "pausing"
            _write_state(workdir, dict(_JOB))
    return {"ok": True, "cancel_requested": True, "pausa_graciosa": True,
            "job_id": st.get("job_id"), "status": "pausing" if started else st.get("status", "idle"),
            "nota": "a forja sela e faz FSYNC_STATE da camada atual antes de parar; use --resume para retomar"}


def start_forge_job(body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    """Inicia a forja real em background. Sem `source_index`/`model` informado, NÃO finge execução."""
    if not isinstance(body, dict):
        body = {}
    source = body.get("source_index") or body.get("index_path") or body.get("index")
    model = body.get("model") or body.get("repo_id")
    if not source and not model:
        with _LOCK:
            _JOB.clear()
            _JOB.update({"status": "aguardando_source_index", "job_id": None, "started": False,
                         "executado": False, "updated_utc": _now(),
                         "erro": "informe source_index (model.safetensors.index.json/.safetensors) "
                                 "ou model (repo HF) para iniciar a forja real",
                         "nota": "o gatilho não executa mais nada sem um modelo/índice real"})
        return {"started": False, "executado": False, "status": "aguardando_source_index", "job_id": None,
                "erro": "source_index/model ausente", "honesto": True}
    with _LOCK:
        if _JOB.get("status") in ("running", "queued"):
            return {"started": False, "executado": False, "status": _JOB.get("status"),
                    "job_id": _JOB.get("job_id"), "erro": "já existe forja em andamento"}
    params = {
        "source_index": source, "model": model,
        "layers": body.get("layers", "all"),
        "profile": body.get("profile", "72gib"),
        "storage_mode": body.get("storage_mode", "split"),
        "hot_dir": body.get("hot_dir"), "cold_dir": body.get("cold_dir"), "temp_dir": body.get("temp_dir"),
        "out_dir": body.get("out_dir"), "ablate": body.get("ablate", "off"),
        "threads": int(body.get("threads", 6) or 6),
        "temp_cap_gb": float(body.get("temp_cap_gb", 48.0) or 48.0),
        "resume": bool(body.get("resume", True)),
        "schedule": body.get("schedule") or "",
        "bw_limit_mbps": float(body.get("bw_limit_mbps", 0.0) or 0.0),
        "force": bool(body.get("force", False)),
    }
    # fonte pode ser repo HF: resolve índice remoto (metadados leves) na thread
    job_id = "forge_" + uuid.uuid4().hex[:10]
    _CANCEL.clear()
    with _LOCK:
        _JOB.clear()
        _JOB.update({"status": "queued", "job_id": job_id, "started": True, "executado": True,
                     "started_utc": _now(), "updated_utc": _now(), "params": params,
                     "pid": os.getpid(), "cancel_requested": False, "result": None, "error": None,
                     "thread": None, "temp_dir": params.get("temp_dir")})
        state = dict(_JOB)
    _write_state(workdir, state)
    try:
        td = params.get("temp_dir")
        if td:
            pf = Path(str(td)) / "forge.pause"
            if pf.exists() and not _CANCEL.is_set():
                pf.unlink()
    except Exception:
        pass

    def _run() -> None:
        try:
            from axia_forge import local_forge_k31 as LF
            src = params["source_index"]
            if not src and params.get("model"):
                repo = str(params["model"])
                src = f"https://huggingface.co/{repo}/resolve/main/model.safetensors.index.json"
            kwargs = dict(profile=params["profile"], storage_mode=params["storage_mode"],
                          layers=params["layers"], hot_dir=params["hot_dir"], cold_dir=params["cold_dir"],
                          temp_dir=params["temp_dir"], schedule=params["schedule"],
                          bw_limit_mbps=params["bw_limit_mbps"], resume=bool(params["resume"]),
                          ablate=params["ablate"], verbose=False, threads=params["threads"],
                          force=bool(params["force"]), model=params["model"],
                          temp_cap_gb=params["temp_cap_gb"])
            if params.get("out_dir"):
                kwargs["out_dir"] = params["out_dir"]
            res = LF.forjar_local_k31(src, **kwargs)
            with _LOCK:
                if res.get("paused"):
                    _JOB["status"] = "cancelled" if _CANCEL.is_set() else "paused"
                else:
                    _JOB["status"] = "completed" if res.get("ok") else "error"
                _JOB["result"] = {k: v for k, v in res.items() if k not in ("manifest",)}
                if res.get("manifest"):
                    _JOB["manifest_path"] = res.get("manifest_path")
                    _JOB["merkle_root"] = res.get("merkle_root")
                    _JOB["manifest_blake3"] = res.get("manifest_blake3")
                    _JOB["hot_path"] = res.get("hot_path")
                    _JOB["cold_path"] = res.get("cold_path")
                _JOB["finished_utc"] = _now()
                _JOB["updated_utc"] = _now()
                if not res.get("ok"):
                    _JOB["error"] = res.get("erro") or "forja retornou ok=false"
                _write_state(workdir, dict(_JOB))
        except Exception as exc:
            with _LOCK:
                _JOB["status"] = "error"
                _JOB["error"] = f"{type(exc).__name__}: {exc}"
                _JOB["finished_utc"] = _now()
                _JOB["updated_utc"] = _now()
                _write_state(workdir, dict(_JOB))

    th = threading.Thread(target=_run, name=f"aria-{job_id}", daemon=True)
    with _LOCK:
        _JOB["thread"] = th
    th.start()
    return {"started": True, "executado": True, "status": "running", "job_id": job_id,
            "thread": th.name, "assincrono": True, "honesto": True}


def reset_job_state_for_tests() -> None:
    with _LOCK:
        _JOB.clear()
        _JOB.update({"status": "idle", "job_id": None})
    _CANCEL.clear()


__all__ = ["start_forge_job", "forge_job_status", "cancel_forge_job", "reset_job_state_for_tests"]
