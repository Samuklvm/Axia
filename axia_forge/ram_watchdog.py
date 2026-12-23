"""Watchdog de RAM total do Windows para Axia-LocalForge-K3.1 (v0.6.7).

Regra inviolável do host (`13,89 GiB` UMA compartilhados com Radeon RX Vega 7):
- Monitora `psutil.virtual_memory().percent` (RAM GLOBAL do SO, não apenas o RSS
  do processo Python);
- Ao atingir `>= max_ram_pct` (padrão `75.0%`), bloqueia novas alocações pesadas,
  executa `gc.collect()` e aguarda estabilizar abaixo de `resume_ram_pct` (`68.0%`)
  antes de retomar;
- Checa `pause_check_fn()` durante a espera para manter pausa imediata `< 1 s`;
- Se a pressão de RAM persistir por `max_wait_s`, solicita pausa cooperativa limpa
  (`RAMWatchdogPauseRequested`) em vez de deixar o Windows travar.
"""
from __future__ import annotations

import gc
import os
import time
from typing import Any, Callable, Dict, Optional


DEFAULT_MAX_RAM_PCT = 75.0
DEFAULT_RESUME_RAM_PCT = 68.0
DEFAULT_POLL_INTERVAL_S = 0.5
DEFAULT_MAX_WAIT_S = 60.0


class RAMWatchdogPauseRequested(Exception):
    """Pausa cooperativa solicitada quando a RAM global do SO permanece acima do limite."""


def trim_process_working_set() -> None:
    """Devolve páginas de heap livres do processo ao SO (Windows EmptyWorkingSet) sem afetar dados."""
    gc.collect()
    if os.name == "nt":
        try:
            import ctypes
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            ctypes.windll.psapi.EmptyWorkingSet(handle)
        except Exception:
            pass


def system_ram_percent() -> float:
    """Retorna o percentual global de RAM usada do SO (0..100)."""
    try:
        import psutil
        return float(psutil.virtual_memory().percent)
    except Exception:
        return 0.0


def system_ram_snapshot() -> Dict[str, Any]:
    """Fotografia leve da RAM global do sistema e RSS do processo atual."""
    out: Dict[str, Any] = {
        "system_total_gib": 0.0,
        "system_available_gib": 0.0,
        "system_used_gib": 0.0,
        "system_ram_pct": 0.0,
        "process_rss_gib": 0.0,
    }
    try:
        import psutil
        vm = psutil.virtual_memory()
        out["system_total_gib"] = round(float(vm.total) / (1024.0 ** 3), 3)
        out["system_available_gib"] = round(float(vm.available) / (1024.0 ** 3), 3)
        out["system_used_gib"] = round(float(vm.used) / (1024.0 ** 3), 3)
        out["system_ram_pct"] = round(float(vm.percent), 2)
        out["process_rss_gib"] = round(float(psutil.Process().memory_info().rss) / (1024.0 ** 3), 3)
    except Exception:
        pass
    return out


class SystemRAMWatchdog:
    """Guardião de RAM total do Windows (<= 75% na forja)."""

    def __init__(
        self,
        max_ram_pct: Optional[float] = None,
        resume_ram_pct: Optional[float] = None,
        poll_interval_s: float = DEFAULT_POLL_INTERVAL_S,
        max_wait_s: float = DEFAULT_MAX_WAIT_S,
        abort_on_timeout: bool = True,
        enabled: Optional[bool] = None,
        mem_percent_fn: Optional[Callable[[], float]] = None,
        sleep_fn: Optional[Callable[[float], None]] = None,
        on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        if max_ram_pct is None:
            env_max = str(os.environ.get("AXIA_FORGE_RAM_WATCHDOG_PCT", "") or "").strip()
            max_ram_pct = float(env_max) if env_max else DEFAULT_MAX_RAM_PCT
        if resume_ram_pct is None:
            env_res = str(os.environ.get("AXIA_FORGE_RAM_RESUME_PCT", "") or "").strip()
            resume_ram_pct = float(env_res) if env_res else min(DEFAULT_RESUME_RAM_PCT, max(10.0, float(max_ram_pct) - 7.0))
        if enabled is None:
            dis = str(os.environ.get("AXIA_FORGE_RAM_WATCHDOG_DISABLE", "") or "").strip().lower()
            enabled = dis not in ("1", "true", "yes", "on")
        self.max_ram_pct = float(max_ram_pct)
        self.resume_ram_pct = min(float(resume_ram_pct), self.max_ram_pct)
        self.poll_interval_s = max(0.01, float(poll_interval_s))
        self.max_wait_s = max(0.0, float(max_wait_s))
        self.abort_on_timeout = bool(abort_on_timeout)
        self.enabled = bool(enabled)
        self._mem_fn = mem_percent_fn or system_ram_percent
        self._sleep_fn = sleep_fn or time.sleep
        self._on_event = on_event

        self.checks_total = 0
        self.pauses_triggered = 0
        self.gc_runs = 0
        self.total_wait_s = 0.0
        self.last_ram_pct = 0.0
        self.max_observed_pct = 0.0
        self.status = "OK"
        self.last_stage = ""

    def _emit(self, payload: Dict[str, Any]) -> None:
        if self._on_event is not None:
            try:
                self._on_event(payload)
            except Exception:
                pass

    def check(
        self,
        stage: str = "",
        detail: str = "",
        pause_check_fn: Optional[Callable[[], None]] = None,
    ) -> Dict[str, Any]:
        """Verifica RAM global do SO; se >= max_ram_pct, faz GC e aguarda estabilizar."""
        if pause_check_fn is not None:
            pause_check_fn()
        self.checks_total += 1
        self.last_stage = str(stage or "")
        pct = float(self._mem_fn())
        self.last_ram_pct = round(pct, 2)
        if pct > self.max_observed_pct:
            self.max_observed_pct = round(pct, 2)
        if not self.enabled or pct < self.max_ram_pct:
            self.status = "OK"
            return {"ok": True, "paused": False, "ram_pct": self.last_ram_pct, "status": self.status}

        # Pressão detectada: libera memória imediatamente e aguarda cair abaixo de resume_ram_pct
        self.pauses_triggered += 1
        self.status = "WAITING_RAM"
        t0 = time.perf_counter()
        trim_process_working_set()
        self.gc_runs += 1
        pct = float(self._mem_fn())
        self.last_ram_pct = round(pct, 2)
        if pct > self.max_observed_pct:
            self.max_observed_pct = round(pct, 2)
        self._emit({
            "evento": "ram_watchdog_pause",
            "stage": self.last_stage,
            "detail": str(detail or ""),
            "ram_pct": self.last_ram_pct,
            "max_ram_pct": self.max_ram_pct,
            "resume_ram_pct": self.resume_ram_pct,
            "pauses_triggered": self.pauses_triggered,
        })
        while pct >= self.resume_ram_pct:
            if pause_check_fn is not None:
                pause_check_fn()
            elapsed = time.perf_counter() - t0
            if elapsed >= self.max_wait_s:
                break
            step = min(self.poll_interval_s, max(0.01, self.max_wait_s - elapsed))
            self._sleep_fn(step)
            trim_process_working_set()
            self.gc_runs += 1
            pct = float(self._mem_fn())
            self.last_ram_pct = round(pct, 2)
            if pct > self.max_observed_pct:
                self.max_observed_pct = round(pct, 2)
            if pct < self.resume_ram_pct:
                break
        waited = round(time.perf_counter() - t0, 3)
        self.total_wait_s = round(self.total_wait_s + waited, 3)

        if pct >= self.max_ram_pct:
            self.status = "RAM_HIGH_TIMEOUT"
            self._emit({
                "evento": "ram_watchdog_timeout",
                "stage": self.last_stage,
                "ram_pct": self.last_ram_pct,
                "max_ram_pct": self.max_ram_pct,
                "waited_s": waited,
            })
            if self.abort_on_timeout:
                raise RAMWatchdogPauseRequested(
                    f"RAM global do Windows em {self.last_ram_pct:.1f}% >= {self.max_ram_pct:.1f}% "
                    f"após {waited:.1f}s e {self.gc_runs} GC(s); pausa cooperativa acionada para evitar crash"
                )
        else:
            self.status = "OK"
            self._emit({
                "evento": "ram_watchdog_resume",
                "stage": self.last_stage,
                "ram_pct": self.last_ram_pct,
                "waited_s": waited,
            })
        return {
            "ok": pct < self.max_ram_pct,
            "paused": True,
            "waited_s": waited,
            "ram_pct": self.last_ram_pct,
            "status": self.status,
        }

    def stats(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "max_ram_pct": self.max_ram_pct,
            "resume_ram_pct": self.resume_ram_pct,
            "checks_total": int(self.checks_total),
            "pauses_triggered": int(self.pauses_triggered),
            "gc_runs": int(self.gc_runs),
            "total_wait_s": round(float(self.total_wait_s), 3),
            "last_ram_pct": round(float(self.last_ram_pct), 2),
            "max_observed_pct": round(float(self.max_observed_pct), 2),
            "status": self.status,
        }


__all__ = [
    "DEFAULT_MAX_RAM_PCT",
    "DEFAULT_RESUME_RAM_PCT",
    "DEFAULT_POLL_INTERVAL_S",
    "DEFAULT_MAX_WAIT_S",
    "RAMWatchdogPauseRequested",
    "SystemRAMWatchdog",
    "system_ram_percent",
    "system_ram_snapshot",
]
