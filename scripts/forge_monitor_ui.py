"""Monitor desktop de precisão da forja Axia-LocalForge-K3.1 (v0.6.6).

Interface standalone em tkinter puro (zero navegador/servidor extra, < 30 MiB RSS),
tema Preto Obsidiana #0D0D0C + Ciano Suave #6CB8C6, leitura somente-leitura a cada
1000 ms de `<temp_dir>/forge_progress.json` (tolerante a escrita atômica concorrente),
checagem real do PID via psutil, console das últimas 40 linhas do log, pausa graciosa
(`forge.pause`), retomada (`run_forge_kimi_obliterated.ps1`) e banner de conclusão.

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
from pathlib import Path
from typing import Any, Dict, List, Optional

BG = "#0D0D0C"
CARD = "#151514"
CARD2 = "#1B1B19"
BORDER = "#2A2A27"
ACCENT = "#6CB8C6"
TEXT = "#E8E6E1"
MUTED = "#8A8A84"
GREEN = "#5FD38A"
RED = "#E06C75"
AMBER = "#E5C07B"
BANNER_GREEN = "#123321"


def ler_progresso(temp_dir: Any) -> Dict[str, Any]:
    """Lê `forge_progress.json` de forma tolerante a escrita concorrente."""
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


def formatar_tempo(seg: Any) -> str:
    try:
        s = max(0, int(float(seg)))
    except Exception:
        return "--:--:--"
    h, r = divmod(s, 3600)
    m, ss = divmod(r, 60)
    return f"{h:02d}:{m:02d}:{ss:02d}"


def ler_ultimas_linhas(log_path: Path, n: int = 40) -> List[str]:
    try:
        if not log_path.exists():
            return []
        size = log_path.stat().st_size
        with log_path.open("rb") as f:
            take = min(size, 128 * 1024)
            f.seek(size - take)
            raw = f.read(take).decode("utf-8", errors="replace")
        lines = raw.splitlines()
        return lines[-max(1, int(n)):]
    except Exception:
        return []


def _fmt(v: Any, suf: str = "", casas: int = 2, default: str = "--") -> str:
    try:
        return f"{float(v):.{casas}f}{suf}"
    except Exception:
        return default


class ForgeMonitorUI:
    def __init__(self, args: argparse.Namespace) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.ttk = ttk
        self.args = args
        self.temp_dir = Path(str(args.temp_dir))
        self.hot_dir = Path(str(args.hot_dir)) if args.hot_dir else None
        self.cold_dir = Path(str(args.cold_dir)) if args.cold_dir else None
        self.log_path = Path(str(args.log_file)) if args.log_file else (self.temp_dir / "forge_kimi_obliterated.log")
        self.resume_script = Path(str(args.resume_script)) if args.resume_script else (self.temp_dir / "run_forge_kimi_obliterated.ps1")
        self.interval_ms = max(250, int(args.interval_ms or 1000))
        self.root = tk.Tk()
        self.root.title("Axia LocalForge · Monitor de Precisão")
        self.root.configure(bg=BG)
        self.root.geometry("980x760")
        self.root.minsize(860, 640)
        self._last_log_sig = None
        self._last_status = ""
        self._construir()
        self.atualizar()

    def _card(self, parent, **kw):
        tk = self.tk
        return tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1, **kw)

    def _construir(self) -> None:
        tk = self.tk
        style = self.ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Accent.Horizontal.TProgressbar", troughcolor="#22221F", background=ACCENT,
                        bordercolor=BORDER, lightcolor=ACCENT, darkcolor=ACCENT, thickness=18)
        style.configure("Sub.Horizontal.TProgressbar", troughcolor="#22221F", background="#4C98A6",
                        bordercolor=BORDER, lightcolor="#4C98A6", darkcolor="#4C98A6", thickness=10)
        style.configure("TCheckbutton", background=CARD2, foreground=TEXT)

        # Cabeçalho
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=18, pady=(14, 8))
        left = tk.Frame(head, bg=BG)
        left.pack(side="left", fill="x", expand=True)
        self.lbl_model = tk.Label(left, text="Axia LocalForge — aguardando telemetria...", bg=BG, fg=TEXT,
                                  font=("Segoe UI", 17, "bold"), anchor="w")
        self.lbl_model.pack(anchor="w")
        self.lbl_profile = tk.Label(left, text="72 GiB Split · C: NVMe + D: SATA", bg=BG, fg=MUTED,
                                    font=("Segoe UI", 10), anchor="w")
        self.lbl_profile.pack(anchor="w", pady=(2, 0))
        self.badge = tk.Label(head, text="AGUARDANDO", bg=CARD2, fg=AMBER, font=("Segoe UI", 11, "bold"),
                              padx=14, pady=7)
        self.badge.pack(side="right", anchor="e")
        self.lbl_pid = tk.Label(head, text="PID —", bg=BG, fg=MUTED, font=("Consolas", 9))
        self.lbl_pid.pack(side="right", padx=(0, 12))

        # Banner de conclusão (oculto até COMPLETED)
        self.banner = tk.Label(self.root, text="", bg=BANNER_GREEN, fg=GREEN, font=("Segoe UI", 13, "bold"),
                               pady=9)
        self._banner_visivel = False

        # Bloco principal
        main = self._card(self.root)
        main.pack(fill="x", padx=18, pady=(4, 8))
        self.lbl_pct = tk.Label(main, text="0.00%", bg=CARD, fg=ACCENT, font=("Segoe UI", 42, "bold"))
        self.lbl_pct.pack(anchor="w", padx=16, pady=(10, 0))
        self.pb_main = self.ttk.Progressbar(main, maximum=100.0, style="Accent.Horizontal.TProgressbar")
        self.pb_main.pack(fill="x", padx=16, pady=(4, 8))
        row = tk.Frame(main, bg=CARD)
        row.pack(fill="x", padx=16, pady=(0, 6))
        self.lbl_layer = tk.Label(row, text="Camada — de —", bg=CARD, fg=TEXT, font=("Segoe UI", 12, "bold"))
        self.lbl_layer.pack(side="left")
        self.lbl_stage = tk.Label(row, text="STARTING", bg=CARD, fg=AMBER, font=("Consolas", 10, "bold"))
        self.lbl_stage.pack(side="right")
        self.lbl_detail = tk.Label(main, text="Aguardando início da forja...", bg=CARD, fg=TEXT,
                                   font=("Segoe UI", 11), anchor="w", justify="left", wraplength=900)
        self.lbl_detail.pack(fill="x", padx=16, pady=(2, 4))
        self.pb_sub = self.ttk.Progressbar(main, maximum=100.0, style="Sub.Horizontal.TProgressbar")
        self.pb_sub.pack(fill="x", padx=16, pady=(0, 12))
        self.lbl_sub = tk.Label(main, text="etapa 0.00%", bg=CARD, fg=MUTED, font=("Consolas", 9))
        self.lbl_sub.pack(anchor="e", padx=16, pady=(0, 8))

        # 4 cartões
        cards = tk.Frame(self.root, bg=BG)
        cards.pack(fill="x", padx=18, pady=(0, 8))
        for i in range(4):
            cards.grid_columnconfigure(i, weight=1, uniform="cards")
        self.card_labels: Dict[str, Any] = {}
        specs = [
            ("speed", "VELOCIDADE & TEMPO", ACCENT),
            ("ram", "MEMÓRIA RAM", GREEN),
            ("ssd", "SSD TEMPORÁRIO", AMBER),
            ("split", "CARTUCHO SPLIT", "#C79BF2"),
        ]
        for i, (key, title, color) in enumerate(specs):
            c = self._card(cards)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
            tk.Label(c, text=title, bg=CARD, fg=color, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(10, 2))
            v1 = tk.Label(c, text="—", bg=CARD, fg=TEXT, font=("Segoe UI", 13, "bold"), anchor="w")
            v1.pack(anchor="w", padx=12)
            v2 = tk.Label(c, text="", bg=CARD, fg=MUTED, font=("Consolas", 9), anchor="w", justify="left")
            v2.pack(anchor="w", padx=12, pady=(2, 10))
            self.card_labels[key] = (v1, v2)

        # Console de log
        logf = self._card(self.root)
        logf.pack(fill="both", expand=True, padx=18, pady=(0, 8))
        top = tk.Frame(logf, bg=CARD)
        top.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(top, text="CONSOLE DE EVENTOS AO VIVO", bg=CARD, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left")
        self.var_auto = tk.BooleanVar(value=True)
        self.ttk.Checkbutton(top, text="Auto-rolar", variable=self.var_auto).pack(side="right")
        self.txt_log = tk.Text(logf, bg="#0A0A09", fg="#CFCFC8", insertbackground=ACCENT, relief="flat",
                               font=("Consolas", 9), height=11, wrap="word", padx=8, pady=6)
        self.txt_log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.txt_log.configure(state="disabled")

        # Barra inferior
        foot = tk.Frame(self.root, bg=BG)
        foot.pack(fill="x", padx=18, pady=(0, 12))
        self.btn_pause = tk.Button(foot, text="Pausar após camada atual", command=self._pausar,
                                   bg=CARD2, fg=TEXT, activebackground="#2A2A27", activeforeground=TEXT,
                                   relief="flat", padx=14, pady=7, font=("Segoe UI", 10, "bold"))
        self.btn_pause.pack(side="left")
        self.btn_resume = tk.Button(foot, text="Retomar (--resume)", command=self._retomar,
                                    bg=ACCENT, fg="#081012", activebackground="#8ED0DC", activeforeground="#081012",
                                    relief="flat", padx=14, pady=7, font=("Segoe UI", 10, "bold"))
        self.btn_resume.pack(side="left", padx=8)
        self.btn_open = tk.Button(foot, text="Abrir pasta do log", command=self._abrir_pasta,
                                  bg=CARD2, fg=TEXT, activebackground="#2A2A27", activeforeground=TEXT,
                                  relief="flat", padx=14, pady=7, font=("Segoe UI", 10, "bold"))
        self.btn_open.pack(side="left")
        self.lbl_footer = tk.Label(foot, text="", bg=BG, fg=MUTED, font=("Consolas", 9))
        self.lbl_footer.pack(side="right")

    # ---------------------------------------------------------------- ações
    def _pausar(self) -> None:
        try:
            self.temp_dir.mkdir(parents=True, exist_ok=True)
            (self.temp_dir / "forge.pause").write_text("pausar após a camada atual\n", encoding="utf-8")
            self.lbl_footer.configure(text="forge.pause criado — pausa graciosa ao fim da camada")
        except Exception as exc:
            self.lbl_footer.configure(text=f"falha ao pausar: {exc}")

    def _retomar(self) -> None:
        try:
            pf = self.temp_dir / "forge.pause"
            if pf.exists():
                pf.unlink()
        except Exception:
            pass
        p = ler_progresso(self.temp_dir)
        vivo = pid_vivo(p.get("pid")) if not p.get("_ausente") else False
        if not vivo and self.resume_script.exists():
            try:
                subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.resume_script)],
                    cwd=str(self.temp_dir), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                )
                self.lbl_footer.configure(text="retomada disparada em processo separado")
            except Exception as exc:
                self.lbl_footer.configure(text=f"falha ao retomar: {exc}")
        else:
            self.lbl_footer.configure(text="pausa removida; forja retomará no próximo ciclo" if vivo
                                      else "script de retomada não encontrado")

    def _abrir_pasta(self) -> None:
        try:
            alvo = self.log_path.parent if self.log_path.exists() else self.temp_dir
            alvo.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(alvo))  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["explorer", str(alvo)])
        except Exception as exc:
            self.lbl_footer.configure(text=f"não foi possível abrir a pasta: {exc}")

    # ---------------------------------------------------------------- update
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

    def _atualizar_uma_vez(self) -> None:
        p = ler_progresso(self.temp_dir)
        if p.get("_ausente") or p.get("_erro"):
            self.lbl_detail.configure(text="Aguardando forge_progress.json..." if p.get("_ausente") else f"Telemetria: {p.get('_erro')}")
            self._render_log()
            return
        status = str(p.get("status") or "STARTING").upper()
        pct = float(p.get("overall_pct") or 0.0)
        sub = float(p.get("sub_pct") or 0.0)
        self.lbl_model.configure(text=str(p.get("model") or "OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED"))
        mode = str(p.get("storage_mode") or "split")
        prof = str(p.get("profile") or "72gib")
        self.lbl_profile.configure(text=f"{prof} · {mode} · C: NVMe Hot + D: SATA Cold/Temp · trava {_fmt(p.get('temp_cap_gb', 48), ' GB', 1)}")
        self.lbl_pct.configure(text=f"{pct:.2f}%")
        try:
            self.pb_main["value"] = max(0.0, min(100.0, pct))
        except Exception:
            pass
        try:
            self.pb_sub["value"] = max(0.0, min(100.0, sub))
        except Exception:
            pass
        ld = p.get("layers_done", 0)
        tl = p.get("total_layers", 93)
        cl = p.get("current_layer")
        self.lbl_layer.configure(text=f"Camada {cl if cl is not None else ld} de {tl} · concluídas: {ld}/{tl}")
        stage = str(p.get("current_stage") or "STARTING")
        self.lbl_stage.configure(text=stage)
        self.lbl_detail.configure(text=str(p.get("stage_detail") or ""))
        extra = ""
        if stage == "COMPRESS" and p.get("expert_total"):
            extra = f" · especialista {p.get('expert_current', 0)}/{p.get('expert_total', 0)}"
        elif stage == "FETCH" and p.get("shard_total"):
            extra = f" · shard {p.get('shard_current', 0)}/{p.get('shard_total', 0)}"
        self.lbl_sub.configure(text=f"etapa {sub:.2f}%{extra}")

        # PID + selo
        pid = p.get("pid")
        vivo = pid_vivo(pid)
        pid_txt = f"PID {pid}" if pid else "PID —"
        if status not in ("COMPLETED", "ERROR") and pid and not vivo:
            pid_txt += " · INATIVO"
        self.lbl_pid.configure(text=pid_txt)
        badge = {
            "STARTING": ("INICIANDO", AMBER), "CANARY": ("CANÁRIO", ACCENT),
            "RUNNING": ("RODANDO" if vivo or not pid else "RODANDO (PID?)", ACCENT),
            "PAUSING": ("PAUSANDO", AMBER), "PAUSED": ("PAUSADO", AMBER),
            "COMPLETED": ("CONCLUÍDO ✓", GREEN), "ERROR": ("ERRO", RED),
        }.get(status, (status, MUTED))
        if status == "RUNNING" and pid and not vivo:
            badge = ("SEM PROCESSO", RED)
        self.badge.configure(text=badge[0], fg=badge[1])

        # cartões
        speed = p.get("download_speed_mb_s") or 0.0
        speed_line = f"{_fmt(speed, ' MB/s', 2)} · {_fmt(float(speed or 0) * 8.0, ' Mbps', 1)}"
        elapsed = formatar_tempo(p.get("elapsed_s"))
        eta = formatar_tempo(p.get("eta_s")) if p.get("eta_s") is not None else "--:--:--"
        v1, v2 = self.card_labels["speed"]
        v1.configure(text=speed_line)
        v2.configure(text=f"decorrido {elapsed}\nETA restante {eta}")
        v1, v2 = self.card_labels["ram"]
        rss = p.get("ram_rss_gib") or 0.0
        peak = p.get("ram_peak_gib") or 0.0
        v1.configure(text=f"{_fmt(rss, ' GiB', 2)} / 8,00 GiB")
        v2.configure(text=f"pico {_fmt(peak, ' GiB', 2)}\nlimite duro 6,0 GiB (teto 8,0)")
        v1, v2 = self.card_labels["ssd"]
        temp_gb = p.get("temp_ssd_gb") or 0.0
        cap = p.get("temp_cap_gb") or 48.0
        v1.configure(text=f"{_fmt(temp_gb, ' GB', 2)} / {_fmt(cap, ' GB', 1)}")
        v2.configure(text=f"uso real em {self.temp_dir}\ntrava rígida {_fmt(cap, ' GB', 1)}")
        v1, v2 = self.card_labels["split"]
        hot_gb = float(p.get("hot_gib") or 0.0)
        cold_gb = float(p.get("cold_gib") or 0.0)
        v1.configure(text=f"Hot {_fmt(hot_gb, ' GiB', 2)}")
        v2.configure(text=f"Cold {_fmt(cold_gb, ' GiB', 2)}\nHot {self.hot_dir or 'C: NVMe'} · Cold {self.cold_dir or 'D: SATA'}")

        # banner de conclusão
        if status == "COMPLETED":
            self.banner.configure(
                text=(f"CONVERSÃO CONCLUÍDA — {pct:.2f}%  ·  tempo total {elapsed}  ·  "
                      f".hot {_fmt(hot_gb, ' GiB', 2)}  ·  .cold {_fmt(cold_gb, ' GiB', 2)}  ·  "
                      f"BLAKE3: {p.get('blake3_status') or 'OK'}"),
                bg=BANNER_GREEN, fg=GREEN)
            if not self._banner_visivel:
                self.banner.pack(fill="x", padx=18, pady=(0, 6), before=self.root.winfo_children()[2])
                self._banner_visivel = True
        elif status == "ERROR":
            self.banner.configure(text=f"ERRO NA FORJA: {p.get('last_error') or 'ver log'}", bg="#3A1518", fg=RED)
            if not self._banner_visivel:
                self.banner.pack(fill="x", padx=18, pady=(0, 6), before=self.root.winfo_children()[2])
                self._banner_visivel = True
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


def smoke_test(temp_dir: Any) -> int:
    p = ler_progresso(temp_dir)
    if p.get("_ausente") or p.get("_erro"):
        print(json.dumps({"ok": False, "smoke_test": True, "erro": p.get("_erro") or "forge_progress.json ausente"}, ensure_ascii=False))
        return 2
    out = {
        "ok": True, "smoke_test": True, "status": p.get("status"), "overall_pct": p.get("overall_pct"),
        "current_layer": p.get("current_layer"), "current_stage": p.get("current_stage"),
        "stage_detail": p.get("stage_detail"), "pid": p.get("pid"), "pid_vivo": pid_vivo(p.get("pid")),
        "ram_rss_gib": p.get("ram_rss_gib"), "temp_ssd_gb": p.get("temp_ssd_gb"),
        "hot_gib": p.get("hot_gib"), "cold_gib": p.get("cold_gib"),
        "elapsed": formatar_tempo(p.get("elapsed_s")),
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Monitor desktop de precisão da forja Axia (tkinter puro)")
    ap.add_argument("--temp-dir", default=r"D:\Axia\temp")
    ap.add_argument("--hot-dir", default=r"C:\Axia\models")
    ap.add_argument("--cold-dir", default=r"D:\Axia\cold")
    ap.add_argument("--log-file", default=None)
    ap.add_argument("--resume-script", default=None)
    ap.add_argument("--interval-ms", type=int, default=1000)
    ap.add_argument("--smoke-test", action="store_true", help="lê a telemetria uma vez e sai (sem abrir janela)")
    args = ap.parse_args(argv)
    if args.smoke_test:
        return smoke_test(args.temp_dir)
    ui = ForgeMonitorUI(args)
    return ui.run()


if __name__ == "__main__":
    raise SystemExit(main())
