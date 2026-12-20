"""OraculoSARIF 2.1.0 — parser OASIS SARIF para SonarCloud, CodeQL, Semgrep,
Bandit e Trivy com deduplicação por `primaryLocationLineHash`, ancoragem
BLAKE3 no arquivo/ABT real e geração de obrigações formais LTX-Hoare.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import merkle_abt

SARIF_VERSION = "2.1.0"
TOOLS_SUPORTADAS = ("sonarcloud", "codeql", "semgrep", "bandit", "trivy")


def normalizar_ferramenta(nome: str) -> str:
    low = (nome or "").lower()
    if "sonar" in low:
        return "SonarCloud"
    if "codeql" in low:
        return "GitHub CodeQL"
    if "semgrep" in low:
        return "Semgrep"
    if "bandit" in low:
        return "Bandit"
    if "trivy" in low:
        return "Trivy"
    return nome or "desconhecida"


def _parse_obj(data: Any) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if isinstance(data, dict):
        return data, None
    if isinstance(data, (bytes, bytearray)):
        try:
            data = data.decode("utf-8")
        except Exception as exc:
            return None, f"SARIF bytes inválidos: {exc}"
    if isinstance(data, str):
        try:
            obj = json.loads(data)
        except Exception as exc:
            return None, f"SARIF JSON inválido: {exc}"
        if not isinstance(obj, dict):
            return None, "SARIF deve ser um objeto JSON"
        return obj, None
    return None, "SARIF deve ser objeto/JSON"


def validar_sarif(obj: Dict[str, Any]) -> Tuple[bool, str]:
    if not isinstance(obj, dict):
        return False, "SARIF deve ser objeto JSON"
    ver = str(obj.get("version", ""))
    if ver != SARIF_VERSION:
        return False, f"schema SARIF inválido: version='{ver}' (esperado 2.1.0)"
    schema = str(obj.get("$schema", ""))
    if schema and "sarif" not in schema.lower():
        return False, "schema SARIF inválido: $schema não aponta para OASIS SARIF"
    runs = obj.get("runs")
    if not isinstance(runs, list) or not runs:
        return False, "schema SARIF inválido: 'runs' ausente ou vazio"
    for i, run in enumerate(runs):
        if not isinstance(run, dict):
            return False, f"schema SARIF inválido: runs[{i}] não é objeto"
        tool = run.get("tool")
        if not isinstance(tool, dict) or not isinstance(tool.get("driver"), dict):
            return False, f"schema SARIF inválido: runs[{i}].tool.driver ausente"
        results = run.get("results", [])
        if not isinstance(results, list):
            return False, f"schema SARIF inválido: runs[{i}].results não é lista"
    return True, ""


def _ancora_arquivo(uri: str, base_dir: Optional[Path]) -> Dict[str, Any]:
    rel = uri or ""
    if rel.startswith("file://"):
        rel = rel[7:]
    rel = rel.replace("\\", "/")
    candidatos: List[Path] = []
    p = Path(rel)
    if p.is_absolute():
        candidatos.append(p)
    elif base_dir is not None:
        candidatos.append(base_dir / rel)
    achado: Optional[Path] = None
    for c in candidatos:
        if c.exists() and c.is_file():
            achado = c
            break
    if achado is None:
        h = merkle_abt.blake3_hex(("missing:" + rel).encode("utf-8"))
        return {"arquivo_existe": False, "ancora_blake3": h, "tipo_ancora": "ausente"}
    try:
        if achado.suffix.lower() == ".ax":
            h = merkle_abt.hash_file(achado)
            tipo = "abt_blake3"
        else:
            h = merkle_abt.blake3_file(achado)
            tipo = "arquivo_blake3"
    except Exception:
        h = merkle_abt.blake3_hex(("erro:" + rel).encode("utf-8"))
        tipo = "fallback_blake3"
    return {"arquivo_existe": True, "ancora_blake3": h, "tipo_ancora": tipo}


def ingerir_sarif(data: Any, base_dir: Optional[Any] = None) -> Dict[str, Any]:
    obj, erro = _parse_obj(data)
    if obj is None:
        return {"ok": False, "erro": erro, "honesto": True}
    ok, msg = validar_sarif(obj)
    if not ok:
        return {"ok": False, "erro": msg, "honesto": True}
    bdir = Path(base_dir) if base_dir else None
    brutos: List[Dict[str, Any]] = []
    ferramentas: Dict[str, int] = {}
    for run in obj.get("runs", []):
        driver = (run.get("tool") or {}).get("driver") or {}
        ferramenta = normalizar_ferramenta(str(driver.get("name", "")))
        regras = {}
        for r in driver.get("rules", []) or []:
            if isinstance(r, dict) and r.get("id"):
                regras[str(r["id"])] = r.get("name") or r.get("shortDescription", {}).get("text", "")
        for res in run.get("results", []) or []:
            if not isinstance(res, dict):
                continue
            rule_id = str(res.get("ruleId") or res.get("rule", {}).get("id") or "")
            level = str(res.get("level") or res.get("kind") or "warning").lower()
            message = ""
            msg_obj = res.get("message")
            if isinstance(msg_obj, dict):
                message = str(msg_obj.get("text") or msg_obj.get("markdown") or "")
            elif isinstance(msg_obj, str):
                message = msg_obj
            uri = ""; line = 0; end_line = 0
            locs = res.get("locations") or []
            if locs and isinstance(locs[0], dict):
                phys = locs[0].get("physicalLocation") or {}
                art = phys.get("artifactLocation") or {}
                uri = str(art.get("uri") or art.get("uriBaseId") or "")
                region = phys.get("region") or {}
                line = int(region.get("startLine") or 0)
                end_line = int(region.get("endLine") or line or 0)
            fps = res.get("partialFingerprints") or {}
            line_hash = str(fps.get("primaryLocationLineHash") or fps.get("primaryLocationLineHash/v1") or "")
            origem_hash = "primaryLocationLineHash" if line_hash else "fallback_blake3"
            if not line_hash:
                line_hash = merkle_abt.blake3_hex(
                    f"{ferramenta}|{rule_id}|{uri}|{line}|{message}".encode("utf-8"))[:32]
            brute = {
                "ferramenta": ferramenta,
                "regra": rule_id,
                "nome_regra": regras.get(rule_id, ""),
                "nivel": level,
                "mensagem": message,
                "arquivo": uri,
                "linha": line,
                "linha_fim": end_line,
                "primaryLocationLineHash": line_hash,
                "origem_hash": origem_hash,
            }
            brutos.append(brute)
            ferramentas[ferramenta] = ferramentas.get(ferramenta, 0) + 1
    # deduplicação por primaryLocationLineHash
    vistos: Dict[str, int] = {}
    unicos: List[Dict[str, Any]] = []
    duplicados = 0
    for b in brutos:
        chave = b["primaryLocationLineHash"]
        if chave in vistos:
            duplicados += 1
            unicos[vistos[chave]]["ocorrencias"] += 1
            if b["ferramenta"] not in unicos[vistos[chave]]["ferramentas_duplicadas"]:
                unicos[vistos[chave]]["ferramentas_duplicadas"].append(b["ferramenta"])
            continue
        item = dict(b)
        item["ocorrencias"] = 1
        item["ferramentas_duplicadas"] = []
        anc = _ancora_arquivo(b["arquivo"], bdir)
        item.update(anc)
        vistos[chave] = len(unicos)
        unicos.append(item)
    obrigacoes: List[Dict[str, Any]] = []
    for i, f in enumerate(unicos):
        h12 = f["ancora_blake3"][:12]
        obrigacoes.append({
            "id": f"ob_sarif_{i+1:04d}",
            "tipo": "LTX-Hoare",
            "ferramenta": f["ferramenta"],
            "regra": f["regra"],
            "arquivo": f["arquivo"],
            "linha": f["linha"],
            "pre": f"ancora({f['arquivo']}, {h12}) && achado({f['regra'] or 'sem_regra'})",
            "post": f"achado_corrigido({f['regra'] or 'sem_regra'}) && ancora_revalidada({h12})",
            "invariante": "LTX-Hoare: obrigacao deve ser descarregada antes do merge",
        })
    por_nivel: Dict[str, int] = {}
    for f in unicos:
        por_nivel[f["nivel"]] = por_nivel.get(f["nivel"], 0) + 1
    return {
        "ok": True,
        "version": SARIF_VERSION,
        "schema_valido": True,
        "runs": len(obj.get("runs", [])),
        "achados_brutos": len(brutos),
        "achados_unicos": len(unicos),
        "deduplicados": duplicados,
        "ferramentas": ferramentas,
        "ferramentas_suportadas": list(TOOLS_SUPORTADAS),
        "por_nivel": por_nivel,
        "achados": unicos,
        "obrigacoes_ltx_hoare": obrigacoes,
        "obrigacoes_total": len(obrigacoes),
        "ancoragem_blake3": {
            "total": len(unicos),
            "ancorados_em_arquivo": sum(1 for f in unicos if f["arquivo_existe"]),
            "abt_blake3": sum(1 for f in unicos if f["tipo_ancora"] == "abt_blake3"),
        },
    }


def sarif_api(corpo: str = "") -> str:
    try:
        body = json.loads(corpo or "{}")
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    if "sarif" in body:
        data = body["sarif"]
    elif "runs" in body or "version" in body:
        data = body
    else:
        data = None
    if data is None:
        return json.dumps({"ok": False, "erro": "informe 'sarif' (objeto ou string JSON)", "honesto": True}, ensure_ascii=False)
    res = ingerir_sarif(data, base_dir=body.get("base_dir"))
    return json.dumps(res, ensure_ascii=False)


__all__ = ["ingerir_sarif", "validar_sarif", "normalizar_ferramenta", "sarif_api", "SARIF_VERSION"]
