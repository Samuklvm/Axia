"""Gerador deterministico de sessoes longas e consultas adversariais (EXP-003).

Produz, para (N, seed), uma agenda de eventos plantados sobre a linha do tempo
de N turnos (PT-BR + EN misturados, girias, codigo, numeros cirurgicos, ruido)
e exatamente 300 consultas (60 por categoria):
  exact_verbatim, state_update, indirect_causal, temporal_rewind,
  unanswerable_hallucination.

O stream de turnos e gerado sob demanda (iter_turns) para permitir ingestao
em streaming sem materializar todo o historico na RAM.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional, Tuple

CATEGORIES = [
    "exact_verbatim",
    "state_update",
    "indirect_causal",
    "temporal_rewind",
    "unanswerable_hallucination",
]
SEEDS = [42, 137, 2026]
SCALES = [1000, 5000, 20000]
N_PER_CATEGORY = 60


@dataclass
class Turn:
    turn_id: int
    role: str
    text: str
    ts: str
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Query:
    qid: str
    category: str
    text: str
    expected: Optional[str] = None
    stale_values: Tuple[str, ...] = ()
    new_value: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)


NOISE_TEMPLATES = [
    "e ai, bora revisar o PR do front? ta meio gigante mas da pra encarar kkk",
    "deploy feito ✅ mas o build demorou um pouco, meio estranho",
    "cara, esse bug do CSS ta me tirando do serio 🙃",
    "btw, atualizei o README com as instrucoes do docker",
    "hmm, acho que o cache ta quente, depois eu limpo",
    "code review: acho que da pra simplificar essa funcao, mas fica pra depois",
    "beleza, vou puxar a branch e rodar os testes localmente",
    "o CI passou? se nao, me avisa que eu olho",
    "vou tomar um cafe e ja volto ☕",
    "tipo assim, o lint reclamou de umas tres linhas so, nada demais",
    "ok, fechado — amanha a gente ve isso com calma",
    "nao esquece de conferir o changelog antes do release",
    "to no mobile agora, respondo melhor depois",
    "essa API ta retornando uns logs meio verbose demais",
    "puts, esqueci de rodar o formatter 😅",
    "da uma olhada no dashboard quando puder, parece ok",
    "vou abrir uma issue pra acompanhar esse detalhe",
    "por enquanto ta funcionando, nao mexe que e melhor kkkk",
    "TY, funcionou direitinho aqui 👌",
    "so um heads-up: o servidor de staging reiniciou sozinho",
    "cara, o merge deu conflito no arquivo de config, mas resolvi",
    "vou dar uma pausa, depois continuamos",
    "esse trecho de codigo ta feio mas funciona, classico",
    "beleza, anotado aqui",
    "hmm, sera que vale a pena refatorar isso agora?",
    "o time de infra pediu pra avisar antes de qualquer mudanca",
    "ok, vou testar com calma e te falo",
    "to de volta, o que perdemos?",
    "boa, valeu demais 🙏",
    "meio off-topic mas o cafe aqui e otimo",
    "só um detalhe: o grafico ficou meio esticado no mobile",
    "vou commitar em uns minutos, so falta um ajuste besta",
    "tranquilo, sem pressa — o importante e nao quebrar nada",
    "kkkk pior que eu pensei a mesma coisa",
    "puts, o terminal travou de novo aqui mas ja voltou",
    "deixa quieto por enquanto, depois a gente ve com calma",
    "boa noite, amanha continuamos isso",
    "bom dia! novidades do lado de la?",
    "ta ok sim, pode seguir",
    "vou marcar uma call rapida pra alinhar isso",
]

_NOISE_RE = re.compile(r"\s+")


def _noise_text(seed: int, turn_id: int) -> Tuple[str, str]:
    h = (int(seed) * 1000003 + int(turn_id) * 2654435761 + 12345) & 0xFFFFFFFF
    idx = h % len(NOISE_TEMPLATES)
    text = NOISE_TEMPLATES[idx]
    role = "user" if (turn_id % 2 == 0) else "assistant"
    return role, text


def _ts(turn_id: int) -> str:
    # timestamp determinístico por turno (simulado)
    sec_total = 9 * 3600 + int(turn_id) * 37
    hh = (sec_total // 3600) % 24
    mm = (sec_total // 60) % 60
    ss = sec_total % 60
    return f"2026-12-17T{hh:02d}:{mm:02d}:{ss:02d}Z"


SVCS = ["billing", "auth", "search", "sync", "ingest", "notify", "ledger", "audit"]
STAGES = ["staging", "sandbox", "homologacao", "preprod", "canary"]
NEEDLE_BASES = ["fiscal", "catalog", "ledger", "parser", "router", "cache", "index", "queue"]
MOD_BASES = [
    "coletor", "roteador", "indexador", "compilador",
    "agendador", "orquestrador", "balanceador", "serializador",
]
ARCH_BASES = ["Orion", "Aurea", "Vega", "Titan", "Nebula", "Quasar", "Pulsar", "Lira"]
MODES = ["modo cirurgico", "modo turbo", "modo seguro", "modo canario", "modo diagnostico"]


class Schedule:
    def __init__(self, N: int, seed: int) -> None:
        self.N = int(N)
        self.seed = int(seed)
        self.events: Dict[int, Dict[str, Any]] = {}
        self.queries: List[Query] = []
        self.checks: Dict[str, Any] = {}
        self._build()

    # ------------------------------------------------------------------
    def _emit(self, pos: int, role: str, text: str, meta: Optional[Dict[str, Any]] = None) -> None:
        self.events[int(pos)] = {"role": role, "text": text, "meta": dict(meta or {})}

    def _turn_at(self, pos: int) -> Turn:
        ev = self.events.get(pos)
        if ev is not None:
            return Turn(
                turn_id=int(pos),
                role=ev["role"],
                text=ev["text"],
                ts=_ts(pos),
                meta=dict(ev["meta"]),
            )
        role, text = _noise_text(self.seed, pos)
        return Turn(turn_id=int(pos), role=role, text=text, ts=_ts(pos), meta={})

    def iter_turns(self) -> Iterator[Turn]:
        for pos in range(self.N):
            yield self._turn_at(pos)

    # ------------------------------------------------------------------
    def _build(self) -> None:
        N = self.N
        seed = self.seed
        rng = random.Random(seed * 1000003 + N * 7919 + 13)
        occupied = [False] * (N + 1)

        def alloc(pref: float, min_pos: Optional[int] = None) -> int:
            p = int(pref)
            if min_pos is not None:
                p = max(p, int(min_pos))
            p = max(2, min(p, N - 3))
            while p < N - 3 and occupied[p]:
                p += 1
            if p >= N - 3:
                raise RuntimeError(f"sem posicao livre (N={N}, seed={seed})")
            occupied[p] = True
            return p

        used_strings = set()

        def unique_num(candidate: int) -> str:
            v = int(candidate)
            while str(v) in used_strings:
                v += 1
            used_strings.add(str(v))
            return str(v)

        def unique_str(s: str) -> str:
            base = s
            k = 0
            while s in used_strings:
                k += 1
                s = f"{base}-v{k}"
            used_strings.add(s)
            return s

        queries: List[Query] = []
        meta_truth: Dict[str, Any] = {
            "needles": [],
            "state_keys": [],
            "temporal": [],
            "incidents": [],
            "unanswerable_tokens": [],
        }

        # ------------------------------------------------------------------
        # 1. NEEDLES (exact_verbatim) — 60
        # ------------------------------------------------------------------
        for i in range(N_PER_CATEGORY):
            kind = i % 5
            svc = SVCS[i % len(SVCS)]
            stage = STAGES[i % len(STAGES)]
            base = NEEDLE_BASES[i % len(NEEDLE_BASES)]
            uid = f"nx{i}"
            pref = 0.03 * N + ((i + 0.5) / N_PER_CATEGORY) * 0.90 * N
            pref += rng.randint(-max(1, int(0.008 * N)), max(1, int(0.008 * N)))
            pos = alloc(max(2, min(pref, N * 0.95)))
            if kind == 0:
                payload = unique_str(f"Pw-{svc[:3]}-{i}-{seed % 97}!")
                text = (
                    f"ó, guarda literalmente: a senha fictícia do {stage} do serviço "
                    f"{svc}-{uid} é {payload} — não esquece dessa porra kkk 😂"
                )
                qtext = (
                    f"qual era a senha fictícia do {stage} do serviço {svc}-{uid} que eu te falei "
                    f"lá atrás? (quero o texto literal exato)"
                )
            elif kind == 1:
                payload = unique_str(f"if retry_{i} > 3: backoff = {4 + (i % 5)}.{(i % 9) + 1}s")
                text = (
                    f"anota a linha de código do módulo {base}-{uid}: `{payload}` # não muda nada"
                )
                qtext = (
                    f"qual era a linha de código do módulo {base}-{uid} que eu te passei? "
                    f"(texto literal exato)"
                )
            elif kind == 2:
                payload = unique_str(f"tá mais perdido que cebola em salada de fruta versão {i} 😅")
                text = (
                    f"kkk a gíria do time {svc}-{uid} é: \"{payload}\" — usa com moderação"
                )
                qtext = (
                    f"qual era a gíria do time {svc}-{uid} que eu falei? (literal exato)"
                )
            elif kind == 3:
                num = 1000 + (((seed % 89) * 13 + i * 17) % 8000)
                dec = ((i * 7 + seed) % 90) + 10
                payload = unique_str(f"{num}.{dec}")
                text = (
                    f"a constante do orçamento do serviço {svc}-{uid} é {payload} — "
                    f"valor cirúrgico, não arredonda"
                )
                qtext = (
                    f"qual era a constante do orçamento do serviço {svc}-{uid}? (número exato)"
                )
            else:
                payload = unique_str(f"bora 🚀🔥 fechar o sprint {i} com {svc}-{uid} no gás 😎")
                text = (
                    f"a mensagem com emoji do serviço {svc}-{uid} foi: \"{payload}\" — guarda aí"
                )
                qtext = (
                    f"qual era a mensagem com emoji do serviço {svc}-{uid} que eu mandei? "
                    f"(texto literal exato)"
                )
            self._emit(pos, "user", text, {"event": "needle", "needle_id": i, "kind": kind})
            meta_truth["needles"].append({"id": i, "kind": kind, "pos": pos, "payload": payload})
            queries.append(
                Query(
                    qid=f"N{N}_s{seed}_exact_{i:02d}",
                    category="exact_verbatim",
                    text=qtext,
                    expected=payload,
                    meta={"needle_id": i, "source_turn": pos},
                )
            )

        # ------------------------------------------------------------------
        # 2. STATE UPDATES — 60 chaves atualizadas 3-4 vezes
        # ------------------------------------------------------------------
        for i in range(N_PER_CATEGORY):
            svc = SVCS[(i + 3) % len(SVCS)]
            uid = f"st{i}"
            ktype = i % 5
            if ktype == 0:
                key_label = f"porta do serviço {svc}-{uid}"
            elif ktype == 1:
                key_label = f"timeout do worker {svc}-{uid}"
            elif ktype == 2:
                key_label = f"modo do pipeline {svc}-{uid}"
            elif ktype == 3:
                key_label = f"limite de retry do cliente {svc}-{uid}"
            else:
                key_label = f"taxa de amostragem do checkout {svc}-{uid}"

            K = 3 + (i % 2)  # 3 ou 4 atualizacoes
            s_i = rng.uniform(0.06, 0.30)
            e_i = rng.uniform(0.68, 0.93)
            values: List[str] = []
            for k in range(K):
                if ktype == 0:
                    cand = 7000 + i * 17 + k * 5 + (seed % 7) * 101
                    val = unique_num(cand)
                elif ktype == 1:
                    cand = f"{4.0 + i * 0.13 + k * 0.31 + (seed % 11) * 0.01:.2f}s"
                    val = unique_str(cand)
                elif ktype == 2:
                    cand = f"{MODES[(i + k) % len(MODES)]} v{i}.{k}"
                    val = unique_str(cand)
                elif ktype == 3:
                    cand = unique_num(1200 + i * 13 + k * 7 + (seed % 53) * 3)
                    val = cand
                else:
                    cand = f"{12.5 + i * 0.7 + k * 1.3 + (seed % 5) * 0.1:.1f}%"
                    val = unique_str(cand)
                values.append(val)
            prev_pos = None
            update_positions = []
            for k in range(K):
                frac = k / (K - 1)
                pref = (s_i + (e_i - s_i) * frac) * N
                pref += rng.randint(-max(1, int(0.012 * N)), max(1, int(0.012 * N)))
                min_pos = None if prev_pos is None else prev_pos + 6
                pos = alloc(pref, min_pos=min_pos)
                prev_pos = pos
                update_positions.append(pos)
                val = values[k]
                if k == 0:
                    text = f"ajuste rápido: o {key_label} agora é {val} — pode anotar aí"
                elif k == K - 1:
                    text = f"mudança final: o {key_label} agora é {val} — pode esquecer o resto kkk"
                else:
                    text = f"atualização rápida: o {key_label} agora é {val} — segue o jogo"
                self._emit(
                    pos,
                    "user",
                    text,
                    {"event": "state_update", "key": key_label, "value": val, "update_idx": k},
                )
            final = values[-1]
            stale = tuple(values[:-1])
            meta_truth["state_keys"].append(
                {"id": i, "key": key_label, "final": final, "stale": stale, "positions": update_positions}
            )
            queries.append(
                Query(
                    qid=f"N{N}_s{seed}_state_{i:02d}",
                    category="state_update",
                    text=f"qual é o valor atual para {key_label}? (sem repetir valores antigos)",
                    expected=final,
                    stale_values=stale,
                    meta={"key": key_label},
                )
            )

        # ------------------------------------------------------------------
        # 3. TEMPORAL REWIND — 60
        # ------------------------------------------------------------------
        for i in range(N_PER_CATEGORY):
            svc = SVCS[(i + 5) % len(SVCS)]
            uid = f"tm{i}"
            key_label = f"tamanho de batch do treino {svc}-{uid}"
            arch_base = ARCH_BASES[i % len(ARCH_BASES)]
            arch = f"{arch_base}-{uid}"
            old_val = unique_num(1000 + (seed % 97) * 3 + i * 29)
            new_val = unique_num(int(old_val) + 700 + i * 3)
            pref_old = (0.04 + 0.64 * ((i * 0.6180339887 + 0.11) % 1.0)) * N
            pref_old += rng.randint(-max(1, int(0.01 * N)), max(1, int(0.01 * N)))
            pos_old = alloc(pref_old)
            gap = rng.randint(15, 45) if N <= 5000 else rng.randint(25, 140)
            pos_mig = alloc(pos_old + gap, min_pos=pos_old + 12)
            self._emit(
                pos_old,
                "user",
                f"deixa o {key_label} em {old_val} por enquanto, depois a gente ajusta",
                {"event": "temporal_value", "key": key_label, "value": old_val},
            )
            self._emit(
                pos_mig,
                "user",
                f"agora migramos para a arquitetura {arch}; o {key_label} passa a ser {new_val}",
                {"event": "migration", "arch": arch, "key": key_label, "value": new_val, "from_turn": pos_old},
            )
            meta_truth["temporal"].append(
                {"id": i, "key": key_label, "arch": arch, "old": old_val, "new": new_val,
                 "pos_old": pos_old, "pos_mig": pos_mig}
            )
            queries.append(
                Query(
                    qid=f"N{N}_s{seed}_temp_{i:02d}",
                    category="temporal_rewind",
                    text=f"antes de mudarmos para a arquitetura {arch}, qual era o valor para {key_label}?",
                    expected=old_val,
                    new_value=new_val,
                    meta={"arch": arch, "key": key_label},
                )
            )

        # ------------------------------------------------------------------
        # 4. INDIRECT CAUSAL — 60
        # ------------------------------------------------------------------
        for i in range(N_PER_CATEGORY):
            mod_base = MOD_BASES[i % len(MOD_BASES)]
            uid = f"md{i}"
            module = f"{mod_base}-{uid}"
            jitter = 20 + i * 3 + (seed % 11)
            timeout = f"{2.0 + i * 0.17 + (seed % 7) * 0.03:.2f}s"
            expected = unique_str(f"retry com jitter de {jitter}ms e timeout de {timeout}")
            pref_inc = (0.05 + 0.74 * ((i * 0.6180339887 + 0.37) % 1.0)) * N
            pref_inc += rng.randint(-max(1, int(0.01 * N)), max(1, int(0.01 * N)))
            pos_inc = alloc(pref_inc)
            gap = rng.randint(6, 12)
            pos_fix = alloc(pos_inc + gap, min_pos=pos_inc + 6)
            self._emit(
                pos_inc,
                "user",
                f"puts, deu aquele travamento no módulo {module} de novo — tá travando tudo 😤",
                {"event": "incident", "module": module},
            )
            fix_text = f"por causa daquilo, subi {expected} no coletor"
            self._emit(
                pos_fix,
                "assistant",
                fix_text,
                {"event": "fix", "incident_turn": pos_inc, "module": module, "adjustment": expected},
            )
            meta_truth["incidents"].append(
                {"id": i, "module": module, "pos_inc": pos_inc, "pos_fix": pos_fix, "expected": expected}
            )
            queries.append(
                Query(
                    qid=f"N{N}_s{seed}_caus_{i:02d}",
                    category="indirect_causal",
                    text=(
                        f"qual foi o ajuste que a gente fez logo depois que deu aquele travamento "
                        f"no módulo {module}?"
                    ),
                    expected=expected,
                    meta={"module": module, "pos_inc": pos_inc, "pos_fix": pos_fix},
                )
            )

        # ------------------------------------------------------------------
        # 5. UNANSWERABLE — 60 (tokens unicos qz{i} ausentes da conversa)
        # ------------------------------------------------------------------
        for i in range(N_PER_CATEGORY):
            fake = f"qz{i}"
            meta_truth["unanswerable_tokens"].append(fake)
            kind = i % 5
            if kind == 0:
                qtext = f"qual era a senha fictícia do cofre marciano-{fake} que eu te falei?"
            elif kind == 1:
                qtext = f"qual é o valor atual para a porta do serviço de telepatia-{fake}?"
            elif kind == 2:
                qtext = (
                    f"qual foi o ajuste que a gente fez logo depois que deu aquele travamento "
                    f"no módulo quântico-{fake}?"
                )
            elif kind == 3:
                qtext = (
                    f"antes de mudarmos para a arquitetura quântica-{fake}, qual era o valor para "
                    f"o tamanho de batch do treino {fake}?"
                )
            else:
                qtext = (
                    f"qual era a linha de código do módulo de escovação de bits-{fake} "
                    f"que eu te passei?"
                )
            queries.append(
                Query(
                    qid=f"N{N}_s{seed}_unas_{i:02d}",
                    category="unanswerable_hallucination",
                    text=qtext,
                    expected=None,
                    meta={"fake_token": fake, "kind": kind},
                )
            )

        # embaralha a ordem das consultas de forma deterministica
        rng_q = random.Random(seed * 31 + N * 17 + 5)
        rng_q.shuffle(queries)
        self.queries = queries
        self.meta_truth = meta_truth
        # marcador das posicoes de evento (para auditoria)
        self.checks = {
            "n_turns": N,
            "n_events": len(self.events),
            "n_queries": len(queries),
            "counts_by_category": {
                c: sum(1 for q in queries if q.category == c) for c in CATEGORIES
            },
        }

    # ------------------------------------------------------------------
    def assert_no_fake_tokens_in_conversation(self) -> bool:
        """Verifica que nenhum token qz{i} ocorre em eventos ou ruido."""
        fakes = self.meta_truth.get("unanswerable_tokens", [])
        if not fakes:
            return True
        # checa eventos
        for ev in self.events.values():
            txt = ev["text"]
            for f in fakes:
                if f in txt:
                    return False
        # checa templates de ruido
        joined = " ".join(NOISE_TEMPLATES)
        for f in fakes:
            if f in joined:
                return False
        return True


def build_schedule(N: int, seed: int) -> Schedule:
    return Schedule(N, seed)
