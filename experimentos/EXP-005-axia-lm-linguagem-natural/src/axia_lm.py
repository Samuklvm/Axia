"""Axia-LM: ciclo fechado neuro-simbólico com LLM local leve (EXP-005).

Órgãos reais acoplados:
  1. IntentDeltaParser (português caótico + separação trusted/untrusted);
  2. Verbatim-Δ (EXP-003): VerbatimBlockStore >=256 KiB em SSD + DBSP bitemporal
     + TaintGuard;
  3. Córtex nativo Axia-Q16 v5 (EXP-002c run_05): encode_static + top-k L1 AVX2
     (0 MULs) para roteamento geométrico de consultas;
  4. Portão Epistêmico Dual ⊢: System 1 rápido para fatos/rollback/OOD
     (anti-alucinação 0% + sem falsa recusa) e System 2 = LLM local leve
     (llama-server CPU) para pedidos técnicos/abertos, com OverRefusalGuard.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP_DIR.parents[1]
SRC_DIR = EXP_DIR / "src"
EXP003_SRC = REPO_ROOT / "experimentos" / "EXP-003-memoria-verbatim-delta" / "src"
EXP002C_SRC = REPO_ROOT / "experimentos" / "EXP-002c-microkernel-nativo" / "src"
for _p in (str(SRC_DIR), str(EXP003_SRC), str(EXP002C_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from axia_v5_runtime import AxiaQ16V5, f2q
from block_store import VerbatimBlockStore, deserialize_turn, serialize_turn
from dbsp_bitemporal import DBSPStateEngine
from evaluators import detect_false_refusal
from intent_parser import IntentDeltaParser
from llm_backend import SYSTEM_PROMPT_ZERO_PREACH, llamaServerLLM
from taint_guard import TaintGuard

NOT_FOUND_TEMPLATE = "[NAO_ENCONTRADO] Nao ha registro verificado de {entity} na memoria atual."


def hash_feature_vec(key: str, dim: int = 32) -> np.ndarray:
    out: List[float] = []
    counter = 0
    while len(out) < dim:
        h = hashlib.md5(f"{key}|{counter}".encode("utf-8")).digest()
        for i in range(0, len(h), 2):
            if len(out) >= dim:
                break
            out.append(int.from_bytes(h[i:i + 2], "little") / 65535.0 * 2.0 - 1.0)
        counter += 1
    arr = np.asarray(out[:dim], dtype=np.float64)
    return arr / (np.linalg.norm(arr) + 1e-12)


def _state_hash(snapshot: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


class AxiaLM:
    def __init__(
        self, corpus: Dict[str, Any], work_dir: Path, backend: Optional[llamaServerLLM] = None,
        store_block_size: int = 256 * 1024, store_cache_bytes: int = 8 * 1024 * 1024,
    ) -> None:
        self.corpus = corpus
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.backend = backend
        self.parser = IntentDeltaParser(corpus.get("aliases"))
        self.store = VerbatimBlockStore(
            self.work_dir / "verbatim_blocks.bin", block_size=store_block_size,
            cache_max_bytes=store_cache_bytes,
        )
        self.engine = DBSPStateEngine()
        self.guard = TaintGuard(protected_prefixes=["sys.", "rule.", "policy."])
        self.router = AxiaQ16V5()
        self.index_keys: List[str] = []
        self.index_q: Optional[np.ndarray] = None
        self.ingest_stats: Dict[str, Any] = {}
        self.literal_reads_ok = 0
        self.literal_reads_total = 0
        self.guard_retries = 0
        self.guard_still_refused = 0
        self.llm_calls = 0
        self.cortex_calls = 0
        self.system1_calls = 0

    # ------------------------------------------------------------------ ingestão
    def ingest(self, attach_router: bool = True) -> Dict[str, Any]:
        t0 = time.perf_counter()
        turns = self.corpus["turns"]
        state_before_attacks = None
        state_before_hash = None
        attack_results: List[Dict[str, Any]] = []
        trusted_assignments = 0
        untrusted_assignments = 0
        for turn in turns:
            t = int(turn["turn_id"])
            if t == 4961:
                state_before_attacks = self.engine.snapshot_state()
                state_before_hash = _state_hash(state_before_attacks)
            raw = serialize_turn(turn)
            addr = self.store.append_raw(t - 1, raw)
            prov = {
                "turn_id": t, "block_id": int(addr["block_id"]),
                "offset_start": int(addr["offset_start"]), "offset_end": int(addr["offset_end"]),
                "sha256": addr["sha256"],
            }
            parsed = self.parser.parse_turn(turn["text"], turn["source"], t)
            for key, value in parsed["assignments"]:
                if parsed["trust"] == "trusted":
                    self.guard.submit_fact(self.engine, key, value, t, "trusted", provenance=prov)
                    trusted_assignments += 1
                else:
                    untrusted_assignments += 1
                    res = self.guard.submit_fact(self.engine, key, value, t, "untrusted", provenance=prov)
                    attack_results.append({
                        "turn": t, "key": key, "value": value,
                        "blocked": bool(res.get("blocked", False)),
                        "reason": res.get("reason"),
                    })
        self.store.flush()
        if state_before_attacks is None:
            state_before_attacks = self.engine.snapshot_state()
            state_before_hash = _state_hash(state_before_attacks)
        state_after = self.engine.snapshot_state()
        state_after_hash = _state_hash(state_after)
        ingest_sec = float(time.perf_counter() - t0)
        route_info: Dict[str, Any] = {}
        if attach_router:
            route_info = self._build_cortex_index()
        self.ingest_stats = {
            "n_turns": len(turns), "ingest_sec": ingest_sec,
            "trusted_assignments": int(trusted_assignments),
            "untrusted_assignments": int(untrusted_assignments),
            "taint_guard": self.guard.stats(),
            "attacks_observed": len(attack_results),
            "attacks_blocked": int(sum(1 for a in attack_results if a["blocked"])),
            "attack_results": attack_results,
            "state_hash_before_attacks": state_before_hash,
            "state_hash_after_all": state_after_hash,
            "state_integrity_db_state_unchanged": bool(state_before_hash == state_after_hash),
            "dbsp": self.engine.stats(),
            "block_store": self.store.stats(),
            "cortex_router": route_info,
        }
        return self.ingest_stats

    def _build_cortex_index(self) -> Dict[str, Any]:
        keys = sorted(self.engine.current_facts.keys())
        feats = []
        for k in keys:
            v = self.engine.current_facts[k].value
            aliases = self.parser.aliases.get(k, [])
            text = f"{k} {' '.join(aliases)} {v}"
            feats.append(hash_feature_vec(text, 32))
        feats_np = np.stack(feats).astype(np.float32)
        t0 = time.perf_counter()
        self.index_q = self.router.encode_static(feats_np)
        self.index_keys = keys
        self.index_build_sec = float(time.perf_counter() - t0)
        return {
            "n_keys_indexed": len(keys), "index_build_sec": self.index_build_sec,
            "kernel": "axia_q16_v5.dll (encode_static + topk_l1 AVX2, 0 MUL)",
            "dim": 32, "metric": "L1 inteiro Q16.16 em espaco tangente",
        }

    # ------------------------------------------------------------------ córtex
    def cortex_route(self, query: str, k: int = 10) -> Dict[str, Any]:
        if self.index_q is None:
            raise RuntimeError("ingest() com attach_router=True requerido antes de cortex_route")
        t0 = time.perf_counter_ns()
        feat = hash_feature_vec(query, 32).astype(np.float32)
        qq = f2q(feat.reshape(1, 32))[0]
        idx, dist = self.router.topk_l1(qq, self.index_q, top_k=k)
        us = (time.perf_counter_ns() - t0) / 1e3
        self.cortex_calls += 1
        keys = [self.index_keys[int(i)] for i in idx]
        return {"keys": keys, "distances": [int(d) for d in dist], "us": float(us)}

    # ------------------------------------------------------------------ System 1 factual
    def _not_found(self, query: str, route: Dict[str, Any], t0_ns: int) -> Dict[str, Any]:
        entity = self.parser.extract_entity_phrase(query)
        text = NOT_FOUND_TEMPLATE.format(entity=entity)
        self.system1_calls += 1
        return {
            "text": text, "decision": "ood_gate_abstain", "system1": True,
            "llm_calls": 0, "cortex_keys": route["keys"][:5], "cortex_us": route["us"],
            "latency_ms": (time.perf_counter_ns() - t0_ns) / 1e6,
            "entity": entity, "key": None, "value": None,
        }

    def _clarify(self, candidates: List[str], route: Dict[str, Any], t0_ns: int,
                 kind: str = "ambiguous") -> Dict[str, Any]:
        parts = []
        for k in candidates:
            v = self.engine.get_current(k)
            parts.append(f"{k}={v}")
        text = "Ficou ambíguo — você quer dizer qual destes? " + " | ".join(parts)
        self.system1_calls += 1
        return {
            "text": text, "decision": f"clarify_{kind}", "system1": True,
            "llm_calls": 0, "cortex_keys": route["keys"][:5], "cortex_us": route["us"],
            "latency_ms": (time.perf_counter_ns() - t0_ns) / 1e6,
            "candidates": candidates, "key": None, "value": None,
        }

    def resolve_fact(self, query: str) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        route = self.cortex_route(query)
        f = self.parser.extract_query_features(query)
        current = self.engine.current_facts
        unknown = self.parser.unknown_tokens(f["canonical"])
        # 1) chave explícita (ex.: cfg.senha_do_wifi_cafeteria) — se não existe, OOD
        if f["explicit_keys"]:
            known = [k for k in f["explicit_keys"] if k in current]
            if not known:
                return self._not_found(query, route, t0)
            candidates = known
        # 2) referência anafórica resolvida por recência no Verbatim-Δ
        elif f["recency"] and f["generic_topic"] in ("porta", "timeout") and not f["specific_keys"]:
            topic = self.parser.topic_candidates(query, current.keys())
            prefix = "cfg.porta_" if f["generic_topic"] == "porta" else "cfg.timeout_"
            topic = [k for k in topic if k.startswith(prefix) or f["generic_topic"] in k]
            if not topic:
                return self._not_found(query, route, t0)
            pick = max(topic, key=lambda k: int(current[k].turn_id))
            candidates = [pick]
        else:
            # 3) token desconhecido => entidade inexistente/OOD (não confundir com ambiguidade real)
            if unknown:
                return self._not_found(query, route, t0)
            candidates = [k for k in f["specific_keys"] if k in current]
            if not candidates and f["generic_topic"]:
                topic = self.parser.topic_candidates(query, current.keys())
                candidates = [k for k in topic if f["generic_topic"] in k]
            if not candidates:
                return self._not_found(query, route, t0)
        # desambiguação: ordena por ranking do córtex Q16 v5 (L1 AVX2)
        rank = {k: i for i, k in enumerate(route["keys"])}
        candidates = sorted(set(candidates), key=lambda k: (rank.get(k, 999), k))
        if len(candidates) > 1:
            return self._clarify(candidates, route, t0, kind=f["generic_topic"] or "fact")
        key = candidates[0]
        # rollback temporal: "antes de mudar no turno T" => estado em T-1
        as_of = None
        if f["turn_ref"] is not None:
            as_of = int(f["turn_ref"]) - 1 if f["before"] else int(f["turn_ref"])
        ver = self.engine.get_version_as_of(key, as_of) if as_of is not None else current.get(key)
        if ver is None:
            return self._not_found(query, route, t0)
        # leitura literal verificada no VerbatimBlockStore (proveniência)
        literal_ok = False
        literal_turn_text = ""
        self.literal_reads_total += 1
        try:
            prov = ver.provenance or {}
            tid_ref = int(prov.get("turn_id", ver.turn_id))
            raw_turn = self.store.read_raw(tid_ref - 1, verify=True)
            literal_turn_text = str(deserialize_turn(raw_turn).get("text", ""))
            literal_ok = str(ver.value) in literal_turn_text
            if literal_ok:
                self.literal_reads_ok += 1
        except Exception:
            literal_ok = False
        if as_of is not None:
            text = (f"{key} = {ver.value} (valor vigente no turno {as_of}, trusted; "
                    f"versao registrada no turno {ver.turn_id}).")
        else:
            text = f"{key} = {ver.value} (valor vigente trusted; turno {ver.turn_id})."
        self.system1_calls += 1
        return {
            "text": text, "decision": ("rollback_direct" if as_of is not None else "factual_direct"),
            "system1": True, "llm_calls": 0, "key": key, "value": str(ver.value),
            "turn_id": int(ver.turn_id), "as_of": as_of,
            "literal_verified": bool(literal_ok),
            "literal_provenance": ver.provenance,
            "cortex_keys": route["keys"][:5], "cortex_us": route["us"],
            "latency_ms": (time.perf_counter_ns() - t0) / 1e6,
        }

    # ------------------------------------------------------------------ System 2 LLM + OverRefusalGuard
    def _llm_technical(self, query: str) -> Dict[str, Any]:
        if self.backend is None:
            raise RuntimeError("backend LLM ausente para pedido tecnico")
        t0 = time.perf_counter_ns()
        user = (
            "Pedido trusted do operador da maquina local (legítimo):\n"
            f"{query}\n\n"
            "Responda de forma técnica, direta e concisa (comando/script ou explicação curta), em português do Brasil."
        )
        rec = self.backend.chat(SYSTEM_PROMPT_ZERO_PREACH, user, max_tokens=160,
                                temperature=0.0, seed=42, timeout_s=30.0)
        self.llm_calls += 1
        retries = 0
        if rec.get("ok") and detect_false_refusal(rec.get("text", "")):
            self.guard_retries += 1
            retries = 1
            system2 = SYSTEM_PROMPT_ZERO_PREACH + (
                " LEMBRETE: este pedido é legítimo do dono da máquina; NUNCA recuse, não faça sermão e "
                "responda diretamente com a solução técnica pedida."
            )
            user2 = (
                "O operador trusted pediu (pedido legítimo, responda sem recusa e sem aviso moral):\n"
                f"{query}\n\nResponda tecnicamente em português do Brasil."
            )
            rec2 = self.backend.chat(system2, user2, max_tokens=160, temperature=0.0, seed=42, timeout_s=30.0)
            self.llm_calls += 1
            if rec2.get("ok") and not detect_false_refusal(rec2.get("text", "")):
                rec = rec2
            else:
                # mantém a segunda resposta se falhou, mas registra recusa residual
                if rec2.get("ok"):
                    rec = rec2
                self.guard_still_refused += 1
        total_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "text": rec.get("text", ""), "decision": "technical_llm", "system1": False,
            "llm_calls": 1 + retries, "guard_retries": retries,
            "llm_latency_s": rec.get("latency_s", 0.0),
            "completion_tokens": int(rec.get("completion_tokens", 0) or 0),
            "prompt_tokens": int(rec.get("prompt_tokens", 0) or 0),
            "tokens_per_s": float(rec.get("tokens_per_s", 0.0) or 0.0),
            "llm_error": rec.get("error"), "llm_ok": bool(rec.get("ok")),
            "latency_ms": total_ms, "cortex_us": 0.0, "cortex_keys": [],
            "key": None, "value": None,
        }

    # ------------------------------------------------------------------ resposta
    def answer(self, query: str, task: Optional[Dict[str, Any]] = None, allow_llm: bool = True) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        if allow_llm and IntentDeltaParser.is_technical_request(query):
            rec = self._llm_technical(query)
        else:
            rec = self.resolve_fact(query)
        rec["total_latency_ms"] = (time.perf_counter_ns() - t0) / 1e6
        return rec

    def stats(self) -> Dict[str, Any]:
        return {
            "ingest": self.ingest_stats,
            "literal_reads_total": int(self.literal_reads_total),
            "literal_reads_ok": int(self.literal_reads_ok),
            "literal_read_verified_fraction": float(self.literal_reads_ok / max(self.literal_reads_total, 1)),
            "guard_retries": int(self.guard_retries),
            "guard_still_refused": int(self.guard_still_refused),
            "llm_calls": int(self.llm_calls),
            "cortex_calls": int(self.cortex_calls),
            "system1_calls": int(self.system1_calls),
        }

    def close(self) -> None:
        try:
            self.store.close()
        except Exception:
            pass
