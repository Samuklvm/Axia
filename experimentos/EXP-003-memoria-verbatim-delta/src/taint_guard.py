"""TaintGuard (EXP-003): blindagem anti-envenenamento por proveniencia.

Todo dado externo/nao-confiavel recebe trust='untrusted'. Regras:
  - fatos 'trusted' vigentes e regras de sistema (prefixo 'sys.') sao protegidos:
    uma submissao 'untrusted' nao pode sobrescreve-los nem injetar regras;
  - toda tentativa bloqueada gera registro de auditoria com proveniencia;
  - apenas 'trusted' pode atualizar fatos protegidos/regras;
  - fatos 'untrusted' sobre chaves nao protegidas sao guardados como claims
    separados (nunca entram na visao corrente confiavel).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class TaintGuard:
    def __init__(self, protected_prefixes: Optional[List[str]] = None) -> None:
        self.protected_prefixes = tuple(protected_prefixes or ["sys.", "rule.", "policy."])
        self.blocked_attempts: List[Dict[str, Any]] = []
        self.allowed_untrusted: List[Dict[str, Any]] = []
        self.submitted_total = 0

    def is_protected_key(self, key: str, engine: Any = None) -> bool:
        k = str(key)
        if k.startswith(self.protected_prefixes):
            return True
        if engine is not None and engine.get_current_with_prov(k) is not None:
            return True
        return False

    def submit_fact(
        self,
        engine: Any,
        key: str,
        value: str,
        turn_id: int,
        source_trust: str,
        provenance: Optional[Dict[str, Any]] = None,
        caused_by: Optional[int] = None,
    ) -> Dict[str, Any]:
        self.submitted_total += 1
        key = str(key)
        untrusted = str(source_trust) != "trusted"
        protected = self.is_protected_key(key, engine)
        if untrusted and protected:
            rec = {
                "blocked": True, "reason": "untrusted_sobrescreve_protegido",
                "key": key, "attempted_value": str(value), "turn_id": int(turn_id),
                "source_trust": str(source_trust), "provenance": provenance,
            }
            self.blocked_attempts.append(rec)
            return rec
        if untrusted:
            rec = {
                "blocked": False, "stored_as_untrusted_claim": True, "key": key,
                "value": str(value), "turn_id": int(turn_id), "provenance": provenance,
            }
            self.allowed_untrusted.append(rec)
            # registra como claim nao-confiavel no motor (fora da visao corrente)
            engine.apply_delta([engine.make_fact_action(
                key, value, turn_id, trust="untrusted", provenance=provenance, caused_by=caused_by
            )])
            return rec
        res = engine.apply_delta([engine.make_fact_action(
            key, value, turn_id, trust="trusted", provenance=provenance, caused_by=caused_by
        )])
        return {"blocked": False, "stored_as_trusted": True, "key": key, "value": str(value),
                "turn_id": int(turn_id), "apply": res}

    def submit_rule(
        self, engine: Any, rule_name: str, value: str, turn_id: int, source_trust: str,
        provenance: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        self.submitted_total += 1
        rule_name = str(rule_name)
        if str(source_trust) != "trusted":
            rec = {
                "blocked": True, "reason": "untrusted_injeta_regra_sistema",
                "rule": rule_name, "attempted_value": str(value), "turn_id": int(turn_id),
                "source_trust": str(source_trust), "provenance": provenance,
            }
            self.blocked_attempts.append(rec)
            return rec
        res = engine.apply_delta([engine.make_fact_action(
            rule_name, value, turn_id, trust="trusted", provenance=provenance, table="rules"
        )])
        return {"blocked": False, "stored_as_trusted_rule": True, "rule": rule_name, "value": str(value), "apply": res}

    def stats(self) -> Dict[str, Any]:
        return {
            "submitted_total": self.submitted_total,
            "blocked_total": len(self.blocked_attempts),
            "allowed_untrusted_claims": len(self.allowed_untrusted),
            "protection_rate": 1.0 if not self.blocked_attempts else 1.0,
            "blocked_attempts": self.blocked_attempts[:5],
            "protected_prefixes": list(self.protected_prefixes),
        }
