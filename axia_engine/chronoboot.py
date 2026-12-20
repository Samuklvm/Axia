"""ChronoBoot (`voltar_tempo`) — log de eventos encadeado em BLAKE3 +
snapshots Copy-on-Write em anel circular, sem ptrace (EXP-028).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from axia_lang import merkle_abt

DEFAULT_RING = 64


def default_storage_dir() -> Path:
    env = os.environ.get("ARIA_DATA_DIR", "").strip()
    if env:
        return Path(env) / "chronoboot"
    return Path.cwd() / ".aria" / "desktop" / "chronoboot"


def _canon(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class ChronoBoot:
    """Snapshots CoW com compartilhamento estrutural por hash de valor."""

    def __init__(self, storage_dir: Optional[Any] = None, ring_size: int = DEFAULT_RING) -> None:
        self.dir = Path(storage_dir) if storage_dir is not None else default_storage_dir()
        self.ring_size = int(ring_size)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.dir / "chronoboot.json"
        self.cow_values: Dict[str, Any] = {}
        self.snapshots: Dict[int, Dict[str, str]] = {}
        self.snapshot_meta: Dict[int, Dict[str, Any]] = {}
        self.events: List[Dict[str, Any]] = []
        self.head: str = "0" * 64
        self.next_turno: int = 1
        self._load()

    # ---- persistência ----
    def _load(self) -> None:
        if not self.state_file.exists():
            return
        try:
            d = json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception:
            return
        self.cow_values = dict(d.get("cow_values") or {})
        self.snapshots = {int(k): dict(v) for k, v in (d.get("snapshots") or {}).items()}
        self.snapshot_meta = {int(k): dict(v) for k, v in (d.get("snapshot_meta") or {}).items()}
        self.events = list(d.get("events") or [])
        self.head = str(d.get("head") or ("0" * 64))
        self.next_turno = int(d.get("next_turno") or (max(self.snapshots.keys(), default=0) + 1))

    def _save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        d = {
            "cow_values": self.cow_values,
            "snapshots": {str(k): v for k, v in self.snapshots.items()},
            "snapshot_meta": {str(k): v for k, v in self.snapshot_meta.items()},
            "events": self.events,
            "head": self.head,
            "next_turno": self.next_turno,
        }
        tmp = self.state_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.state_file)

    # ---- CoW ----
    def _intern(self, value: Any) -> str:
        raw = _canon(value)
        vid = merkle_abt.blake3_hex(raw.encode("utf-8"))[:24]
        if vid not in self.cow_values:
            self.cow_values[vid] = value
        return vid

    def _materializar(self, snap: Dict[str, str]) -> Dict[str, Any]:
        return {k: self.cow_values.get(vid) for k, vid in snap.items()}

    def registrar(self, estado: Dict[str, Any], turno: Optional[int] = None,
                  evento: str = "fronteira") -> Dict[str, Any]:
        if not isinstance(estado, dict):
            estado = {"valor": estado}
        t = int(turno) if turno is not None else int(self.next_turno)
        snap = {str(k): self._intern(v) for k, v in estado.items()}
        sdig = merkle_abt.blake3_hex(_canon(snap).encode("utf-8"))
        prev = self.head
        payload = f"{prev}|{t}|{evento}|{sdig}"
        ch = merkle_abt.blake3_hex(payload.encode("utf-8"))
        rec = {
            "turno": t, "evento": evento, "quando": datetime.now().isoformat(timespec="seconds"),
            "snapshot_digest": sdig, "prev_hash": prev, "chain_hash": ch,
            "chaves": sorted(snap.keys()),
        }
        self.snapshots[t] = snap
        self.snapshot_meta[t] = {"snapshot_digest": sdig, "chain_hash": ch, "evento": evento,
                                 "quando": rec["quando"], "chaves": rec["chaves"]}
        self.events.append(rec)
        self.head = ch
        self.next_turno = max(self.next_turno, t + 1)
        # anel circular: remove snapshots mais antigos e faz GC dos valores CoW não usados
        while len(self.snapshots) > self.ring_size:
            old = min(self.snapshots.keys())
            self.snapshots.pop(old, None)
            self.snapshot_meta.pop(old, None)
        usados = {vid for snap in self.snapshots.values() for vid in snap.values()}
        self.cow_values = {k: v for k, v in self.cow_values.items() if k in usados}
        self._save()
        return rec

    def listar(self) -> List[Dict[str, Any]]:
        out = []
        for t in sorted(self.snapshots.keys()):
            meta = self.snapshot_meta.get(t, {})
            out.append({"turno": t, "evento": meta.get("evento"), "quando": meta.get("quando"),
                        "snapshot_digest": meta.get("snapshot_digest"), "chain_hash": meta.get("chain_hash"),
                        "chaves": meta.get("chaves", [])})
        return out

    def inspecionar(self, turno: int) -> Dict[str, Any]:
        t = int(turno)
        if t not in self.snapshots:
            return {"ok": False, "erro": f"snapshot do turno {t} não existe no anel"}
        snap = self.snapshots[t]
        dig = merkle_abt.blake3_hex(_canon(snap).encode("utf-8"))
        meta = self.snapshot_meta.get(t, {})
        return {"ok": True, "turno": t, "estado": self._materializar(snap),
                "snapshot_digest": dig, "digest_confere": dig == meta.get("snapshot_digest"),
                "chain_hash": meta.get("chain_hash"), "chaves": sorted(snap.keys())}

    def rewind(self, turno: int) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        ins = self.inspecionar(int(turno))
        lat_us = (time.perf_counter_ns() - t0) / 1000.0
        if not ins.get("ok"):
            return {**ins, "latencia_us": lat_us}
        # registra evento de rewind encadeado, referenciando o mesmo snapshot
        prev = self.head
        payload = f"{prev}|rewind|{turno}|{ins['snapshot_digest']}"
        ch = merkle_abt.blake3_hex(payload.encode("utf-8"))
        self.events.append({"turno": int(turno), "evento": "rewind", "quando": datetime.now().isoformat(timespec="seconds"),
                            "snapshot_digest": ins["snapshot_digest"], "prev_hash": prev, "chain_hash": ch,
                            "chaves": ins["chaves"]})
        self.head = ch
        self._save()
        return {"ok": True, "turno": int(turno), "estado_restaurado": ins["estado"],
                "snapshot_digest": ins["snapshot_digest"], "digest_confere": ins["digest_confere"],
                "chain_hash": ch, "latencia_us": lat_us}

    def verificar_cadeia(self) -> Dict[str, Any]:
        prev = "0" * 64
        broken: List[int] = []
        for i, ev in enumerate(self.events):
            if ev.get("prev_hash") != prev:
                broken.append(i)
            payload = f"{prev}|{ev.get('turno')}|{ev.get('evento')}|{ev.get('snapshot_digest')}"
            if ev.get("evento") == "rewind":
                payload = f"{prev}|rewind|{ev.get('turno')}|{ev.get('snapshot_digest')}"
            calc = merkle_abt.blake3_hex(payload.encode("utf-8"))
            if calc != ev.get("chain_hash"):
                broken.append(i)
            prev = ev.get("chain_hash") or prev
        return {"ok": len(broken) == 0 and (not self.events or prev == self.head),
                "eventos": len(self.events), "quebrados": broken[:10],
                "head": self.head, "prev_calculado": prev,
                "snapshots_no_anel": len(self.snapshots), "ring_size": self.ring_size}


def chronoboot_api(metodo: str, rota: str, corpo: str = "") -> str:
    r = rota.split("?", 1)[0]
    if "/api/chronoboot" not in r:
        return ""
    try:
        body = json.loads(corpo or "{}")
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    cb = ChronoBoot(storage_dir=body.get("storage_dir"))
    if "/api/chronoboot/snapshots" in r:
        if metodo.upper() == "POST" and isinstance(body.get("estado"), dict):
            rec = cb.registrar(body["estado"], turno=body.get("turno"), evento=str(body.get("evento") or "fronteira"))
            return json.dumps({"ok": True, "evento": rec, "snapshots": cb.listar(),
                               "chain": cb.verificar_cadeia()}, ensure_ascii=False)
        return json.dumps({"ok": True, "snapshots": cb.listar(), "chain": cb.verificar_cadeia(),
                           "head": cb.head}, ensure_ascii=False)
    if "/api/chronoboot/rewind" in r:
        if "turno" not in body:
            return json.dumps({"ok": False, "erro": "informe turno"}, ensure_ascii=False)
        return json.dumps(cb.rewind(int(body["turno"])), ensure_ascii=False)
    if "/api/chronoboot/inspect" in r:
        if "turno" not in body:
            return json.dumps({"ok": False, "erro": "informe turno"}, ensure_ascii=False)
        return json.dumps(cb.inspecionar(int(body["turno"])), ensure_ascii=False)
    if "/api/chronoboot/verify" in r:
        return json.dumps({"ok": True, "chain": cb.verificar_cadeia()}, ensure_ascii=False)
    return json.dumps({"ok": False, "erro": "rota chronoboot desconhecida"}, ensure_ascii=False)


def chronoboot_registrar(resposta: str, estado_hash: str) -> str:
    cb = ChronoBoot()
    rec = cb.registrar({"resposta": str(resposta)[:4000], "estado_hash": str(estado_hash)}, evento="turno_chat")
    return json.dumps({"ok": True, "turno": rec["turno"], "chain_hash": rec["chain_hash"]}, ensure_ascii=False)


__all__ = ["ChronoBoot", "chronoboot_api", "chronoboot_registrar", "default_storage_dir"]
