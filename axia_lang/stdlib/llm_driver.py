"""Runtime LLM da Aria: llama-server com perfil de RAM reduzida + Modo Soneca.

Perfil padrão (seguro para 16 GB / Ryzen 5 5600GT):
  --parallel 1            um único slot de KV cache (sem multiplicação)
  --cache-type-k q8_0     KV cache quantizado em 8 bits
  --cache-type-v q8_0
  --flash-attn on         exigido pelo KV quantizado (fallback automático)
  --ctx-size 2048
  --threads 6             NUNCA acima de 6 threads
  --batch-size 256 --ubatch-size 128

O processo do llama-server NÃO nasce junto com o objeto: o System 1
(Verbatim-Δ + DBSP + Q16 v6) funciona com o LLM dormindo (< 200 MB). O
servidor acorda sob demanda (`wake`) e volta a dormir após `idle_timeout_s`
(padrão 180 s) ou por `sleep()` manual.

O SHA-256 do GGUF é sempre calculado em streaming (chunks de 1 MiB), sem
carregar o arquivo na RAM do Python.
"""

from __future__ import annotations

import atexit
import hashlib
import os
import re
import socket
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
import requests

REPO_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = REPO_ROOT / ".cache_models"
DEFAULT_MODEL = CACHE_DIR / "Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf"
DEFAULT_SERVER = CACHE_DIR / "llama_cpp_bin" / "llama-server.exe"
MAX_THREADS = 6

# Amostragem anti-loop (llama-server /v1/chat/completions)
DEFAULT_REPEAT_PENALTY = 1.18
DEFAULT_REPEAT_LAST_N = 128
DEFAULT_FREQUENCY_PENALTY = 0.25
DEFAULT_PRESENCE_PENALTY = 0.15
DEFAULT_TEMPERATURE = 0.45
DEFAULT_TOP_P = 0.90
DEFAULT_MAX_TOKENS = 420

# Perfis de reasoner suportados (o compacto e o default; o inteligente e plugavel
# se o .gguf existir em .cache_models/, sem download obrigatorio).
MODEL_PROFILES = {
    "compacto": {
        "rotulo": "Compacto (1.5B · ~1,2 GB)",
        "modelo": "Dolphin3.0-Qwen2.5-1.5B-Q4_K_M.gguf",
        "tamanho_gb": 1.2,
    },
    "inteligente": {
        "rotulo": "Inteligente (3B/4B Q4 · ~2,3–2,8 GB)",
        "modelo": "Qwen2.5-3B-Instruct-Q4_K_M.gguf",
        "tamanho_gb": 2.5,
    },
}
SMART_MODEL_DOWNLOAD_CMD = (
    'python -c "from huggingface_hub import hf_hub_download; '
    "hf_hub_download(repo_id='Qwen/Qwen2.5-3B-Instruct-GGUF', "
    "filename='qwen2.5-3b-instruct-q4_k_m.gguf', local_dir='.cache_models')"
    '"'
)

_FLAG_CACHE: Dict[str, set] = {}
_SHA_CACHE: Dict[str, str] = {}


def sha256_file_stream(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """SHA-256 em streaming; nunca lê o arquivo inteiro para a RAM."""
    p = Path(path)
    key = f"{p.resolve()}|{p.stat().st_size}|{p.stat().st_mtime_ns}"
    if key in _SHA_CACHE:
        return _SHA_CACHE[key]
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(int(chunk_size)), b""):
            h.update(chunk)
    digest = h.hexdigest()
    _SHA_CACHE[key] = digest
    return digest


def _list_cached_gguf(cache_dir: Path | None = None) -> List[Path]:
    d = Path(cache_dir) if cache_dir else CACHE_DIR
    try:
        return sorted(p for p in d.glob("*.gguf") if p.is_file())
    except Exception:
        return []


def find_intelligent_model(cache_dir: Path | None = None) -> Path | None:
    """Localiza um GGUF 3B/4B Q4 já presente em .cache_models/ (sem baixar nada)."""
    files = _list_cached_gguf(cache_dir)
    ranked: List[Path] = []
    for p in files:
        name = p.name.lower()
        if not name.endswith(".gguf"):
            continue
        if "1.5b" in name or "dolphin" in name or "embed" in name:
            continue
        if ("qwen" in name and ("3b" in name or "4b" in name)) or (
            ("3b" in name or "4b" in name) and "q4" in name and "instruct" in name
        ):
            ranked.append(p)
    if not ranked:
        return None
    # prefere 3B instruct q4_k_m; depois maior arquivo (mais capacidade)
    ranked.sort(key=lambda p: (0 if ("qwen3" in p.name.lower() or "qwen2.5" in p.name.lower()) else 1,
                               -p.stat().st_size))
    return ranked[0]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _find_server_exe() -> Path:
    if DEFAULT_SERVER.exists():
        return DEFAULT_SERVER
    try:
        from provision_llm import ensure_llama_server  # type: ignore
        info = ensure_llama_server()
        exe = Path(info["exe"])
        if exe.exists():
            return exe
    except Exception:
        pass
    found = sorted(CACHE_DIR.rglob("llama-server.exe"))
    if found:
        return found[0]
    raise FileNotFoundError(
        "llama-server.exe ausente em .cache_models/llama_cpp_bin; "
        "rode provision_llm.ensure_llama_server() ou coloque o binário no cache."
    )


def _supported_flags(server_exe: Path) -> set:
    key = str(server_exe)
    if key in _FLAG_CACHE:
        return _FLAG_CACHE[key]
    flags: set = set()
    try:
        cflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        out = subprocess.run(
            [str(server_exe), "--help"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=20, creationflags=cflags,
        ).stdout
        for token in ("--cache-type-k", "--cache-type-v", "--flash-attn",
                      "--parallel", "--batch-size", "--ubatch-size", "--ctx-size",
                      "--cache-ram", "--no-warmup", "--no-cache-idle-slots",
                      "--no-repack", "--repack"):
            if token in out:
                flags.add(token.lstrip("-"))
    except Exception:
        pass
    _FLAG_CACHE[key] = flags
    return flags


def _norm_loop_token(tok: str) -> str:
    return re.sub(r"^[^\w]+|[^\w]+$", "", str(tok or "").lower(), flags=re.UNICODE)


def _cortar_loop_repeticao(texto: str) -> str:
    """Guarda anti-loop determinístico pós-geração.

    Detecta n-gramas (1..4 tokens) repetidos consecutivamente >= 4 vezes
    (ex.: "aprender, aprender, aprender, aprender...") e corta no último
    período coerente antes da repetição; sem período anterior, conserva a
    primeira ocorrência do padrão e fecha a frase.
    """
    original = str(texto or "")
    if not original.strip():
        return original
    norm = re.sub(r"\s+", " ", original).strip()
    raw_tokens = norm.split(" ")
    ntoks = [_norm_loop_token(tok) for tok in raw_tokens]
    n_tokens = len(raw_tokens)
    found_i = -1
    found_n = 0
    for i in range(n_tokens):
        for n in range(1, 5):
            if i + 4 * n > n_tokens:
                break
            pat = ntoks[i:i + n]
            if any(not x for x in pat):
                continue
            ok = True
            for k in range(1, 4):
                if ntoks[i + k * n:i + (k + 1) * n] != pat:
                    ok = False
                    break
            if ok:
                found_i, found_n = i, n
                break
        if found_i >= 0:
            break
    if found_i < 0:
        return original
    # posição em caracteres do início do bloco repetido no texto normalizado
    pos = sum(len(raw_tokens[j]) + 1 for j in range(found_i))
    prefix = norm[:pos].rstrip()
    # corta no último período coerente antes da repetição
    last_end = -1
    for m in re.finditer(r"[.!?…]", prefix):
        last_end = m.end()
    if last_end >= 12:
        return prefix[:last_end].rstrip()
    # sem período anterior: mantém apenas a primeira ocorrência do padrão
    first_block = " ".join(raw_tokens[found_i:found_i + found_n]).strip()
    base = ((prefix + " " + first_block) if prefix else first_block).strip()
    base = re.sub(r"[,\s;:–—-]+$", "", base).rstrip()
    if base and base[-1] not in ".!?…":
        base += "."
    return base or original


def _aparar_corte_incompleto(texto: str) -> str:
    """Se a geracao bateu no limite de tokens, fecha no ultimo fim de frase.

    Evita mostrar resposta cortada no meio da palavra/frase no chat.
    """
    t = str(texto or "").rstrip()
    if not t:
        return t
    if t[-1] in ".!?…\"')]}":
        return t
    corte = max(t.rfind("."), t.rfind("!"), t.rfind("?"), t.rfind("…"))
    if corte >= max(12, len(t) // 3):
        return t[: corte + 1].rstrip()
    esp = t.rfind(" ")
    if esp >= 12:
        return t[:esp].rstrip() + "…"
    return t


class AriaLLMRuntime:
    """Cliente llama-server com Modo Soneca (Lazy System 2)."""

    def __init__(
        self,
        model_path: Optional[str | Path] = None,
        server_exe: Optional[str | Path] = None,
        port: Optional[int] = None,
        ctx_size: int = 2048,
        threads: int = MAX_THREADS,
        batch_size: int = 256,
        ubatch_size: int = 128,
        kv_type: str = "q8_0",
        flash_attn: str = "on",
        seed: int = 42,
        request_timeout_s: float = 30.0,
        startup_timeout_s: float = 90.0,
        idle_timeout_s: float = 180.0,
        auto_start: bool = False,
        verbose: bool = False,
        cache_ram_mb: int = 64,
        no_cache_idle_slots: bool = True,
        no_warmup: bool = True,
        no_repack: bool = True,
        extra_args: Optional[List[str]] = None,
    ) -> None:
        self.model_path = Path(model_path) if model_path else DEFAULT_MODEL
        if not self.model_path.exists():
            raise FileNotFoundError(f"GGUF ausente: {self.model_path}")
        self.server_exe = Path(server_exe) if server_exe else _find_server_exe()
        self.port = int(port) if port else free_port()
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.ctx_size = max(512, int(ctx_size))
        self.threads = min(MAX_THREADS, max(1, int(threads)))
        self.batch_size = max(32, int(batch_size))
        self.ubatch_size = max(16, min(int(ubatch_size), self.batch_size))
        self.kv_type = str(kv_type)
        self.flash_attn = str(flash_attn)
        self.seed = int(seed)
        self.request_timeout_s = float(request_timeout_s)
        self.startup_timeout_s = float(startup_timeout_s)
        self.idle_timeout_s = float(idle_timeout_s)
        self.verbose = bool(verbose)
        self.cache_ram_mb = max(0, int(cache_ram_mb))
        self.no_cache_idle_slots = bool(no_cache_idle_slots)
        self.no_warmup = bool(no_warmup)
        self.no_repack = bool(no_repack)
        self.extra_args = list(extra_args or [])

        self.proc: Optional[subprocess.Popen] = None
        self.load_seconds: Optional[float] = None
        self.fallback_reason: Optional[str] = None
        self.model_sha256: Optional[str] = None
        self.calls: List[Dict[str, Any]] = []
        self._log_fh: Optional[Any] = None
        self._lock = threading.RLock()
        self._idle_stop = threading.Event()
        self._idle_thread: Optional[threading.Thread] = None
        self._last_activity = 0.0
        self._peak_server_rss = 0.0
        self._sleeping = True
        self._closed = False
        self._log_path = CACHE_DIR / "aria_llama_server.log"
        self._sha_streamed = False

        # SHA-256 em streaming (não carrega o GGUF na RAM).
        self.model_sha256 = sha256_file_stream(self.model_path)
        self._sha_streamed = True

        atexit.register(self.close)
        if auto_start:
            self.wake()

    # ------------------------------------------------------------------ estado
    @property
    def is_sleeping(self) -> bool:
        return self.proc is None or self.proc.poll() is not None

    @property
    def is_awake(self) -> bool:
        return not self.is_sleeping

    def model_info(self) -> Dict[str, Any]:
        return {
            "arquivo": self.model_path.name,
            "tamanho_gb": round(self.model_path.stat().st_size / 1e9, 4),
            "sha256": self.model_sha256,
            "sha256_stream_chunk_mb": 1,
            "server_exe": str(self.server_exe),
            "ctx_size": self.ctx_size,
            "threads": self.threads,
            "parallel": 1,
            "kv_type": self.kv_type,
            "flash_attn": self.flash_attn,
            "batch_size": self.batch_size,
            "ubatch_size": self.ubatch_size,
        }

    # ------------------------------------------------------------------ processo
    def _build_cmd(self, fallback: bool = False) -> List[str]:
        flags = _supported_flags(self.server_exe)
        cmd = [
            str(self.server_exe), "-m", str(self.model_path),
            "-c", str(self.ctx_size), "-t", str(self.threads), "-ngl", "0",
            "--host", "127.0.0.1", "--port", str(self.port),
            "--seed", str(self.seed), "--no-webui", "--jinja",
            "-b", str(self.batch_size), "-ub", str(self.ubatch_size),
        ]
        if "parallel" in flags:
            cmd += ["-np", "1"]
        # O cache de prompts do llama-server tem teto padrão de 8 GiB; limitar
        # evita que ele cresça e domine o RSS do processo.
        if "cache-ram" in flags:
            cmd += ["-cram", str(self.cache_ram_mb)]
        if self.no_cache_idle_slots and "no-cache-idle-slots" in flags:
            cmd += ["--no-cache-idle-slots"]
        if self.no_warmup and "no-warmup" in flags:
            cmd += ["--no-warmup"]
        # Repack Q4_K aloca uma copia extra (~600 MB neste modelo); desligar
        # mantem a RAM baixa ao custo de inferencia um pouco mais lenta.
        if self.no_repack and "no-repack" in flags:
            cmd += ["--no-repack"]
        if not fallback:
            if "cache-type-k" in flags and "cache-type-v" in flags:
                cmd += ["-ctk", self.kv_type, "-ctv", self.kv_type]
            if "flash-attn" in flags:
                cmd += ["-fa", self.flash_attn]
        cmd += self.extra_args
        return cmd

    def _start_once(self, fallback: bool = False) -> None:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._log_fh = open(self._log_path, "a", encoding="utf-8", errors="ignore")
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        t0 = time.perf_counter()
        self.proc = subprocess.Popen(
            self._build_cmd(fallback=fallback),
            stdout=self._log_fh, stderr=subprocess.STDOUT,
            creationflags=creationflags,
        )
        deadline = time.perf_counter() + self.startup_timeout_s
        while time.perf_counter() < deadline:
            if self.proc.poll() is not None:
                rc = self.proc.returncode
                raise RuntimeError(
                    f"llama-server encerrou no start (rc={rc}); log: {self._log_path}"
                )
            try:
                r = requests.get(self.base_url + "/health", timeout=1.5)
                if r.status_code == 200:
                    self.load_seconds = float(time.perf_counter() - t0)
                    self._sleeping = False
                    self._last_activity = time.perf_counter()
                    return
            except Exception:
                pass
            time.sleep(0.15)
        raise TimeoutError("timeout aguardando /health do llama-server")

    def wake(self) -> None:
        """Acorda o servidor sob demanda (idempotente)."""
        with self._lock:
            if self._closed:
                raise RuntimeError("runtime ja encerrado")
            if self.is_awake:
                self._last_activity = time.perf_counter()
                return
            self.fallback_reason = None
            try:
                self._start_once(fallback=False)
            except Exception as exc:
                # Fallback automático: sem KV quantizado / sem flash-attn.
                self._terminate_proc()
                self.fallback_reason = f"{type(exc).__name__}: {exc}"
                self._start_once(fallback=True)
            self._ensure_idle_thread()
            self._last_activity = time.perf_counter()

    def _terminate_proc(self) -> None:
        proc = self.proc
        self.proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=10)
            except Exception:
                try:
                    proc.kill()
                    proc.wait(timeout=5)
                except Exception:
                    pass
        if self._log_fh is not None:
            try:
                self._log_fh.close()
            except Exception:
                pass
            self._log_fh = None
        self._sleeping = True

    def sleep(self) -> None:
        """Descarrega o llama-server e libera toda a RAM do LLM."""
        with self._lock:
            self._capture_peak()
            self._terminate_proc()

    def _capture_peak(self) -> None:
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            sp = psutil.Process(proc.pid)
            rss = float(sp.memory_info().rss)
            self._peak_server_rss = max(self._peak_server_rss, rss)
        except Exception:
            pass

    # ------------------------------------------------------------------ idle
    def _ensure_idle_thread(self) -> None:
        if self._idle_thread is not None and self._idle_thread.is_alive():
            return
        self._idle_stop.clear()
        self._idle_thread = threading.Thread(
            target=self._idle_loop, name="aria-llm-idle", daemon=True
        )
        self._idle_thread.start()

    def _idle_loop(self) -> None:
        while not self._idle_stop.is_set():
            if self.idle_timeout_s > 0 and self.is_awake:
                if (time.perf_counter() - self._last_activity) >= self.idle_timeout_s:
                    try:
                        self.sleep()
                    except Exception:
                        pass
            self._idle_stop.wait(1.0)

    # ------------------------------------------------------------------ memória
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
                self._peak_server_rss = max(self._peak_server_rss, srv_rss)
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
            "server_peak_wset_mb": max(srv_peak / 1e6, self._peak_server_rss / 1e6),
            "total_rss_mb": (main_rss + srv_rss) / 1e6,
            "total_peak_wset_mb": (main_peak + max(srv_peak, self._peak_server_rss)) / 1e6,
            "model_file_mb": self.model_path.stat().st_size / 1e6,
            "sleeping": self.is_sleeping,
            "idle_timeout_s": self.idle_timeout_s,
        }

    # ------------------------------------------------------------------ inferência
    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = DEFAULT_TEMPERATURE,
        top_p: float = DEFAULT_TOP_P,
        seed: Optional[int] = None,
        timeout_s: Optional[float] = None,
        retries: int = 1,
        history: Optional[List[Dict[str, str]]] = None,
        repeat_penalty: float = DEFAULT_REPEAT_PENALTY,
        repeat_last_n: int = DEFAULT_REPEAT_LAST_N,
        frequency_penalty: float = DEFAULT_FREQUENCY_PENALTY,
        presence_penalty: float = DEFAULT_PRESENCE_PENALTY,
    ) -> Dict[str, Any]:
        if self._closed:
            raise RuntimeError("runtime ja encerrado")
        self.wake()
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        try:
            from ..runtime import _historico_para_mensagens, _sanitizar_conteudo_historico
            hist_itens = _historico_para_mensagens(history) if history else []
        except Exception:
            hist_itens = [h for h in (history or []) if isinstance(h, dict)]
            _sanitizar_conteudo_historico = None  # type: ignore[assignment]
        for item in hist_itens:
            if isinstance(item, dict) and item.get("role") in ("system", "user", "assistant"):
                content = str(item.get("content") or "")
                if _sanitizar_conteudo_historico is not None:
                    content = _sanitizar_conteudo_historico(content)
                if content.strip():
                    messages.append({"role": str(item["role"]), "content": content})
        messages.append({"role": "user", "content": user_prompt})
        # v0.6.4: Segredo<T> nunca entra no prompt do modelo neural
        try:
            from axia_connectors.secret_vault import validar_sem_segredo
            for _m in messages:
                validar_sem_segredo(_m.get("content", ""), f"prompt.{_m.get('role')}")
        except ImportError:
            pass
        payload: Dict[str, Any] = {
            "messages": messages,
            "temperature": float(temperature),
            "top_p": float(top_p),
            "seed": int(self.seed if seed is None else seed),
            "repeat_penalty": float(repeat_penalty),
            "repeat_last_n": int(repeat_last_n),
            "frequency_penalty": float(frequency_penalty),
            "presence_penalty": float(presence_penalty),
        }
        if max_tokens is not None and int(max_tokens) > 0:
            payload["max_tokens"] = int(max_tokens)
        timeout = float(timeout_s if timeout_s is not None else self.request_timeout_s)
        last_err = None
        for attempt in range(retries + 1):
            t0 = time.perf_counter()
            try:
                r = requests.post(
                    self.base_url + "/v1/chat/completions",
                    json=payload, timeout=timeout,
                )
                r.raise_for_status()
                dt = float(time.perf_counter() - t0)
                data = r.json()
                choice = data["choices"][0]
                text = str(choice["message"].get("content") or "").strip()
                finish = choice.get("finish_reason")
                sem_loop = _cortar_loop_repeticao(text)
                anti_loop_cut = sem_loop != text
                text = sem_loop
                truncated = bool(anti_loop_cut)
                if finish == "length":
                    aparado = _aparar_corte_incompleto(text)
                    truncated = truncated or (aparado != text)
                    text = aparado
                usage = data.get("usage") or {}
                comp = int(usage.get("completion_tokens", 0) or 0)
                prompt_t = int(usage.get("prompt_tokens", 0) or 0)
                rec = {
                    "ok": True, "text": text, "latency_s": dt,
                    "prompt_tokens": prompt_t, "completion_tokens": comp,
                    "total_tokens": int(usage.get("total_tokens", prompt_t + comp) or (prompt_t + comp)),
                    "tokens_per_s": float(comp / dt) if dt > 0 else 0.0,
                    "finish_reason": finish, "truncated_by_limit": truncated,
                    "anti_loop_cut": anti_loop_cut,
                    "timeout": False, "error": None,
                }
                self.calls.append({
                    "latency_s": dt, "completion_tokens": comp,
                    "prompt_tokens": prompt_t, "tokens_per_s": rec["tokens_per_s"],
                    "finish_reason": rec["finish_reason"], "ok": True,
                    "timeout": False,
                })
                self._last_activity = time.perf_counter()
                return rec
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                dt = float(time.perf_counter() - t0)
                timed_out = "Timeout" in type(exc).__name__ or "timed out" in str(exc).lower()
                self.calls.append({
                    "latency_s": dt, "completion_tokens": 0, "prompt_tokens": 0,
                    "tokens_per_s": 0.0, "finish_reason": None, "ok": False,
                    "timeout": bool(timed_out), "error": last_err,
                })
                if attempt < retries:
                    time.sleep(0.2)
        return {
            "ok": False, "text": "", "latency_s": float(timeout), "prompt_tokens": 0,
            "completion_tokens": 0, "total_tokens": 0, "tokens_per_s": 0.0,
            "finish_reason": "error",
            "timeout": bool(last_err and "timeout" in last_err.lower()),
            "error": last_err,
        }

    def chat_stream(
        self,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = DEFAULT_TEMPERATURE,
        top_p: float = DEFAULT_TOP_P,
        seed: Optional[int] = None,
        timeout_s: Optional[float] = None,
        retries: int = 1,
        history: Optional[List[Dict[str, str]]] = None,
        repeat_penalty: float = DEFAULT_REPEAT_PENALTY,
        repeat_last_n: int = DEFAULT_REPEAT_LAST_N,
        frequency_penalty: float = DEFAULT_FREQUENCY_PENALTY,
        presence_penalty: float = DEFAULT_PRESENCE_PENALTY,
        stream_callback: Optional[Any] = None,
        cancel_event: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Streaming token-a-token real via `stream: true` do llama-server (SSE OpenAI).

        `stream_callback(piece)` é chamado a cada delta; retornar False cancela.
        `cancel_event` (threading.Event) interrompe a leitura e fecha a resposta HTTP.
        """
        if self._closed:
            raise RuntimeError("runtime ja encerrado")
        self.wake()
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        try:
            from ..runtime import _historico_para_mensagens, _sanitizar_conteudo_historico
            hist_itens = _historico_para_mensagens(history) if history else []
        except Exception:
            hist_itens = [h for h in (history or []) if isinstance(h, dict)]
            _sanitizar_conteudo_historico = None  # type: ignore[assignment]
        for item in hist_itens:
            if isinstance(item, dict) and item.get("role") in ("system", "user", "assistant"):
                content = str(item.get("content") or "")
                if _sanitizar_conteudo_historico is not None:
                    content = _sanitizar_conteudo_historico(content)
                if content.strip():
                    messages.append({"role": str(item["role"]), "content": content})
        messages.append({"role": "user", "content": user_prompt})
        try:
            from axia_connectors.secret_vault import validar_sem_segredo
            for _m in messages:
                validar_sem_segredo(_m.get("content", ""), f"prompt.{_m.get('role')}")
        except ImportError:
            pass
        payload: Dict[str, Any] = {
            "messages": messages,
            "temperature": float(temperature), "top_p": float(top_p),
            "seed": int(self.seed if seed is None else seed),
            "repeat_penalty": float(repeat_penalty), "repeat_last_n": int(repeat_last_n),
            "frequency_penalty": float(frequency_penalty), "presence_penalty": float(presence_penalty),
            "stream": True, "stream_options": {"include_usage": True},
        }
        if max_tokens is not None and int(max_tokens) > 0:
            payload["max_tokens"] = int(max_tokens)
        timeout = float(timeout_s if timeout_s is not None else self.request_timeout_s)
        last_err = None
        for attempt in range(retries + 1):
            t0 = time.perf_counter()
            pieces: List[str] = []
            finish = None
            usage: Dict[str, Any] = {}
            cancelled = False
            try:
                with requests.post(self.base_url + "/v1/chat/completions", json=payload,
                                   timeout=(10.0, timeout), stream=True) as r:
                    if r.status_code >= 400:
                        raise RuntimeError(f"HTTP {r.status_code}: {(r.text or '')[:200]}")
                    for raw_line in r.iter_lines(decode_unicode=False):
                        if cancel_event is not None and cancel_event.is_set():
                            cancelled = True
                            break
                        if not raw_line:
                            continue
                        line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, (bytes, bytearray)) else str(raw_line)
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except Exception:
                            continue
                        if obj.get("usage"):
                            usage = obj.get("usage") or {}
                        choices = obj.get("choices") or []
                        if not choices:
                            continue
                        ch0 = choices[0] or {}
                        delta = ch0.get("delta") or {}
                        piece = delta.get("content")
                        if piece:
                            pieces.append(str(piece))
                            if stream_callback is not None:
                                try:
                                    keep = stream_callback(str(piece))
                                except Exception:
                                    keep = False
                                if keep is False:
                                    cancelled = True
                                    break
                        if ch0.get("finish_reason"):
                            finish = ch0.get("finish_reason")
                dt = float(time.perf_counter() - t0)
                raw_text = "".join(pieces)
                text = raw_text
                anti_loop_cut = False
                truncated = False
                if not cancelled:
                    sem_loop = _cortar_loop_repeticao(text)
                    anti_loop_cut = sem_loop != text
                    text = sem_loop
                    truncated = bool(anti_loop_cut)
                    if finish == "length":
                        aparado = _aparar_corte_incompleto(text)
                        truncated = truncated or (aparado != text)
                        text = aparado
                comp = int(usage.get("completion_tokens", len(pieces)) or len(pieces))
                prompt_t = int(usage.get("prompt_tokens", 0) or 0)
                rec = {
                    "ok": True, "text": text, "texto_stream_bruto": raw_text, "latency_s": dt,
                    "prompt_tokens": prompt_t, "completion_tokens": comp,
                    "total_tokens": int(usage.get("total_tokens", prompt_t + comp) or (prompt_t + comp)),
                    "tokens_per_s": float(comp / dt) if dt > 0 else 0.0,
                    "finish_reason": ("cancelled" if cancelled else (finish or "stop")),
                    "truncated_by_limit": bool(truncated), "anti_loop_cut": bool(anti_loop_cut),
                    "cancelled": bool(cancelled), "streamed": True, "timeout": False, "error": None,
                }
                self.calls.append({
                    "latency_s": dt, "completion_tokens": comp, "prompt_tokens": prompt_t,
                    "tokens_per_s": rec["tokens_per_s"], "finish_reason": rec["finish_reason"],
                    "ok": True, "timeout": False, "streamed": True, "cancelled": bool(cancelled),
                })
                self._last_activity = time.perf_counter()
                return rec
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                dt = float(time.perf_counter() - t0)
                timed_out = "Timeout" in type(exc).__name__ or "timed out" in str(exc).lower()
                if pieces and stream_callback is not None:
                    # já houve streaming parcial: não reenvia para não duplicar tokens
                    raw_text = "".join(pieces)
                    rec = {"ok": True, "text": raw_text, "texto_stream_bruto": raw_text, "latency_s": dt,
                           "prompt_tokens": 0, "completion_tokens": len(pieces),
                           "total_tokens": len(pieces), "tokens_per_s": 0.0,
                           "finish_reason": "error_partial", "truncated_by_limit": False,
                           "anti_loop_cut": False, "cancelled": False, "streamed": True,
                           "timeout": bool(timed_out), "error": last_err}
                    self.calls.append({"latency_s": dt, "completion_tokens": len(pieces), "prompt_tokens": 0,
                                       "tokens_per_s": 0.0, "finish_reason": "error_partial", "ok": False,
                                       "timeout": bool(timed_out), "error": last_err, "streamed": True})
                    return rec
                self.calls.append({"latency_s": dt, "completion_tokens": 0, "prompt_tokens": 0,
                                   "tokens_per_s": 0.0, "finish_reason": None, "ok": False,
                                   "timeout": bool(timed_out), "error": last_err})
                if attempt < retries:
                    time.sleep(0.2)
        return {"ok": False, "text": "", "latency_s": float(timeout), "prompt_tokens": 0,
                "completion_tokens": 0, "total_tokens": 0, "tokens_per_s": 0.0,
                "finish_reason": "error", "timeout": bool(last_err and "timeout" in last_err.lower()),
                "error": last_err, "streamed": True}

    def stats(self) -> Dict[str, Any]:
        ok = [c for c in self.calls if c.get("ok")]
        lat = [c["latency_s"] for c in ok]
        comp = sum(c["completion_tokens"] for c in ok)
        tt = sum(c["latency_s"] for c in ok)
        lat_sorted = sorted(lat)
        p50 = lat_sorted[len(lat_sorted) // 2] if lat_sorted else 0.0
        return {
            "n_calls": len(self.calls),
            "n_ok": len(ok),
            "n_errors": len(self.calls) - len(ok),
            "n_timeouts": int(sum(1 for c in self.calls if c.get("timeout"))),
            "total_completion_tokens": int(comp),
            "total_prompt_tokens": int(sum(c["prompt_tokens"] for c in ok)),
            "total_latency_s": float(tt),
            "tokens_per_s_global": float(comp / tt) if tt > 0 else 0.0,
            "latency_p50_s": float(p50),
            "load_seconds": self.load_seconds,
            "fallback_reason": self.fallback_reason,
            "sleeping": self.is_sleeping,
            "model": self.model_info(),
        }

    # ------------------------------------------------------------------ ciclo
    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._idle_stop.set()
        thread = self._idle_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=3.0)
        self._idle_thread = None
        self.sleep()

    def __enter__(self) -> "AriaLLMRuntime":
        self.wake()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


__all__ = [
    "AriaLLMRuntime", "DEFAULT_MODEL", "DEFAULT_SERVER", "MAX_THREADS",
    "DEFAULT_REPEAT_PENALTY", "DEFAULT_REPEAT_LAST_N", "DEFAULT_FREQUENCY_PENALTY",
    "DEFAULT_PRESENCE_PENALTY", "DEFAULT_TEMPERATURE", "DEFAULT_TOP_P", "DEFAULT_MAX_TOKENS",
    "MODEL_PROFILES", "SMART_MODEL_DOWNLOAD_CMD", "find_intelligent_model",
    "_aparar_corte_incompleto", "_cortar_loop_repeticao", "free_port", "sha256_file_stream",
]
