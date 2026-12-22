"""@excelencia — auditor estático MUL=0 / DIV=0 (EXP-028).

- WCAG 2.1 AA com LUT sRGB de 512 B (256 x uint16) + pesos fixos shift-add
  (0 MUL / 0 DIV): comparação inteira `2*(Lhi+0,05) >= 9*(Llo+0,05)`.
- Detecta placeholders (TODO/FIXME/Lorem ipsum/...resto/implemente aqui),
  `transition: all` e `backdrop-filter` em áreas roláveis.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

LUT_BYTES = 512
W_R = 13930   # 0.21255 * 65536 (shift-add inteiro)
W_G = 46871   # 0.71519 * 65536
W_B = 4735    # 0.07225 * 65536
# LUT sRGB 512 B (256 x uint16), truncada para baixo: WCAG 2.1 AA conservador
_LUT_SRGB = tuple(
    int((((i / 255.0 + 0.055) / 1.055) ** 2.4 if i / 255.0 > 0.04045 else i / 255.0 / 12.92) * 65535.0)
    for i in range(256)
)


def _mul_sa(a: int, b: int) -> int:
    """Produto inteiro sem operador de multiplicação (soma de deslocamentos)."""
    neg = False
    if a < 0:
        a = -a; neg = not neg
    if b < 0:
        b = -b; neg = not neg
    acc = 0
    while a:
        if a & 1:
            acc += b
        a >>= 1
        b <<= 1
    return -acc if neg else acc


def _lin_q16(rgb: Sequence[int]) -> int:
    r, g, b = int(rgb[0]) & 255, int(rgb[1]) & 255, int(rgb[2]) & 255
    lr, lg, lb = _LUT_SRGB[r], _LUT_SRGB[g], _LUT_SRGB[b]
    return (_mul_sa(lr, W_R) + _mul_sa(lg, W_G) + _mul_sa(lb, W_B)) >> 16


def passa_wcag_aa(rgb1: Sequence[int], rgb2: Sequence[int]) -> bool:
    """True se contraste >= 4,5:1 (aritmética inteira, 0 MUL / 0 DIV)."""
    l1 = _lin_q16(rgb1)
    l2 = _lin_q16(rgb2)
    hi = l1 if l1 >= l2 else l2
    lo = l2 if l1 >= l2 else l1
    a = hi + 3277   # + 0.05 * 65535
    b = lo + 3277
    # 2*a >= 9*b  (9*b = (b<<3)+b; 2*a = a<<1)
    return (a << 1) >= ((b << 3) + b)


def _srgb_lin_float(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def contrast_ratio_float(rgb1: Sequence[int], rgb2: Sequence[int]) -> float:
    def lum(rgb: Sequence[int]) -> float:
        r, g, b = (int(x) & 255 for x in rgb[:3])
        return 0.2126 * _srgb_lin_float(r) + 0.7152 * _srgb_lin_float(g) + 0.0722 * _srgb_lin_float(b)
    l1, l2 = lum(rgb1), lum(rgb2)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def hex_para_rgb(h: str) -> Optional[Tuple[int, int, int]]:
    s = (h or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c + c for c in s)
    if len(s) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return None
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def validar_pares_srgb(n: int = 100000, seed: int = 628) -> Dict[str, Any]:
    rng = random.Random(seed)
    fp = 0; fn = 0; acertos = 0
    min_ratio = 999.0; max_ratio = 1.0
    for _ in range(n):
        c1 = (rng.randrange(256), rng.randrange(256), rng.randrange(256))
        c2 = (rng.randrange(256), rng.randrange(256), rng.randrange(256))
        ref = contrast_ratio_float(c1, c2)
        ref_ok = ref >= 4.5
        pred = passa_wcag_aa(c1, c2)
        if ref < 4.5 and pred:
            fp += 1
        if ref >= 4.5 and not pred:
            fn += 1
        if pred == ref_ok:
            acertos += 1
        if ref < min_ratio:
            min_ratio = ref
        if ref > max_ratio:
            max_ratio = ref
    return {
        "n_pares": int(n), "seed": seed,
        "falsos_positivos": int(fp), "falsos_negativos": int(fn),
        "acertos": int(acertos), "acuracia_pct": 100.0 * acertos / max(n, 1),
        "min_contraste": round(min_ratio, 4), "max_contraste": round(max_ratio, 4),
        "lut_bytes": LUT_BYTES, "lut_entries": len(_LUT_SRGB),
        "mul_ops": 0, "div_ops": 0,
        "exemplo_preto_branco": {
            "passa": passa_wcag_aa((0, 0, 0), (255, 255, 255)),
            "ratio": round(contrast_ratio_float((0, 0, 0), (255, 255, 255)), 3),
        },
        "exemplo_cinza_ruim": {
            "passa": passa_wcag_aa((120, 120, 120), (140, 140, 140)),
            "ratio": round(contrast_ratio_float((120, 120, 120), (140, 140, 140)), 3),
        },
    }


_PLACEHOLDERS = [
    ("TODO", re.compile(r"\bTODO\b", re.I)),
    ("FIXME", re.compile(r"\bFIXME\b", re.I)),
    ("Lorem ipsum", re.compile(r"lorem\s+ipsum", re.I)),
    ("...resto", re.compile(r"\.\.\.\s*resto\b", re.I)),
    ("implemente aqui", re.compile(r"implemente\s+aqui", re.I)),
    ("transition: all", re.compile(r"transition\s*:\s*all\b", re.I)),
]
_SCROLL_SEL_RE = re.compile(r"(feed|chat|scroll|list|messages|settings-body|drawer-body|orch-scroll|rightdrawer|rol[aá]vel)", re.I)


def _linha_de(texto: str, pos: int) -> int:
    return texto.count("\n", 0, pos) + 1


@dataclass(frozen=True)
class PlaybookRule:
    """Regra verificável proposta dinamicamente por um Playbook de conhecimento."""
    rule_id: str
    playbook: str
    description: str
    pattern: str
    mode: str = "forbid"  # "forbid" (não pode ocorrer) ou "require" (deve ocorrer)
    severity: str = "warning"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def validate_playbook_rule(rule: Dict[str, Any]) -> PlaybookRule:
    """Valida segurança e compilação regex de uma regra proposta por Playbook."""
    if not isinstance(rule, dict):
        raise ValueError("regra deve ser um dicionário")
    rule_id = str(rule.get("rule_id") or "").strip()
    playbook = str(rule.get("playbook") or "custom").strip()
    description = str(rule.get("description") or rule_id).strip()
    pattern = str(rule.get("pattern") or "").strip()
    mode = str(rule.get("mode") or "forbid").strip().lower()
    severity = str(rule.get("severity") or "warning").strip().lower()
    if not rule_id or not re.fullmatch(r"[a-zA-Z0-9_.-]{2,64}", rule_id):
        raise ValueError(f"rule_id inválido: {rule_id!r}")
    if not pattern or len(pattern) > 256:
        raise ValueError("pattern regex vazio ou excede 256 caracteres")
    if mode not in ("forbid", "require"):
        raise ValueError(f"mode inválido: {mode!r}")
    if severity not in ("info", "warning", "error"):
        severity = "warning"
    re.compile(pattern, re.I)
    return PlaybookRule(
        rule_id=rule_id,
        playbook=playbook,
        description=description,
        pattern=pattern,
        mode=mode,
        severity=severity,
    )


def load_playbook_rules(rules_path: Optional[Path] = None) -> List[PlaybookRule]:
    """Carrega regras verificáveis de `ARIA_DATA_DIR/knowledge/excelencia_rules.json`."""
    import os
    if rules_path is None:
        env = os.environ.get("ARIA_DATA_DIR", "").strip()
        if not env:
            return []
        rules_path = Path(env) / "knowledge" / "excelencia_rules.json"
    if not rules_path.exists():
        return []
    try:
        raw = json.loads(rules_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    out: List[PlaybookRule] = []
    if isinstance(raw, list):
        for item in raw:
            try:
                out.append(validate_playbook_rule(item))
            except Exception:
                continue
    return out


def auditar_codigo(
    texto: str,
    *,
    extra_rules: Optional[Sequence[Any]] = None,
    rules_path: Optional[Path] = None,
) -> Dict[str, Any]:
    src = texto or ""
    problemas: List[Dict[str, Any]] = []
    for nome, pat in _PLACEHOLDERS:
        for m in pat.finditer(src):
            problemas.append({"tipo": nome, "linha": _linha_de(src, m.start()),
                              "trecho": src[max(0, m.start() - 30):m.end() + 40].replace("\n", " ")})
    # blocos CSS: backdrop-filter em áreas roláveis (por seletor ou overflow)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", src, re.S):
        sel, body = m.group(1).strip(), m.group(2)
        if re.search(r"backdrop-filter\s*:", body, re.I):
            rolavel = bool(_SCROLL_SEL_RE.search(sel)) or bool(re.search(r"overflow(?:-y)?\s*:\s*(?:auto|scroll)", body, re.I))
            if rolavel:
                problemas.append({"tipo": "backdrop-filter em area rolavel",
                                  "linha": _linha_de(src, m.start()), "trecho": sel[:80]})
        # pares de cor inline com contraste insuficiente no mesmo bloco
        cores = re.findall(r"(?:^|[;{\s])(color|background(?:-color)?)\s*:\s*(#[0-9a-fA-F]{3,6})", body, re.I)
        fg = next((c for k, c in cores if k.lower() == "color"), None)
        bg = next((c for k, c in cores if k.lower().startswith("background")), None)
        if fg and bg:
            r1, r2 = hex_para_rgb(fg), hex_para_rgb(bg)
            if r1 and r2 and not passa_wcag_aa(r1, r2):
                problemas.append({"tipo": "contraste_insuficiente",
                                  "linha": _linha_de(src, m.start()),
                                  "trecho": f"{fg} sobre {bg} ({contrast_ratio_float(r1, r2):.2f}:1 < 4.5:1)"})
    # pares inline color/background-color em style="..."
    for m in re.finditer(r'style="([^"]*)"', src, re.I):
        body = m.group(1)
        fgm = re.search(r"(?<![-a-z])color\s*:\s*(#[0-9a-fA-F]{3,6})", body, re.I)
        bgm = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,6})", body, re.I)
        if fgm and bgm:
            r1, r2 = hex_para_rgb(fgm.group(1)), hex_para_rgb(bgm.group(1))
            if r1 and r2 and not passa_wcag_aa(r1, r2):
                problemas.append({"tipo": "contraste_insuficiente", "linha": _linha_de(src, m.start()),
                                  "trecho": f"{fgm.group(1)} sobre {bgm.group(1)}"})
    # Regras dinâmicas propostas por Playbooks (v0.7.0)
    dyn_rules: List[PlaybookRule] = []
    if rules_path is not None:
        dyn_rules.extend(load_playbook_rules(rules_path))
    if extra_rules:
        for r in extra_rules:
            if isinstance(r, PlaybookRule):
                dyn_rules.append(r)
            elif isinstance(r, dict):
                dyn_rules.append(validate_playbook_rule(r))
    for dr in dyn_rules:
        pat = re.compile(dr.pattern, re.I)
        if dr.mode == "forbid":
            for m in pat.finditer(src):
                problemas.append({
                    "tipo": f"playbook:{dr.rule_id}",
                    "playbook": dr.playbook,
                    "severity": dr.severity,
                    "linha": _linha_de(src, m.start()),
                    "trecho": dr.description,
                })
        elif dr.mode == "require":
            if not pat.search(src):
                problemas.append({
                    "tipo": f"playbook:{dr.rule_id}",
                    "playbook": dr.playbook,
                    "severity": dr.severity,
                    "linha": 1,
                    "trecho": f"ausente: {dr.description}",
                })
    return {
        "ok": len(problemas) == 0,
        "total": len(problemas),
        "problemas": problemas[:50],
        "playbook_rules_applied": len(dyn_rules),
        "auditor": "@excelencia v2 (MUL=0/DIV=0 + Playbook Rules)",
    }


def auditar_artifact(
    texto: str,
    *,
    extra_rules: Optional[Sequence[Any]] = None,
    rules_path: Optional[Path] = None,
) -> Dict[str, Any]:
    res = auditar_codigo(texto, extra_rules=extra_rules, rules_path=rules_path)
    res["artifact_ok"] = bool(res["ok"])
    res["bloqueia_entrega"] = not res["ok"]
    return res


def excelencia_api(metodo: str, rota: str, corpo: str = "") -> str:
    r = rota.split("?", 1)[0]
    if "/api/excelencia" not in r and "/api/artifacts/audit" not in r:
        return ""
    try:
        body = json.loads(corpo or "{}")
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    txt = str(body.get("html") or body.get("texto") or body.get("conteudo") or "")
    if not txt:
        return json.dumps({"ok": False, "erro": "informe html/texto para auditoria @excelencia"}, ensure_ascii=False)
    extra = body.get("extra_rules") if isinstance(body.get("extra_rules"), list) else None
    return json.dumps(auditar_artifact(txt, extra_rules=extra), ensure_ascii=False)


__all__ = [
    "PlaybookRule",
    "auditar_artifact",
    "auditar_codigo",
    "contrast_ratio_float",
    "excelencia_api",
    "hex_para_rgb",
    "load_playbook_rules",
    "passa_wcag_aa",
    "validar_pares_srgb",
    "validate_playbook_rule",
    "LUT_BYTES",
]
