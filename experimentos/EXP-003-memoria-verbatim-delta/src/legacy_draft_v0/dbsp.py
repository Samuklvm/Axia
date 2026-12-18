"""DBSPStateEngine: estado vivo incremental em Z-sets bitemporais com proveniencia.

- Fatos/regras com chave, valor, tempo valido [valid_from, valid_to) e tx_time.
- Z-set: peso +1 para fatos ativos; retratacoes -1 (sem resumos).
- Proveniencia obrigatoria (turn_id, byte_span, sha256) apontando ao turno literal.
- Arestas causais: caused_by, supersedes, refers_to.
- Viagem no tempo as_of(t) e reversibilidade exata de deltas.
"""

from __future__ import annotations

import copy
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple


def normalize_phrase(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    out = []
    for ch in s:
        if ch.isalnum() or ch.isspace():
            out.append(ch)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def _fact_identity(fact: Dict[str, Any]) -> Tuple[str, str, int, int]:
    return (
        str(fact["key"]),
        str(fact["value"]),
        int(fact["valid_from"]),
        int(fact["tx_time"]),
    )


class DBSPStateEngine:
    def __init__(self) -> None:
        # historico completo de versoes por chave (chaves normalizadas)
        self.versions: Dict[str, List[Dict[str, Any]]] = {}
        # versao corrente ativa por chave
        self.current: Dict[str, Dict[str, Any]] = {}
        # Z-set ativo: (key, value, valid_from, tx_time) -> peso (+1 ativo)
        self.zset: Dict[Tuple[str, str, int, int], int] = {}
        # rotulo canonico -> chave normalizada
        self.key_labels: Dict[str, str] = {}
        # chave normalizada -> rotulo canonico
        self.label_of: Dict[str, str] = {}
        # arestas: (src_turn, tipo, dst_turn)
        self.edges: Set[Tuple[int, str, int]] = set()
        # migracoes: arch_norm -> turn_id
        self.arch_turns: Dict[str, int] = {}
        # incidentes: module_norm -> turn_id
        self.incident_turns: Dict[str, int] = {}
        # correcoes: incident_turn -> fix_turn
        self.fix_of_incident: Dict[int, int] = {}
        # pilha de transacoes (cada uma lista de undos)
        self.delta_log: List[List[Dict[str, Any]]] = []

    # ------------------------------------------------------------------
    # Z-set helpers
    # ------------------------------------------------------------------

    def _z_inc(self, fact: Dict[str, Any]) -> None:
        ident = _fact_identity(fact)
        self.zset[ident] = self.zset.get(ident, 0) + 1

    def _z_dec(self, fact: Dict[str, Any]) -> None:
        ident = _fact_identity(fact)
        w = self.zset.get(ident, 0) - 1
        if w == 0:
            self.zset.pop(ident, None)
        else:
            self.zset[ident] = w

    def active_facts(self) -> List[Dict[str, Any]]:
        return list(self.current.values())

    # ------------------------------------------------------------------
    # Operacoes reversiveis
    # ------------------------------------------------------------------

    def _do_insert_fact(self, fact_input: Dict[str, Any]) -> Dict[str, Any]:
        key_raw = str(fact_input["key"])
        key = normalize_phrase(key_raw)
        fact = {
            "key": key,
            "label": key_raw,
            "value": str(fact_input["value"]),
            "valid_from": int(fact_input["valid_from"]),
            "valid_to": None if fact_input.get("valid_to") is None else int(fact_input["valid_to"]),
            "tx_time": int(fact_input.get("tx_time", fact_input["valid_from"])),
            "provenance": copy.deepcopy(fact_input["provenance"]),
        }
        prev = self.current.get(key)
        prev_valid_to_old = None if prev is None else prev["valid_to"]
        prev_turn = None
        if prev is not None:
            prev["valid_to"] = fact["valid_from"]
            self._z_dec(prev)
            prev_turn = int(prev["provenance"]["turn_id"])
        if key not in self.versions:
            self.versions[key] = []
            self.key_labels[key_raw] = key
            self.label_of[key] = key_raw
        # insere mantendo ordem por valid_from
        lst = self.versions[key]
        lst.append(fact)
        lst.sort(key=lambda f: (f["valid_from"], f["tx_time"]))
        self.current[key] = fact
        self._z_inc(fact)
        prov_turn = int(fact["provenance"]["turn_id"])
        added_edge = None
        if prev_turn is not None:
            e = (prov_turn, "supersedes", prev_turn)
            if e not in self.edges:
                self.edges.add(e)
                added_edge = e
        undo = {
            "kind": "insert_fact",
            "key": key,
            "fact": fact,
            "prev": prev,
            "prev_valid_to_old": prev_valid_to_old,
            "added_edge": added_edge,
            "new_key": (len(self.versions[key]) == 1 and prev is None),
            "label": key_raw,
        }
        return undo

    def _undo_insert_fact(self, undo: Dict[str, Any]) -> None:
        key = undo["key"]
        fact = undo["fact"]
        prev = undo["prev"]
        lst = self.versions[key]
        # remove o fato inserido
        for i in range(len(lst) - 1, -1, -1):
            if lst[i] is fact:
                lst.pop(i)
                break
        self._z_dec(fact)
        if undo.get("added_edge") is not None:
            self.edges.discard(undo["added_edge"])
        if prev is not None:
            prev["valid_to"] = undo["prev_valid_to_old"]
            self.current[key] = prev
            self._z_inc(prev)
        else:
            self.current.pop(key, None)
            if not lst:
                self.versions.pop(key, None)
                self.label_of.pop(key, None)
                for lab, kn in list(self.key_labels.items()):
                    if kn == key:
                        self.key_labels.pop(lab, None)
                        break

    def _do_retract_fact(self, key_raw: str, retract_time: int) -> Dict[str, Any]:
        key = normalize_phrase(key_raw)
        cur = self.current.get(key)
        if cur is None:
            raise KeyError(f"chave inexistente para retratacao: {key_raw}")
        old_valid_to = cur["valid_to"]
        cur["valid_to"] = int(retract_time)
        self._z_dec(cur)
        self.current.pop(key, None)
        return {
            "kind": "retract_fact",
            "key": key,
            "fact": cur,
            "old_valid_to": old_valid_to,
        }

    def _undo_retract_fact(self, undo: Dict[str, Any]) -> None:
        cur = undo["fact"]
        cur["valid_to"] = undo["old_valid_to"]
        self.current[undo["key"]] = cur
        self._z_inc(cur)

    def _do_add_edge(self, src: int, etype: str, dst: int) -> Dict[str, Any]:
        e = (int(src), str(etype), int(dst))
        existed = e in self.edges
        if not existed:
            self.edges.add(e)
        return {"kind": "add_edge", "edge": e, "existed": existed}

    def _undo_add_edge(self, undo: Dict[str, Any]) -> None:
        if not undo["existed"]:
            self.edges.discard(undo["edge"])

    def _do_register_arch(self, arch: str, turn_id: int) -> Dict[str, Any]:
        norm = normalize_phrase(arch)
        existed = norm in self.arch_turns
        old = self.arch_turns.get(norm)
        self.arch_turns[norm] = int(turn_id)
        return {"kind": "register_arch", "norm": norm, "existed": existed, "old": old}

    def _undo_register_arch(self, undo: Dict[str, Any]) -> None:
        if undo["existed"]:
            self.arch_turns[undo["norm"]] = undo["old"]
        else:
            self.arch_turns.pop(undo["norm"], None)

    def _do_register_incident(self, module: str, turn_id: int) -> Dict[str, Any]:
        norm = normalize_phrase(module)
        existed = norm in self.incident_turns
        old = self.incident_turns.get(norm)
        self.incident_turns[norm] = int(turn_id)
        return {"kind": "register_incident", "norm": norm, "existed": existed, "old": old}

    def _undo_register_incident(self, undo: Dict[str, Any]) -> None:
        if undo["existed"]:
            self.incident_turns[undo["norm"]] = undo["old"]
        else:
            self.incident_turns.pop(undo["norm"], None)

    def _do_register_fix(self, incident_turn: int, fix_turn: int) -> Dict[str, Any]:
        old = self.fix_of_incident.get(int(incident_turn))
        self.fix_of_incident[int(incident_turn)] = int(fix_turn)
        return {"kind": "register_fix", "incident": int(incident_turn), "old": old}

    def _undo_register_fix(self, undo: Dict[str, Any]) -> None:
        inc = undo["incident"]
        if undo["old"] is None:
            self.fix_of_incident.pop(inc, None)
        else:
            self.fix_of_incident[inc] = undo["old"]

    # ------------------------------------------------------------------
    # API de deltas / retratacao / arestas
    # ------------------------------------------------------------------

    def apply_delta(self, ops: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Aplica ops e retorna a lista de undos (usada por revert)."""
        undo_list: List[Dict[str, Any]] = []
        for op in ops:
            kind = op.get("op")
            if kind == "insert":
                undo = self._do_insert_fact(op)
            elif kind == "retract":
                undo = self._do_retract_fact(op["key"], op.get("valid_from", op.get("tx_time", 0)))
            elif kind == "assert":
                undo = self._do_insert_fact(op["fact"])
            else:
                raise ValueError(f"op desconhecido: {kind}")
            undo_list.append(undo)
        self.delta_log.append(undo_list)
        return undo_list

    def revert_undos(self, undo_list: List[Dict[str, Any]]) -> None:
        for undo in reversed(undo_list):
            kind = undo["kind"]
            if kind == "insert_fact":
                self._undo_insert_fact(undo)
            elif kind == "retract_fact":
                self._undo_retract_fact(undo)
            elif kind == "add_edge":
                self._undo_add_edge(undo)
            elif kind == "register_arch":
                self._undo_register_arch(undo)
            elif kind == "register_incident":
                self._undo_register_incident(undo)
            elif kind == "register_fix":
                self._undo_register_fix(undo)
            else:
                raise ValueError(f"undo desconhecido: {kind}")

    def revert_last(self, k: int = 1) -> None:
        for _ in range(int(k)):
            undo = self.delta_log.pop()
            self.revert_undos(undo)

    def revert_all(self) -> None:
        while self.delta_log:
            undo = self.delta_log.pop()
            self.revert_undos(undo)

    def insert_value(
        self, key_label: str, value: str, valid_from: int, provenance: Dict[str, Any], tx_time: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        return self.apply_delta(
            [
                {
                    "op": "insert",
                    "key": key_label,
                    "value": value,
                    "valid_from": int(valid_from),
                    "tx_time": int(valid_from if tx_time is None else tx_time),
                    "provenance": provenance,
                }
            ]
        )

    def add_edge(self, src: int, etype: str, dst: int) -> None:
        undo = self._do_add_edge(src, etype, dst)
        self.delta_log.append([undo])

    def register_arch(self, arch: str, turn_id: int) -> None:
        undo = self._do_register_arch(arch, turn_id)
        self.delta_log.append([undo])

    def register_incident(self, module: str, turn_id: int) -> None:
        undo = self._do_register_incident(module, turn_id)
        self.delta_log.append([undo])

    def register_fix(self, incident_turn: int, fix_turn: int) -> None:
        undo = self._do_register_fix(incident_turn, fix_turn)
        self.delta_log.append([undo])

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------

    def _lookup_key(self, key_label: str) -> Optional[str]:
        norm = normalize_phrase(key_label)
        if norm in self.versions:
            return norm
        if norm in self.key_labels:
            return self.key_labels[norm]
        return None

    def get_current(self, key_label: str) -> Optional[Dict[str, Any]]:
        key = self._lookup_key(key_label)
        if key is None:
            return None
        return self.current.get(key)

    def as_of_key(self, key_label: str, turn: int) -> Optional[Dict[str, Any]]:
        key = self._lookup_key(key_label)
        if key is None:
            return None
        t = int(turn)
        best = None
        for f in self.versions.get(key, []):
            vf = int(f["valid_from"])
            vt = f["valid_to"]
            if vf <= t and (vt is None or t < int(vt)):
                if best is None or (vf, f["tx_time"]) >= (int(best["valid_from"]), int(best["tx_time"])):
                    best = f
        return best

    def as_of(self, turn: int) -> List[Dict[str, Any]]:
        out = []
        for key in self.versions:
            f = self.as_of_key(key, turn)
            if f is not None:
                out.append(f)
        return out

    def incident_for_module(self, module: str) -> Optional[int]:
        norm = normalize_phrase(module)
        if norm in self.incident_turns:
            return self.incident_turns[norm]
        return None

    def arch_turn(self, arch: str) -> Optional[int]:
        norm = normalize_phrase(arch)
        if norm in self.arch_turns:
            return self.arch_turns[norm]
        # tenta casamento por tokens (tolerancia a artigo/prefixo)
        toks = set(norm.split())
        for k, v in self.arch_turns.items():
            if toks and toks <= set(k.split()):
                return v
        return None

    def neighbors(self, turn_id: int, etype: str, direction: str = "both") -> List[int]:
        tid = int(turn_id)
        out: List[int] = []
        for (src, et, dst) in self.edges:
            if et != etype:
                continue
            if direction in ("out", "both") and src == tid:
                out.append(dst)
            if direction in ("in", "both") and dst == tid:
                out.append(src)
        return sorted(set(out))

    # ------------------------------------------------------------------
    # Snapshot (para testes de reversibilidade)
    # ------------------------------------------------------------------

    def snapshot(self) -> Dict[str, Any]:
        return {
            "versions": copy.deepcopy(self.versions),
            "current": copy.deepcopy(self.current),
            "zset": {k: v for k, v in sorted(self.zset.items())},
            "edges": sorted(self.edges),
            "arch_turns": dict(sorted(self.arch_turns.items())),
            "incident_turns": dict(sorted(self.incident_turns.items())),
            "fix_of_incident": dict(sorted(self.fix_of_incident.items())),
        }
