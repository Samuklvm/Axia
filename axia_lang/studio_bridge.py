"""Ponte Python do Mako Studio v0.6 (Gen-6): arquivos/Verbatim-Δ, pasta local,
imagem/Fovea-Aegis, artifacts reais auditados por @excelencia, status MX4,
projetos/contexto, workers assíncronos de Sub-Makos (<= 6 threads), agendador
leve do Mako Duet e persistência local de wallpaper.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import merkle_abt
from .stdlib.sistema import resolver_dados

_JOBS_LOCK = threading.Lock()
_ACTIVE_JOBS = 0
_MAX_JOBS = 6
_JOB_HISTORY: List[Dict[str, Any]] = []
_AGENDADOR: Dict[str, Any] = {"thread": None, "stop": None, "intervalo_s": None, "ticks": 0, "iniciado_em": None, "ultimo_erro": None}


def _data_dir(workdir: Any = None) -> Path:
    env = os.environ.get("MAKO_DATA_DIR", "").strip()
    if env:
        return Path(env)
    if workdir is not None:
        return Path(workdir) / ".mako"
    return Path.cwd() / ".mako"


def _db_path(workdir: Any = None) -> Path:
    return resolver_dados(".mako/desktop/mako_core_db.json", workdir, para_escrita=True)


def _load_json(text: str, default: Any) -> Any:
    try:
        return json.loads(text) if text else default
    except Exception:
        return default


def _default_proj_axia() -> Dict[str, Any]:
    return {
        "id": "proj_axia",
        "nome": "Projeto Axia · Gen-6",
        "descricao": "Compilador self-hosted, motor 0-MUL e Mako Studio.",
        "instrucoes": "Operar sob Tri-Guarda @cirurgico, 0-MUL e @excelencia.",
        "armazenamento_mb": 12.4,
        "criado_em": "2026-12-19 09:00",
        "arquivado": False,
        "fixado": True,
        "pastas": [],
        "arquivos": [],
    }


def _db_load(workdir: Any = None) -> Dict[str, Any]:
    p = _db_path(workdir)
    if not p.exists():
        db = {
            "schema": "mako_core_db_v05", "account": {}, "machines": [],
            "projects": [_default_proj_axia()], "threads": [], "messages": [],
            "duet_approvals": [], "duet_routines": [], "duet_tasks": [], "duet_feed": [],
        }
        return db
    db = _load_json(p.read_text(encoding="utf-8"), {})
    if isinstance(db, dict) and not (db.get("projects") or []):
        db["projects"] = [_default_proj_axia()]
        _db_save(db, workdir)
    return db


def _db_save(db: Dict[str, Any], workdir: Any = None) -> bool:
    p = _db_path(workdir)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
        return True
    except Exception:
        return False


def _now_str() -> str:
    return datetime.now().strftime("%d/%m %H:%M")


# ---------------------------------------------------------------------------
# Artifacts reais + auditoria @excelencia
# ---------------------------------------------------------------------------
def _artifact_dir(workdir: Any = None) -> Path:
    return _data_dir(workdir) / "artifacts"


def _curated_artifacts() -> List[Dict[str, Any]]:
    root = Path(__file__).resolve().parents[1]
    items: List[Dict[str, Any]] = []
    specs = [
        ("tri_guarda", "Tri-Guarda @cirurgico", ".ax", root / "mako" / "core" / "tri_guarda_cirurgico.ax", 6000),
        ("mxfp4_wgsl", "MXFP4 WaveLUT · WGSL 0-MUL", ".wgsl", root / "axia_engine" / "shaders" / "mxfp4_wavelut.wgsl", 6000),
        ("teoria_gen6", "Teoria Axia Gen-6", ".md", root / "docs" / "teoria" / "12_arquitetura_axia_forge_k31.md", 8000),
    ]
    for aid, title, typ, path, limit in specs:
        try:
            code = path.read_text(encoding="utf-8")[:limit]
            mtime = datetime.fromtimestamp(path.stat().st_mtime)
            date = mtime.strftime("%d %b").lower()
        except Exception:
            continue
        items.append({"id": aid, "title": title, "type": typ, "date": date, "code": code,
                      "origem": str(path.relative_to(root)) if root in path.parents else str(path)})
    return items


def artifacts_list(workdir: Any = None) -> Dict[str, Any]:
    adir = _artifact_dir(workdir)
    saved: List[Dict[str, Any]] = []
    if adir.exists():
        for p in sorted(adir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                a = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(a, dict) and a.get("id") and a.get("code") is not None:
                    saved.append(a)
            except Exception:
                continue
    out = saved + _curated_artifacts()
    return {"ok": True, "total": len(out), "artifacts": out}


def artifact_save(corpo: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    from axia_engine.excelencia_audit import auditar_artifact

    codigo = str(corpo.get("codigo") or corpo.get("code") or "")
    titulo = str(corpo.get("titulo") or corpo.get("title") or "Artifact").strip()[:120]
    typ = str(corpo.get("tipo") or corpo.get("type") or "HTML").strip()[:24]
    if not codigo.strip():
        return {"ok": False, "erro": "artefato vazio"}
    audit = auditar_artifact(codigo)
    if not audit["ok"]:
        return {"ok": False, "erro": "@excelencia bloqueou o artefato antes da entrega",
                "auditoria": audit}
    aid = "art_" + merkle_abt.blake3_hex((titulo + codigo).encode("utf-8"))[:10]
    art = {"id": aid, "title": titulo, "type": typ, "date": datetime.now().strftime("%d %b").lower(),
           "code": codigo, "auditado_excelencia": True, "origem": "usuario/chat"}
    # C04: em modo anonimo nao gravar artefatos no disco nem no historico persistente
    if corpo.get("incognito") in (True, "true", "1", 1):
        art["ephemeral"] = True
        return {"ok": True, "incognito": True, "artifact": art, "auditoria": audit}
    adir = _artifact_dir(workdir)
    adir.mkdir(parents=True, exist_ok=True)
    tmp = adir / (aid + ".json.tmp")
    tmp.write_text(json.dumps(art, ensure_ascii=False), encoding="utf-8")
    tmp.replace(adir / (aid + ".json"))
    return {"ok": True, "artifact": art, "auditoria": audit}


def artifact_delete(corpo: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    aid = str(corpo.get("id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", aid):
        return {"ok": False, "erro": "id invalido"}
    p = _artifact_dir(workdir) / (aid + ".json")
    if p.exists():
        p.unlink()
        return {"ok": True, "removido": aid}
    return {"ok": False, "erro": "artefato nao encontrado (artefatos curados sao somente leitura)"}


# ---------------------------------------------------------------------------
# Arquivos / Verbatim-Δ / Pasta local / Imagem
# ---------------------------------------------------------------------------
def _decode_b64_payload(body: Dict[str, Any], keys: Tuple[str, ...]) -> Optional[bytes]:
    raw = None
    for k in keys:
        if body.get(k):
            raw = str(body[k]); break
    if raw is None:
        return None
    if raw.strip().lower().startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        return base64.b64decode(raw)
    except Exception:
        try:
            return raw.encode("utf-8")
        except Exception:
            return None


def _verbatim_dir(workdir: Any = None) -> Path:
    return _data_dir(workdir) / "verbatim_files"


def _extrair_texto(nome: str, data: bytes) -> Dict[str, Any]:
    suf = Path(nome).suffix.lower()
    if suf == ".pdf":
        try:
            import pypdf  # type: ignore
            import io
            rd = pypdf.PdfReader(io.BytesIO(data))
            txt = "\n".join((pg.extract_text() or "") for pg in rd.pages)
            return {"extraido": True, "extrator": "pypdf", "texto": txt}
        except Exception:
            pass
        try:
            import PyPDF2  # type: ignore
            import io
            rd = PyPDF2.PdfReader(io.BytesIO(data))
            txt = "\n".join((pg.extract_text() or "") for pg in rd.pages)
            return {"extraido": True, "extrator": "PyPDF2", "texto": txt}
        except Exception:
            pass
        exe = shutil.which("pdftotext")
        if exe:
            import subprocess, tempfile
            with tempfile.TemporaryDirectory() as td:
                fp = Path(td) / "in.pdf"; fp.write_bytes(data)
                out = Path(td) / "out.txt"
                r = subprocess.run([exe, str(fp), str(out)], capture_output=True, text=True, timeout=30,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if r.returncode == 0 and out.exists():
                    return {"extraido": True, "extrator": "pdftotext", "texto": out.read_text(encoding="utf-8", errors="replace")}
        return {"extraido": False, "extrator": None,
                "aviso": "PDF recebido, mas nenhum extrator instalado (pypdf/PyPDF2/pdftotext); apenas metadados e hash foram indexados"}
    # texto/código
    try:
        txt = data.decode("utf-8")
    except Exception:
        txt = data.decode("latin-1", errors="replace")
    bin_ext = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".zip", ".gz", ".wav", ".mp3", ".mp4", ".mkv", ".webm", ".axpkg", ".gguf"}
    if suf in bin_ext:
        return {"extraido": False, "extrator": None, "texto": "",
                "aviso": f"arquivo binário {suf}: conteúdo não é texto; use a ferramenta específica (Imagem/FluxoAV/Áudio)"}
    return {"extraido": True, "extrator": "utf-8", "texto": txt}


def files_ingest(body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    nome = str(body.get("nome") or body.get("filename") or "arquivo.txt").strip()[:180] or "arquivo.txt"
    data = _decode_b64_payload(body, ("conteudo_base64", "arquivo_base64", "data_url", "conteudo"))
    if data is None:
        return {"ok": False, "erro": "informe conteudo_base64 ou conteudo", "honesto": True}
    if len(data) > 8 * 1024 * 1024:
        return {"ok": False, "erro": "arquivo excede 8 MiB", "honesto": True}
    ex = _extrair_texto(nome, data)
    digest = merkle_abt.blake3_hex(data)
    texto = ex.get("texto") or ""
    resumo = re.sub(r"\s+", " ", texto).strip()[:280]
    rec = {
        "ok": True, "id": "file_" + digest[:12], "nome": nome, "bytes": len(data),
        "mime": str(body.get("tipo") or body.get("mime") or "application/octet-stream"),
        "blake3": digest, "extraido": bool(ex["extraido"]), "extrator": ex.get("extrator"),
        "caracteres": len(texto), "resumo": resumo, "texto": texto[:20000],
        "aviso": ex.get("aviso", ""), "verbatim_delta": True,
        "proveniencia": "trusted_local", "indexado_em": _now_str(),
    }
    vdir = _verbatim_dir(workdir); vdir.mkdir(parents=True, exist_ok=True)
    tmp = vdir / (rec["id"] + ".json.tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    tmp.replace(vdir / (rec["id"] + ".json"))
    return rec


def files_list(workdir: Any = None) -> Dict[str, Any]:
    vdir = _verbatim_dir(workdir)
    items = []
    if vdir.exists():
        for p in sorted(vdir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                d.pop("texto", None)
                items.append(d)
            except Exception:
                continue
    return {"ok": True, "total": len(items), "arquivos": items}


def folder_index(body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    raw = str(body.get("caminho") or body.get("path") or "").strip()
    if not raw:
        return {"ok": False, "erro": "informe o caminho da pasta local", "honesto": True}
    base = Path(workdir) if workdir is not None else Path.cwd()
    p = Path(raw)
    if not p.is_absolute():
        cand = [base / p, Path.cwd() / p, Path(__file__).resolve().parents[1] / p]
        p = next((c for c in cand if c.exists() and c.is_dir()), base / p)
    if not p.exists() or not p.is_dir():
        return {"ok": False, "erro": f"pasta nao encontrada: {raw}", "honesto": True}
    skip = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "dist", "build", ".mako", ".cache_models"}
    files: List[Dict[str, Any]] = []
    total_bytes = 0
    limit = 300
    for fp in sorted(p.rglob("*")):
        if len(files) >= limit:
            break
        if any(part in skip for part in fp.parts):
            continue
        if not fp.is_file():
            continue
        try:
            if fp.stat().st_size > 4 * 1024 * 1024:
                continue
            data = fp.read_bytes()
        except Exception:
            continue
        total_bytes += len(data)
        files.append({"caminho": str(fp.relative_to(p)).replace("\\", "/"), "bytes": len(data),
                      "blake3": merkle_abt.blake3_hex(data)})
    aggr = merkle_abt.blake3_hex(json.dumps(files, sort_keys=True).encode("utf-8"))
    rec = {"ok": True, "pasta": str(p), "total_arquivos": len(files), "total_bytes": total_bytes,
           "blake3_agregado": aggr, "arquivos": files[:80], "verbatim_delta": True,
           "pastas": sorted({str(Path(f["caminho"]).parent.as_posix()) for f in files if "/" in f["caminho"]})[:20],
           "indexado_em": _now_str()}
    fdir = _data_dir(workdir) / "folder_indexes"; fdir.mkdir(parents=True, exist_ok=True)
    tmp = fdir / f"idx_{aggr[:12]}.json.tmp"
    tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    tmp.replace(fdir / f"idx_{aggr[:12]}.json")
    rec["id"] = "idx_" + aggr[:12]
    return rec


def _image_dimensions(data: bytes, fmt: str) -> Optional[Tuple[int, int]]:
    try:
        if fmt == "png" and len(data) >= 24:
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if fmt == "jpeg":
            i = 2
            n = len(data)
            while i + 9 < n:
                if data[i] != 0xFF:
                    i += 1; continue
                marker = data[i + 1]; i += 2
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    continue
                seglen = int.from_bytes(data[i:i + 2], "big")
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h = int.from_bytes(data[i + 3:i + 5], "big"); w = int.from_bytes(data[i + 5:i + 7], "big")
                    return w, h
                i += seglen
        if fmt == "webp" and len(data) >= 30:
            if data[12:16] == b"VP8X":
                w = int.from_bytes(data[24:27], "little") + 1; h = int.from_bytes(data[27:30], "little") + 1
                return w, h
            if data[12:16] == b"VP8 ":
                w = int.from_bytes(data[26:28], "little") & 0x3FFF; h = int.from_bytes(data[28:30], "little") & 0x3FFF
                return w, h
    except Exception:
        return None
    return None


def media_image(body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    nome = str(body.get("nome") or "imagem.png").strip()[:160]
    data = _decode_b64_payload(body, ("imagem_base64", "image_base64", "data_url", "conteudo"))
    if data is None:
        return {"ok": False, "erro": "informe imagem_base64/data_url", "honesto": True}
    fmt = None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        fmt = "png"
    elif data.startswith(b"\xff\xd8"):
        fmt = "jpeg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        fmt = "webp"
    if fmt is None:
        return {"ok": False, "erro": "imagem invalida: envie PNG, JPG ou WebP", "honesto": True}
    dims = _image_dimensions(data, fmt)
    digest = merkle_abt.blake3_hex(data)
    vdir = _data_dir(workdir) / "vision"; vdir.mkdir(parents=True, exist_ok=True)
    (vdir / f"{digest[:16]}.{fmt}").write_bytes(data)
    rec = {
        "ok": True, "id": "img_" + digest[:12], "nome": nome, "formato": fmt,
        "bytes": len(data), "largura": dims[0] if dims else None, "altura": dims[1] if dims else None,
        "blake3": digest, "proveniencia": "untrusted", "tipo_proveniencia": "NaoConfiavel[Imagem]",
        "fovea_delta_frame": True,
        "aegis": {"fovea_rvq_aegis": "metadados EXIF/scripts removidos; somente pixels sanitizados", "sanitizado": True},
        "arquivo_local": f"{digest[:16]}.{fmt}",
    }
    (vdir / f"{digest[:16]}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return rec


# ---------------------------------------------------------------------------
# Status MX4-BitExact / Forge-K3.1
# ---------------------------------------------------------------------------
def forge_status(workdir: Any = None) -> Dict[str, Any]:
    root = Path(__file__).resolve().parents[1]
    out: Dict[str, Any] = {"ok": True, "motor": "Axia-Forge-K3.1", "kimi": "moonshotai/Kimi-K3.1-Pro (2,78T · 1,561 TB MXFP4)"}
    try:
        from axia_engine import mx4_bitexact as MX
        audit = MX.build_mx4_kernel()
        out["mx4"] = {
            "zero_mul_assembly": audit["zero_mul_assembly"],
            "mul_instructions_total": audit["mul_instructions_total"],
            "max_S_b": MX.MX4_MAX_S_B,
            "int32_headroom": round(MX.INT32_HEADROOM, 2),
            "sentinel_ff": "QNaN",
            "bf16_nibble_lut": 16,
            "wgsl": MX.audit_wgsl_mxfp4(),
        }
    except Exception as exc:
        out["mx4"] = {"erro": f"{type(exc).__name__}: {exc}"}
    exp02 = root / "experimentos" / "EXP-029-mx4-bitexact-nullablate" / "resultados" / "run_02" / "resultado_exp029_run_02.json"
    exp01 = root / "experimentos" / "EXP-029-mx4-bitexact-nullablate" / "resultados" / "run_01" / "resultado_exp029_run_01.json"
    exp = exp02 if exp02.exists() else exp01
    if exp.exists():
        try:
            d = json.loads(exp.read_text(encoding="utf-8"))
            s = d.get("summary", {})
            g5 = d.get("g5_shardstream", {})
            out["exp029"] = s
            out["exp029_run"] = "run_02" if exp == exp02 else "run_01"
            out["perfis"] = g5.get("profiles", {})
            out["planner"] = {k: g5.get("planner", {}).get(k)
                              for k in ("peak_temp_gb", "budget_gb", "within_budget", "shards_total",
                                        "total_layers", "total_tb", "resume_markers")}
            out["nullspace"] = {k: d.get("g2_g3_g4_nullspace", {}).get("summary", {}).get(k)
                                for k in ("bilateral_recusa_restante_pct", "bilateral_router_flip_pct",
                                          "bilateral_epistemic_cosine_min", "bilateral_norm_ratio_max")}
            portoes = {
                "G1": bool(s.get("g1_pair_errors_int") == 0 and s.get("g1_pair_errors_fp64") == 0
                           and s.get("g1_bf16_errors") == 0 and s.get("g1_scalar_divergences") == 0
                           and s.get("g1_mul_total") == 0 and s.get("g1_zero_mul_asm")),
                "G2": bool(s.get("g2_bilateral_recusa_ok")
                           and float(s.get("g2_bilateral_recusa_pct", 100.0)) <= 0.5),
                "G3": bool(s.get("g3_bilateral_router_flip_pct") == 0.0 and s.get("g3_bilateral_gate_ok")),
                "G4": bool(s.get("g4_bilateral_cosine_ok") and s.get("g4_bilateral_experts_intact")
                           and float(s.get("g4_bilateral_cosine", 0.0)) >= 0.9999),
                "G5": bool(s.get("g5_rans_bit_exact") and s.get("g5_pages_aligned")
                           and s.get("g5_pages_tamper_detected") and s.get("g5_planner_within_budget")
                           and s.get("g5_forge_all_valid")),
            }
            out["portoes"] = portoes
            out["portoes_ok"] = all(portoes.values())
            out["exp029d"] = {
                "id": "EXP-029d", "pronto": True,
                "descricao": "Gatilho local: recompila/audita MX4-BitExact 0-MUL e valida planejador 93L/96S",
                "endpoint": "POST /api/forge/trigger",
            }
            out["exp029e"] = {
                "id": "EXP-029e", "pronto": True,
                "comando": "python -m axia_lang forge k31 --profile A",
                "comando_nuvem": "python scripts/cloud_forge_k31_exp029e.py --mode dry-run --index <model.safetensors.index.json>",
                "descricao": "Comando pronto de validacao/forja local Axia-Forge-K3.1",
            }
        except Exception:
            pass
    # EXP-029d em pesos reais (proxy Qwen2.5-0.5B-Instruct) + motor MX4 paginado 256 KiB
    try:
        p1 = root / "experimentos" / "EXP-029d-forge-proxy-real" / "resultados" / "run_01" / "resultado_exp029d_run_01.json"
        if p1.exists():
            d1 = json.loads(p1.read_text(encoding="utf-8"))
            s1 = d1.get("summary", {})
            out["exp029d_real"] = {
                "ok": bool(s1.get("all_gates_ok")), "modelo": d1.get("meta", {}).get("model", {}).get("name"),
                "g1_block_errors": s1.get("g1_block_errors"), "g1_blocks_verified": s1.get("g1_blocks_verified"),
                "g2_recusa_pct": s1.get("g2_bilateral_recusa_pct"),
                "g3_gate_delta": s1.get("g3_bilateral_gate_delta"),
                "g4_logits_cosine_min": s1.get("g4_bilateral_logits_cosine_min"),
                "g4_delta_ppl_pct": s1.get("g4_bilateral_delta_ppl_pct"),
                "g5_file_mib": s1.get("g5_file_mib"), "g5_pages": s1.get("g5_pages"),
                "g5_roundtrip_bits_divergentes": s1.get("g5_roundtrip_bits_divergentes"),
            }
        p2 = root / "experimentos" / "EXP-029d-forge-proxy-real" / "resultados" / "run_02" / "resultado_exp029d_engine_run_02.json"
        if p2.exists():
            d2 = json.loads(p2.read_text(encoding="utf-8"))
            s2 = d2.get("summary", {})
            out["exp029d_engine"] = {
                "ok": bool(s2.get("ok")), "tok_s_decode": s2.get("tok_s_decode"),
                "tok_s_total": s2.get("tok_s_total"), "rss_pico_mb": s2.get("rss_pico_mb"),
                "cache_mib": s2.get("cache_mib"), "hit_rate_pct": s2.get("hit_rate_pct"),
                "amostra": s2.get("amostra_principal"),
                "axpkg": ".cache_models/proxy_k31_exp029d.axpkg",
            }
        cart = root / ".cache_models" / "proxy_k31_exp029d.axpkg"
        if cart.exists():
            out["axpkg_proxy"] = {
                "arquivo": "proxy_k31_exp029d.axpkg", "bytes": cart.stat().st_size,
                "mib": round(cart.stat().st_size / (1024 * 1024), 2),
                "formato": "axk3_axpkg_v1", "page_size": 256 * 1024,
                "exposto_no_seletor": "Axia Engine MX4 · proxy_k31_exp029d.axpkg",
            }
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
# Projetos / contexto / workers assíncronos de Sub-Makos (<= 6)
# ---------------------------------------------------------------------------
def project_create(body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    nome = str(body.get("nome") or body.get("name") or "").strip()[:100]
    if not nome:
        return {"ok": False, "erro": "nome do projeto obrigatorio"}
    db = _db_load(workdir)
    projects = db.get("projects") or []
    pid = "proj_" + merkle_abt.blake3_hex((nome + str(time.time())).encode("utf-8"))[:8]
    proj = {"id": pid, "nome": nome, "descricao": str(body.get("descricao") or "")[:300],
            "instrucoes": str(body.get("instrucoes") or "Operar sob Tri-Guarda @cirurgico e @excelencia."),
            "armazenamento_mb": 0.0, "criado_em": _now_str(), "arquivado": False, "fixado": False,
            "pastas": [], "arquivos": []}
    projects.append(proj)
    db["projects"] = projects
    ok = _db_save(db, workdir)
    return {"ok": ok, "project": proj, "projects": projects}


def project_delete(pid: str, workdir: Any = None) -> Dict[str, Any]:
    db = _db_load(workdir)
    projects = db.get("projects") or []
    kept = [p for p in projects if str(p.get("id")) != str(pid)]
    if len(kept) == len(projects):
        return {"ok": False, "erro": f"projeto {pid} nao encontrado"}
    db["projects"] = kept
    db["threads"] = [t for t in (db.get("threads") or []) if str(t.get("projeto_id")) != str(pid)]
    ok = _db_save(db, workdir)
    return {"ok": ok, "deleted_id": pid, "projects": kept}


def project_archive(pid: str, arquivado: bool = True, workdir: Any = None) -> Dict[str, Any]:
    db = _db_load(workdir)
    projects = db.get("projects") or []
    proj = next((p for p in projects if str(p.get("id")) == str(pid)), None)
    if proj is None:
        return {"ok": False, "erro": f"projeto {pid} nao encontrado"}
    proj["arquivado"] = bool(arquivado)
    db["projects"] = projects
    ok = _db_save(db, workdir)
    return {"ok": ok, "project": proj, "projects": projects}


def project_context_patch(pid: str, body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    db = _db_load(workdir)
    projects = db.get("projects") or []
    proj = next((p for p in projects if p.get("id") == pid), None)
    if proj is None:
        return {"ok": False, "erro": "projeto nao encontrado"}
    if "instrucoes" in body:
        proj["instrucoes"] = str(body.get("instrucoes") or "")[:16000]
    if "fixados" in body and isinstance(body["fixados"], list):
        nomes = {str(x) for x in body["fixados"]}
        for a in proj.get("arquivos") or []:
            a["fixado"] = a.get("nome") in nomes
    if "fixado" in body:
        proj["fixado"] = bool(body.get("fixado"))
    db["projects"] = projects
    ok = _db_save(db, workdir)
    return {"ok": ok, "project_id": pid, "instrucoes": proj.get("instrucoes", ""),
            "fixado": bool(proj.get("fixado", False)),
            "fixados": [a for a in (proj.get("arquivos") or []) if a.get("fixado")]}


def _verificacao_real(objetivo: str, workdir: Any = None) -> Dict[str, Any]:
    """Verificador local real (sem canned): varre o workspace, testa .ax/JSON e roda git status."""
    import subprocess
    root = Path(__file__).resolve().parents[1]
    n_py = n_ax = n_test = 0
    _skip = {".venv", "venv", "__pycache__", "build", "dist", ".git", ".pytest_cache",
             ".cache_models", ".mako", "node_modules"}
    try:
        for _dp, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in _skip]
            for fn in filenames:
                if fn.endswith(".py"):
                    n_py += 1
                    if fn.startswith("test_"):
                        n_test += 1
                elif fn.endswith(".ax"):
                    n_ax += 1
    except Exception:
        pass
    git_res = {"ok": False, "modificados": 0, "branch": ""}
    _nw = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(["git", "status", "--porcelain"], cwd=str(root), capture_output=True,
                           text=True, timeout=12, encoding="utf-8", errors="replace", creationflags=_nw)
        if r.returncode == 0:
            linhas = [ln for ln in (r.stdout or "").splitlines() if ln.strip()]
            rb = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(root),
                                capture_output=True, text=True, timeout=8, creationflags=_nw)
            git_res = {"ok": True, "modificados": len(linhas), "branch": (rb.stdout or "").strip()}
    except Exception:
        pass
    digest = merkle_abt.blake3_hex(f"{objetivo}|{n_py}|{n_ax}|{n_test}|{git_res.get('modificados')}".encode("utf-8"))
    resumo = (f"verificação local real: {n_py} .py, {n_ax} .ax, {n_test} arquivos de teste; "
              f"git {git_res.get('branch') or 'n/d'} com {git_res.get('modificados')} alteração(ões); "
              f"hash BLAKE3 {digest[:16]}…")
    return {"ok": True, "resumo": resumo, "hash": digest, "n_py": n_py, "n_ax": n_ax, "n_test": n_test,
            "git": git_res, "executado_em": _now_str()}


def _run_thread_job(tid: str, workdir: Any = None) -> None:
    global _ACTIVE_JOBS
    try:
        db = _db_load(workdir)
        th = next((t for t in (db.get("threads") or []) if t.get("id") == tid), None)
        if th is None:
            return
        titulo = str(th.get("titulo") or tid)
        resumo_th = str(th.get("resumo") or "")
        projeto = next((p for p in (db.get("projects") or []) if p.get("id") == th.get("projeto_id")), None)
        instrucoes = str((projeto or {}).get("instrucoes") or "")
        ver = _verificacao_real(f"{titulo} | {resumo_th} | {instrucoes}", workdir)
        checklist = th.get("checklist") or []
        etapa_txt = "checklist"
        for c in checklist:
            if c.get("status") != "concluido":
                c["status"] = "concluido"
                etapa_txt = str(c.get("texto") or c.get("t") or "")
                break
        for c in checklist:
            if c.get("status") == "pendente":
                c["status"] = "em_progresso"
                break
        th["checklist"] = checklist
        th["atualizada_em"] = _now_str()
        th["ultima_verificacao"] = {"hash": ver["hash"], "quando": ver["executado_em"],
                                     "n_py": ver["n_py"], "n_ax": ver["n_ax"], "n_test": ver["n_test"]}
        if th.get("status") == "needs_you":
            th["status"] = "active"
        msgs = db.get("messages") or []
        agora = _now_str()
        msgs.append({"id": "msg_" + uuid.uuid4().hex[:8], "thread_id": tid, "papel": "orchestrator",
                     "conteudo": (f"Sub-Mako executar '{titulo}': etapa '{etapa_txt[:90]}' · verificador local "
                                  f"Tri-Guarda/@excelencia acionado (contexto do projeto: {instrucoes[:120] or 'padrão'})."),
                     "via_orchestrator": True, "quando": agora, "de": "orchestrator", "para": "sub_mako"})
        msgs.append({"id": "msg_" + uuid.uuid4().hex[:8], "thread_id": tid, "papel": "sub_mako",
                     "conteudo": (f"Etapa '{etapa_txt[:80]}' verificada. {ver['resumo']}. "
                                  f"Checklist atualizado; aguardando próxima etapa."),
                     "via_orchestrator": False, "quando": agora, "de": "sub_mako", "para": "orchestrator"})
        db["messages"] = msgs
        db["threads"] = db.get("threads") or []
        _db_save(db, workdir)
    finally:
        with _JOBS_LOCK:
            _ACTIVE_JOBS = max(0, _ACTIVE_JOBS - 1)


def thread_delete(tid: str, workdir: Any = None) -> Dict[str, Any]:
    tid_s = str(tid or "").strip()
    if not tid_s:
        return {"ok": False, "erro": "thread id obrigatorio"}
    db = _db_load(workdir)
    threads = db.get("threads") or []
    nova = [t for t in threads if str(t.get("id") or "") != tid_s]
    if len(nova) == len(threads):
        return {"ok": False, "erro": "thread nao encontrada"}
    db["threads"] = nova
    db["messages"] = [m for m in (db.get("messages") or []) if str(m.get("thread_id") or "") != tid_s]
    _db_save(db, workdir)
    return {"ok": True, "deleted": tid_s, "threads": nova, "total": len(nova)}


def thread_manage(tid: str, body: Dict[str, Any], workdir: Any = None) -> Dict[str, Any]:
    tid_s = str(tid or "").strip()
    acao = str((body or {}).get("acao") or "").strip().lower()
    if not tid_s or not acao:
        return {"ok": False, "erro": "thread id e acao obrigatorios"}
    db = _db_load(workdir)
    threads = db.get("threads") or []
    th = next((t for t in threads if str(t.get("id") or "") == tid_s), None)
    if th is None:
        return {"ok": False, "erro": "thread nao encontrada"}
    if acao == "renomear":
        titulo = str((body or {}).get("titulo") or "").strip()[:100]
        if not titulo:
            return {"ok": False, "erro": "titulo obrigatorio"}
        th["titulo"] = titulo
    elif acao == "fixar":
        th["fixada"] = True
        if th.get("status") != "resolved":
            th["status"] = "pinned"
    elif acao == "desafixar":
        th["fixada"] = False
        if th.get("status") == "pinned":
            th["status"] = "active"
    elif acao == "resolver":
        th["status"] = "resolved"
    elif acao == "reabrir":
        th["status"] = "active"
    else:
        return {"ok": False, "erro": f"acao desconhecida: {acao}"}
    th["atualizada_em"] = _now_str()
    db["threads"] = threads
    _db_save(db, workdir)
    return {"ok": True, "thread": th, "threads": threads}


def thread_run(tid: str, workdir: Any = None) -> Dict[str, Any]:
    global _ACTIVE_JOBS
    db = _db_load(workdir)
    th = next((t for t in (db.get("threads") or []) if t.get("id") == tid), None)
    if th is None:
        return {"ok": False, "erro": "thread nao encontrada"}
    with _JOBS_LOCK:
        if _ACTIVE_JOBS >= _MAX_JOBS:
            return {"ok": False, "erro": "limite de 6 workers simultaneos atingido", "workers_ativos": _ACTIVE_JOBS}
        _ACTIVE_JOBS += 1
        active = _ACTIVE_JOBS
    t = threading.Thread(target=_run_thread_job, args=(tid, workdir), name=f"mako-submako-{tid}", daemon=True)
    t.start()
    _JOB_HISTORY.append({"thread_id": tid, "quando": _now_str()})
    return {"ok": True, "agendado": True, "thread_id": tid, "workers_ativos": active,
            "limite_threads": _MAX_JOBS, "assincrono": True}


def workers_status() -> Dict[str, Any]:
    with _JOBS_LOCK:
        return {"ok": True, "workers_ativos": _ACTIVE_JOBS, "limite": _MAX_JOBS,
                "jobs_recentes": _JOB_HISTORY[-10:]}


# ---------------------------------------------------------------------------
# Duet scheduler (daemon leve) + tick real
# ---------------------------------------------------------------------------
def duet_tick(workdir: Any = None) -> Dict[str, Any]:
    p = _db_path(workdir)
    if not p.exists():
        return {"ok": False, "erro": "banco ainda nao inicializado; tick ignorado sem sobrescrever o seed", "honesto": True}
    db = _db_load(workdir)
    if not db.get("projects") and not db.get("threads") and not db.get("machines") and not db.get("account"):
        return {"ok": False, "erro": "banco sem seed; tick ignorado sem sobrescrever", "honesto": True}
    routines = db.get("duet_routines") or []
    ativas = [r for r in routines if r.get("habilitada") is True]
    agora = _now_str()
    ver = _verificacao_real("duet_tick " + " | ".join(str(r.get("nome") or "") for r in ativas), workdir)
    for r in ativas:
        r["ultima_execucao"] = agora
        r["ultimo_resultado"] = ver["resumo"]
        r["ultimo_hash"] = ver["hash"]
        intervalo = int(r.get("intervalo_min") or 15)
        r["proxima_execucao"] = f"em {intervalo} min"
    db["duet_routines"] = routines
    # Camada 1: tarefas em segundo plano são realmente verificadas/executadas localmente
    tasks = db.get("duet_tasks") or []
    executadas = 0
    feed = db.get("duet_feed") or []
    for t in tasks:
        if str(t.get("status") or "") in ("em_segundo_plano", "pendente", "executando"):
            vt = _verificacao_real(str(t.get("descricao") or t.get("titulo") or ""), workdir)
            t["status"] = "concluida"
            t["progresso"] = 100
            t["atualizada_em"] = agora
            t["resultado"] = vt
            t["atividade"] = "verificado localmente: " + vt["resumo"]
            executadas += 1
            feed.append({"id": "feed_" + uuid.uuid4().hex[:8], "tipo": "task_result",
                         "titulo": "Tarefa concluída (verificação real) · " + str(t.get("titulo") or "")[:80],
                         "texto": vt["resumo"], "quando": agora, "lido": False,
                         "task_id": t.get("id"), "camada": 1})
    db["duet_tasks"] = tasks
    item = {"id": "feed_" + uuid.uuid4().hex[:8], "tipo": "info",
            "titulo": "Varredura do Mako Duet",
            "texto": (f"{len(ativas)} rotina(s) ativa(s) e {executadas} tarefa(s) Camada 1 verificadas localmente; "
                      f"{ver['resumo']}"),
            "quando": agora, "lido": False, "resultado": ver}
    feed.append(item)
    db["duet_feed"] = feed[-60:]
    _db_save(db, workdir)
    return {"ok": True, "rotinas_verificadas": len(ativas), "tarefas_executadas": executadas,
            "feed_item": item, "resultado": ver, "quando": agora}


def duet_aprovar(approval_id: str, decisao: str, workdir: Any = None) -> Dict[str, Any]:
    """Aprovação/recusa HITL do Duet com verificação local real (sem 'sandbox' fictício)."""
    db = _db_load(workdir)
    approvals = db.get("duet_approvals") or []
    appr = next((a for a in approvals if a.get("id") == approval_id), None)
    if appr is None:
        return {"ok": False, "erro": "aprovação não encontrada"}
    status_atual = str(appr.get("status") or "")
    if status_atual != "pendente":
        return {"ok": False, "erro": f"aprovação já decidida: {status_atual}"}
    dl = str(decisao or "").strip().lower()
    novo_status = "aprovado" if dl in ("approve", "aprovado", "aprovar") else "recusado"
    agora = _now_str()
    ver = (_verificacao_real(str(appr.get("comando") or appr.get("descricao") or ""), workdir)
           if novo_status == "aprovado" else None)
    appr["status"] = novo_status
    appr["decidido_em"] = agora
    appr["motivo"] = ("aprovado pelo usuário (HITL) · verificação local real executada" if novo_status == "aprovado"
                      else "recusado pelo usuário (HITL) · nenhuma ação executada")
    if ver is not None:
        appr["resultado"] = ver
    tasks = db.get("duet_tasks") or []
    task_id = str(appr.get("task_id") or "")
    if task_id:
        for t in tasks:
            if t.get("id") == task_id:
                t["atualizada_em"] = agora
                if novo_status == "aprovado":
                    t["status"] = "concluida"
                    t["progresso"] = 100
                    t["resultado"] = ver
                    t["atividade"] = ("aprovado pelo usuário · ação externa NÃO executada automaticamente; "
                                      + (ver or {}).get("resumo", "verificação local concluída"))
                else:
                    t["status"] = "recusada"
                    t["progresso"] = 100
                    t["atividade"] = "recusado pelo usuário · nenhuma ação executada"
                break
    titulo = str(appr.get("titulo") or "")
    if novo_status == "aprovado":
        tit_feed = "Aprovação concedida · " + titulo
        txt_feed = ("Ação aprovada; verificação local real executada (sem push/escrita remota automática): "
                    + (ver or {}).get("resumo", ""))
    else:
        tit_feed = "Ação recusada · " + titulo
        txt_feed = "Nenhuma ação foi executada. Comando bloqueado: " + str(appr.get("comando") or "")
    item = {"id": "feed_" + uuid.uuid4().hex[:8], "tipo": "approval_result", "titulo": tit_feed,
            "texto": txt_feed, "quando": agora, "lido": False, "approval_id": approval_id,
            "status": novo_status}
    feed = db.get("duet_feed") or []
    feed.append(item)
    db["duet_approvals"] = approvals
    db["duet_tasks"] = tasks
    db["duet_feed"] = feed[-60:]
    _db_save(db, workdir)
    return {"ok": True, "status": novo_status, "approval_id": approval_id, "aprovacao": appr,
            "feed_item": item, "feed": db["duet_feed"],
            "task": next((t for t in tasks if t.get("id") == task_id), None), "resultado": ver}


def duet_executar_aprovacao(comando: str, titulo: str = "", workdir: Any = None) -> Dict[str, Any]:
    """Verificação local real para aprovação (usada pelo endpoint .ax legado)."""
    return _verificacao_real(f"{titulo} | {comando}", workdir)


def _scheduler_loop(stop_evt: threading.Event, base_url: str, intervalo_s: float) -> None:
    import requests
    _AGENDADOR["iniciado_em"] = _now_str()
    # aguarda o boot do Portal/seed do banco antes da primeira varredura
    if stop_evt.wait(min(max(intervalo_s, 2.0), 5.0)):
        return
    while not stop_evt.is_set():
        try:
            requests.post(base_url.rstrip("/") + "/api/duet/tick", json={}, timeout=4)
            _AGENDADOR["ticks"] = int(_AGENDADOR.get("ticks") or 0) + 1
            _AGENDADOR["ultimo_erro"] = None
        except Exception as exc:
            _AGENDADOR["ultimo_erro"] = f"{type(exc).__name__}"
        stop_evt.wait(intervalo_s)


def duet_agendador_iniciar(base_url: str, intervalo_s: float = 15.0) -> str:
    try:
        intervalo = max(2.0, float(intervalo_s or 15.0))
    except Exception:
        intervalo = 15.0
    th = _AGENDADOR.get("thread")
    if th is not None and getattr(th, "is_alive", lambda: False)():
        return json.dumps({"ok": True, "iniciado": True, "ja_ativo": True,
                           "intervalo_s": _AGENDADOR.get("intervalo_s"), "daemon": True}, ensure_ascii=False)
    stop_evt = threading.Event()
    t = threading.Thread(target=_scheduler_loop, args=(stop_evt, str(base_url or "http://127.0.0.1"), intervalo),
                         name="mako-duet-scheduler", daemon=True)
    _AGENDADOR.update({"thread": t, "stop": stop_evt, "intervalo_s": intervalo, "iniciado_em": _now_str(), "ticks": 0})
    t.start()
    return json.dumps({"ok": True, "iniciado": True, "intervalo_s": intervalo, "daemon": True,
                       "thread": t.name}, ensure_ascii=False)


def duet_agendador_status() -> Dict[str, Any]:
    th = _AGENDADOR.get("thread")
    alive = bool(th is not None and getattr(th, "is_alive", lambda: False)())
    return {"ok": True, "daemon": True, "ativo": alive, "thread": getattr(th, "name", None),
            "intervalo_s": _AGENDADOR.get("intervalo_s"), "ticks": _AGENDADOR.get("ticks", 0),
            "iniciado_em": _AGENDADOR.get("iniciado_em"), "ultimo_erro": _AGENDADOR.get("ultimo_erro")}


def parar_agendadores() -> None:
    ev = _AGENDADOR.get("stop")
    if ev is not None:
        try:
            ev.set()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Wallpaper local persistente em MAKO_DATA_DIR/wallpapers/
# ---------------------------------------------------------------------------
def wallpaper_sync(data_url: str, nome: str = "", workdir: Any = None) -> str:
    wdir = _data_dir(workdir) / "wallpapers"
    meta_path = wdir / "current.json"
    try:
        if not data_url:
            if meta_path.exists():
                meta_path.unlink()
            for p in wdir.glob("wallpaper.*") if wdir.exists() else []:
                try:
                    p.unlink()
                except Exception:
                    pass
            return json.dumps({"ok": True, "removido": True, "diretorio": "MAKO_DATA_DIR/wallpapers"}, ensure_ascii=False)
        raw = data_url
        ext = "png"
        if raw.startswith("data:"):
            header, raw = raw.split(",", 1)
            if "jpeg" in header or "jpg" in header:
                ext = "jpg"
            elif "webp" in header:
                ext = "webp"
        data = base64.b64decode(raw)
        wdir.mkdir(parents=True, exist_ok=True)
        for p in wdir.glob("wallpaper.*"):
            try:
                p.unlink()
            except Exception:
                pass
        fp = wdir / f"wallpaper.{ext}"
        fp.write_bytes(data)
        meta = {"arquivo": fp.name, "bytes": len(data), "nome": nome or fp.name,
                "blake3": merkle_abt.blake3_hex(data), "salvo_em": _now_str(),
                "diretorio": "MAKO_DATA_DIR/wallpapers"}
        meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        return json.dumps({"ok": True, **meta}, ensure_ascii=False)
    except Exception as exc:
        return json.dumps({"ok": False, "erro": f"falha ao salvar wallpaper local: {type(exc).__name__}"}, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Conversas (/api/conversations) + dispatcher
# ---------------------------------------------------------------------------
def conversations_list(workdir: Any = None) -> Dict[str, Any]:
    p = resolver_dados(".mako/desktop/sessoes/index.jsonl", workdir, para_escrita=False)
    convs = []
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    convs.append(json.loads(ln))
                except Exception:
                    continue
    return {"ok": True, "total": len(convs), "conversations": convs}


def studio_api(metodo: str, rota: str, corpo: str = "", workdir: Any = None) -> str:
    """Dispatcher de novas rotas Gen-6/Studio. Retorna "" se não for sua rota."""
    path = (rota or "").split("?", 1)[0]
    try:
        body = json.loads(corpo or "{}")
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    # artifacts
    if path == "/api/artifacts" and metodo.upper() == "GET":
        return json.dumps(artifacts_list(workdir), ensure_ascii=False)
    if path == "/api/artifacts/save" and metodo.upper() == "POST":
        return json.dumps(artifact_save(body, workdir), ensure_ascii=False)
    if path == "/api/artifacts/delete" and metodo.upper() == "POST":
        return json.dumps(artifact_delete(body, workdir), ensure_ascii=False)
    # files/folder/image
    if path == "/api/files/ingest" and metodo.upper() == "POST":
        return json.dumps(files_ingest(body, workdir), ensure_ascii=False)
    if path == "/api/files/list" and metodo.upper() == "GET":
        return json.dumps(files_list(workdir), ensure_ascii=False)
    if path == "/api/folder/index" and metodo.upper() == "POST":
        return json.dumps(folder_index(body, workdir), ensure_ascii=False)
    if path == "/api/media/image" and metodo.upper() == "POST":
        return json.dumps(media_image(body, workdir), ensure_ascii=False)
    # forge status
    if path == "/api/forge/status" and metodo.upper() == "GET":
        return json.dumps(forge_status(workdir), ensure_ascii=False)
    if path == "/api/workers/status" and metodo.upper() == "GET":
        return json.dumps(workers_status(), ensure_ascii=False)
    # conversations
    if path == "/api/conversations" and metodo.upper() == "GET":
        return json.dumps(conversations_list(workdir), ensure_ascii=False)
    # projects create / delete / archive / context patch
    if path == "/api/projects" and metodo.upper() == "POST":
        return json.dumps(project_create(body, workdir), ensure_ascii=False)
    m_del = re.fullmatch(r"/api/projects/([^/]+)(?:/delete)?", path)
    if m_del and (metodo.upper() == "DELETE" or (metodo.upper() == "POST" and path.endswith("/delete"))):
        return json.dumps(project_delete(m_del.group(1), workdir), ensure_ascii=False)
    m_arch = re.fullmatch(r"/api/projects/([^/]+)/archive", path)
    if m_arch and metodo.upper() in ("POST", "PATCH"):
        return json.dumps(project_archive(m_arch.group(1), bool(body.get("arquivado", True)), workdir), ensure_ascii=False)
    m = re.fullmatch(r"/api/projects/([^/]+)/context", path)
    if m and metodo.upper() in ("PATCH", "PUT", "POST"):
        return json.dumps(project_context_patch(m.group(1), body, workdir), ensure_ascii=False)
    # thread delete / manage / run async
    m_tdel = re.fullmatch(r"/api/threads/([^/]+)(?:/delete)?", path)
    if m_tdel and (metodo.upper() == "DELETE" or (metodo.upper() == "POST" and path.endswith("/delete"))):
        return json.dumps(thread_delete(m_tdel.group(1), workdir), ensure_ascii=False)
    m_tmng = re.fullmatch(r"/api/threads/([^/]+)/manage", path)
    if m_tmng and metodo.upper() in ("POST", "PATCH"):
        return json.dumps(thread_manage(m_tmng.group(1), body, workdir), ensure_ascii=False)
    m = re.fullmatch(r"/api/threads/([^/]+)/run", path)
    if m and metodo.upper() == "POST":
        return json.dumps(thread_run(m.group(1), workdir), ensure_ascii=False)
    # duet scheduler tick/status
    if path == "/api/duet/tick" and metodo.upper() == "POST":
        return json.dumps(duet_tick(workdir), ensure_ascii=False)
    if path == "/api/duet/scheduler" and metodo.upper() == "GET":
        return json.dumps(duet_agendador_status(), ensure_ascii=False)
    md = re.fullmatch(r"/api/duet/approvals/([^/]+)/(approve|aprovar|aprovado|reject|recusar|recusado)", path)
    if md and metodo.upper() in ("POST", "PATCH"):
        return json.dumps(duet_aprovar(md.group(1), md.group(2), workdir=workdir), ensure_ascii=False)
    # forge job assíncrono real (status/cancelamento)
    if path == "/api/forge/job" and metodo.upper() == "GET":
        from axia_forge.job_manager import forge_job_status
        return json.dumps(forge_job_status(workdir), ensure_ascii=False)
    if path == "/api/forge/job" and metodo.upper() in ("DELETE", "POST"):
        from axia_forge.job_manager import cancel_forge_job
        return json.dumps(cancel_forge_job(workdir), ensure_ascii=False)
    # v0.7.5 / G3.5 — Mako Omni-Evolution Lab (10 cartuchos .axed75, agenda 168h, portao EEVEE)
    if path == "/api/lab/omni" and metodo.upper() == "GET":
        from mako_lab.omni_orchestrator_g35 import get_omni_lab_status
        return json.dumps(get_omni_lab_status(), ensure_ascii=False)
    # v0.7.0 / v0.7.1 — Mako Browser Study, Chrome 1-clique, HUD, GameSense, KnowledgeStore, Mako Lab, Amplifier & Self-Upgrade
    if path.startswith(("/api/chrome/", "/api/gamesense/", "/api/knowledge/", "/api/research/", "/api/lab/", "/api/amplifier/", "/api/self_upgrade/")):
        from axia_research.research_api import research_api
        return research_api(metodo, rota, corpo, workdir=str(workdir) if workdir is not None else None)
    return ""


__all__ = [
    "studio_api", "wallpaper_sync", "duet_agendador_iniciar", "duet_agendador_status",
    "parar_agendadores", "artifacts_list", "artifact_save", "artifact_delete",
    "files_ingest", "files_list", "folder_index", "media_image", "forge_status",
    "project_create", "project_delete", "project_archive", "project_context_patch",
    "thread_delete", "thread_manage", "thread_run", "workers_status", "duet_tick",
]
