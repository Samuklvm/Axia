"""DBSPStateEngine (EXP-003): Z-sets incrementais e grafo bitemporal.

Processa cada turno como delta Delta S_t em O(|Delta S_t|), com custo zero
quando Delta S_t = vazio. Mantem visoes materializadas incrementais (fatos
vigentes, regras de sistema, Z-set de pesos +1/-1, arestas causais) e um
historico bitemporal (valid_from/valid_to, tx_time/turn_id) que permite
consultar o estado atual (ultima versao confiavel prevalece) e fazer rollback
temporal exato para qualquer turno passado sem apagar historia. Cada versao
carrega proveniencia literal (turn_id + endereco de bloco/offset/sha256).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FactVersion:
    version_id: int
    key: str
    value: str
    turn_id: int
    trust: str
    table: str = "facts"
    valid_from: int = 0
    valid_to: Optional[int] = None
    tx_time: int = 0
    provenance: Optional[Dict[str, Any]] = None
    caused_by: Optional[int] = None
    prev_version_id: Optional[int] = None
    active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version_id": self.version_id, "key": self.key, "value": self.value,
            "turn_id": self.turn_id, "trust": self.trust, "table": self.table,
            "valid_from": self.valid_from, "valid_to": self.valid_to,
            "tx_time": self.tx_time, "provenance": self.provenance,
            "caused_by": self.caused_by, "prev_version_id": self.prev_version_id,
            "active": self.active,
        }


class DBSPStateEngine:
    def __init__(self) -> None:
        self.versions: Dict[str, List[FactVersion]] = {}
        self.current_facts: Dict[str, FactVersion] = {}
        self.current_rules: Dict[str, FactVersion] = {}
        self.untrusted_claims: List[Dict[str, Any]] = []
        self.zset: Dict[Tuple[str, str, str], int] = {}
        self.causal_edges: List[Tuple[str, int, int]] = []
        self._next_version_id = 1
        self.ops_total = 0
        self.delta_calls = 0
        self.zero_delta_calls = 0
        self.zero_delta_ns_total = 0
        self.contradictions_resolved = 0
        self.updates_total = 0
        self.time_ns_total = 0

    # ------------------------------------------------------------------
    def make_fact_action(
        self, key: str, value: str, turn_id: int, trust: str = "trusted",
        provenance: Optional[Dict[str, Any]] = None, valid_from: Optional[int] = None,
        caused_by: Optional[int] = None, table: str = "facts",
    ) -> Dict[str, Any]:
        return {
            "action": "fact_upsert", "table": table, "key": key, "value": value,
            "turn_id": int(turn_id), "trust": trust, "provenance": provenance,
            "valid_from": int(turn_id if valid_from is None else valid_from),
            "caused_by": caused_by,
        }

    def apply_delta(self, delta: List[Dict[str, Any]], tx_turn: Optional[int] = None) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        self.delta_calls += 1
        if not delta:
            self.zero_delta_calls += 1
            dt = time.perf_counter_ns() - t0
            self.zero_delta_ns_total += dt
            return {"ops": 0, "wall_ns": int(dt), "zero_delta": True}
        ops = 0
        applied_ids: List[int] = []
        for ev in delta:
            act = ev.get("action", "fact_upsert")
            if act == "fact_upsert":
                table = ev.get("table", "facts")
                key = str(ev["key"])
                value = str(ev["value"])
                turn_id = int(ev["turn_id"])
                trust = str(ev.get("trust", "trusted"))
                tx = int(turn_id if tx_turn is None else ev.get("tx_time", tx_turn))
                if trust != "trusted":
                    self.untrusted_claims.append({
                        "key": key, "value": value, "turn_id": turn_id,
                        "trust": trust, "provenance": ev.get("provenance"),
                    })
                    self.ops_total += 1
                    ops += 1
                    continue
                cur_map = self.current_rules if table == "rules" else self.current_facts
                prev = cur_map.get(key)
                vid = self._next_version_id
                self._next_version_id += 1
                ver = FactVersion(
                    version_id=vid, key=key, value=value, turn_id=turn_id,
                    trust=trust, table=table, valid_from=int(ev.get("valid_from", turn_id)),
                    valid_to=None, tx_time=tx, provenance=ev.get("provenance"),
                    caused_by=ev.get("caused_by"), prev_version_id=prev.version_id if prev else None,
                )
                if prev is not None:
                    # retrata a tupla anterior na visao corrente (Z-set); historico permanece
                    old_key = (table, key, prev.value)
                    self.zset[old_key] = self.zset.get(old_key, 0) - 1
                    if self.zset[old_key] == 0:
                        del self.zset[old_key]
                    if prev.value != value:
                        self.contradictions_resolved += 1
                    prev.valid_to = tx
                self.zset[(table, key, value)] = self.zset.get((table, key, value), 0) + 1
                self.versions.setdefault(key, []).append(ver)
                cur_map[key] = ver
                if ver.caused_by is not None:
                    self.causal_edges.append(("caused_by", int(ver.caused_by), vid))
                applied_ids.append(vid)
                self.ops_total += 1
                self.updates_total += 1
                ops += 1
            elif act == "fact_undo":
                # inverso exato de um fact_upsert (usado em testes de reversibilidade)
                vid = int(ev["version_id"])
                found = None
                found_key = None
                for key, vlist in self.versions.items():
                    for v in vlist:
                        if v.version_id == vid and v.active:
                            found = v
                            found_key = key
                            break
                    if found:
                        break
                if found is None:
                    continue
                table = found.table
                cur_map = self.current_rules if table == "rules" else self.current_facts
                zkey = (table, found.key, found.value)
                self.zset[zkey] = self.zset.get(zkey, 0) - 1
                if self.zset[zkey] == 0:
                    del self.zset[zkey]
                found.active = False
                found_key = found.key
                vlist = self.versions.get(found_key, [])
                new_vlist = [v for v in vlist if v.version_id != vid]
                if new_vlist:
                    self.versions[found_key] = new_vlist
                else:
                    self.versions.pop(found_key, None)
                if self.current_rules.get(found.key) and self.current_rules[found.key].version_id == vid:
                    prev_id = found.prev_version_id
                    if prev_id is None:
                        self.current_rules.pop(found.key, None)
                    else:
                        prev = next((v for v in self.versions.get(found.key, []) if v.version_id == prev_id and v.active), None)
                        if prev is None:
                            self.current_rules.pop(found.key, None)
                        else:
                            prev.valid_to = None
                            self.current_rules[found.key] = prev
                            self.zset[(table, prev.key, prev.value)] = self.zset.get((table, prev.key, prev.value), 0) + 1
                elif self.current_facts.get(found.key) and self.current_facts[found.key].version_id == vid:
                    prev_id = found.prev_version_id
                    if prev_id is None:
                        self.current_facts.pop(found.key, None)
                    else:
                        prev = next((v for v in self.versions.get(found.key, []) if v.version_id == prev_id and v.active), None)
                        if prev is None:
                            self.current_facts.pop(found.key, None)
                        else:
                            prev.valid_to = None
                            self.current_facts[found.key] = prev
                            self.zset[(table, prev.key, prev.value)] = self.zset.get((table, prev.key, prev.value), 0) + 1
                self.causal_edges = [e for e in self.causal_edges if e[2] != vid and not (e[0] == "caused_by" and e[1] == vid)]
                if vid in applied_ids:
                    applied_ids.remove(vid)
                self.ops_total += 1
                ops += 1
            else:
                raise ValueError(f"acao desconhecida: {act}")
        dt = time.perf_counter_ns() - t0
        self.time_ns_total += dt
        return {"ops": ops, "wall_ns": int(dt), "zero_delta": False, "applied_version_ids": applied_ids}

    def inverse_delta(self, applied: List[int]) -> List[Dict[str, Any]]:
        return [{"action": "fact_undo", "version_id": int(v)} for v in reversed(applied)]

    # ------------------------------------------------------------------
    def get_current(self, key: str, table: str = "facts") -> Optional[str]:
        cur = self.current_rules if table == "rules" else self.current_facts
        ver = cur.get(key)
        return ver.value if ver else None

    def get_current_with_prov(self, key: str, table: str = "facts") -> Optional[FactVersion]:
        cur = self.current_rules if table == "rules" else self.current_facts
        return cur.get(key)

    def _select_version(self, key: str, valid_turn: int, tx_turn: int) -> Optional[FactVersion]:
        best = None
        for v in self.versions.get(key, []):
            if not v.active:
                continue
            if v.tx_time > tx_turn:
                continue
            if v.valid_from > valid_turn:
                continue
            if v.valid_to is not None and valid_turn >= v.valid_to:
                continue
            if best is None or (v.tx_time, v.version_id) > (best.tx_time, best.version_id):
                best = v
        return best

    def get_as_of(self, key: str, turn_id: int) -> Optional[str]:
        """Rollback temporal exato: valor vigente no turno t0 (tx_time <= t0)."""
        ver = self._select_version(key, int(turn_id), int(turn_id))
        return ver.value if ver else None

    def get_version_as_of(self, key: str, turn_id: int) -> Optional[FactVersion]:
        return self._select_version(key, int(turn_id), int(turn_id))

    def state_at(self, valid_turn: int, tx_turn: int) -> Dict[str, str]:
        """Consulta bitemporal: verdade em valid_time com conhecimento em tx_time."""
        out: Dict[str, str] = {}
        for key in self.versions:
            ver = self._select_version(key, int(valid_turn), int(tx_turn))
            if ver is not None:
                out[key] = ver.value
        return out

    def view_as_of(self, turn_id: int) -> Dict[str, str]:
        return self.state_at(int(turn_id), int(turn_id))

    def rollback_to(self, turn_id: int) -> Dict[str, str]:
        """Retorna a visao exata do turno passado sem apagar historia/causalidade."""
        return self.view_as_of(int(turn_id))

    def snapshot_state(self) -> Dict[str, Any]:
        return {
            "zset": sorted((list(k), int(v)) for k, v in self.zset.items()),
            "current_facts": sorted((k, v.version_id, v.value) for k, v in self.current_facts.items()),
            "current_rules": sorted((k, v.version_id, v.value) for k, v in self.current_rules.items()),
            "versions": sorted((k, [(v.version_id, v.value, v.turn_id, v.active, v.valid_to) for v in vs]) for k, vs in self.versions.items()),
            "causal_edges": sorted(self.causal_edges),
        }

    def stats(self) -> Dict[str, Any]:
        return {
            "n_versions": sum(len(v) for v in self.versions.values()),
            "n_keys": len(self.versions),
            "n_zset_entries": len(self.zset),
            "n_causal_edges": len(self.causal_edges),
            "ops_total": int(self.ops_total),
            "delta_calls": int(self.delta_calls),
            "zero_delta_calls": int(self.zero_delta_calls),
            "zero_delta_ns_total": int(self.zero_delta_ns_total),
            "contradictions_resolved": int(self.contradictions_resolved),
            "updates_total": int(self.updates_total),
        }
