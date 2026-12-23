"""Monitor desktop editorial da forja Axia-LocalForge-K3.1 (v0.6.6-turbo-fetch-ui).

Interface standalone em tkinter puro (zero navegador/servidor extra, < 35 MiB RSS),
estética editorial escura quente inspirada em produtos Anthropic:
  - fundo carvão quente #141413, cartões #1D1C1A (borda #2E2C28), console #181715;
  - texto marfim #F5F2EB, secundário #A8A298, destaque terracota #D97757,
    verde menta #6DBE8B, âmbar #E0A458, vermelho suave #D96B6B;
  - tipografia hierárquica: serifada (Georgia/Cambria) no título e no número gigante
    de progresso; sans moderna (Segoe UI Variable/Inter/Segoe UI) em textos e botões;
    monoespaçada tabular (Cascadia Mono/JetBrains Mono/Consolas) em telemetria e console.

Recursos:
  - Per-Monitor DPI Awareness V2 antes de `tk.Tk()` (fontes nítidas em HiDPI);
  - barras de progresso arredondadas desenhadas em `tk.Canvas` (sem ttk.Progressbar);
  - linguagem direta: FETCH -> "Baixando arquivo da camada", COMPRESS -> "Comprimindo
    camada para formato Axia", APPEND_PAGES -> "Salvando e selando no SSD", etc.;
  - 4 cartões: Velocidade e Tempo Restante, Memória RAM, Pasta Temporária (D:),
    Modelo Pronto (C: + D:) com contagem REAL de *.axpkg.hot/*.axpkg.cold em MiB/GiB;
  - pausa imediata `forge.pause_now` (botão principal "Pausar agora"): cria a flag,
    aguarda até 4 s o encerramento limpo e, se necessário, encerra a árvore do processo
    (terminate -> kill) gravando status PAUSED sem corromper forge.state/L0..LN;
  - pausa secundária "Pausar ao fim da camada" (`forge.pause`);
  - "Retomar (--resume)": remove as flags, confere PID duplicado, relança o script
    de retomada e muda o badge imediatamente para "RETOMANDO...";
  - console com detecção automática UTF-8 / UTF-16LE (nunca exibe NUL ou losangos).

Uso:
  pythonw scripts/forge_monitor_ui.py --temp-dir D:\\Axia\\temp --hot-dir C:\\Axia\\models --cold-dir D:\\Axia\\cold
  python scripts/forge_monitor_ui.py --temp-dir D:\\Axia\\temp --smoke-test
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ------------------------------------------------------------------ paleta Anthropic
BG = "#141413"            # carvão quente
CARD = "#1D1C1A"          # cartões
BORDER = "#2E2C28"        # borda sutil
BAR_BG = "#181715"        # trilho de barras / console
CONSOLE_BG = "#181715"
TEXT = "#F5F2EB"          # marfim
MUTED = "#A8A298"         # secundário
ACCENT = "#D97757"        # terracota suave (barra principal / ação primária)
ACCENT_HOVER = "#E58B6F"
ACCENT_ACTIVE = "#C76345"
BAR2 = "#9DB8B2"          # marfim/ciano suave (etapa atual)
GREEN = "#6DBE8B"         # concluído / saudável
GREEN_HOVER = "#84CDA0"
GREEN_BG = "#18271F"
AMBER = "#E0A458"         # pausado / atenção
AMBER_BG = "#2A2114"
RED = "#D96B6B"           # erro
RED_BG = "#2D1A1A"
BTN_BG = "#262420"
BTN_HOVER = "#34302B"
BTN_GREEN_BG = "#22382B"
BTN_GREEN_HOVER = "#2D4A39"
INK_ON_ACCENT = "#1B120E"

ETAPAS_HUMANAS = {
    "STARTING": "Inicializando a forja",
    "FETCH": "Baixando arquivo da camada",
    "FORWARD": "Analisando a camada (forward real)",
    "ABLATE_KS": "Aplicando Ablate-KS",
    "COMPRESS": "Comprimindo camada para formato Axia",
    "APPEND_PAGES": "Salvando e selando no SSD",
    "FSYNC_STATE": "Confirmando gravação no SSD",
    "UNLINK_SHARD": "Limpando arquivos temporários",
    "PAUSED": "Forja pausada",
    "PAUSING": "Pausando com segurança",
    "COMPLETED": "Conversão concluída",
    "ERROR": "Erro na forja",
}

MENSAGEM_PAUSA_NOW = "Pausado pelo usuário (download parcial preservado para retomar)"

PERFIS_METAS: Dict[str, Dict[str, Any]] = {
    "72gib": {"hot_gib": 58.54, "cold_gib": 13.48, "total_gib": 71.99, "label": "72gib"},
    "ultra214": {"hot_gib": 86.1, "cold_gib": 127.6, "total_gib": 213.7, "label": "ultra214"},
    "ultra-214": {"hot_gib": 86.1, "cold_gib": 127.6, "total_gib": 213.7, "label": "ultra214"},
    "ultra-165": {"hot_gib": 112.0, "cold_gib": 65.5, "total_gib": 165.31, "label": "ultra-165"},
    "ultra165": {"hot_gib": 112.0, "cold_gib": 65.5, "total_gib": 165.31, "label": "ultra-165"},
    "ultra-161": {"hot_gib": 109.0, "cold_gib": 63.8, "total_gib": 160.93, "label": "ultra-161"},
    "hyper-forge": {"hot_gib": 77.89, "cold_gib": 417.0, "total_gib": 494.89, "label": "Hyper-Forge C:-Light Zero-Loss"},
    "c-light-zero-loss": {"hot_gib": 77.89, "cold_gib": 417.0, "total_gib": 494.89, "label": "Hyper-Forge C:-Light Zero-Loss"},
}


def resumo_meta_perfil(profile: Any) -> Dict[str, Any]:
    key = str(profile or "72gib").strip().lower()
    return dict(PERFIS_METAS.get(key, {"hot_gib": 58.54, "cold_gib": 13.48, "total_gib": 71.99, "label": str(profile or "72gib")}))


# ------------------------------------------------------------------ helpers puros (testáveis headless)
def ler_progresso(temp_dir: Any) -> Dict[str, Any]:
    """Lê `forge_progress.json` de forma tolerante a escrita atômica concorrente."""
    p = Path(str(temp_dir)) / "forge_progress.json"
    try:
        raw = p.read_text(encoding="utf-8")
        d = json.loads(raw)
        return d if isinstance(d, dict) else {"_erro": "progresso inválido"}
    except FileNotFoundError:
        return {"_ausente": True}
    except Exception as exc:
        return {"_erro": f"{type(exc).__name__}: {exc}"}


def pid_vivo(pid: Any) -> bool:
    try:
        import psutil
        n = int(pid)
        if n <= 0:
            return False
        if not psutil.pid_exists(n):
            return False
        p = psutil.Process(n)
        return p.is_running() and p.status() != getattr(psutil, "STATUS_ZOMBIE", "zombie")
    except Exception:
        return False


def encontrar_pids_forja(temp_dir: Any = None) -> List[int]:
    """Localiza processos reais da forja (forge-local-k31 / local_forge_k31) via psutil."""
    pids: List[int] = []
    try:
        import psutil
        me = os.getpid()
        for p in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if p.pid == me:
                    continue
                cl = " ".join(p.info.get("cmdline") or [])
                if "forge-local-k31" in cl or "local_forge_k31" in cl:
                    if p.is_running() and p.status() != getattr(psutil, "STATUS_ZOMBIE", "zombie"):
                        pids.append(int(p.pid))
            except Exception:
                continue
        if not pids and temp_dir is not None:
            prog = ler_progresso(temp_dir)
            pid = prog.get("pid")
            if pid and pid_vivo(pid):
                try:
                    cl = " ".join(psutil.Process(int(pid)).cmdline() or [])
                    if "forge" in cl.lower() or "axia_lang" in cl.lower():
                        pids.append(int(pid))
                except Exception:
                    pass
    except Exception:
        pass
    return sorted(set(pids))


def formatar_tempo(seg: Any) -> str:
    try:
        s = max(0, int(float(seg)))
    except Exception:
        return "--:--:--"
    h, r = divmod(s, 3600)
    m, ss = divmod(r, 60)
    return f"{h:02d}:{m:02d}:{ss:02d}"


def formatar_eta_humano(seg: Any) -> str:
    """ETA legível: '~3m 42s', '~1h 30m', '~1d 1h'; None -> '--'."""
    if seg is None:
        return "--"
    try:
        s = max(0, int(round(float(seg))))
    except Exception:
        return "--"
    if s == 0:
        return "0s"
    if s < 60:
        return f"~{s}s"
    if s < 3600:
        m, ss = divmod(s, 60)
        return f"~{m}m {ss:02d}s" if ss else f"~{m}m"
    if s < 86400:
        h, r = divmod(s, 3600)
        m = r // 60
        return f"~{h}h {m:02d}m"
    d, r = divmod(s, 86400)
    h = r // 3600
    return f"~{d}d {h}h"


def _num_br(valor: float, casas: int) -> str:
    return f"{float(valor):.{int(casas)}f}".replace(".", ",")


def formatar_bytes_binario(n: Any) -> str:
    """Bytes binários pt-BR: B / KiB / MiB (1 casa) / GiB e TiB (2 casas)."""
    try:
        v = max(0, int(float(n or 0)))
    except Exception:
        v = 0
    if v < 1024:
        return f"{v} B"
    if v < 1024 ** 2:
        return f"{_num_br(v / 1024.0, 1)} KiB"
    if v < 1024 ** 3:
        return f"{_num_br(v / (1024.0 ** 2), 1)} MiB"
    if v < 1024 ** 4:
        return f"{_num_br(v / (1024.0 ** 3), 2)} GiB"
    return f"{_num_br(v / (1024.0 ** 4), 2)} TiB"


def _somar_sufixo(diretorio: Any, sufixo: str) -> int:
    total = 0
    try:
        if not diretorio:
            return 0
        base = Path(str(diretorio))
        if not base.exists():
            return 0
        for p in base.rglob(f"*{sufixo}"):
            try:
                if p.is_file():
                    total += int(p.stat().st_size)
            except Exception:
                pass
    except Exception:
        pass
    return total


def contar_cartuchos(hot_dir: Any, cold_dir: Any) -> Dict[str, int]:
    """Soma REAL de todos os *.axpkg.hot em hot_dir e *.axpkg.cold em cold_dir."""
    hb = _somar_sufixo(hot_dir, ".axpkg.hot")
    cb = _somar_sufixo(cold_dir, ".axpkg.cold")
    return {"hot_bytes": hb, "cold_bytes": cb, "total_bytes": hb + cb}


def _bytes_cartuchos_telemetria(progresso: Dict[str, Any]) -> Tuple[int, int]:
    try:
        if "hot_bytes" in progresso or "cold_bytes" in progresso:
            return int(progresso.get("hot_bytes") or 0), int(progresso.get("cold_bytes") or 0)
        return (int(float(progresso.get("hot_gib") or 0.0) * 1024 ** 3),
                int(float(progresso.get("cold_gib") or 0.0) * 1024 ** 3))
    except Exception:
        return 0, 0


def titulo_etapa_humano(stage: Any) -> str:
    """Traduz o código técnico da etapa para linguagem direta em português."""
    key = str(stage or "").strip().upper()
    if key in ETAPAS_HUMANAS:
        return ETAPAS_HUMANAS[key]
    return "Processando a camada"


def texto_em_mb_ou_gib(mb_s: Any) -> str:
    try:
        v = max(0.0, float(mb_s or 0.0))
    except Exception:
        v = 0.0
    return f"{_num_br(v, 1)} MB/s · {_num_br(v * 8.0, 0)} Mbps"


def texto_velocidade_etapa(progresso: Dict[str, Any]) -> str:
    """Texto do cartão de velocidade: download no FETCH; ritmo da etapa em FORWARD/COMPRESS."""
    stage = str(progresso.get("current_stage") or "").strip().upper()
    if stage == "FETCH":
        return texto_em_mb_ou_gib(progresso.get("download_speed_mb_s") or 0.0)
    ss = progresso.get("stage_speed_mb_s")
    if ss is not None:
        try:
            return f"Etapa {_num_br(max(0.0, float(ss)), 1)} MB/s"
        except Exception:
            pass
    if stage in ("COMPLETED", "PAUSED", "ERROR", "STARTING"):
        return "—"
    return "Etapa em andamento"


def metricas_cartao_velocidade(speed_mb_s: Any, elapsed_s: Any, eta_s: Any) -> Dict[str, str]:
    return {
        "velocidade": texto_em_mb_ou_gib(speed_mb_s),
        "decorrido": f"Decorrido {formatar_tempo(elapsed_s)}",
        "restante": f"Falta {formatar_eta_humano(eta_s)}",
    }


# ------------------------------------------------------------------ console UTF-8 / UTF-16LE
def _decodificar_texto(raw: bytes, offset_impar: bool = False) -> str:
    """Decodifica UTF-16LE/BE (com/sem BOM) ou UTF-8, nunca deixando NUL/losangos."""
    if not raw:
        return ""
    try:
        if raw.startswith(b"\xff\xfe"):
            txt = raw[2:].decode("utf-16-le", errors="replace")
        elif raw.startswith(b"\xfe\xff"):
            txt = raw[2:].decode("utf-16-be", errors="replace")
        elif raw.startswith(b"\xef\xbb\xbf"):
            txt = raw[3:].decode("utf-8", errors="replace")
        else:
            sample = raw[:4096]
            nuls = sample.count(b"\x00")
            if len(sample) >= 16 and nuls >= max(4, len(sample) // 5):
                even_nul = sum(1 for i in range(0, len(sample) - 1, 2) if sample[i] == 0)
                odd_nul = sum(1 for i in range(1, len(sample), 2) if sample[i] == 0)
                if odd_nul >= even_nul:
                    body = raw
                    if offset_impar and len(body) > 1:
                        body = body[1:]
                    if len(body) % 2 == 1 and not offset_impar:
                        body = body[:-1]
                    txt = body.decode("utf-16-le", errors="replace")
                else:
                    body = raw
                    if offset_impar and len(body) > 1:
                        body = body[1:]
                    if len(body) % 2 == 1 and not offset_impar:
                        body = body[:-1]
                    txt = body.decode("utf-16-be", errors="replace")
            else:
                txt = raw.decode("utf-8-sig", errors="replace")
    except Exception:
        txt = raw.decode("utf-8", errors="replace")
    return txt.replace("\x00", "")


def ler_ultimas_linhas(log_path: Path, n: int = 40) -> List[str]:
    try:
        log_path = Path(str(log_path))
        if not log_path.exists():
            return []
        size = log_path.stat().st_size
        take = min(size, 256 * 1024)
        start = size - take
        with log_path.open("rb") as f:
            f.seek(start)
            raw = f.read(take)
        # se o tail começa no meio de um par UTF-16 (offset ímpar), alinha
        offset_impar = (start % 2) == 1 and not (raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"))
        txt = _decodificar_texto(raw, offset_impar=offset_impar)
        lines = txt.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
        return lines[-max(1, int(n)):]
    except Exception:
        return []


# ------------------------------------------------------------------ DPI awareness (Windows 11)
def ativar_dpi_awareness() -> bool:
    """Per-Monitor DPI Awareness V2 antes de criar o Tk (fontes nítidas, sem borrão)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
    except Exception:
        return False
    try:
        shcore = ctypes.windll.shcore
        try:
            shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
            shcore.SetProcessDpiAwareness.restype = ctypes.c_long
        except Exception:
            pass
        hr = shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        if int(hr) == 0:
            return True
    except Exception:
        pass
    try:
        return bool(ctypes.windll.user32.SetProcessDPIAware())
    except Exception:
        return False


def escolher_fontes(familias: Optional[Any] = None) -> Dict[str, str]:
    """Detecta a melhor fonte instalada: serifada editorial, sans moderna e mono tabular."""
    fams: set = set()
    if familias is not None:
        try:
            fams = {str(f) for f in familias}
        except Exception:
            fams = set()

    def pick(cands: List[str], default: str) -> str:
        for c in cands:
            if c in fams:
                return c
        return default

    return {
        "serif": pick(["Georgia", "Cambria", "Times New Roman", "Book Antiqua"], "Georgia"),
        "sans": pick(["Segoe UI Variable Display", "Segoe UI Variable Text", "Inter", "Segoe UI", "Arial"], "Segoe UI"),
        "mono": pick(["Cascadia Mono", "JetBrains Mono", "Cascadia Code", "Consolas", "Courier New"], "Consolas"),
    }


# ------------------------------------------------------------------ pausa imediata / forçada (headless)
def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _gravar_json_atomico(path: Path, data: Dict[str, Any]) -> bool:
    try:
        tmp = path.with_name(path.name + ".tmp")
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        with tmp.open("wb") as f:
            f.write(raw)
            try:
                f.flush()
                os.fsync(f.fileno())
            except Exception:
                pass
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                return True
            except PermissionError:
                if attempt == 7:
                    return False
                time.sleep(0.01)
    except Exception:
        return False
    return False


def gravar_status_pausado(temp_dir: Any, detalhe: str = MENSAGEM_PAUSA_NOW) -> bool:
    """Garante telemetria PAUSED (preserva todos os campos; forge.state não é tocado)."""
    p = Path(str(temp_dir)) / "forge_progress.json"
    d = ler_progresso(temp_dir)
    if d.get("_ausente") or d.get("_erro"):
        d = {}
    d.update({
        "status": "PAUSED", "current_stage": "PAUSED", "sub_pct": 0.0,
        "stage_detail": str(detalhe), "updated_utc": _agora_iso(),
    })
    return _gravar_json_atomico(p, d)


def pausar_agora_arquivos(temp_dir: Any) -> Path:
    t = Path(str(temp_dir))
    t.mkdir(parents=True, exist_ok=True)
    flag = t / "forge.pause_now"
    flag.write_text("pausar agora\n", encoding="utf-8")
    return flag


def forcar_pausa_segura(temp_dir: Any, pids: Optional[List[int]] = None) -> Dict[str, Any]:
    """Encerra a árvore de processos da forja (terminate -> kill) e grava PAUSED.

    Usado pela UI quando a forja não encerra sozinha em 4 s (ex.: chamada nativa
    hf_xet bloqueada). Preserva forge.state, L0..LN e o .part/.part.meta.
    """
    alvos = list(pids) if pids is not None else encontrar_pids_forja(temp_dir)
    encerrados: List[int] = []
    forcados: List[int] = []
    try:
        import psutil
        procs = []
        for pid in alvos:
            try:
                procs.append(psutil.Process(int(pid)))
            except Exception:
                pass
        for p in procs:
            try:
                for ch in p.children(recursive=True):
                    try:
                        ch.terminate()
                    except Exception:
                        pass
                p.terminate()
                encerrados.append(int(p.pid))
            except Exception:
                pass
        # aguarda até 1,5 s o encerramento cooperativo
        fim = time.perf_counter() + 1.5
        vivos = [p for p in procs if p.is_running()]
        while vivos and time.perf_counter() < fim:
            time.sleep(0.1)
            vivos = [p for p in vivos if p.is_running()]
        for p in vivos:
            try:
                for ch in p.children(recursive=True):
                    try:
                        ch.kill()
                    except Exception:
                        pass
                p.kill()
                forcados.append(int(p.pid))
            except Exception:
                pass
    except Exception:
        pass
    gravar_status_pausado(temp_dir)
    return {"ok": True, "pids": alvos, "terminate": encerrados, "kill": forcados}


# ------------------------------------------------------------------ UI tkinter
class RoundedBar:
    """Barra de progresso arredondada desenhada em tk.Canvas (substitui ttk.Progressbar)."""

    def __init__(self, tk_mod: Any, parent: Any, height: int = 14, fill: str = ACCENT,
                 trough: str = BAR_BG, card_bg: str = CARD, pct: float = 0.0) -> None:
        self.tk = tk_mod
        self.fill = fill
        self.trough = trough
        self._pct = max(0.0, min(100.0, float(pct or 0.0)))
        self.canvas = tk_mod.Canvas(parent, height=int(height), bg=card_bg, highlightthickness=0,
                                    bd=0, relief="flat")
        self.canvas.bind("<Configure>", lambda _e: self.redraw())

    @property
    def widget(self) -> Any:
        return self.canvas

    def set(self, pct: Any) -> None:
        try:
            self._pct = max(0.0, min(100.0, float(pct or 0.0)))
        except Exception:
            self._pct = 0.0
        self.redraw()

    def _rr(self, x1: float, y1: float, x2: float, y2: float, r: float, **kw: Any) -> None:
        if x2 - x1 <= 0.5 or y2 - y1 <= 0.5:
            return
        r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
        if r <= 0.5:
            self.canvas.create_rectangle(x1, y1, x2, y2, outline="", **kw)
            return
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.canvas.create_polygon(pts, smooth=True, splinesteps=14, outline="", **kw)

    def redraw(self) -> None:
        c = self.canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w <= 1:
            w = int(c.cget("width") or 60)
        if h <= 1:
            h = int(c.cget("height") or 14)
        r = h / 2.0
        self._rr(1, 1, w - 1, h - 1, r, fill=self.trough)
        if self._pct > 0.0:
            fw = max(h, (w - 2) * self._pct / 100.0) if self._pct < 100.0 else (w - 2)
            fw = min(fw, w - 2)
            self._rr(1, 1, 1 + fw, h - 1, r, fill=self.fill)


class ForgeMonitorUI:
    def __init__(self, args: argparse.Namespace) -> None:
        ativar_dpi_awareness()
        import tkinter as tk
        import tkinter.font as tkfont
        self.tk = tk
        self.args = args
        self.temp_dir = Path(str(args.temp_dir))
        self.hot_dir = Path(str(args.hot_dir)) if args.hot_dir else None
        self.cold_dir = Path(str(args.cold_dir)) if args.cold_dir else None
        self.log_path = Path(str(args.log_file)) if args.log_file else (self.temp_dir / "forge_kimi_obliterated.log")
        self.resume_script = Path(str(args.resume_script)) if args.resume_script else (self.temp_dir / "run_forge_kimi_obliterated.ps1")
        self.interval_ms = max(250, int(args.interval_ms or 1000))
        self.root = tk.Tk()
        self.root.title("Axia LocalForge · Monitor")
        self.root.configure(bg=BG)
        try:
            dpi = float(self.root.winfo_fpixels("1i"))
        except Exception:
            dpi = 96.0
        self.scale = max(1.0, min(2.5, dpi / 96.0))
        self.root.geometry(f"{self._px(1120)}x{self._px(900)}")
        self.root.minsize(self._px(940), self._px(740))
        self.fontes = escolher_fontes(set(tkfont.families(self.root)))
        self._last_log_sig: Optional[int] = None
        self._last_status = ""
        self._banner_visivel = False
        self._retomando_ate = 0.0
        self._mensagem_footer = ""
        self._footer_ate = 0.0
        self._pausa_pids: List[int] = []
        self._pausa_deadline = 0.0
        self._pausa_t0 = 0.0
        self._construir()
        self.atualizar()

    # ---------------------------------------------------------------- util
    def _px(self, n: float) -> int:
        return max(1, int(round(float(n) * getattr(self, "scale", 1.0))))

    def _f(self, kind: str, size: int, weight: str = "normal") -> Tuple[str, int, str]:
        return (self.fontes.get(kind, "Segoe UI"), int(size), weight)

    def _card(self, parent: Any, **kw: Any) -> Any:
        return self.tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, **kw)

    def _botao(self, parent: Any, text: str, command: Any, kind: str = "secondary") -> Any:
        tk = self.tk
        palette = {
            "primary": (ACCENT, ACCENT_HOVER, ACCENT_ACTIVE, INK_ON_ACCENT, ACCENT),
            "secondary": (BTN_BG, BTN_HOVER, BTN_HOVER, TEXT, TEXT),
            "green": (BTN_GREEN_BG, BTN_GREEN_HOVER, BTN_GREEN_HOVER, GREEN, GREEN),
            "ghost": (BG, CARD, CARD, MUTED, TEXT),
        }
        bg, hover, active, fg, abg_fg = palette.get(kind, palette["secondary"])
        btn = tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                        activebackground=active, activeforeground=abg_fg,
                        relief="flat", bd=0, highlightthickness=0, padx=self._px(16), pady=self._px(9),
                        font=self._f("sans", 10, "bold"), cursor="hand2")
        btn.bind("<Enter>", lambda _e: btn.configure(bg=hover))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
        return btn

    # ---------------------------------------------------------------- construção
    def _construir(self) -> None:
        tk = self.tk
        px = self._px
        # ----- cabeçalho editorial
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=px(24), pady=(px(20), px(10)))
        left = tk.Frame(head, bg=BG)
        left.pack(side="left", fill="x", expand=True)
        self.lbl_model = tk.Label(left, text="Monitor da Forja Axia", bg=BG, fg=TEXT,
                                  font=self._f("serif", 20, "bold"), anchor="w")
        self.lbl_model.pack(anchor="w")
        self.lbl_profile = tk.Label(left, text="Aguardando telemetria da forja...", bg=BG, fg=MUTED,
                                    font=self._f("sans", 10), anchor="w")
        self.lbl_profile.pack(anchor="w", pady=(px(2), 0))
        right = tk.Frame(head, bg=BG)
        right.pack(side="right", anchor="ne")
        self.badge = tk.Label(right, text="AGUARDANDO", bg=BTN_BG, fg=AMBER,
                              font=self._f("sans", 10, "bold"), padx=px(14), pady=px(6))
        self.badge.pack(anchor="e")
        self.lbl_pid = tk.Label(right, text="PID —", bg=BG, fg=MUTED, font=self._f("mono", 9))
        self.lbl_pid.pack(anchor="e", pady=(px(4), 0))

        # banner (conclusão / pausa / erro) — oculto até necessário
        self.banner = tk.Label(self.root, text="", bg=GREEN_BG, fg=GREEN,
                               font=self._f("sans", 11, "bold"), pady=px(10), padx=px(12))
        self.hero = self._card(self.root)
        self.hero.pack(fill="x", padx=px(24), pady=(px(4), px(12)))

        # ----- herói: número gigante serifado + barras arredondadas
        hero_in = tk.Frame(self.hero, bg=CARD)
        hero_in.pack(fill="x", padx=px(22), pady=px(18))
        top = tk.Frame(hero_in, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text="PROGRESSO GERAL", bg=CARD, fg=MUTED, font=self._f("sans", 9, "bold")).pack(anchor="w")
        self.lbl_pct = tk.Label(hero_in, text="0,00%", bg=CARD, fg=TEXT, font=self._f("serif", 46, "bold"))
        self.lbl_pct.pack(anchor="w", pady=(px(2), px(6)))
        self.bar_main = RoundedBar(tk, hero_in, height=px(14), fill=ACCENT, trough=BAR_BG, card_bg=CARD)
        self.bar_main.widget.pack(fill="x", pady=(0, px(14)))
        stage_row = tk.Frame(hero_in, bg=CARD)
        stage_row.pack(fill="x")
        self.lbl_layer = tk.Label(stage_row, text="Camada — de —", bg=CARD, fg=MUTED,
                                  font=self._f("sans", 10), anchor="w")
        self.lbl_layer.pack(side="left")
        self.lbl_stage_code = tk.Label(stage_row, text="", bg=CARD, fg=MUTED, font=self._f("mono", 8), anchor="e")
        self.lbl_stage_code.pack(side="right")
        self.lbl_stage = tk.Label(hero_in, text="Aguardando o início da forja", bg=CARD, fg=TEXT,
                                  font=self._f("sans", 14, "bold"), anchor="w")
        self.lbl_stage.pack(fill="x", pady=(px(2), px(2)))
        self.lbl_detail = tk.Label(hero_in, text="", bg=CARD, fg=MUTED, font=self._f("sans", 10),
                                   anchor="w", justify="left", wraplength=px(980))
        self.lbl_detail.pack(fill="x", pady=(0, px(12)))
        self.bar_sub = RoundedBar(tk, hero_in, height=px(8), fill=BAR2, trough=BAR_BG, card_bg=CARD)
        self.bar_sub.widget.pack(fill="x")
        sub_row = tk.Frame(hero_in, bg=CARD)
        sub_row.pack(fill="x", pady=(px(5), 0))
        tk.Label(sub_row, text="Etapa atual", bg=CARD, fg=MUTED, font=self._f("sans", 9)).pack(side="left")
        self.lbl_sub = tk.Label(sub_row, text="0,00%", bg=CARD, fg=BAR2, font=self._f("mono", 9), anchor="e")
        self.lbl_sub.pack(side="right")

        # ----- 4 cartões
        cards = tk.Frame(self.root, bg=BG)
        cards.pack(fill="x", padx=px(24), pady=(0, px(12)))
        for i in range(4):
            cards.grid_columnconfigure(i, weight=1, uniform="cards")
        self.cards: Dict[str, Dict[str, Any]] = {}
        specs = [
            ("speed", "VELOCIDADE E TEMPO RESTANTE"),
            ("ram", "MEMÓRIA RAM"),
            ("ssd", "PASTA TEMPORÁRIA"),
            ("split", "MODELO PRONTO"),
        ]
        for i, (key, title) in enumerate(specs):
            c = self._card(cards)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else px(6), 0 if i == 3 else px(6)))
            lbl_title = tk.Label(c, text=title, bg=CARD, fg=MUTED, font=self._f("sans", 8, "bold"), anchor="w")
            lbl_title.pack(anchor="w", padx=px(14), pady=(px(12), px(2)))
            v1 = tk.Label(c, text="—", bg=CARD, fg=TEXT, font=self._f("mono", 12, "bold"), anchor="w")
            v1.pack(anchor="w", padx=px(14))
            mini = None
            if key == "ssd":
                mini = RoundedBar(tk, c, height=px(6), fill=AMBER, trough=BAR_BG, card_bg=CARD)
                mini.widget.pack(fill="x", padx=px(14), pady=(px(6), 0))
            v2 = tk.Label(c, text="", bg=CARD, fg=MUTED, font=self._f("mono", 8), anchor="w", justify="left")
            v2.pack(anchor="w", padx=px(14), pady=(px(4), px(12)))
            self.cards[key] = {"frame": c, "title": lbl_title, "v1": v1, "v2": v2, "mini": mini}

        # ----- console
        logf = self._card(self.root)
        logf.pack(fill="both", expand=True, padx=px(24), pady=(0, px(12)))
        top_log = tk.Frame(logf, bg=CARD)
        top_log.pack(fill="x", padx=px(14), pady=(px(10), px(4)))
        tk.Label(top_log, text="CONSOLE DE EVENTOS", bg=CARD, fg=MUTED,
                 font=self._f("sans", 9, "bold")).pack(side="left")
        self.var_auto = tk.BooleanVar(value=True)
        tk.Checkbutton(top_log, text="Auto-rolar", variable=self.var_auto, bg=CARD, fg=MUTED,
                       activebackground=CARD, activeforeground=TEXT, selectcolor=CONSOLE_BG,
                       highlightthickness=0, bd=0, font=self._f("sans", 9)).pack(side="right")
        self.txt_log = tk.Text(logf, bg=CONSOLE_BG, fg="#D8D2C7", insertbackground=TEXT, relief="flat",
                               font=self._f("mono", 9), height=10, wrap="word", padx=px(10), pady=px(8),
                               highlightthickness=0, bd=0)
        self.txt_log.pack(fill="both", expand=True, padx=px(12), pady=(0, px(12)))
        self.txt_log.configure(state="disabled")

        # ----- barra de ações
        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", padx=px(24), pady=(0, px(16)))
        self.btn_pause_now = self._botao(foot, "Pausar agora", self._pausar_agora, "primary")
        self.btn_pause_now.pack(side="left")
        self.btn_pause_end = self._botao(foot, "Pausar ao fim da camada", self._pausar_ao_fim, "secondary")
        self.btn_pause_end.pack(side="left", padx=(px(8), 0))
        self.btn_resume = self._botao(foot, "Retomar (--resume)", self._retomar, "green")
        self.btn_resume.pack(side="left", padx=(px(8), 0))
        self.btn_open = self._botao(foot, "Abrir pasta do log", self._abrir_pasta, "ghost")
        self.btn_open.pack(side="left", padx=(px(8), 0))
        self.lbl_footer = tk.Label(foot, text="", bg=BG, fg=MUTED, font=self._f("mono", 8))
        self.lbl_footer.pack(side="right")

    # ---------------------------------------------------------------- ações
    def _definir_footer(self, texto: str, duracao_s: float = 12.0) -> None:
        self._mensagem_footer = texto
        self._footer_ate = time.time() + duracao_s
        try:
            self.lbl_footer.configure(text=texto)
        except Exception:
            pass

    def _pausar_ao_fim(self) -> None:
        try:
            self.temp_dir.mkdir(parents=True, exist_ok=True)
            (self.temp_dir / "forge.pause").write_text("pausar ao fim da camada atual\n", encoding="utf-8")
            self._definir_footer("Pausa ao fim da camada solicitada (forge.pause)", 15.0)
        except Exception as exc:
            self._definir_footer(f"falha ao solicitar pausa: {exc}", 15.0)

    def _pausar_agora(self) -> None:
        try:
            pausar_agora_arquivos(self.temp_dir)
        except Exception as exc:
            self._definir_footer(f"falha ao criar forge.pause_now: {exc}", 15.0)
            return
        pids = encontrar_pids_forja(self.temp_dir)
        self._pausa_pids = pids
        if not pids:
            gravar_status_pausado(self.temp_dir)
            self._definir_footer("Nenhum processo ativo encontrado — telemetria marcada como PAUSED", 15.0)
            return
        self._pausa_t0 = time.perf_counter()
        self._pausa_deadline = time.perf_counter() + 4.0
        try:
            self.badge.configure(text="PAUSANDO", fg=AMBER)
            self._definir_footer("Pausa imediata solicitada — aguardando a forja encerrar (até 4 s)...", 10.0)
        except Exception:
            pass
        self.root.after(120, self._verificar_pausa_agora)

    def _verificar_pausa_agora(self) -> None:
        try:
            vivos = [pid for pid in self._pausa_pids if pid_vivo(pid)]
            if not vivos:
                # encerrou limpo: garante telemetria PAUSED (caso o processo tenha sido interrompido)
                d = ler_progresso(self.temp_dir)
                if str(d.get("status") or "").upper() != "PAUSED":
                    gravar_status_pausado(self.temp_dir)
                dt = time.perf_counter() - self._pausa_t0
                self._pausa_pids = []
                self.badge.configure(text="PAUSADO", fg=AMBER)
                self._definir_footer(f"Forja pausada em {dt:.1f}s — progresso e camadas seladas preservados", 20.0)
                self._atualizar_uma_vez()
                return
            if time.perf_counter() >= self._pausa_deadline:
                res = forcar_pausa_segura(self.temp_dir, self._pausa_pids)
                self._pausa_pids = []
                self.badge.configure(text="PAUSADO", fg=AMBER)
                self._definir_footer("Pausa forçada após 4 s (download nativo bloqueado) — forge.state preservado "
                                     f"(kill={res.get('kill', [])})", 25.0)
                self._atualizar_uma_vez()
                return
            self.root.after(150, self._verificar_pausa_agora)
        except Exception as exc:
            self._definir_footer(f"erro ao verificar pausa: {exc}", 15.0)

    def _retomar(self) -> None:
        for nome in ("forge.pause_now", "forge.pause"):
            try:
                f = self.temp_dir / nome
                if f.exists():
                    f.unlink()
            except Exception:
                pass
        vivos = encontrar_pids_forja(self.temp_dir)
        if vivos:
            self._definir_footer(f"Já existe uma forja ativa (PID {', '.join(str(x) for x in vivos)}) — não duplicando", 15.0)
            return
        if not self.resume_script.exists():
            self._definir_footer(f"Script de retomada não encontrado: {self.resume_script}", 20.0)
            return
        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.resume_script)],
                cwd=str(self.temp_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            self._retomando_ate = time.time() + 45.0
            self.badge.configure(text="RETOMANDO...", fg=ACCENT)
            self._definir_footer("Retomada disparada (--resume) — reutilizando camadas seladas e download parcial", 20.0)
        except Exception as exc:
            self._definir_footer(f"falha ao retomar: {exc}", 20.0)

    def _abrir_pasta(self) -> None:
        try:
            alvo = self.log_path.parent if self.log_path.exists() else self.temp_dir
            alvo.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(alvo))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["explorer", str(alvo)])
        except Exception as exc:
            self._definir_footer(f"não foi possível abrir a pasta: {exc}", 15.0)

    # ---------------------------------------------------------------- atualização
    def atualizar(self) -> None:
        try:
            self._atualizar_uma_vez()
        except Exception as exc:
            try:
                self.lbl_footer.configure(text=f"erro de leitura: {type(exc).__name__}: {exc}")
            except Exception:
                pass
        try:
            self.root.after(self.interval_ms, self.atualizar)
        except Exception:
            pass

    def _bytes_cartuchos(self, p: Dict[str, Any]) -> Tuple[int, int]:
        if self.hot_dir is not None or self.cold_dir is not None:
            c = contar_cartuchos(self.hot_dir, self.cold_dir)
            return int(c["hot_bytes"]), int(c["cold_bytes"])
        return _bytes_cartuchos_telemetria(p)

    def _mostrar_banner(self, texto: str, bg: str, fg: str) -> None:
        self.banner.configure(text=texto, bg=bg, fg=fg)
        if not self._banner_visivel:
            self.banner.pack(fill="x", padx=self._px(24), pady=(0, self._px(10)), before=self.hero)
            self._banner_visivel = True

    def _ocultar_banner(self) -> None:
        if self._banner_visivel:
            self.banner.pack_forget()
            self._banner_visivel = False

    def _atualizar_uma_vez(self) -> None:
        p = ler_progresso(self.temp_dir)
        if p.get("_ausente") or p.get("_erro"):
            msg = "Aguardando a telemetria da forja (forge_progress.json)..." if p.get("_ausente") else f"Telemetria indisponível: {p.get('_erro')}"
            self.lbl_detail.configure(text=msg)
            self._render_log()
            if time.time() < self._retomando_ate:
                self.badge.configure(text="RETOMANDO...", fg=ACCENT)
            elif time.time() >= self._footer_ate:
                self.lbl_footer.configure(text=f"atualizado {time.strftime('%H:%M:%S')} · leitura {self.interval_ms} ms")
            return
        status = str(p.get("status") or "STARTING").upper()
        pct = float(p.get("overall_pct") or 0.0)
        sub = float(p.get("sub_pct") or 0.0)
        self.lbl_model.configure(text=str(p.get("model") or "Modelo sem nome"))
        prof = str(p.get("profile") or "72gib")
        meta_p = resumo_meta_perfil(prof)
        mode = str(p.get("storage_mode") or "split")
        cap = float(p.get("temp_cap_gb") or 48.0)
        self.lbl_profile.configure(
            text=(f"Perfil {meta_p['label']} · modo {mode} · "
                  f"alvo ~{_num_br(meta_p['hot_gib'], 1)} GiB Hot + ~{_num_br(meta_p['cold_gib'], 1)} GiB Cold · "
                  f"trava {_num_br(cap, 1)} GB")
        )
        self.lbl_pct.configure(text=f"{_num_br(pct, 2)}%")
        self.bar_main.set(pct)
        self.bar_sub.set(sub)
        ld = int(p.get("layers_done") or 0)
        tl = int(p.get("total_layers") or 93)
        cl = p.get("current_layer")
        camada_txt = f"Camada {cl if cl is not None else ld} de {tl}"
        self.lbl_layer.configure(text=f"{camada_txt} · {ld} concluída(s) de {tl}")
        stage = str(p.get("current_stage") or "STARTING").upper()
        self.lbl_stage_code.configure(text=f"código interno: {stage}")
        self.lbl_stage.configure(text=titulo_etapa_humano(stage))
        self.lbl_detail.configure(text=str(p.get("stage_detail") or ""))
        extra = ""
        if stage == "FETCH" and p.get("shard_total"):
            extra = f" · shard {p.get('shard_current', 0)}/{p.get('shard_total', 0)}"
        elif stage == "COMPRESS" and p.get("expert_total"):
            extra = f" · especialista {p.get('expert_current', 0)}/{p.get('expert_total', 0)}"
        self.lbl_sub.configure(text=f"etapa {_num_br(sub, 2)}%{extra}")

        # PID + selo
        pid = p.get("pid")
        vivo = pid_vivo(pid)
        pid_txt = f"PID {pid}" if pid else "PID —"
        if status not in ("COMPLETED", "ERROR") and pid and not vivo:
            pid_txt += " · inativo"
        self.lbl_pid.configure(text=pid_txt)
        badge_map = {
            "STARTING": ("INICIANDO", AMBER), "CANARY": ("CANÁRIO", BAR2),
            "RUNNING": ("RODANDO", BAR2), "PAUSING": ("PAUSANDO", AMBER),
            "PAUSED": ("PAUSADO", AMBER), "COMPLETED": ("CONCLUÍDO ✓", GREEN),
            "ERROR": ("ERRO", RED),
        }
        badge_txt, badge_fg = badge_map.get(status, (status, MUTED))
        if status == "RUNNING" and pid and not vivo:
            badge_txt, badge_fg = "SEM PROCESSO", RED
        if time.time() < self._retomando_ate and status in ("PAUSED", "STARTING"):
            badge_txt, badge_fg = "RETOMANDO...", ACCENT
        elif status in ("RUNNING", "CANARY"):
            self._retomando_ate = 0.0
        self.badge.configure(text=badge_txt, fg=badge_fg)

        # ----- cartões
        speed = float(p.get("download_speed_mb_s") or 0.0)
        mvel = metricas_cartao_velocidade(speed, p.get("elapsed_s"), p.get("eta_s"))
        hf_gbps = float(p.get("hyper_forge_gbps") or 0.0)
        hf_spd = float(p.get("hyper_forge_speedup") or 0.0)
        if hf_gbps > 0.0:
            self.cards["speed"]["v1"].configure(text=f"{_num_br(speed, 1)} MB/s · {_num_br(hf_gbps, 2)} GB/s")
            self.cards["speed"]["v2"].configure(
                text=f"Hyper-Forge {_num_br(hf_spd, 1)}× vs 150s · {p.get('bit_exact_status') or 'Bit-Exato 0,0 ULP'}\n{mvel['decorrido']}"
            )
        else:
            self.cards["speed"]["v1"].configure(text=texto_velocidade_etapa(p))
            self.cards["speed"]["v2"].configure(text=f"{mvel['decorrido']}\n{mvel['restante']}")

        rss = float(p.get("ram_rss_gib") or 0.0)
        peak = float(p.get("ram_peak_gib") or 0.0)
        ram_lim = float(p.get("ram_limit_gib") or 8.0)
        self.cards["ram"]["v1"].configure(text=f"{_num_br(rss, 2)} / {_num_br(ram_lim, 2)} GiB")
        self.cards["ram"]["v2"].configure(
            text=f"pico registrado {_num_br(peak, 2)} GiB\n"
                 + ("trava Hyper-Forge <= 3,125 GiB (teto 4,0)" if ram_lim <= 4.0 else "limite duro 6,0 GiB (teto 8,0)")
        )

        temp_gb = float(p.get("temp_ssd_gb") or 0.0)
        letra_temp = (self.temp_dir.drive or "D:").upper()
        if str(prof).lower() in ("hyper-forge", "c-light-zero-loss") or cap == 0.0:
            self.cards["ssd"]["title"].configure(text=f"STAGING ZERO-TEMP ({letra_temp})")
            self.cards["ssd"]["v1"].configure(text="0 B temp (Zero-Temp)")
            self.cards["ssd"]["v2"].configure(text=f"IORING v{p.get('ioring_version') or 3} · CONCURRENCY={p.get('xet_concurrency') or '4'}")
            try:
                self.cards["ssd"]["mini"].set(0.0)
            except Exception:
                pass
        else:
            self.cards["ssd"]["title"].configure(text=f"PASTA TEMPORÁRIA ({letra_temp})")
            self.cards["ssd"]["v1"].configure(text=f"{_num_br(temp_gb, 2)} / {_num_br(cap, 1)} GB")
            folga = max(0.0, cap - temp_gb)
            self.cards["ssd"]["v2"].configure(text=f"folga {_num_br(folga, 2)} GB · trava rígida {_num_br(cap, 1)} GB")
            try:
                self.cards["ssd"]["mini"].set((temp_gb / max(cap, 1e-9)) * 100.0)
            except Exception:
                pass

        hot_b, cold_b = self._bytes_cartuchos(p)
        hot_txt = formatar_bytes_binario(hot_b)
        cold_txt = formatar_bytes_binario(cold_b)
        total_txt = formatar_bytes_binario(hot_b + cold_b)
        ssd_dist = p.get("ssd_distribution") or {}
        if ssd_dist:
            dist_txt = " · ".join(f"{k} {v.get('free_gib', 0):.0f}G" for k, v in sorted(ssd_dist.items()))
            self.cards["split"]["title"].configure(text="MODELO PRONTO (4 SSDs C:/D:/E:/F:)")
            self.cards["split"]["v1"].configure(text=f"{total_txt} · Bit-Exato 0,0 ULP")
            self.cards["split"]["v2"].configure(text=f"Hot C: {hot_txt} · Cold D/E/F: {cold_txt}\nLivres: {dist_txt}")
        else:
            hd = (self.hot_dir.drive.upper() if self.hot_dir is not None and self.hot_dir.drive else "Hot")
            cd = (self.cold_dir.drive.upper() if self.cold_dir is not None and self.cold_dir.drive else "Cold")
            self.cards["split"]["title"].configure(text=f"MODELO PRONTO ({hd} + {cd})")
            self.cards["split"]["v1"].configure(text=f"{total_txt} salvos")
            hd_lbl = f"Hot {hd}" if str(hd).endswith(":") else f"Hot {hd}:"
            cd_lbl = f"Cold {cd}" if str(cd).endswith(":") else f"Cold {cd}:"
            self.cards["split"]["v2"].configure(
                text=(f"{hd_lbl} {hot_txt} / ~{_num_br(meta_p['hot_gib'], 1)} GiB\n"
                      f"{cd_lbl} {cold_txt} / ~{_num_br(meta_p['cold_gib'], 1)} GiB")
            )

        # banner contextual
        if status == "COMPLETED":
            self._mostrar_banner(
                f"CONVERSÃO CONCLUÍDA — {_num_br(pct, 2)}%  ·  tempo total {formatar_tempo(p.get('elapsed_s'))}  ·  "
                f"Hot {hot_txt}  ·  Cold {cold_txt}  ·  BLAKE3: {p.get('blake3_status') or 'OK'}",
                GREEN_BG, GREEN)
        elif status == "ERROR":
            self._mostrar_banner(f"ERRO NA FORJA: {p.get('last_error') or 'consulte o log'}", RED_BG, RED)
        elif status == "PAUSED":
            self._mostrar_banner("Forja pausada — clique em Retomar (--resume) para continuar de onde parou.", AMBER_BG, AMBER)
        else:
            self._ocultar_banner()

        # rodapé
        if time.time() < self._footer_ate and self._mensagem_footer:
            self.lbl_footer.configure(text=self._mensagem_footer)
        else:
            self.lbl_footer.configure(text=f"atualizado {time.strftime('%H:%M:%S')} · leitura {self.interval_ms} ms")
        self._render_log()
        self._last_status = status

    def _render_log(self) -> None:
        lines = ler_ultimas_linhas(self.log_path, 40)
        sig = hash("\n".join(lines)) if lines else 0
        if sig == self._last_log_sig:
            return
        self._last_log_sig = sig
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        if not lines:
            self.txt_log.insert("end", f"(sem log ainda em {self.log_path})")
        else:
            self.txt_log.insert("end", "\n".join(lines))
        self.txt_log.configure(state="disabled")
        if bool(self.var_auto.get()):
            self.txt_log.see("end")

    def run(self) -> int:
        self.root.mainloop()
        return 0


# ------------------------------------------------------------------ smoke-test headless
def smoke_test(temp_dir: Any, hot_dir: Any = None, cold_dir: Any = None) -> int:
    p = ler_progresso(temp_dir)
    if p.get("_ausente") or p.get("_erro"):
        print(json.dumps({"ok": False, "smoke_test": True,
                          "erro": p.get("_erro") or "forge_progress.json ausente"}, ensure_ascii=False))
        return 2
    if hot_dir is not None or cold_dir is not None:
        cont = contar_cartuchos(hot_dir, cold_dir)
        hot_b, cold_b = cont["hot_bytes"], cont["cold_bytes"]
    else:
        hot_b, cold_b = _bytes_cartuchos_telemetria(p)
    stage = p.get("current_stage")
    out = {
        "ok": True, "smoke_test": True, "status": p.get("status"),
        "overall_pct": p.get("overall_pct"), "current_layer": p.get("current_layer"),
        "current_stage": stage, "etapa_humana": titulo_etapa_humano(stage) if stage else "",
        "stage_detail": p.get("stage_detail"), "pid": p.get("pid"), "pid_vivo": pid_vivo(p.get("pid")),
        "ram_rss_gib": p.get("ram_rss_gib"), "ram_peak_gib": p.get("ram_peak_gib"),
        "temp_ssd_gb": p.get("temp_ssd_gb"), "hot_gib": p.get("hot_gib"), "cold_gib": p.get("cold_gib"),
        "hot_bytes": hot_b, "cold_bytes": cold_b,
        "hot_formatado": formatar_bytes_binario(hot_b), "cold_formatado": formatar_bytes_binario(cold_b),
        "total_pronto_formatado": formatar_bytes_binario(hot_b + cold_b),
        "elapsed": formatar_tempo(p.get("elapsed_s")),
        "eta_humana": formatar_eta_humano(p.get("eta_s")),
        "velocidade": texto_velocidade_etapa(p),
        "stage_speed_mb_s": p.get("stage_speed_mb_s"),
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Monitor desktop editorial da forja Axia (tkinter puro)")
    ap.add_argument("--temp-dir", default=r"D:\Axia\temp")
    ap.add_argument("--hot-dir", default=r"C:\Axia\models")
    ap.add_argument("--cold-dir", default=r"D:\Axia\cold")
    ap.add_argument("--log-file", default=None)
    ap.add_argument("--resume-script", default=None)
    ap.add_argument("--interval-ms", type=int, default=1000)
    ap.add_argument("--smoke-test", action="store_true", help="lê a telemetria uma vez e sai (sem abrir janela)")
    args = ap.parse_args(argv)
    if args.smoke_test:
        return smoke_test(args.temp_dir, hot_dir=args.hot_dir, cold_dir=args.cold_dir)
    ativar_dpi_awareness()
    ui = ForgeMonitorUI(args)
    return ui.run()


if __name__ == "__main__":
    raise SystemExit(main())
