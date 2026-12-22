"""Governador Automático de Hardware GameSense (v0.7.0).

Monitora periodicamente (3 s) CPU/RAM, ociosidade do usuário no Windows e
presença de aplicativos 3D / tela cheia (DirectX/Vulkan/jogos), alternando
automaticamente a Aria entre 3 marchas:

- Turbo     : PC ocioso > 10 min   | até 4 threads (NORMAL)       | <= 70% RAM total Windows
- Moderado  : Uso comum do PC      | 2-3 threads (BELOW_NORMAL)   | <= 55% RAM total Windows
- Modo Jogo : App 3D / tela cheia  | 1-2 threads (IDLE)           | < 350 MiB RSS Aria,
              pausa cooperativa de testes pesados/forja no checkpoint e retomada
              automática 30 s após o jogo fechar.
"""
from __future__ import annotations

import ctypes
import gc
import os
import sys
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import psutil

GEAR_TURBO = "Turbo"
GEAR_MODERADO = "Moderado"
GEAR_JOGO = "Modo Jogo"

_GAME_PROCESS_HINTS = (
    "valorant", "cs2.exe", "csgo.exe", "dota2.exe", "league of legends",
    "eldenring.exe", "cyberpunk2077.exe", "gta5.exe", "rdr2.exe",
    "fortniteclient", "overwatch.exe", "apex", "r5apex.exe",
    "minecraft", "javaw.exe", "genshinimpact.exe", "rocketleague.exe",
    "baldursgate3", "bg3.exe", "warframe", "destiny2.exe", "starfield.exe",
    "witcher3.exe", "hollow_knight", "hades.exe", "terraria.exe", "robloxplayerbeta.exe",
)

_SHELL_CLASSES = {"progman", "workerw", "shell_traywnd", "shell_secondarytraywnd"}


@dataclass(frozen=True)
class GearPolicy:
    gear: str
    max_threads: int
    priority: str
    max_ram_pct: float
    max_aria_rss_mib: Optional[float]
    heavy_tasks_allowed: bool
    cooperative_pause: bool
    gpu_allowed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


POLICIES: Dict[str, GearPolicy] = {
    GEAR_TURBO: GearPolicy(
        gear=GEAR_TURBO,
        max_threads=4,
        priority="NORMAL",
        max_ram_pct=70.0,
        max_aria_rss_mib=None,
        heavy_tasks_allowed=True,
        cooperative_pause=False,
        gpu_allowed=False,
    ),
    GEAR_MODERADO: GearPolicy(
        gear=GEAR_MODERADO,
        max_threads=3,
        priority="BELOW_NORMAL",
        max_ram_pct=55.0,
        max_aria_rss_mib=None,
        heavy_tasks_allowed=False,
        cooperative_pause=False,
        gpu_allowed=False,
    ),
    GEAR_JOGO: GearPolicy(
        gear=GEAR_JOGO,
        max_threads=2,
        priority="IDLE",
        max_ram_pct=55.0,
        max_aria_rss_mib=350.0,
        heavy_tasks_allowed=False,
        cooperative_pause=True,
        gpu_allowed=False,
    ),
}


def get_windows_idle_seconds() -> float:
    """Retorna segundos desde a última entrada física de mouse/teclado no Windows."""
    if sys.platform != "win32":
        return 0.0
    try:
        class _LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        lii = _LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            return 0.0
        tick = ctypes.windll.kernel32.GetTickCount()
        elapsed_ms = (tick - lii.dwTime) & 0xFFFFFFFF
        return float(elapsed_ms) / 1000.0
    except Exception:
        return 0.0


def detect_3d_or_fullscreen_app() -> Tuple[bool, str]:
    """Detecta jogo 3D ou aplicativo em tela cheia no Windows (zero falsos positivos no desktop)."""
    # 1) Heurística leve de processos 3D/jogos ativos
    own_pid = os.getpid()
    try:
        for proc in psutil.process_iter(["pid", "name"]):
            pid = int(proc.info.get("pid") or 0)
            if pid == own_pid:
                continue
            name = str(proc.info.get("name") or "").lower()
            if any(h in name for h in _GAME_PROCESS_HINTS):
                return True, f"process:{name}"
    except Exception:
        pass

    # 2) Janela em primeiro plano cobrindo 100% do monitor (exceto shell/desktop/próprio processo)
    if sys.platform == "win32":
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                cls_buf = ctypes.create_unicode_buffer(128)
                user32.GetClassNameW(hwnd, cls_buf, 128)
                cls_name = cls_buf.value.strip().lower()
                pid_c = ctypes.c_ulong(0)
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_c))
                if cls_name not in _SHELL_CLASSES and int(pid_c.value) != own_pid:
                    class _RECT(ctypes.Structure):
                        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

                    class _MONITORINFO(ctypes.Structure):
                        _fields_ = [("cbSize", ctypes.c_uint), ("rcMonitor", _RECT),
                                    ("rcWork", _RECT), ("dwFlags", ctypes.c_uint)]

                    wrect = _RECT()
                    if user32.GetWindowRect(hwnd, ctypes.byref(wrect)):
                        hmon = user32.MonitorFromWindow(hwnd, 2)
                        mi = _MONITORINFO()
                        mi.cbSize = ctypes.sizeof(_MONITORINFO)
                        if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                            mr = mi.rcMonitor
                            covers = (
                                wrect.left <= mr.left
                                and wrect.top <= mr.top
                                and wrect.right >= mr.right
                                and wrect.bottom >= mr.bottom
                                and (mr.right - mr.left) >= 640
                                and (mr.bottom - mr.top) >= 480
                            )
                            if covers:
                                # Exclui janelas maximizadas comuns com borda/barra de título checando WS_CAPTION
                                style = user32.GetWindowLongW(hwnd, -16)  # GWL_STYLE
                                has_caption = bool(style & 0x00C00000)
                                if not has_caption:
                                    return True, f"fullscreen:{cls_name or 'hwnd'}"
        except Exception:
            pass
    return False, ""


def _apply_windows_priority(priority_name: str) -> bool:
    try:
        p = psutil.Process(os.getpid())
        if sys.platform == "win32":
            mapping = {
                "NORMAL": psutil.NORMAL_PRIORITY_CLASS,
                "BELOW_NORMAL": psutil.BELOW_NORMAL_PRIORITY_CLASS,
                "IDLE": psutil.IDLE_PRIORITY_CLASS,
            }
            target = mapping.get(priority_name)
            if target is not None:
                p.nice(target)
                return True
        else:
            mapping = {"NORMAL": 0, "BELOW_NORMAL": 5, "IDLE": 15}
            p.nice(mapping.get(priority_name, 0))
            return True
    except Exception:
        return False
    return False


class GameSenseGovernor:
    """Governador automático de hardware 3 marchas com pausa cooperativa e cooldown de 30s."""

    def __init__(
        self,
        *,
        poll_interval_s: float = 3.0,
        turbo_idle_threshold_s: float = 600.0,
        game_resume_cooldown_s: float = 30.0,
        apply_os_priority: bool = False,
        idle_fn: Optional[Callable[[], float]] = None,
        game_fn: Optional[Callable[[], Tuple[bool, str]]] = None,
        ram_pct_fn: Optional[Callable[[], float]] = None,
        rss_mib_fn: Optional[Callable[[], float]] = None,
        cpu_pct_fn: Optional[Callable[[], float]] = None,
        clock_fn: Optional[Callable[[], float]] = None,
    ) -> None:
        self.poll_interval_s = float(poll_interval_s)
        self.turbo_idle_threshold_s = float(turbo_idle_threshold_s)
        self.game_resume_cooldown_s = float(game_resume_cooldown_s)
        self.apply_os_priority = bool(apply_os_priority)
        self._idle_fn = idle_fn or get_windows_idle_seconds
        self._game_fn = game_fn or detect_3d_or_fullscreen_app
        self._ram_pct_fn = ram_pct_fn or (lambda: float(psutil.virtual_memory().percent))
        self._rss_mib_fn = rss_mib_fn or (lambda: psutil.Process(os.getpid()).memory_info().rss / (1024.0 * 1024.0))
        self._cpu_pct_fn = cpu_pct_fn or (lambda: float(psutil.cpu_percent(interval=None)))
        self._clock_fn = clock_fn or time.monotonic

        self._lock = threading.Lock()
        self._policy: GearPolicy = POLICIES[GEAR_MODERADO]
        self._last_game_seen_at: Optional[float] = None
        self._cooldown_remaining_s: float = 0.0
        self._paused: bool = False
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = rodando, clear = pausado cooperativamente
        self._last_snapshot: Dict[str, Any] = {}
        self.transitions: List[Dict[str, Any]] = []
        self._callbacks: List[Callable[[Dict[str, Any]], None]] = []
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def current_policy(self) -> GearPolicy:
        with self._lock:
            return self._policy

    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    def wait_if_paused(self, timeout_s: float = 0.5) -> bool:
        """Retorna True quando liberado para continuar; False se ainda pausado após timeout."""
        return self._pause_event.wait(timeout=max(0.01, float(timeout_s)))

    def on_change(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        with self._lock:
            self._callbacks.append(callback)

    def evaluate_once(self) -> Dict[str, Any]:
        """Executa 1 ciclo de leitura de telemetria e atualiza marcha + pausa cooperativa."""
        now = float(self._clock_fn())
        idle_s = float(self._idle_fn())
        game_active, game_reason = self._game_fn()
        ram_pct = float(self._ram_pct_fn())
        rss_mib = float(self._rss_mib_fn())
        cpu_pct = float(self._cpu_pct_fn())

        callbacks_to_fire: List[Callable[[Dict[str, Any]], None]] = []
        with self._lock:
            prev_gear = self._policy.gear
            prev_paused = self._paused

            if game_active:
                self._last_game_seen_at = now
                target_gear = GEAR_JOGO
                self._cooldown_remaining_s = self.game_resume_cooldown_s
                paused = True
            else:
                if self._last_game_seen_at is not None:
                    elapsed_since_game = now - self._last_game_seen_at
                    if elapsed_since_game < self.game_resume_cooldown_s:
                        # Ainda aguardando cooldown de 30s pós-jogo antes de retomar tarefas pesadas
                        self._cooldown_remaining_s = round(self.game_resume_cooldown_s - elapsed_since_game, 2)
                        target_gear = GEAR_MODERADO
                        paused = True
                    else:
                        self._last_game_seen_at = None
                        self._cooldown_remaining_s = 0.0
                        target_gear = GEAR_TURBO if idle_s > self.turbo_idle_threshold_s else GEAR_MODERADO
                        paused = False
                else:
                    self._cooldown_remaining_s = 0.0
                    target_gear = GEAR_TURBO if idle_s > self.turbo_idle_threshold_s else GEAR_MODERADO
                    paused = False

            policy = POLICIES[target_gear]
            # Proteção extra de teto de RAM global na marcha atual
            ram_throttled = ram_pct > policy.max_ram_pct
            rss_over_game_cap = (
                policy.max_aria_rss_mib is not None and rss_mib >= policy.max_aria_rss_mib
            )
            if ram_throttled or rss_over_game_cap:
                gc.collect()
                paused = True

            self._policy = policy
            self._paused = paused
            if paused:
                self._pause_event.clear()
            else:
                self._pause_event.set()

            if self.apply_os_priority and target_gear != prev_gear:
                _apply_windows_priority(policy.priority)

            snapshot = {
                "ok": True,
                "gear": policy.gear,
                "policy": policy.to_dict(),
                "paused": paused,
                "heavy_tasks_allowed": policy.heavy_tasks_allowed and not paused,
                "cooldown_remaining_s": self._cooldown_remaining_s,
                "telemetry": {
                    "idle_s": round(idle_s, 2),
                    "game_active": bool(game_active),
                    "game_reason": game_reason,
                    "ram_pct": round(ram_pct, 2),
                    "aria_rss_mib": round(rss_mib, 2),
                    "cpu_pct": round(cpu_pct, 2),
                    "ram_throttled": ram_throttled,
                    "rss_over_game_cap": rss_over_game_cap,
                },
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            self._last_snapshot = snapshot
            if target_gear != prev_gear or paused != prev_paused:
                self.transitions.append({
                    "from": prev_gear,
                    "to": target_gear,
                    "paused": paused,
                    "reason": game_reason or ("cooldown" if self._cooldown_remaining_s > 0 else "telemetry"),
                    "ram_pct": round(ram_pct, 2),
                    "aria_rss_mib": round(rss_mib, 2),
                })
                callbacks_to_fire = list(self._callbacks)

        for cb in callbacks_to_fire:
            try:
                cb(snapshot)
            except Exception:
                pass
        return snapshot

    def status(self) -> Dict[str, Any]:
        with self._lock:
            if self._last_snapshot:
                out = dict(self._last_snapshot)
                out["transitions"] = list(self.transitions[-20:])
                return out
        return self.evaluate_once()

    def start_background(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.evaluate_once()
        self._thread = threading.Thread(
            target=self._poll_loop, name="axia-gamesense-governor", daemon=True
        )
        self._thread.start()

    def _poll_loop(self) -> None:
        while not self._stop.wait(timeout=self.poll_interval_s):
            try:
                self.evaluate_once()
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None


_DEFAULT_GOVERNOR: Optional[GameSenseGovernor] = None


def get_default_governor() -> GameSenseGovernor:
    global _DEFAULT_GOVERNOR
    if _DEFAULT_GOVERNOR is None:
        _DEFAULT_GOVERNOR = GameSenseGovernor(apply_os_priority=False)
    return _DEFAULT_GOVERNOR
