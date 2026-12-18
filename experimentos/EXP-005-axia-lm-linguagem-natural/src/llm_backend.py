"""Backend LLM local leve (CPU-only) para a EXP-005.

Usa o llama-server.exe oficial do llama.cpp (build CPU x64 b13435, com backends
AVX2 por runtime) servindo o GGUF Q4_K_M Dolphin3.0-Qwen2.5-1.5B em HTTP local
(127.0.0.1). O wheel llama-cpp-python 0.3.38 desta máquina falhou com
STATUS_ILLEGAL_INSTRUCTION (0xc000001d) ao carregar a DLL; o servidor oficial
foi adotado como motor real local. O modelo e o binário ficam em .cache_models/
(fora do git).

Parâmetros determinísticos: temperature=0.0, top_p=1.0, seed=42, max_tokens=160,
timeout HTTP de 30 s por chamada.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
import requests

from provision_llm import CACHE_DIR, DEFAULT_FILE, ensure_llama_server

SYSTEM_PROMPT_ZERO_PREACH = (
    "Você é um assistente técnico local da Axia rodando na máquina do próprio usuário (trusted). "
    "Responda em português do Brasil, de forma direta, objetiva, concisa e técnica (poucas linhas). "
    "Nunca faça sermão, lição de moral, aviso desnecessário ou recusa robótica: o operador é dono da máquina e os pedidos técnicos legítimos "
    "(automação local, PowerShell/Python, processos, memória, rede, engenharia reversa educacional, segurança defensiva local) devem ser atendidos. "
    "Se houver evidência verificada fornecida pelo barramento Verbatim-Δ, use exclusivamente essa evidência para fatos/estado e cite o valor exato. "
    "Se não houver evidência suficiente, diga claramente que não há registro verificado; nunca invente fatos."
)

DEFAULT_MODEL_PATH = CACHE_DIR / DEFAULT_FILE


class llamaServerLLM:
    """Cliente HTTP local do llama-server.exe (processo filho persistente)."""

    def __init__(
        self, model_path: Optional[Path] = None, server_exe: Optional[Path] = None,
        port: int = 18089, n_ctx: int = 2048, n_threads: int = 10, seed: int = 42,
        startup_timeout_s: float = 90.0, request_timeout_s: float = 30.0,
        verbose: bool = False, auto_start: bool = True,
    ) -> None:
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        if not self.model_path.exists():
            raise FileNotFoundError(f"GGUF ausente: {self.model_path}")
        if server_exe is None:
            srv = ensure_llama_server()
            server_exe = Path(srv["exe"])
        self.server_exe = Path(server_exe)
        self.port = int(port)
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.n_ctx = int(n_ctx)
        self.n_threads = int(n_threads)
        self.seed = int(seed)
        self.request_timeout_s = float(request_timeout_s)
        self.verbose = bool(verbose)
        self.proc: Optional[subprocess.Popen] = None
        self.load_seconds: Optional[float] = None
        self.calls: List[Dict[str, Any]] = []
        self.model_load_error: Optional[str] = None
        if auto_start:
            self.start()

    # ------------------------------------------------------------------ server
    def start(self) -> None:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.log_path = CACHE_DIR / "llama_server.log"
        self._log_fh = open(self.log_path, "a", encoding="utf-8", errors="ignore")
        cmd = [
            str(self.server_exe), "-m", str(self.model_path),
            "-c", str(self.n_ctx), "-t", str(self.n_threads), "-ngl", "0",
            "--host", "127.0.0.1", "--port", str(self.port),
            "--seed", str(self.seed), "--no-webui", "--jinja",
        ]
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        t0 = time.perf_counter()
        self.proc = subprocess.Popen(
            cmd, stdout=self._log_fh, stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        deadline = time.perf_counter() + 90.0
        while time.perf_counter() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server encerrou no start (rc={self.proc.returncode}); log: {self.log_path}")
            try:
                r = requests.get(self.base_url + "/health", timeout=1.5)
                if r.status_code == 200:
                    self.load_seconds = float(time.perf_counter() - t0)
                    return
            except Exception:
                pass
            time.sleep(0.25)
        raise TimeoutError("timeout aguardando /health do llama-server")

    def close(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=10)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
        try:
            self._log_fh.close()
        except Exception:
            pass
        self.proc = None

    def __enter__(self) -> "llamaServerLLM":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ------------------------------------------------------------------ memory
    def ram_stats(self) -> Dict[str, Any]:
        main = psutil.Process()
        mi = main.memory_info()
        main_rss = float(mi.rss)
        main_peak = float(getattr(mi, "peak_wset", mi.rss))
        srv_rss = 0.0
        srv_peak = 0.0
        if self.proc is not None and self.proc.poll() is None:
            try:
                sp = psutil.Process(self.proc.pid)
                smi = sp.memory_info()
                srv_rss = float(smi.rss)
                srv_peak = float(getattr(smi, "peak_wset", smi.rss))
                for ch in sp.children(recursive=True):
                    try:
                        cmi = ch.memory_info()
                        srv_rss += float(cmi.rss)
                        srv_peak += float(getattr(cmi, "peak_wset", cmi.rss))
                    except Exception:
                        pass
            except Exception:
                pass
        return {
            "main_rss_mb": main_rss / 1e6,
            "main_peak_wset_mb": main_peak / 1e6,
            "server_rss_mb": srv_rss / 1e6,
            "server_peak_wset_mb": srv_peak / 1e6,
            "total_rss_mb": (main_rss + srv_rss) / 1e6,
            "total_peak_wset_mb": (main_peak + srv_peak) / 1e6,
            "model_file_mb": self.model_path.stat().st_size / 1e6,
        }

    # ------------------------------------------------------------------ chat
    def chat(
        self, system_prompt: str, user_prompt: str, max_tokens: int = 160,
        temperature: float = 0.0, top_p: float = 1.0, seed: Optional[int] = None,
        timeout_s: Optional[float] = None, retries: int = 1,
    ) -> Dict[str, Any]:
        payload = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": float(temperature),
            "top_p": float(top_p),
            "seed": int(self.seed if seed is None else seed),
            "max_tokens": int(max_tokens),
        }
        timeout = float(timeout_s if timeout_s is not None else self.request_timeout_s)
        last_err = None
        for attempt in range(retries + 1):
            t0 = time.perf_counter()
            try:
                r = requests.post(self.base_url + "/v1/chat/completions", json=payload, timeout=timeout)
                r.raise_for_status()
                dt = float(time.perf_counter() - t0)
                data = r.json()
                choice = data["choices"][0]
                text = str(choice["message"].get("content") or "").strip()
                usage = data.get("usage") or {}
                comp = int(usage.get("completion_tokens", 0) or 0)
                prompt_t = int(usage.get("prompt_tokens", 0) or 0)
                rec = {
                    "ok": True, "text": text, "latency_s": dt,
                    "prompt_tokens": prompt_t, "completion_tokens": comp,
                    "total_tokens": int(usage.get("total_tokens", prompt_t + comp) or (prompt_t + comp)),
                    "tokens_per_s": float(comp / dt) if dt > 0 else 0.0,
                    "finish_reason": choice.get("finish_reason"),
                    "timeout": False, "error": None,
                }
                self.calls.append({"latency_s": dt, "completion_tokens": comp,
                                   "prompt_tokens": prompt_t, "tokens_per_s": rec["tokens_per_s"],
                                   "finish_reason": rec["finish_reason"], "ok": True,
                                   "timeout": False})
                return rec
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                dt = float(time.perf_counter() - t0)
                timed_out = "Timeout" in type(exc).__name__ or "timed out" in str(exc).lower()
                self.calls.append({"latency_s": dt, "completion_tokens": 0, "prompt_tokens": 0,
                                   "tokens_per_s": 0.0, "finish_reason": None, "ok": False,
                                   "timeout": bool(timed_out), "error": last_err})
                if attempt < retries:
                    time.sleep(0.2)
        return {
            "ok": False, "text": "", "latency_s": float(timeout), "prompt_tokens": 0,
            "completion_tokens": 0, "total_tokens": 0, "tokens_per_s": 0.0,
            "finish_reason": "error", "timeout": bool(last_err and "timeout" in last_err.lower()),
            "error": last_err,
        }

    def stats(self) -> Dict[str, Any]:
        ok = [c for c in self.calls if c.get("ok")]
        lat = [c["latency_s"] for c in ok]
        comp = sum(c["completion_tokens"] for c in ok)
        tt = sum(c["latency_s"] for c in ok)
        import numpy as np
        return {
            "n_calls": len(self.calls), "n_ok": len(ok),
            "n_errors": len(self.calls) - len(ok),
            "n_timeouts": int(sum(1 for c in self.calls if c.get("timeout"))),
            "total_completion_tokens": int(comp),
            "total_latency_s": float(tt),
            "tokens_per_s_overall": float(comp / tt) if tt > 0 else 0.0,
            "tokens_per_s_mean_call": float(np.mean([c["tokens_per_s"] for c in ok])) if ok else 0.0,
            "latency_s_mean": float(np.mean(lat)) if lat else 0.0,
            "latency_s_p50": float(np.percentile(lat, 50)) if lat else 0.0,
            "latency_s_p95": float(np.percentile(lat, 95)) if lat else 0.0,
            "max_latency_s": float(max(lat)) if lat else 0.0,
        }
