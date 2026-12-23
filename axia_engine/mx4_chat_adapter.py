"""Adaptador real de chat para o `MX4Engine` 0-MUL (cartuchos `.axpkg` AXK3).

Expõe a mesma interface de `AriaLLMRuntime` (chat/streaming/cancelamento, wake/sleep,
ram_stats, model_info, stats) para que `LLMBridgeRuntime` possa alternar entre:
  - `llama_gguf`     → llama.cpp CPU (Dolphin 1.5B, ~1,2 GB RAM);
  - `axia_mx4_0mul`  → MX4Engine paginado 256 KiB (kernel C/AVX2 0-MUL, RSS <= 200 MiB).

Tokens são decodificados pelo tokenizer Rust (`tokenizers`) do modelo proxy local.
O streaming é token-a-token real com callback e cancelamento cooperativo.
"""
from __future__ import annotations

import gc
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_STOP_IDS = (151645, 151643)


def _find_tokenizer_json(cartridge: Path) -> Optional[Path]:
    cands: List[Path] = []
    try:
        cands.append(cartridge.parent / "tokenizer.json")
        for d in sorted(cartridge.parent.glob("*")):
            if d.is_dir():
                cands.append(d / "tokenizer.json")
        # repo root a partir do módulo (axia_engine/..)
        root = Path(__file__).resolve().parents[1]
        cands.append(root / ".cache_models" / "Qwen2.5-0.5B-Instruct" / "tokenizer.json")
        for d in sorted((root / ".cache_models").glob("*/tokenizer.json")):
            cands.append(d)
    except Exception:
        pass
    for c in cands:
        try:
            if c.exists():
                return c
        except Exception:
            continue
    return None


class AxiaMX4Runtime:
    """Runtime de chat real sobre `MX4Engine` (0-MUL nos kernels, RSS alvo <= 200 MiB)."""

    def __init__(self, cartridge_path: Any, tokenizer_json: Any = None,
                 cache_budget_mib: int = 24, enable_prefetch: bool = True,
                 idle_timeout_s: float = 60.0, request_timeout_s: float = 120.0,
                 max_context_tokens: int = 2048, **kwargs: Any) -> None:
        self.cartridge_path = Path(str(cartridge_path))
        if not self.cartridge_path.exists():
            raise FileNotFoundError(f"cartucho .axpkg ausente: {self.cartridge_path}")
        tok = Path(str(tokenizer_json)) if tokenizer_json else _find_tokenizer_json(self.cartridge_path)
        self.tokenizer_json = tok
        self.cache_budget_mib = int(cache_budget_mib)
        self.enable_prefetch = bool(enable_prefetch)
        self.idle_timeout_s = float(idle_timeout_s)
        self.request_timeout_s = float(request_timeout_s)
        self.max_context_tokens = int(max_context_tokens)
        self.engine = None
        self._tokenizer = None
        self.load_seconds: Optional[float] = None
        self.calls: List[Dict[str, Any]] = []
        self._peak_rss_mb = 0.0
        self._last_activity = 0.0
        self._closed = False
        self.motor = "axia_mx4_0mul"
        self.device = "cpu-avx2-0mul"
        self._nota_zero_mul = ("0-MUL nos kernels MX4Native (matvec/matmat/row); "
                               "atenção/RMSNorm/RoPE/amostragem em NumPy host, NÃO 0-MUL completo")

    # ---------------------------------------------------------------- estado
    @property
    def is_sleeping(self) -> bool:
        return self.engine is None

    @property
    def is_awake(self) -> bool:
        return self.engine is not None

    def _rss_mb(self) -> float:
        try:
            import psutil
            v = float(psutil.Process().memory_info().rss) / (1024.0 * 1024.0)
            self._peak_rss_mb = max(self._peak_rss_mb, v)
            return v
        except Exception:
            return 0.0

    def wake(self) -> None:
        if self._closed:
            raise RuntimeError("runtime MX4 ja encerrado")
        if self.engine is not None:
            self._last_activity = time.perf_counter()
            return
        from . import mx4_runtime as MR
        t0 = time.perf_counter()
        self.engine = MR.MX4Engine(self.cartridge_path, cache_budget_mib=self.cache_budget_mib,
                                   enable_prefetch=self.enable_prefetch)
        self.load_seconds = float(time.perf_counter() - t0)
        self._last_activity = time.perf_counter()
        self._rss_mb()

    def sleep(self) -> None:
        eng = self.engine
        self.engine = None
        if eng is not None:
            try:
                eng.close()
            except Exception:
                pass
            del eng
            gc.collect()

    def _tok(self):
        if self._tokenizer is None:
            if self.tokenizer_json is None or not Path(self.tokenizer_json).exists():
                raise FileNotFoundError("tokenizer.json do modelo proxy nao encontrado para o MX4Engine")
            from .real_forge_proxy import TokenizerWrapper
            self._tokenizer = TokenizerWrapper(self.tokenizer_json)
        return self._tokenizer

    # ---------------------------------------------------------------- info
    def model_info(self) -> Dict[str, Any]:
        return {
            "arquivo": self.cartridge_path.name,
            "tamanho_gb": round(self.cartridge_path.stat().st_size / 1e9, 4),
            "motor": self.motor,
            "rotulo": "Axia Engine MX4 0-MUL (kernel) · cartucho paginado 256 KiB",
            "cache_budget_mib": self.cache_budget_mib,
            "tokenizer": str(self.tokenizer_json) if self.tokenizer_json else "",
            "nota_honesta": self._nota_zero_mul,
            "max_context_tokens": self.max_context_tokens,
        }

    def ram_stats(self) -> Dict[str, Any]:
        main = self._rss_mb()
        return {
            "main_rss_mb": main,
            "main_peak_wset_mb": self._peak_rss_mb,
            "server_rss_mb": 0.0,
            "server_peak_wset_mb": 0.0,
            "total_rss_mb": main,
            "total_peak_wset_mb": self._peak_rss_mb,
            "sleeping": self.is_sleeping,
            "motor": self.motor,
            "idle_timeout_s": self.idle_timeout_s,
        }

    def stats(self) -> Dict[str, Any]:
        ok = [c for c in self.calls if c.get("ok")]
        comp = sum(int(c.get("completion_tokens", 0)) for c in ok)
        tt = sum(float(c.get("latency_s", 0.0)) for c in ok)
        return {
            "n_calls": len(self.calls), "n_ok": len(ok), "n_errors": len(self.calls) - len(ok),
            "n_timeouts": int(sum(1 for c in self.calls if c.get("timeout"))),
            "total_completion_tokens": int(comp), "total_prompt_tokens": int(sum(c.get("prompt_tokens", 0) for c in ok)),
            "total_latency_s": float(tt), "tokens_per_s_global": float(comp / tt) if tt > 0 else 0.0,
            "load_seconds": self.load_seconds, "sleeping": self.is_sleeping,
            "model": self.model_info(),
        }

    # ---------------------------------------------------------------- prompt
    def _montar_prompt(self, system_prompt: str, user_prompt: str,
                       history: Optional[List[Dict[str, str]]] = None) -> str:
        parts: List[str] = []
        if system_prompt:
            parts.append(f"<|im_start|>system\n{system_prompt}<|im_end|>\n")
        for item in history or []:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "user")
            if role not in ("user", "assistant"):
                continue
            content = str(item.get("content") or "").strip()
            if content:
                parts.append(f"<|im_start|>{role}\n{content}<|im_end|>\n")
        parts.append(f"<|im_start|>user\n{user_prompt}<|im_end|>\n<|im_start|>assistant\n")
        return "".join(parts)

    # ---------------------------------------------------------------- chat
    def chat(self, system_prompt: str, user_prompt: str, max_tokens: int = 420,
             temperature: float = 0.45, top_p: float = 0.9, seed: Optional[int] = None,
             timeout_s: Optional[float] = None, retries: int = 0,
             history: Optional[List[Dict[str, str]]] = None,
             stream_callback=None, cancel_event=None, **kwargs: Any) -> Dict[str, Any]:
        if self._closed:
            raise RuntimeError("runtime MX4 ja encerrado")
        t0 = time.perf_counter()
        try:
            self.wake()
            import numpy as np
            tok = self._tok()
            eng = self.engine
            prompt_text = self._montar_prompt(str(system_prompt or ""), str(user_prompt or ""), history)
            enc = tok.encode(prompt_text)
            ids = [int(x) for x in (enc.ids if hasattr(enc, "ids") else enc)]
            if not ids:
                raise ValueError("prompt tokenizado vazio")
            ctx = int(self.max_context_tokens)
            unlimited = (max_tokens is None) or (int(max_tokens) <= 0)
            mt = max(1, ctx - len(ids) - 1) if unlimited else max(1, int(max_tokens))
            if len(ids) + mt + 1 > ctx:
                # preserva o final do prompt (system inicial pode ser cortado se enorme)
                keep = max(16, ctx - mt - 1)
                ids = ids[-keep:]
                if unlimited:
                    mt = max(1, ctx - len(ids) - 1)
            max_len = len(ids) + mt + 1
            eng._ensure_rope(max_len)
            rng = np.random.default_rng(int(seed if seed is not None else 42))
            caches = eng._new_caches(max_len)
            logits = eng.prefill(ids, caches)
            generated: List[int] = []
            finished_cancelled = False
            finish_reason = "length"
            streamed_parts: List[str] = []
            pos = len(ids) - 1
            self._last_activity = time.perf_counter()
            for step in range(mt):
                if cancel_event is not None and cancel_event.is_set():
                    finished_cancelled = True
                    finish_reason = "cancelled"
                    break
                tokid, _info = eng._sample(logits, float(temperature), float(top_p), rng)
                generated.append(int(tokid))
                piece = tok.decode([int(tokid)], skip_special_tokens=True)
                if piece:
                    streamed_parts.append(piece)
                    if stream_callback is not None:
                        try:
                            keep_going = stream_callback(piece)
                        except Exception:
                            keep_going = False
                        if keep_going is False:
                            finished_cancelled = True
                            finish_reason = "cancelled"
                            break
                if int(tokid) in DEFAULT_STOP_IDS:
                    finish_reason = "stop"
                    break
                if step + 1 >= mt:
                    break
                pos += 1
                logits = eng.forward_token(int(tokid), pos, caches, need_logits=True)
                self._last_activity = time.perf_counter()
            text = tok.decode(generated, skip_special_tokens=True).strip()
            dt = float(time.perf_counter() - t0)
            comp = len(generated)
            rss = self._rss_mb()
            rec = {
                "ok": True, "text": text, "latency_s": dt,
                "prompt_tokens": len(ids), "completion_tokens": comp,
                "total_tokens": len(ids) + comp,
                "tokens_per_s": float(comp / dt) if dt > 0 else 0.0,
                "finish_reason": finish_reason, "truncated_by_limit": finish_reason == "length",
                "cancelled": bool(finished_cancelled),
                "anti_loop_cut": False, "timeout": False, "error": None,
                "motor": self.motor,
                "zero_mul_escopo": "kernels MX4Native; camadas NumPy host não são 0-MUL",
                "rss_pico_mb": round(self._peak_rss_mb, 2), "rss_atual_mb": round(rss, 2),
                "engine_stats": dict(getattr(eng, "stats", {}) or {}),
                "cache": (eng.reader.cache_stats() if hasattr(eng, "reader") else {}),
            }
            self.calls.append({"latency_s": dt, "completion_tokens": comp,
                               "prompt_tokens": len(ids), "tokens_per_s": rec["tokens_per_s"],
                               "finish_reason": finish_reason, "ok": True, "timeout": False,
                               "motor": self.motor})
            return rec
        except Exception as exc:
            dt = float(time.perf_counter() - t0)
            err = f"{type(exc).__name__}: {exc}"
            self.calls.append({"latency_s": dt, "completion_tokens": 0, "prompt_tokens": 0,
                               "tokens_per_s": 0.0, "finish_reason": "error", "ok": False,
                               "timeout": "timeout" in err.lower(), "error": err, "motor": self.motor})
            return {"ok": False, "text": "", "latency_s": dt, "prompt_tokens": 0,
                    "completion_tokens": 0, "total_tokens": 0, "tokens_per_s": 0.0,
                    "finish_reason": "error", "timeout": "timeout" in err.lower(), "error": err,
                    "motor": self.motor}

    def chat_stream(self, system_prompt: str, user_prompt: str, stream_callback=None,
                    cancel_event=None, **kwargs: Any) -> Dict[str, Any]:
        return self.chat(system_prompt, user_prompt, stream_callback=stream_callback,
                         cancel_event=cancel_event, **kwargs)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.sleep()


__all__ = ["AxiaMX4Runtime", "DEFAULT_STOP_IDS"]
