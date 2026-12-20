#!/usr/bin/env python3
"""EXP-029e — Axia-Forge-K3.1 Cloud Kit para `moonshotai/Kimi-K3.1-Pro`.

Kit nuvem (custo zero local no dry-run) que lê `model.safetensors.index.json`
(93 camadas / 96 shards / 1,561 TB MXFP4 / W_gate 896 experts), planeja
temporários <= 80 GiB, executa os 5 portões no dry-run e, no modo full,
baixa SOMENTE os shards das camadas L19–L20 em subprocesso isolado, valida
W_gate 896 experts no header real dos shards e forja L19–L20 com rANS
bit-exato + páginas 256 KiB seladas BLAKE3.

Modos:
    python scripts/cloud_forge_k31_exp029e.py --mode dry-run --index caminho/model.safetensors.index.json
    python scripts/cloud_forge_k31_exp029e.py --dry-run-plan --index indice_simulado.json
    python scripts/cloud_forge_k31_exp029e.py --mode full --profile A --index ... --shards-dir ...
    python scripts/cloud_forge_k31_exp029e.py --mode full --profile A --index ... --force

Trava: `--mode full` exige `resultado_exp029e_dryrun.json` aprovado com o mesmo
fingerprint do índice; sem isso, somente com `--force` explícito.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from axia_forge import shardstream_k31 as SS  # noqa: E402
from axia_forge.nullspace_moe_abliteration import compose_g_rms  # noqa: E402
from axia_lang import merkle_abt  # noqa: E402

EXP_DIR = ROOT / "experimentos" / "EXP-029e-kimi-k31-cloud-kit"
DEFAULT_OUT = EXP_DIR / "resultados" / "run_01"
DEFAULT_MODEL = "moonshotai/Kimi-K3.1-Pro"
FOCUS_LAYERS_DEFAULT = (19, 20)
BUDGET_BYTES = SS.BUDGET_BYTES_DEFAULT  # 80 GiB
EXPECTED_LAYERS = 93
EXPECTED_SHARDS = 96
EXPECTED_EXPERTS = 896
TOTAL_KIMI_BYTES = int(SS.KIMI_K31["total_bytes"])
_LAYER_RE = re.compile(r"(?:^|\.)layers?\.(\d+)\.")
_GATE_KEY_RE = re.compile(r"(?:^|\.)(?:block_sparse_moe\.gate|mlp\.gate|moe\.gate|router)\.weight$")
EXPERTS_KEYS = ("n_routed_experts", "num_routed_experts", "n_experts", "num_experts",
                "moe_num_experts", "num_local_experts", "experts")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _layer_of(tensor_name: str) -> int:
    m = _LAYER_RE.search(tensor_name)
    return int(m.group(1)) if m else -1


def load_index(path_or_obj: Any) -> Dict[str, Any]:
    if isinstance(path_or_obj, dict):
        return path_or_obj
    p = Path(str(path_or_obj))
    if not p.exists():
        raise FileNotFoundError(f"indice safetensors ausente: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def index_fingerprint(index: Dict[str, Any], model: str) -> str:
    blob = json.dumps({"model": model, "index": index}, ensure_ascii=False,
                      sort_keys=True, separators=(",", ":")).encode("utf-8")
    return merkle_abt.blake3_hex(blob)


def index_topology(index: Dict[str, Any]) -> Dict[str, Any]:
    wm = index.get("weight_map") or {}
    layers: Dict[int, List[str]] = {}
    shards_by_layer: Dict[int, set] = {}
    for tensor, shard in wm.items():
        li = _layer_of(str(tensor))
        layers.setdefault(li, []).append(str(tensor))
        shards_by_layer.setdefault(li, set()).add(str(shard))
    shards = sorted({str(s) for s in wm.values()})
    meta = index.get("metadata") or {}
    total_size = int(meta.get("total_size") or 0)
    if not total_size:
        sizes = meta.get("shard_sizes") or {}
        total_size = int(sum(int(v) for v in sizes.values())) if sizes else 0
    return {
        "layers": sorted(l for l in layers if l >= 0),
        "global_tensors": len(layers.get(-1, [])),
        "shards": shards,
        "shards_by_layer": {l: sorted(v) for l, v in shards_by_layer.items() if l >= 0},
        "all_layer_shards": sorted(shards_by_layer.get(-1, set())),
        "total_size_meta": total_size,
        "tensors": len(wm),
    }


def _extract_experts_from_obj(obj: Any, path: str = "") -> Optional[Tuple[str, int]]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in EXPERTS_KEYS and isinstance(v, (int, float)) and int(v) > 0:
                return f"{path}{k}", int(v)
        for k, v in obj.items():
            got = _extract_experts_from_obj(v, f"{path}{k}.")
            if got:
                return got
    return None


def _read_safetensors_header(path: Path) -> Dict[str, Any]:
    with path.open("rb") as f:
        raw = f.read(8)
        if len(raw) != 8:
            raise ValueError("header safetensors truncado")
        n = int.from_bytes(raw, "little")
        if n <= 0 or n > 64 * 1024 * 1024:
            raise ValueError(f"header safetensors invalido: {n}")
        hdr = json.loads(f.read(n).decode("utf-8"))
    return {k: v for k, v in hdr.items() if k != "__metadata__"}


def verify_w_gate_896(index: Dict[str, Any], config_path: Optional[Path] = None,
                      shards_dirs: Sequence[Path] = ()) -> Dict[str, Any]:
    """Portão G4: W_gate com 896 experts (evidência real: config, metadata ou header do shard)."""
    meta = index.get("metadata") or {}
    sources: List[str] = []
    if config_path and Path(config_path).exists():
        try:
            cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
            got = _extract_experts_from_obj(cfg)
            if got:
                sources.append(f"config.json:{got[0]}")
                if got[1] == EXPECTED_EXPERTS:
                    return {"ok": True, "experts": got[1], "fonte": sources[-1],
                            "detalhe": f"config.json declara {got[1]} experts roteados"}
        except Exception as exc:
            sources.append(f"config.json:erro:{exc}")
    got = _extract_experts_from_obj(meta)
    if got:
        sources.append(f"index.metadata:{got[0]}")
        if got[1] == EXPECTED_EXPERTS:
            return {"ok": True, "experts": got[1], "fonte": sources[-1],
                    "detalhe": f"metadata do indice declara {got[1]} experts roteados"}
    wm = index.get("weight_map") or {}
    gate_tensors = sorted((str(t), str(sh)) for t, sh in wm.items()
                          if ".gate." in str(t) or _GATE_KEY_RE.search(str(t)))
    gate_tensors = [(t, sh) for t, sh in gate_tensors if "gate_proj" not in t]
    for tensor, shard in gate_tensors[:12]:
        for d in shards_dirs:
            p = Path(d) / shard
            if not p.exists():
                continue
            try:
                hdr = _read_safetensors_header(p)
            except Exception as exc:
                sources.append(f"header:{shard}:erro:{exc}")
                continue
            ent = hdr.get(tensor)
            if not ent:
                continue
            shape = [int(x) for x in ent.get("shape", [])]
            if shape and shape[0] == EXPECTED_EXPERTS:
                return {"ok": True, "experts": int(shape[0]), "shape": shape,
                        "fonte": f"shard_header:{shard}:{tensor}", "tensor": tensor,
                        "detalhe": f"header real do shard confirma shape {shape}"}
            sources.append(f"shard_header:{shard}:{tensor}:shape={shape}")
            return {"ok": False, "experts": int(shape[0]) if shape else None, "shape": shape,
                    "fonte": f"shard_header:{shard}:{tensor}", "tensor": tensor,
                    "erro": f"W_gate {shape} nao tem {EXPECTED_EXPERTS} experts", "tentativas": sources}
    return {"ok": False, "experts": None,
            "erro": (f"W_gate {EXPECTED_EXPERTS} experts nao verificavel: forneca config.json, "
                     "metadata do indice ou shards locais com header safetensors"),
            "tentativas": sources}


def rmsnorm_aware_plan(index: Dict[str, Any],
                       focus_layers: Sequence[int] = FOCUS_LAYERS_DEFAULT) -> Dict[str, Any]:
    """Fix RMSNorm-aware: G_rms = G * rms_norm_weight_next[None, :].

    Preserva G?(??(x+?x)) == G?(??x) para ?x em ker(G_rms), mantendo a
    ordena??o argmax/top-k ap?s RMSNorm. Inclui self-check num?rico exato.
    """
    wm = index.get("weight_map") or {}
    focos = []
    for l in focus_layers:
        nxt = int(l) + 1
        candidates = sorted(t for t in wm if f".layers.{nxt}." in f".{t}" and ("input_layernorm.weight" in t))
        if not candidates:
            candidates = sorted(t for t in wm if f"layers.{nxt}." in t and
                                ("layernorm.weight" in t or t.endswith("norm.weight")))
        focos.append({"camada_editada": int(l), "camada_seguinte": nxt,
                      "rms_gain_tensors": candidates[:6],
                      "presente_no_indice": bool(candidates)})
    rng = np.random.default_rng(6331)
    G = rng.normal(size=(8, 24))
    gamma = np.abs(rng.normal(size=24)) + 0.5
    G_rms = compose_g_rms(G, gamma)
    vt = np.linalg.svd(G_rms, full_matrices=True)[2]
    K = vt[min(G_rms.shape) if G_rms.shape[0] < G_rms.shape[1] else G_rms.shape[1]:].T
    delta = K @ rng.normal(size=K.shape[1]) if K.size else np.zeros(24)
    resid = float(np.max(np.abs(G_rms @ delta)))
    ident = float(np.max(np.abs(G @ (gamma[None, :] * delta[None, :]).T)))
    return {
        "ok": bool(resid < 1e-10 and ident < 1e-10),
        "formula": "G_rms = G * rms_norm_weight_next[None, :]",
        "identidade": "G?(??(x+?x)) == G?(??x) para ?x em ker(G_rms)",
        "numeric_check_max_abs": max(resid, ident),
        "focos": focos,
        "todos_presentes_no_indice": bool(all(f["presente_no_indice"] for f in focos)),
    }


def make_plan(index: Dict[str, Any], model: str = DEFAULT_MODEL,
              focus_layers: Sequence[int] = FOCUS_LAYERS_DEFAULT,
              budget_bytes: int = BUDGET_BYTES) -> Dict[str, Any]:
    topo = index_topology(index)
    meta = dict(index.get("metadata") or {})
    shards = topo["shards"]
    shard_sizes: Dict[str, int] = {}
    estimado = False
    raw_sizes = meta.get("shard_sizes")
    if isinstance(raw_sizes, dict) and raw_sizes and all(s in raw_sizes for s in shards):
        shard_sizes = {s: int(raw_sizes[s]) for s in shards}
    else:
        total = int(topo["total_size_meta"] or (TOTAL_KIMI_BYTES if "kimi" in model.lower() else 0))
        if total <= 0:
            total = len(shards) * 16 * 1024 ** 3
        base, rem = divmod(total, max(len(shards), 1))
        shard_sizes = {s: base + (1 if i < rem else 0) for i, s in enumerate(shards)}
        estimado = True
    idx_for_plan = {"weight_map": index.get("weight_map") or {}, "metadata": {"shard_sizes": shard_sizes}}
    plan = SS.plan_shard_lifetimes(idx_for_plan, budget_bytes=budget_bytes)
    focus = [int(x) for x in focus_layers]
    focus_shards = sorted({sh for l in focus for sh in topo["shards_by_layer"].get(l, [])})
    focus_tensors = sum(len(topo["shards_by_layer"].get(l, [])) for l in focus)
    focus_bytes = sum(shard_sizes.get(s, 0) for s in focus_shards)
    layers_plano = [l for l in plan["layers"] if l >= 0]
    markers_foco = [f"layer_{l:02d}.blake3.done" for l in focus]
    return {
        "modelo": model,
        "topologia": {
            "camadas": len(topo["layers"]), "primeira_camada": topo["layers"][0] if topo["layers"] else None,
            "ultima_camada": topo["layers"][-1] if topo["layers"] else None,
            "shards_total": len(shards), "tensores": topo["tensors"],
            "tensores_globais": topo["global_tensors"],
            "total_bytes": int(plan["total_bytes"]), "total_tb": round(plan["total_bytes"] / 1e12, 3),
            "tamanho_shard_estimado": estimado,
        },
        "planejador_shardstream": {
            "total_layers_incl_global": plan["total_layers"], "camadas_reais": len(layers_plano),
            "shards_total": plan["shards_total"], "peak_temp_bytes": plan["peak_temp_bytes"],
            "peak_temp_gb": plan["peak_temp_gb"], "budget_bytes": plan["budget_bytes"],
            "budget_gb": plan["budget_gb"], "within_budget": bool(plan["within_budget"]),
            "subprocess_isolation": bool(plan["subprocess_isolation"]),
            "prefetch_layers": plan["prefetch_layers"],
            "resume_markers": len(plan["resume_markers"]),
            "total_bytes": int(plan["total_bytes"]),
            "total_tb": round(plan["total_bytes"] / 1e12, 3),
        },
        "foco_L19_L20": {
            "camadas": focus, "shards": focus_shards, "shards_count": len(focus_shards),
            "tensores": focus_tensors, "bytes": int(focus_bytes),
            "gb": round(focus_bytes / (1024 ** 3), 3),
            "tb": round(focus_bytes / 1e12, 3),
            "markers": markers_foco,
            "somente_L19_L20": True,
            "within_budget": bool(focus_bytes <= plan["budget_bytes"]),
        },
        "camadas": layers_plano,
        "budget_gb": round(budget_bytes / (1024 ** 3), 3),
        "within_budget": bool(plan["within_budget"]),
        "resume_markers_total": len(plan["resume_markers"]),
        "ok": bool(plan["within_budget"] and len(topo["layers"]) == EXPECTED_LAYERS
                   and len(shards) == EXPECTED_SHARDS),
    }


def run_g1_g2_checks() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """G1 rANS bit-exato (ordem-0 vs delta + canonicalização -0.0) e G2 páginas 256 KiB BLAKE3."""
    import random
    rng = random.Random(6291)
    # Stream sintético com padrão MXFP4 + -0.0 explícito (nibble 8)
    raw = bytearray()
    for i in range(30000):
        b = rng.choice((0x00, 0x11, 0x21, 0x31, 0x42, 0x52, 0x63, 0x73, 0x80, 0x81, 0x12, 0x34, 0x56, 0x78))
        raw.append(b)
    raw_b = bytes(raw)
    canon = SS.canonicalizar_e2m1_bytes(raw_b)
    blob, rmeta = SS.rans_encode(canon, mode="auto")
    dec = SS.rans_decode(blob)
    rans_ok = bool(dec == canon and rmeta["bytes"] == len(blob))
    rmeta2 = {"mode": rmeta["mode"], "bytes": len(blob), "raw_bytes": len(raw_b),
              "ratio": round(len(blob) / max(len(raw_b), 1), 4),
              "order0_bytes": rmeta.get("order0_bytes"), "delta_bytes": rmeta.get("delta_bytes")}
    g1 = {
        "ok": rans_ok,
        "bit_exact": rans_ok, "adaptive_mode": rmeta["mode"], "adaptive_bytes": len(blob),
        "raw_bytes": len(raw_b), "ratio": rmeta2["ratio"],
        "canonicalizou_neg_zero": bool(raw_b != canon),
        "roundtrip_exato": bool(dec == canon),
        "random_roundtrip_ok": rans_ok,
        "detalhe": "rANS adaptativo bit-exato (order0/delta) com canonicalizacao -0.0 -> +0.0",
    }
    payload = bytes(rng.randrange(256) for _ in range(300_000))
    packed = SS.pack_pages(payload)
    v = SS.verify_pages(packed)
    unpacked_ok = SS.unpack_pages(packed) == payload
    tampered = bytearray(packed)
    tampered[256 * 1024 + 128] ^= 0x5A
    tamper_detected = not SS.verify_pages(bytes(tampered))["ok"]
    g2 = {
        "ok": bool(v["ok"] and unpacked_ok and tamper_detected and v["aligned"]),
        "page_size": SS.PAGE_SIZE, "pages": v["pages"], "aligned": bool(v["aligned"]),
        "seals_ok": bool(v["seals_ok"]), "bytes": len(packed),
        "payload_bytes": len(payload), "unpacked_bit_exact": bool(unpacked_ok),
        "tamper_detected": bool(tamper_detected), "seal": "BLAKE3-256",
    }
    return g1, g2


def _gate_summary(plan: Dict[str, Any], g1: Dict[str, Any], g2: Dict[str, Any],
                  g4: Dict[str, Any], expected_experts: int = EXPECTED_EXPERTS) -> Dict[str, Any]:
    topo = plan["topologia"]
    g3 = {
        "ok": bool(plan["ok"]),
        "camadas": topo["camadas"], "shards_total": topo["shards_total"],
        "esperado_camadas": EXPECTED_LAYERS, "esperado_shards": EXPECTED_SHARDS,
        "total_tb": topo["total_tb"], "peak_temp_gb": plan["planejador_shardstream"]["peak_temp_gb"],
        "budget_gb": plan["planejador_shardstream"]["budget_gb"],
        "within_budget": plan["within_budget"],
        "foco_shards_count": plan["foco_L19_L20"]["shards_count"],
        "somente_L19_L20": plan["foco_L19_L20"]["somente_L19_L20"],
        "foco_within_budget": plan["foco_L19_L20"]["within_budget"],
        "resume_markers": plan["planejador_shardstream"]["resume_markers"],
        "subprocess_isolation": plan["planejador_shardstream"]["subprocess_isolation"],
    }
    g4 = dict(g4)
    g4["esperado_experts"] = expected_experts
    rms_ok = bool((g4.get("rmsnorm_aware") or {}).get("ok", True))
    g4["ok"] = bool(g4.get("ok") and g4.get("experts") == expected_experts and rms_ok)
    return {"G1_rans_bitexato": g1, "G2_paginas_256kib_blake3": g2,
            "G3_plano_80gb_93L_96S": g3, "G4_w_gate_896_experts": g4}


def run_dry_run(index: Dict[str, Any], index_path: Optional[Path], out_dir: Path,
                model: str = DEFAULT_MODEL, config_path: Optional[Path] = None,
                shards_dirs: Sequence[Path] = (), plan_only: bool = False,
                simulated: bool = False, verbose: bool = True) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    fp = index_fingerprint(index, model)
    t0 = time.perf_counter()
    plan = make_plan(index, model=model)
    g1, g2 = run_g1_g2_checks()
    g4 = verify_w_gate_896(index, config_path=config_path, shards_dirs=shards_dirs)
    g4["rmsnorm_aware"] = rmsnorm_aware_plan(index)
    portoes = _gate_summary(plan, g1, g2, g4)
    g1_ok = portoes["G1_rans_bitexato"]["ok"]
    g2_ok = portoes["G2_paginas_256kib_blake3"]["ok"]
    g3_ok = portoes["G3_plano_80gb_93L_96S"]["ok"]
    g4_ok = portoes["G4_w_gate_896_experts"]["ok"]
    if plan_only:
        aprovado = False
        g5 = {"ok": True, "trava": "dry-run-plan nao aprova o modo full",
              "detalhe": "rode --mode dry-run para gerar resultado_exp029e_dryrun.json aprovado"}
        portoes["G5_trava_dry_run"] = g5
        portoes_ok = bool(g1_ok and g2_ok and g3_ok)
        saida = "resultado_exp029e_plan.json"
        ok_final = bool(g1_ok and g2_ok and g3_ok)
        modo = "dry_run_plan"
    else:
        portoes_ok = bool(g1_ok and g2_ok and g3_ok and g4_ok)
        aprovado = bool(portoes_ok)
        g5 = {
            "ok": bool(portoes_ok), "aprovado": aprovado, "fingerprint": fp,
            "trava": "modo full exige este JSON aprovado com fingerprint identico (ou --force)",
            "detalhe": "dry-run local sem download de pesos",
        }
        portoes["G5_trava_dry_run"] = g5
        saida = "resultado_exp029e_dryrun.json"
        ok_final = portoes_ok
        modo = "dry_run"
    res = {
        "experimento": "EXP-029e", "titulo": "Axia-Forge-K3.1 Cloud Kit — Kimi-K3.1-Pro",
        "modo": modo, "modelo": model, "gerado_em_utc": _now(),
        "indice": {
            "caminho": str(index_path) if index_path else None,
            "simulado": bool(simulated),
            "fingerprint": fp,
            "tamanho_arquivo_bytes": int(Path(index_path).stat().st_size) if index_path and Path(index_path).exists() else None,
            "tensores": len(index.get("weight_map") or {}),
            "nota": ("topologia declarada 93L/96S/1.561TB/896 experts (validacao do kit; "
                     "na nuvem aponte --index para o model.safetensors.index.json real)"
                     if simulated else "model.safetensors.index.json lido do caminho informado"),
        },
        "plano": plan,
        "portoes": portoes,
        "portoes_ok": portoes_ok,
        "aprovado": aprovado,
        "perfis": SS.PERFIS,
        "l19_l20": plan["foco_L19_L20"],
        "comandos": {
            "dry_run": "python scripts/cloud_forge_k31_exp029e.py --mode dry-run --index <index.json>",
            "full_A": "python scripts/cloud_forge_k31_exp029e.py --mode full --profile A --index <index.json>",
            "full_B": "python scripts/cloud_forge_k31_exp029e.py --mode full --profile B --index <index.json>",
            "full_C": "python scripts/cloud_forge_k31_exp029e.py --mode full --profile C --index <index.json>",
        },
        "tempo_s": round(time.perf_counter() - t0, 2),
    }
    (out_dir / saida).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    if plan_only:
        (out_dir / "resultado_exp029e_plan.md").write_text(_plan_md(res), encoding="utf-8")
    if verbose:
        print(f"[EXP-029e] {modo}: {plan['topologia']['camadas']}L/{plan['topologia']['shards_total']}S "
              f"total={plan['topologia']['total_tb']}TB pico={plan['planejador_shardstream']['peak_temp_gb']}GB "
              f"<= {plan['planejador_shardstream']['budget_gb']}GB foco={plan['foco_L19_L20']['shards']} "
              f"portoes_ok={portoes_ok} aprovado={aprovado} -> {out_dir / saida}", flush=True)
    return {"resultado": res, "ok": ok_final, "saida": str(out_dir / saida)}


def _plan_md(res: Dict[str, Any]) -> str:
    p = res["plano"]
    t = p["topologia"]
    f = p["foco_L19_L20"]
    ps = p["planejador_shardstream"]
    lines = [
        "# EXP-029e — Plano de Forja Kimi-K3.1-Pro (dry-run-plan)",
        "",
        f"- Modelo: `{res['modelo']}` · índice `{res['indice']['caminho']}` · fingerprint `{res['indice']['fingerprint'][:16]}…`",
        f"- Topologia: **{t['camadas']} camadas / {t['shards_total']} shards / {t['total_tb']} TB** ({t['tensores']} tensores).",
        f"- Planejador ShardStream: pico de temporários **{ps['peak_temp_gb']} GiB ≤ {ps['budget_gb']} GiB** "
        f"(`within_budget={ps['within_budget']}`, {ps['resume_markers']} marcadores de retomada, subprocesso isolado).",
        f"- Foco L19–L20: shards `{f['shards']}` ({f['shards_count']} shards, {f['gb']} GiB, {f['tensores']} tensores); "
        f"download restrito a L19–L20.",
        f"- Portões: G1 rANS={res['portoes']['G1_rans_bitexato']['ok']} · "
        f"G2 páginas={res['portoes']['G2_paginas_256kib_blake3']['ok']} · "
        f"G3 plano={res['portoes']['G3_plano_80gb_93L_96S']['ok']} · "
        f"G4 W_gate 896={res['portoes']['G4_w_gate_896_experts']['ok']} · "
        f"G5 trava={res['portoes']['G5_trava_dry_run']['ok']}.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Modo full: trava -> subprocesso de aquisição (somente L19–L20) -> forja
# ---------------------------------------------------------------------------
def verificar_trava(out_dir: Path, fingerprint: str, force: bool = False) -> Dict[str, Any]:
    marker = Path(out_dir) / "resultado_exp029e_dryrun.json"
    if force:
        return {"permitido": True, "forcado": True, "motivo": "--force explicito"}
    if not marker.exists():
        return {"permitido": False, "motivo": f"dry-run aprovado ausente: {marker} (use --mode dry-run ou --force)"}
    try:
        d = json.loads(marker.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"permitido": False, "motivo": f"dry-run JSON invalido: {exc}"}
    if not d.get("aprovado"):
        return {"permitido": False, "motivo": "dry-run existe mas aprovado=false; rode --mode dry-run aprovado ou --force"}
    if str(d.get("indice", {}).get("fingerprint")) != fingerprint:
        return {"permitido": False, "motivo": "fingerprint do indice diverge do dry-run aprovado (use --force)"}
    return {"permitido": True, "forcado": False, "motivo": "dry-run aprovado + fingerprint ok",
            "dry_run": str(marker)}


def acquisition_worker(args: Namespace) -> int:
    """Subprocesso isolado: adquire SOMENTE os shards informados (download ou local)."""
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    files = [str(x) for x in json.loads(args.files_json)]
    results = []
    ok_all = True
    for name in files:
        dst = dest / Path(name).name
        try:
            if args.mode_local_dir:
                src = Path(args.mode_local_dir) / name
                if not src.exists():
                    src = Path(args.mode_local_dir) / Path(name).name
                if not src.exists():
                    raise FileNotFoundError(f"shard local ausente: {name}")
                tmp = dst.with_suffix(dst.suffix + ".tmp")
                shutil.copyfile(src, tmp)
                tmp.replace(dst)
                sha = merkle_abt.sha256_hex(dst.read_bytes()) if hasattr(merkle_abt, "sha256_hex") else hashlib.sha256(dst.read_bytes()).hexdigest()
                results.append({"arquivo": name, "bytes": dst.stat().st_size, "sha256": sha,
                                "origem": "local", "ok": True})
            else:
                import requests
                url = f"https://huggingface.co/{args.repo}/resolve/main/{name}"
                part = dst.with_suffix(dst.suffix + ".part")
                have = part.stat().st_size if part.exists() else 0
                headers = {"Range": f"bytes={have}-"} if have > 0 else {}
                with requests.get(url, headers=headers, stream=True, timeout=(30, 120)) as r:
                    if r.status_code not in (200, 206):
                        raise RuntimeError(f"HTTP {r.status_code} para {url}")
                    mode = "ab" if (have > 0 and r.status_code == 206) else "wb"
                    with part.open(mode) as f:
                        for ch in r.iter_content(1024 * 1024):
                            if ch:
                                f.write(ch)
                part.replace(dst)
                h = hashlib.sha256()
                with dst.open("rb") as f:
                    for ch in iter(lambda: f.read(4 * 1024 * 1024), b""):
                        h.update(ch)
                results.append({"arquivo": name, "bytes": dst.stat().st_size, "sha256": h.hexdigest(),
                                "origem": url, "ok": True})
        except Exception as exc:
            ok_all = False
            results.append({"arquivo": name, "ok": False, "erro": f"{type(exc).__name__}: {exc}"})
    print(json.dumps({"ok": ok_all, "pid": os.getpid(), "mode": "local" if args.mode_local_dir else "download",
                      "shards": results}, ensure_ascii=False))
    return 0 if ok_all else 2


def _acquire_shards_subprocess(shard_names: Sequence[str], dest: Path, repo: str,
                               local_dir: Optional[Path]) -> Dict[str, Any]:
    cmd = [sys.executable, str(Path(__file__).resolve()), "--acquisition-worker",
           "--dest", str(dest), "--repo", repo, "--files-json", json.dumps(list(shard_names))]
    if local_dir is not None:
        cmd += ["--mode-local-dir", str(local_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    out = None
    for line in reversed((r.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                out = json.loads(line)
                break
            except Exception:
                continue
    if out is None:
        return {"ok": False, "returncode": r.returncode, "erro": (r.stderr or r.stdout or "")[-500:],
                "comando": cmd}
    out["returncode"] = r.returncode
    out["cmd"] = cmd[:4]
    return out


def _forge_layer_subprocess(layer: int, src_file: Path, out_dir: Path,
                            canonicalizar: bool = True) -> Dict[str, Any]:
    cmd = [sys.executable, str(ROOT / "axia_forge" / "shardstream_k31.py"),
           "--worker", str(int(layer)), str(src_file), str(out_dir), "1" if canonicalizar else "0"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    marker = Path(out_dir) / f"layer_{int(layer):02d}.blake3.done"
    axk = Path(out_dir) / f"layer_{int(layer):02d}.axk3"
    if r.returncode != 0 or not marker.exists() or not axk.exists():
        return {"ok": False, "layer": int(layer), "returncode": r.returncode,
                "erro": (r.stderr or r.stdout or "")[-400:]}
    meta = json.loads(marker.read_text(encoding="utf-8"))
    v = SS.verify_pages(axk.read_bytes())
    digest = merkle_abt.blake3_hex(axk.read_bytes())
    return {"ok": bool(v.get("ok") and meta.get("blake3") == digest), "layer": int(layer),
            "meta": meta, "pages_ok": bool(v.get("ok")), "pid": None, "worker_rc": r.returncode}


def _concatenate_layer_tensors(index: Dict[str, Any], layer: int, shards_dir: Path,
                               dest: Path) -> Dict[str, Any]:
    """Lê os tensores crus da camada a partir dos shards safetensors e concatena."""
    from axia_engine.real_forge_proxy import SafetensorsReader
    wm = index.get("weight_map") or {}
    tensors = sorted(t for t in wm if _layer_of(str(t)) == layer)
    readers: Dict[str, SafetensorsReader] = {}
    out = bytearray()
    detail = []
    try:
        for t in tensors:
            sh = str(wm[t])
            if sh not in readers:
                readers[sh] = SafetensorsReader(shards_dir / sh)
            raw = readers[sh].read_raw(t)
            out += raw
            detail.append({"tensor": t, "bytes": len(raw), "shape": list(readers[sh].shape(t)),
                           "dtype": readers[sh].dtype(t)})
    finally:
        for rd in readers.values():
            rd.close()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(bytes(out))
    return {"tensores": detail, "bytes": len(out), "arquivo": str(dest)}


def run_full(model: str, profile: str, out_dir: Path, index: Dict[str, Any],
             index_path: Optional[Path], config_path: Optional[Path] = None,
             shards_dir: Optional[Path] = None, force: bool = False,
             profile_name: str = "full", verbose: bool = True) -> Dict[str, Any]:
    profile = str(profile).upper()
    if profile not in SS.PERFIS:
        raise ValueError(f"perfil invalido: {profile} (use A, B ou C)")
    out_dir.mkdir(parents=True, exist_ok=True)
    fp = index_fingerprint(index, model)
    trava = verificar_trava(out_dir, fp, force=force)
    if not trava["permitido"]:
        res = {"experimento": "EXP-029e", "modo": "full", "perfil": profile, "modelo": model,
               "ok": False, "aprovado": False, "erro": trava["motivo"], "trava": trava,
               "indice": {"caminho": str(index_path) if index_path else None, "fingerprint": fp},
               "gerado_em_utc": _now()}
        (out_dir / f"resultado_exp029e_full_{profile}.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        if verbose:
            print(f"[EXP-029e] full bloqueado pela trava: {trava['motivo']}", flush=True)
        return {"resultado": res, "ok": False, "saida": str(out_dir / f"resultado_exp029e_full_{profile}.json")}

    t0 = time.perf_counter()
    plan = make_plan(index, model=model)
    topo = index_topology(index)
    focus = list(FOCUS_LAYERS_DEFAULT)
    focus_shards = plan["foco_L19_L20"]["shards"]
    work_dir = out_dir / f"full_{profile}_work"
    shard_work = work_dir / "shards"
    forge_dir = work_dir / "forged"
    work_dir.mkdir(parents=True, exist_ok=True)
    if verbose:
        print(f"[EXP-029e] full perfil={profile} adquirindo somente shards {focus_shards} (L19-L20)...", flush=True)
    acq = _acquire_shards_subprocess(focus_shards, shard_work, model, shards_dir)
    acq_ok = bool(acq.get("ok"))
    downloaded = [s.get("arquivo") for s in acq.get("shards", []) if s.get("ok")]
    only_focus = bool(acq_ok and set(downloaded) == set(focus_shards)
                      and all(str(Path(x).name) in set(focus_shards) for x in downloaded))
    g4 = verify_w_gate_896(index, config_path=config_path, shards_dirs=[shard_work])
    g4["rmsnorm_aware"] = rmsnorm_aware_plan(index)
    forged: List[Dict[str, Any]] = []
    profile_cfg = dict(SS.PERFIS[profile])
    if acq_ok:
        for l in focus:
            src = work_dir / f"layer_{l:02d}.bin"
            cat = _concatenate_layer_tensors(index, l, shard_work, src)
            fr = _forge_layer_subprocess(l, src, forge_dir, canonicalizar=True)
            fr["origem"] = cat
            forged.append(fr)
            if verbose:
                print(f"[EXP-029e] forja L{l}: ok={fr.get('ok')} bytes={cat['bytes']} "
                      f"pages={fr.get('meta', {}).get('pages')}", flush=True)
    forge_ok = bool(acq_ok and len(forged) == len(focus) and all(f.get("ok") for f in forged))
    g1, g2 = run_g1_g2_checks()
    portoes = _gate_summary(plan, g1, g2, g4)
    g5 = {
        "ok": bool(trava["permitido"] and acq_ok and only_focus and forge_ok),
        "trava_permitida": bool(trava["permitido"]), "forcado": bool(trava.get("forcado")),
        "dry_run_fonte": trava.get("dry_run"),
        "aquisicao_subprocesso": {"ok": acq_ok, "pid": acq.get("pid"), "modo": acq.get("mode"),
                                   "shards_adquiridos": downloaded, "somente_L19_L20": only_focus,
                                   "shards": acq.get("shards")},
        "forja_L19_L20": [{"layer": f.get("layer"), "ok": f.get("ok"),
                           "bytes": f.get("meta", {}).get("raw_bytes"),
                           "pages": f.get("meta", {}).get("pages"),
                           "rans": f.get("meta", {}).get("rans"),
                           "blake3": f.get("meta", {}).get("blake3")} for f in forged],
        "perfil": {"id": profile, **profile_cfg,
                   "canonicalizar_e2m1": True,
                   "nota": ("perfil executado no kit com nucleo sem perda bit-exato; "
                            "etapas de poda/HermTT e cache frio de 8 GiB usam os parametros do perfil no plano nuvem")},
    }
    portoes["G5_trava_logica_e_forja_full"] = g5
    portoes_ok = all(bool(v.get("ok")) for v in portoes.values())
    res = {
        "experimento": "EXP-029e", "modo": "full", "perfil": profile, "modelo": model,
        "gerado_em_utc": _now(), "ok": bool(portoes_ok), "aprovado": bool(portoes_ok),
        "indice": {"caminho": str(index_path) if index_path else None, "fingerprint": fp},
        "trava": trava, "plano": plan, "portoes": portoes, "portoes_ok": bool(portoes_ok),
        "perfil_executado": profile_cfg, "workspace": str(work_dir),
        "tempo_s": round(time.perf_counter() - t0, 2),
    }
    if profile == "C":
        pages_hot = min(sum(int(f.get("meta", {}).get("pages", 0)) for f in forged),
                        (8 * 1024 ** 3) // SS.PAGE_SIZE)
        res["profile_C_hot_pages_8gib"] = int(pages_hot)
    (out_dir / f"resultado_exp029e_full_{profile}.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    if verbose:
        print(f"[EXP-029e] full perfil={profile} ok={portoes_ok} ({res['tempo_s']}s)", flush=True)
    return {"resultado": res, "ok": bool(portoes_ok),
            "saida": str(out_dir / f"resultado_exp029e_full_{profile}.json")}


# ---------------------------------------------------------------------------
# Topologia simulada 93L/96S (para testes offline/dry-run do kit)
# ---------------------------------------------------------------------------
def simulated_kimi_index() -> Dict[str, Any]:
    layer_count = EXPECTED_LAYERS
    shard_count = EXPECTED_SHARDS
    base_sz, rem_sz = divmod(TOTAL_KIMI_BYTES, shard_count)
    shard_names = [f"kimi-k31-{i + 1:05d}-of-{shard_count:05d}.safetensors" for i in range(shard_count)]
    sizes = {sh: base_sz + (1 if i < rem_sz else 0) for i, sh in enumerate(shard_names)}
    extras = {0: [93], 31: [94], 62: [95]}
    wm: Dict[str, str] = {}
    for l in range(layer_count):
        idxs = [l] + extras.get(l, [])
        for j, si in enumerate(idxs):
            sh = shard_names[si]
            if j == 0:
                wm[f"model.layers.{l}.self_attn.o_proj.weight"] = sh
                wm[f"model.layers.{l}.block_sparse_moe.gate.weight"] = sh
                wm[f"model.layers.{l}.mlp.down_proj.weight"] = sh
                wm[f"model.layers.{l}.input_layernorm.weight"] = sh
            else:
                wm[f"model.layers.{l}.experts.{j}.w1.weight"] = sh
                wm[f"model.layers.{l}.experts.{j}.w2.weight"] = sh
    wm["model.embed_tokens.weight"] = shard_names[0]
    wm["lm_head.weight"] = shard_names[95]
    wm["model.norm.weight"] = shard_names[95]
    return {
        "__simulado__": True,
        "metadata": {
            "total_size": TOTAL_KIMI_BYTES, "shard_sizes": sizes,
            "n_routed_experts": EXPECTED_EXPERTS, "num_hidden_layers": layer_count,
            "nota": "topologia declarada Kimi-K3.1-Pro 93L/96S/1,561TB/896 experts (simulada para dry-run offline)",
        },
        "weight_map": wm,
    }


def _resolve_index_path(args: Namespace) -> Tuple[Optional[Path], Optional[Dict[str, Any]], bool]:
    if getattr(args, "index", None):
        p = Path(args.index)
        return p, load_index(p), False
    if getattr(args, "model_dir", None):
        p = Path(args.model_dir) / "model.safetensors.index.json"
        if p.exists():
            return p, load_index(p), False
    if getattr(args, "simulate_topology", False):
        out_dir = Path(args.out_dir) if args.out_dir else DEFAULT_OUT
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / "kimi_k31_topology_simulada.index.json"
        idx = simulated_kimi_index()
        p.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")
        return p, idx, True
    return None, None, False


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--acquisition-worker" in argv:
        ap = argparse.ArgumentParser()
        ap.add_argument("--acquisition-worker", action="store_true")
        ap.add_argument("--dest", required=True)
        ap.add_argument("--repo", default=DEFAULT_MODEL)
        ap.add_argument("--files-json", required=True)
        ap.add_argument("--mode-local-dir", default=None)
        return acquisition_worker(ap.parse_args(argv))
    ap = argparse.ArgumentParser(description="EXP-029e — Cloud Kit Axia-Forge-K3.1 Kimi-K3.1-Pro")
    ap.add_argument("--mode", choices=("dry-run", "full"), default="dry-run")
    ap.add_argument("--dry-run-plan", action="store_true", help="apenas plano (nao aprova modo full)")
    ap.add_argument("--profile", choices=("A", "B", "C"), default="A")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--index", default=None)
    ap.add_argument("--model-dir", default=None)
    ap.add_argument("--config", default=None)
    ap.add_argument("--shards-dir", default=None)
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--simulate-topology", action="store_true",
                    help="gera topologia declarada Kimi 93L/96S/1.561TB/896 experts para validar o kit offline")
    ap.add_argument("--force", action="store_true", help="modo full ignora a trava de dry-run aprovado")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    out_dir = Path(args.out_dir)
    index_path, index, simulated = _resolve_index_path(args)
    if index is None:
        print("[EXP-029e] erro: forneca --index <model.safetensors.index.json>, --model-dir ou --simulate-topology",
              file=sys.stderr)
        return 2
    cfg_path = Path(args.config) if args.config else (
        Path(args.model_dir) / "config.json" if args.model_dir and (Path(args.model_dir) / "config.json").exists() else None)
    shards_dirs: List[Path] = []
    if args.shards_dir:
        shards_dirs.append(Path(args.shards_dir))
    if args.model_dir:
        shards_dirs.append(Path(args.model_dir))
    if args.dry_run_plan and args.mode == "dry-run":
        r = run_dry_run(index, index_path, out_dir, model=args.model, config_path=cfg_path,
                        shards_dirs=shards_dirs, plan_only=True, simulated=simulated,
                        verbose=not args.quiet)
        return 0 if r["ok"] else 2
    if args.mode == "dry-run":
        r = run_dry_run(index, index_path, out_dir, model=args.model, config_path=cfg_path,
                        shards_dirs=shards_dirs, plan_only=False, simulated=simulated,
                        verbose=not args.quiet)
        return 0 if r["ok"] else 2
    r = run_full(args.model, args.profile, out_dir, index, index_path, config_path=cfg_path,
                 shards_dir=Path(args.shards_dir) if args.shards_dir else None,
                 force=args.force, verbose=not args.quiet)
    return 0 if r["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
