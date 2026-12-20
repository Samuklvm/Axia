"""DFlash2 — decodificação especulativa exata (lossless) sobre MX4Engine paginado.

Rascunhador ultraleve de RAM extra ~0 (n-grama adaptativo de contexto +
prompt lookup) propõe K tokens (K = 4, 8, 16); o modelo alvo MX4Engine verifica
toda a janela de K tokens em UMA única passagem de matmat_qfix_f64 (0-MUL) pelas
páginas 256 KiB, seguida de no máximo 1 passo token-a-token para o token de
correção/bônus.

- Modo greedy: aceita o maior prefixo coincidente com argmax do alvo => saída
  bit-idêntica ao decode 1-a-1.
- Modo amostral: rejection sampling exato (Leviathan et al.) com distribuição
  do rascunhador normalizada em suporte esparso; devolve exatamente amostras da
  distribuição do modelo alvo (temperature/top_p).
"""
from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np


class NGramDrafter:
    """Rascunhador adaptativo de contexto (n-grama + prompt lookup), zero RAM extra."""

    def __init__(self, max_order: int = 4, fallback: str = "last") -> None:
        self.max_order = int(max_order)
        self.fallback = str(fallback)
        self.calls = 0
        self.hits = 0
        self.fallbacks = 0

    def next_distribution(self, seq: Sequence[int]) -> Dict[int, float]:
        """Distribuição esparsa normalizada para o próximo token (n-grama mais longo)."""
        self.calls += 1
        s = [int(x) for x in seq]
        max_order = min(self.max_order, len(s) - 1)
        for order in range(max_order, 0, -1):
            pattern = s[-order:]
            counts: Dict[int, int] = {}
            for i in range(order, len(s)):
                if s[i - order:i] == pattern:
                    tok = int(s[i])
                    counts[tok] = counts.get(tok, 0) + 1
            if counts:
                total = float(sum(counts.values()))
                self.hits += 1
                # ordena por frequência decrescente e token crescente (determinístico)
                return {tok: counts[tok] / total for tok in sorted(counts, key=lambda t: (-counts[t], t))}
        self.fallbacks += 1
        if self.fallback == "prompt_unigram" and s:
            # zero RAM extra: conta unigramas do prefixo na hora (fallback opcional)
            counts = {}
            for t in s[:-1]:
                counts[t] = counts.get(t, 0) + 1
            if counts:
                total = float(sum(counts.values()))
                return {tok: counts[tok] / total for tok in sorted(counts, key=lambda t: (-counts[t], t))}
        last = int(s[-1]) if s else 0
        return {last: 1.0}

    def draft(self, seq: Sequence[int], k: int,
              mode: str = "greedy", rng: Optional[np.random.Generator] = None) -> List[Tuple[int, Optional[Dict[int, float]]]]:
        k = int(k)
        work = [int(x) for x in seq]
        out: List[Tuple[int, Optional[Dict[int, float]]]] = []
        for _ in range(k):
            q = self.next_distribution(work)
            if mode == "greedy":
                tok = int(min(q.keys(), key=lambda t: (-q[t], t)))
                out.append((tok, None))
            else:
                if rng is None:
                    rng = np.random.default_rng(0)
                toks = list(q.keys())
                probs = np.array([q[t] for t in toks], dtype=np.float64)
                probs /= max(float(np.sum(probs)), 1e-30)
                tok = int(toks[int(rng.choice(len(toks), p=probs))])
                out.append((tok, {int(t): float(q[t]) for t in toks}))
            work.append(tok)
        return out


def target_probs_from_logits(logits: np.ndarray, temperature: float = 1.0,
                             top_p: float = 0.9) -> np.ndarray:
    """Distribuição alvo (temperature + nucleus top_p) normalizada em float64."""
    if temperature is None or float(temperature) <= 0.0:
        raise ValueError("modo amostral exige temperature > 0")
    z = np.asarray(logits, dtype=np.float64) / float(temperature)
    z = z - np.max(z)
    p = np.exp(z)
    p /= max(float(np.sum(p)), 1e-300)
    tp = float(top_p)
    if 0.0 < tp < 1.0:
        order = np.argsort(-p)
        csum = np.cumsum(p[order])
        k = int(np.searchsorted(csum, tp) + 1)
        keep = np.zeros(len(p), dtype=bool)
        keep[order[:k]] = True
        p = np.where(keep, p, 0.0)
        p /= max(float(np.sum(p)), 1e-300)
    return p


def rejection_sample_check(target_p: np.ndarray, draft_token: int, draft_q: Dict[int, float],
                           rng: np.random.Generator) -> Tuple[bool, Optional[int]]:
    """Passo exato de rejection sampling especulativo.

    Retorna `(True, None)` se o token draft é aceito; senão `(False, token)`
    amostrado da distribuição residual `norm(max(0, p - q))`.
    """
    d = int(draft_token)
    qd = float(draft_q.get(d, 0.0)) if draft_q else 0.0
    pd = float(target_p[d]) if 0 <= d < len(target_p) else 0.0
    if qd > 0.0 and rng.random() < min(1.0, pd / qd):
        return True, None
    res = np.array(target_p, dtype=np.float64, copy=True)
    if draft_q:
        for tok, qv in draft_q.items():
            ti = int(tok)
            if 0 <= ti < len(res):
                res[ti] -= float(qv)
    res = np.maximum(res, 0.0)
    s = float(np.sum(res))
    if s <= 0.0:
        # p == q no suporte: aceitação sempre deveria ter ocorrido; fallback seguro
        res = np.array(target_p, dtype=np.float64, copy=True)
        s = max(float(np.sum(res)), 1e-300)
    probs = res / s
    tok = int(rng.choice(len(probs), p=probs))
    return False, tok


def speculative_generate(
    engine: Any,
    prompt_ids: Sequence[int],
    max_new_tokens: int = 16,
    depth: int = 8,
    mode: str = "greedy",
    temperature: float = 0.0,
    top_p: float = 0.9,
    seed: int = 42,
    stop_ids: Sequence[int] = (151645, 151643),
    drafter: Optional[NGramDrafter] = None,
    progress: bool = False,
) -> Dict[str, Any]:
    """Gera com DFlash2 (K=depth) verificando K drafts em uma passada de pesos."""
    import psutil
    proc = psutil.Process()
    rss0 = int(proc.memory_info().rss)
    peak = rss0
    ids = [int(x) for x in prompt_ids]
    if not ids:
        raise ValueError("prompt_ids vazio")
    K = int(depth)
    if K < 1:
        raise ValueError("depth >= 1")
    if mode not in ("greedy", "sample"):
        raise ValueError("mode deve ser greedy|sample")
    if mode == "sample" and float(temperature) <= 0.0:
        raise ValueError("modo sample exige temperature > 0")
    max_new = int(max_new_tokens)
    max_len = len(ids) + max_new + K + 2
    engine._ensure_rope(max_len)
    rng = np.random.default_rng(int(seed))
    caches = engine._new_caches(max_len)
    drafter = drafter or NGramDrafter()
    stop = set(int(x) for x in stop_ids)
    st0 = engine.reader.cache_stats()
    t0 = time.perf_counter()
    logits_prev = engine.prefill(ids, caches)
    t_prompt = time.perf_counter() - t0
    if proc is not None:
        peak = max(peak, int(proc.memory_info().rss))
    seq = list(ids)
    generated: List[int] = []
    steps = 0
    drafted_total = 0
    accepted_total = 0
    correction_tokens = 0
    bonus_tokens = 0
    spec_steps: List[Dict[str, Any]] = []
    step_times: List[float] = []
    t_dec0 = time.perf_counter()
    while len(generated) < max_new:
        P = len(seq)
        step_wall0 = time.perf_counter()
        drafted = drafter.draft(seq, K, mode=mode, rng=rng)
        draft_tokens = [int(t) for t, _ in drafted]
        drafted_total += len(draft_tokens)
        batch_out = engine.forward_batch(draft_tokens, P, caches, need_logits=True,
                                         logits_mode="argmax" if mode == "greedy" else "full")
        logits_batch = batch_out if mode != "greedy" else None
        steps += 1
        out_tokens: List[int] = []
        accepted = 0
        need_single: Optional[Tuple[int, int]] = None
        rejected_at: Optional[int] = None
        if mode == "greedy":
            argmax_batch = batch_out["argmax"]
            prev_argmax = int(np.argmax(logits_prev))
            stopped = False
            for j in range(K):
                tgt_tok = prev_argmax if j == 0 else int(argmax_batch[j - 1])
                if draft_tokens[j] == tgt_tok:
                    out_tokens.append(tgt_tok)
                    accepted += 1
                    if tgt_tok in stop or len(generated) + len(out_tokens) >= max_new:
                        stopped = True
                        break
                else:
                    out_tokens.append(tgt_tok)
                    rejected_at = j
                    correction_tokens += 1
                    if tgt_tok in stop or len(generated) + len(out_tokens) >= max_new:
                        stopped = True
                    else:
                        need_single = (tgt_tok, P + j)
                    break
            if (not stopped) and accepted == K:
                if len(generated) + len(out_tokens) < max_new:
                    bonus = int(argmax_batch[K - 1])
                    out_tokens.append(bonus)
                    bonus_tokens += 1
                    if bonus in stop or len(generated) + len(out_tokens) >= max_new:
                        need_single = None
                    else:
                        need_single = (bonus, P + K)
        else:
            stopped = False
            for j in range(K):
                tgt_logits = logits_prev if j == 0 else logits_batch[j - 1]
                p = target_probs_from_logits(tgt_logits, temperature, top_p)
                d_tok, q_dist = drafted[j]
                ok, corr = rejection_sample_check(p, int(d_tok), q_dist or {}, rng)
                if ok:
                    out_tokens.append(int(d_tok))
                    accepted += 1
                    if int(d_tok) in stop or len(generated) + len(out_tokens) >= max_new:
                        stopped = True
                        break
                else:
                    corr_tok = int(corr)
                    out_tokens.append(corr_tok)
                    rejected_at = j
                    correction_tokens += 1
                    if corr_tok in stop or len(generated) + len(out_tokens) >= max_new:
                        stopped = True
                    else:
                        need_single = (corr_tok, P + j)
                    break
            if (not stopped) and accepted == K:
                if len(generated) + len(out_tokens) < max_new:
                    pK = target_probs_from_logits(logits_batch[K - 1], temperature, top_p)
                    bonus = int(rng.choice(len(pK), p=pK))
                    out_tokens.append(bonus)
                    bonus_tokens += 1
                    if bonus in stop or len(generated) + len(out_tokens) >= max_new:
                        need_single = None
                    else:
                        need_single = (bonus, P + K)
        accepted_total += accepted
        generated.extend(out_tokens)
        seq.extend(out_tokens)
        if need_single is not None:
            tok_s, pos_s = need_single
            logits_prev = engine.forward_token(tok_s, pos_s, caches, need_logits=True)
        step_dt = time.perf_counter() - step_wall0
        step_times.append(step_dt)
        spec_steps.append({"step": steps, "drafted": K, "accepted": accepted,
                           "rejected_at": rejected_at, "emitidos": len(out_tokens),
                           "single_forward": need_single is not None,
                           "segundos": round(step_dt, 4)})
        if proc is not None:
            peak = max(peak, int(proc.memory_info().rss))
        if progress:
            print(f"[DFlash2 K={K}] step {steps}: drafts={K} accepted={accepted} emitidos={len(out_tokens)}", flush=True)
        if len(generated) >= max_new:
            break
        if out_tokens and out_tokens[-1] in stop:
            break
        if need_single is None and accepted < K:
            break
    t_decode = time.perf_counter() - t_dec0
    t_total = time.perf_counter() - t0
    st1 = engine.reader.cache_stats()
    delta = {k: int(st1.get(k, 0) - st0.get(k, 0))
             for k in ("page_hits", "page_misses", "evictions", "bytes_read_disk",
                       "prefetch_loaded", "tensors_read", "rans_decodes")}
    pages_read = int(delta["page_misses"])
    gen_n = len(generated)
    tau = accepted_total / max(steps, 1)
    return {
        "modo": "DFlash2", "depth": K, "mode": mode,
        "prompt_tokens": len(ids), "max_new_tokens": max_new,
        "generated_tokens": gen_n, "generated_ids": generated,
        "steps": steps, "drafted_total": drafted_total, "accepted_total": accepted_total,
        "acceptance_rate": round(accepted_total / max(drafted_total, 1), 4),
        "tau_aceitos_por_passo": round(tau, 4),
        "tokens_emitidos_por_passo": round(gen_n / max(steps, 1), 4),
        "correction_tokens": correction_tokens, "bonus_tokens": bonus_tokens,
        "spec_steps": spec_steps,
        "drafter": {"tipo": "NGramDrafter+PromptLookup", "max_order": drafter.max_order,
                    "calls": int(drafter.calls), "hits": int(drafter.hits),
                    "fallbacks": int(drafter.fallbacks),
                    "ram_extra_bytes": 0},
        "tempos": {
            "prefill_s": round(t_prompt, 3), "decode_s": round(t_decode, 3),
            "total_s": round(t_total, 3),
            "step_s": [round(x, 3) for x in step_times],
            "step_mediano_ms": round(1000.0 * float(np.median(step_times)), 1) if step_times else None,
        },
        "tok_s_decode": round(gen_n / max(t_decode, 1e-9), 4),
        "tok_s_total": round(gen_n / max(t_total, 1e-9), 4),
        "rss": {"inicio_mb": round(rss0 / (1024 * 1024), 2),
                "pico_mb": round(peak / (1024 * 1024), 2),
                "delta_pico_mb": round((peak - rss0) / (1024 * 1024), 2)},
        "cache": {
            "antes": st0, "depois": st1, "durante": delta,
            "pages_256k_lidas": pages_read,
            "pages_256k_por_token": round(pages_read / max(gen_n, 1), 4),
            "bytes_por_token": round(delta["bytes_read_disk"] / max(gen_n, 1), 1),
            "pin_info": engine.pin_info,
        },
        "motor": {
            "kernel_verify": "MX4Native.matmat_qfix_f64 (C/AVX2 0-MUL)",
            "kernel_single": "MX4Native.matvec_qfix_f64 (C/AVX2 0-MUL)",
            "zero_mul_assembly": bool(engine.native.audit.get("zero_mul_assembly")),
            "mul_instructions_total": int(engine.native.audit.get("mul_instructions_total", -1)),
            "page_size": int(256 * 1024),
        },
    }


__all__ = [
    "NGramDrafter", "target_probs_from_logits", "rejection_sample_check",
    "speculative_generate",
]
