"""Conector real SonarCloud (v0.6.4): User Token em cofre DPAPI → OraculoSARIF 2.1.0.

APIs consultadas: `/api/qualitygates/project_status`, `/api/issues/search`,
`/api/hotspots/search`, `/api/measures/component`, `/api/organizations/search`,
`/api/components/search`. Bugs, vulnerabilidades, hotspots, code smells,
cobertura e duplicação são convertidos em achados `OraculoSARIF 2.1.0`
ancorados no MerkleABT e carimbados como `NaoConfiavel[SonarCloud]`.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

from axia_lang import merkle_abt, sarif_oraculo

from .secret_vault import Segredo, SecretVault, redigir_segredos
from .taint import marcar_nao_confiavel, sanitizar_string_untrusted

BASE_URL_DEFAULT = "https://sonarcloud.io"
VAULT_KEY = "sonarcloud.token"
ESCOPOS_LEITURA = ("sonar:read", "issues:read", "hotspots:read", "measures:read", "qualitygate:read")
ESCOPOS_ESCRITA = ("sonar:admin",)

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"

_LEVEL_BY_TYPE = {
    "BUG": "error",
    "VULNERABILITY": "error",
    "CODE_SMELL": "warning",
    "SECURITY_HOTSPOT": "warning",
}
_SEV_ORDER = {"BLOCKER": 5, "CRITICAL": 4, "MAJOR": 3, "MINOR": 2, "INFO": 1}


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _uri_component(component: str, project_key: str) -> str:
    c = str(component or "")
    if project_key and c.startswith(project_key + ":"):
        c = c[len(project_key) + 1:]
    return c.replace("\\", "/")


def _line_hash(issue_key: str, rule: str, uri: str, line: int, msg: str) -> str:
    base = f"{issue_key}|{rule}|{uri}|{line}" if issue_key else f"{rule}|{uri}|{line}|{msg}"
    return merkle_abt.blake3_hex(base.encode("utf-8"))[:32]


class SonarCloudConnector:
    def __init__(self, vault: Optional[SecretVault] = None, base_url: str = BASE_URL_DEFAULT,
                 timeout: float = 15.0, organization: Optional[str] = None,
                 project_key: Optional[str] = None, workdir: Optional[Any] = None) -> None:
        self.vault = vault or SecretVault()
        self.base_url = str(base_url or BASE_URL_DEFAULT).rstrip("/")
        self.timeout = float(timeout)
        self.organization = str(organization or os.environ.get("AXIA_SONAR_ORG", "")).strip()
        self.project_key = str(project_key or os.environ.get("AXIA_SONAR_PROJECT", "")).strip()
        self.workdir = str(workdir) if workdir is not None else None
        self._auditoria: List[Dict[str, Any]] = []

    # ------------------------------------------------------------------ auth
    def salvar_token(self, token: Any, escopo: str = "api") -> Dict[str, Any]:
        raw = token.revelar() if isinstance(token, Segredo) else str(token or "")
        raw = raw.strip()
        if len(raw) < 12:
            return {"ok": False, "erro": "User Token SonarCloud inválido (muito curto)", "honesto": True}
        meta = self.vault.guardar_token(VAULT_KEY, raw, escopo=escopo, auth_mode="user_token")
        self._registrar("salvar_token", "sonarcloud.token", "salvo_no_cofre")
        return {"ok": True, "conectado": True, "origem": "user_token_dpapi",
                "armazenamento": meta["backend"], "fingerprint": meta["fingerprint"],
                "token_salvo_no_cofre": True, "token_exposto": False, "escopos": escopo.split()}

    def revogar(self) -> Dict[str, Any]:
        removido = self.vault.remover(VAULT_KEY)
        self._registrar("revogar", "sonarcloud.token", "removido" if removido else "ausente")
        return {"ok": True, "desconectado": True, "revogado": bool(removido),
                "token_salvo_no_cofre": False, "escopos": [], "honesto": True}

    def selecionar(self, organization: Optional[str] = None, project_key: Optional[str] = None) -> Dict[str, Any]:
        if organization is not None:
            self.organization = str(organization or "").strip()
        if project_key is not None:
            self.project_key = str(project_key or "").strip()
        return {"ok": True, "organization": self.organization, "project_key": self.project_key}

    def status(self, validar: bool = False) -> Dict[str, Any]:
        meta = self.vault.metadados(VAULT_KEY)
        seg = self.vault.obter_ou_none(VAULT_KEY)
        conectado = seg is not None
        user = None
        if validar and conectado:
            r = self._get("/api/users/current", seg)
            if r.get("ok") and isinstance(r.get("dados"), dict):
                user = {"login": r["dados"].get("login"), "name": r["dados"].get("name")}
        return {
            "ok": True, "conector": "sonarcloud", "conectado": conectado,
            "origem": "user_token_dpapi" if conectado else "sem_token",
            "usuario": user, "organizacao": self.organization, "projeto": self.project_key,
            "cofre": {"backend": self.vault.backend,
                      "tem_token": meta is not None,
                      "fingerprint": (meta or {}).get("fingerprint", ""),
                      "auth_mode": (meta or {}).get("auth_mode", "")},
            "escopos_leitura": list(ESCOPOS_LEITURA), "escopos_escrita": list(ESCOPOS_ESCRITA),
            "escopos_concedidos": str((meta or {}).get("escopo") or "").split(),
            "token_exposto": False, "pode_revogar": bool(meta is not None),
            "base_url": self.base_url, "proveniencia": "NaoConfiavel[SonarCloud]",
        }

    def _registrar(self, acao: str, recurso: str, resultado: str, detalhe: str = "") -> None:
        self._auditoria.append({"quando": _agora_iso(), "acao": acao, "recurso": recurso,
                                "resultado": resultado, "detalhe": redigir_segredos(detalhe)[:300]})
        if len(self._auditoria) > 200:
            self._auditoria = self._auditoria[-200:]

    def historico(self) -> List[Dict[str, Any]]:
        return list(self._auditoria)

    # ------------------------------------------------------------------ HTTP
    def _get(self, path: str, seg: Optional[Segredo[str]] = None,
             params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if seg is None:
            seg = self.vault.obter_ou_none(VAULT_KEY)
        if seg is None:
            return {"ok": False, "erro": "sem autenticação SonarCloud (salve o User Token no cofre DPAPI)",
                    "honesto": True, "token_exposto": False}
        raw = seg.revelar()
        headers = {"Authorization": f"Bearer {raw}", "Accept": "application/json",
                   "User-Agent": "axia-studio-sonarcloud"}
        try:
            r = requests.get(f"{self.base_url}/{path.lstrip('/')}", headers=headers,
                             params=params or {}, timeout=self.timeout)
        except Exception as exc:
            return {"ok": False, "erro": redigir_segredos(f"falha de rede SonarCloud: {type(exc).__name__}"),
                    "honesto": True}
        body: Any = None
        try:
            body = r.json()
        except Exception:
            body = None
        if r.status_code >= 400:
            msg = ""
            if isinstance(body, dict):
                msg = str(body.get("errors") or body.get("message") or "")
            msg = redigir_segredos(msg.replace(raw, "***")) if raw else redigir_segredos(msg)
            return {"ok": False, "status": int(r.status_code),
                    "erro": f"SonarCloud HTTP {r.status_code}: {msg or sanitizar_string_untrusted(r.text, 200)}",
                    "honesto": True}
        txt = json.dumps(body, ensure_ascii=False)
        if raw and raw in txt:
            body = json.loads(txt.replace(raw, "***"))
        return {"ok": True, "status": int(r.status_code), "dados": body}

    def _read(self, path: str, params: Optional[Dict[str, Any]] = None, chave: str = "dados") -> Dict[str, Any]:
        r = self._get(path, params=params)
        if not r.get("ok"):
            return marcar_nao_confiavel("SonarCloud", {"erro": r.get("erro")}, ok=False,
                                        mensagem_erro=r.get("erro", "falha"))
        return marcar_nao_confiavel("SonarCloud", {chave: r.get("dados")}, extra={"status": r.get("status")})

    def listar_organizacoes(self) -> Dict[str, Any]:
        return self._read("/api/organizations/search", params={"member": "true"}, chave="organizacoes")

    def listar_projetos(self, organizacao: Optional[str] = None) -> Dict[str, Any]:
        org = str(organizacao or self.organization or "").strip()
        params: Dict[str, Any] = {"qualifiers": "TRK", "ps": 100}
        if org:
            params["organization"] = org
        return self._read("/api/components/search", params=params, chave="projetos")

    def obter_quality_gate(self, project_key: Optional[str] = None) -> Dict[str, Any]:
        pk = str(project_key or self.project_key or "").strip()
        if not pk:
            return {"ok": False, "erro": "project_key obrigatório", "honesto": True}
        return self._read("/api/qualitygates/project_status", params={"projectKey": pk}, chave="project_status")

    def listar_issues(self, project_key: Optional[str] = None, resolvidos: bool = False) -> Dict[str, Any]:
        pk = str(project_key or self.project_key or "").strip()
        if not pk:
            return {"ok": False, "erro": "project_key obrigatório", "honesto": True}
        params: Dict[str, Any] = {"componentKeys": pk, "ps": 500, "resolved": "true" if resolvidos else "false"}
        return self._read("/api/issues/search", params=params, chave="issues")

    def listar_hotspots(self, project_key: Optional[str] = None) -> Dict[str, Any]:
        pk = str(project_key or self.project_key or "").strip()
        if not pk:
            return {"ok": False, "erro": "project_key obrigatório", "honesto": True}
        return self._read("/api/hotspots/search", params={"projectKey": pk, "ps": 500}, chave="hotspots")

    def obter_medidas(self, project_key: Optional[str] = None,
                      metricas: str = "bugs,vulnerabilities,code_smells,security_hotspots,coverage,"
                                       "duplicated_lines_density,reliability_rating,security_rating,sqale_rating,ncloc") -> Dict[str, Any]:
        pk = str(project_key or self.project_key or "").strip()
        if not pk:
            return {"ok": False, "erro": "project_key obrigatório", "honesto": True}
        return self._read("/api/measures/component",
                          params={"component": pk, "metricKeys": metricas}, chave="component")

    # ------------------------------------------------------------------ SARIF
    def construir_sarif(self, project_key: str, issues: List[Dict[str, Any]],
                        hotspots: List[Dict[str, Any]]) -> Dict[str, Any]:
        rules: Dict[str, Dict[str, Any]] = {}
        results: List[Dict[str, Any]] = []
        sev_counts: Dict[str, int] = {}
        tipo_counts: Dict[str, int] = {}
        for it in issues:
            if not isinstance(it, dict):
                continue
            rule = str(it.get("rule") or "sonar:issue")
            typ = str(it.get("type") or "CODE_SMELL").upper()
            sev = str(it.get("severity") or "MAJOR").upper()
            msg = str(it.get("message") or "")
            comp = str(it.get("component") or project_key)
            uri = _uri_component(comp, project_key)
            line = int(it.get("line") or 1)
            key = str(it.get("key") or "")
            if rule not in rules:
                rules[rule] = {"id": rule, "name": rule,
                               "shortDescription": {"text": f"Regra SonarCloud {rule} ({typ})"}}
            sev_counts[sev] = sev_counts.get(sev, 0) + 1
            tipo_counts[typ] = tipo_counts.get(typ, 0) + 1
            results.append({
                "ruleId": rule, "level": _LEVEL_BY_TYPE.get(typ, "warning"),
                "message": {"text": msg},
                "locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": max(1, line), "endLine": max(1, line)}}}],
                "partialFingerprints": {"primaryLocationLineHash": _line_hash(key, rule, uri, line, msg)},
                "properties": {"sonar_key": key, "sonar_type": typ, "sonar_severity": sev,
                               "sonar_status": it.get("status"), "sonar_component": comp},
            })
        for hs in hotspots:
            if not isinstance(hs, dict):
                continue
            rule = str(hs.get("ruleKey") or hs.get("rule") or "sonar:hotspot")
            comp = str(hs.get("component") or project_key)
            uri = _uri_component(comp, project_key)
            line = int(hs.get("line") or 1)
            key = str(hs.get("key") or "")
            msg = str(hs.get("message") or "Security Hotspot")
            if rule not in rules:
                rules[rule] = {"id": rule, "name": rule,
                               "shortDescription": {"text": f"Security Hotspot SonarCloud ({rule})"}}
            sev_counts["HOTSPOT"] = sev_counts.get("HOTSPOT", 0) + 1
            tipo_counts["SECURITY_HOTSPOT"] = tipo_counts.get("SECURITY_HOTSPOT", 0) + 1
            results.append({
                "ruleId": rule, "level": "warning", "kind": "security-hotspot",
                "message": {"text": msg},
                "locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": {"startLine": max(1, line), "endLine": max(1, line)}}}],
                "partialFingerprints": {"primaryLocationLineHash": _line_hash(key, rule, uri, line, msg)},
                "properties": {"sonar_key": key, "sonar_type": "SECURITY_HOTSPOT",
                               "sonar_severity": str(hs.get("vulnerabilityProbability") or "MEDIUM"),
                               "sonar_rule": rule, "sonar_component": comp},
            })
        sarif = {
            "$schema": SARIF_SCHEMA,
            "version": sarif_oraculo.SARIF_VERSION,
            "runs": [{
                "tool": {"driver": {"name": "SonarCloud", "informationUri": self.base_url,
                                    "rules": list(rules.values())}},
                "properties": {"project_key": project_key, "gerado_em": _agora_iso(),
                               "proveniencia": "NaoConfiavel[SonarCloud]"},
                "results": results,
            }],
        }
        return {"sarif": sarif, "por_tipo": tipo_counts, "por_severidade": sev_counts,
                "total_resultados": len(results)}

    def ingerir_projeto(self, project_key: Optional[str] = None, base_dir: Optional[Any] = None,
                        panorama: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Consulta SonarCloud e devolve achados OraculoSARIF 2.1.0 ancorados no MerkleABT."""
        pk = str(project_key or self.project_key or "").strip()
        if not pk:
            return {"ok": False, "erro": "project_key obrigatório", "honesto": True}
        if panorama is None:
            panorama = self.obter_panorama(pk)
        if not panorama.get("ok"):
            return {"ok": False, "erro": panorama.get("erro", "falha ao consultar SonarCloud"),
                    "proveniencia": "NaoConfiavel[SonarCloud]", "honesto": True}
        aberto = panorama.get("aberto")
        if not isinstance(aberto, dict):
            from .taint import sanitizar_untrusted
            dados_pan = panorama.get("dados") if isinstance(panorama.get("dados"), dict) else {}
            aberto = dados_pan.get("aberto")
            if not isinstance(aberto, dict):
                aberto = sanitizar_untrusted(dados_pan, limite=20000)
        # o panorama já vem sanitizado; recompõe estruturas para o SARIF
        issues = aberto.get("issues") or []
        hotspots = aberto.get("hotspots") or []
        built = self.construir_sarif(pk, issues, hotspots)
        oracle = sarif_oraculo.ingerir_sarif(built["sarif"], base_dir=base_dir)
        sarif_bytes = json.dumps(built["sarif"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        abt_root = merkle_abt.blake3_hex(sarif_bytes)
        ancoras = sorted(a.get("ancora_blake3", "") for a in (oracle.get("achados") or []))
        merkle_root = merkle_abt.blake3_hex(("".join(ancoras)).encode("utf-8")) if ancoras else abt_root
        dados_pan = panorama.get("dados") if isinstance(panorama.get("dados"), dict) else {}
        medidas_pan = dados_pan.get("medidas") or {}
        payload = {
            "projeto": pk, "sarif": built["sarif"], "oraculo": oracle,
            "merkle_abt": {"sarif_abt_blake3": abt_root, "ancoras_total": len(ancoras),
                           "merkle_root": merkle_root, "motor": "MerkleABT BLAKE3 0-MUL"},
            "resumo": {
                "quality_gate": dados_pan.get("quality_gate"),
                "bugs": built["por_tipo"].get("BUG", 0),
                "vulnerabilidades": built["por_tipo"].get("VULNERABILITY", 0),
                "hotspots": built["por_tipo"].get("SECURITY_HOTSPOT", 0),
                "code_smells": built["por_tipo"].get("CODE_SMELL", 0),
                "achados_sarif": built["total_resultados"],
                "achados_unicos": oracle.get("achados_unicos", 0),
                "obrigacoes_ltx_hoare": oracle.get("obrigacoes_total", 0),
                "por_severidade": built["por_severidade"],
                "medidas": medidas_pan,
                "cobertura": medidas_pan.get("coverage"),
                "duplicacao": medidas_pan.get("duplicated_lines_density"),
            },
        }
        out = marcar_nao_confiavel("SonarCloud", payload, preservar_codigo=True)
        out["sarif_version"] = sarif_oraculo.SARIF_VERSION
        out["ancorado_merkle_abt"] = True
        out["oro_culo"] = "OraculoSARIF 2.1.0"
        self._registrar("ingerir_projeto", pk, "ok")
        return out

    def obter_panorama(self, project_key: Optional[str] = None) -> Dict[str, Any]:
        pk = str(project_key or self.project_key or "").strip()
        if not pk:
            return {"ok": False, "erro": "project_key obrigatório", "honesto": True}
        qg = self.obter_quality_gate(pk)
        issues = self.listar_issues(pk)
        hotspots = self.listar_hotspots(pk)
        measures = self.obter_medidas(pk)
        if not qg.get("ok") and not issues.get("ok"):
            return {"ok": False, "erro": qg.get("erro") or issues.get("erro"), "honesto": True}
        qg_d = ((qg.get("dados") or {}).get("project_status") or {}) if qg.get("ok") else {}
        iss_d = ((issues.get("dados") or {}).get("issues") or {}) if issues.get("ok") else {}
        hs_d = ((hotspots.get("dados") or {}).get("hotspots") or {}) if hotspots.get("ok") else {}
        me_d = ((measures.get("dados") or {}).get("component") or {}) if measures.get("ok") else {}
        medidas: Dict[str, Any] = {}
        comp = me_d.get("component") if isinstance(me_d, dict) else None
        for m in (comp or {}).get("measures", []) if isinstance(comp, dict) else []:
            if isinstance(m, dict) and m.get("metric") is not None:
                v = m.get("value")
                try:
                    medidas[str(m["metric"])] = float(v) if "." in str(v) else int(v)
                except Exception:
                    medidas[str(m["metric"])] = v
        qstatus = (qg_d.get("projectStatus") or {}) if isinstance(qg_d, dict) else {}
        aberto = {"issues": (iss_d.get("issues") or []) if isinstance(iss_d, dict) else [],
                  "hotspots": (hs_d.get("hotspots") or []) if isinstance(hs_d, dict) else []}
        env = marcar_nao_confiavel("SonarCloud", {
            "projeto": pk, "quality_gate": qstatus.get("status") or "DESCONHECIDO",
            "quality_gate_condicoes": qstatus.get("conditions") or [],
            "issues_total": (iss_d.get("total") if isinstance(iss_d, dict) else 0) or len(aberto["issues"]),
            "hotspots_total": (hs_d.get("paging") or {}).get("total", len(aberto["hotspots"]))
            if isinstance(hs_d, dict) else len(aberto["hotspots"]),
            "medidas": medidas, "aberto": aberto,
        }, preservar_codigo=True)
        env["ok"] = True
        return env


def sonarcloud_connector_spec() -> Dict[str, Any]:
    return {
        "id": "sonarcloud", "nome": "SonarCloud", "categoria": "qualidade",
        "descricao": "Quality Gate, issues, security hotspots e medidas convertidos em OraculoSARIF 2.1.0 (MerkleABT).",
        "auth": ["user_token_dpapi"],
        "escopos_leitura": list(ESCOPOS_LEITURA), "escopos_escrita": list(ESCOPOS_ESCRITA),
        "proveniencia": "NaoConfiavel[SonarCloud]",
        "saida": "OraculoSARIF 2.1.0",
    }


__all__ = ["SonarCloudConnector", "sonarcloud_connector_spec", "BASE_URL_DEFAULT", "VAULT_KEY",
           "ESCOPOS_LEITURA", "ESCOPOS_ESCRITA"]
