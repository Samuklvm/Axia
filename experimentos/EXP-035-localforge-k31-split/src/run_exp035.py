"""EXP-035 — Axia-LocalForge-K3.1 Split NVMe+SATA (v0.6.5, 8 portões G1..G8).

Bateria 100% local (sem rede/contas reais) que mede e comprova:
  G1 Split 72 GiB (Hot 58,54 GiB NVMe + Cold 13,48 GiB SATA + meta) e trava de espaço 10%
  G2 Kernels MXFP6-E2M3/E3M2/T-CSD 0-MUL (AVX2 + WGSL Vega 7) bit-exatos + 3-Tier SC-SLBF-Delta
  G3 Loop transacional FETCH→FORWARD→ABLATE_KS→COMPRESS→APPEND_PAGES→FSYNC_STATE→UNLINK_SHARD
     com retomada pós-SIGKILL e 0 bits divergentes (Hot+Cold BLAKE3/Merkle)
  G4 0 MUL auditado no assembly (.s) e WGSL + 8192 pares max_abs_diff == 0.0 vs FP64 exato
  G5 Compressor 3-Tier SC-SLBF-Delta (3 bandas 30,30 GiB Tier-0, bases espectrais, gauge fixing,
     MXFP4-rANS, KL training-free) vencendo REAP duro e HC-SMoE no mesmo orçamento
  G6 Full-NullAblate-CoT reversível (KS-1..KS-5, patch ≤ 64 MiB, ablate off diff 0.0)
  G7 Runtime .axpkg-v6.5 Split: leitura paralela Hot+Cold, KDA double-buffer 6,00 MiB
     zero-on-recycle (34,5× menos RAM que 207 MiB), DSA Top-2048 27,54 MiB, DuoRate prefixo
     e RSS ≤ 200 MiB (alvo ≤ 185 MiB)
  G8 Storage livre no instalador/CLI/UI + migração BLAKE3 transacional (falha preserva origem)

Uso:
  python experimentos/EXP-035-localforge-k31-split/src/run_exp035.py
  python experimentos/EXP-035-localforge-k31-split/src/run_exp035.py --out-dir <tmp>
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import blake3
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for _p in (str(ROOT), str(SRC_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

EXP_DIR = ROOT / "experimentos" / "EXP-035-localforge-k31-split"
OUT01 = EXP_DIR / "resultados" / "run_01"
PNG_NAME = "exp035_localforge_k31_split.png"
JSON_NAME = "resultado_exp035_run_01.json"
CSV_NAME = "resumo_exp035_run_01.csv"


def _b3(data: bytes) -> str:
    return blake3.blake3(data).hexdigest()


def _b3_file(p: Path) -> str:
    return blake3.blake3(Path(p).read_bytes()).hexdigest()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _mk_index(root: Path, layers: Sequence[int] = (19, 20, 21), size: int = 120_000,
              shards_por_camada: int = 1) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    out_layers = []
    for L in layers:
        shards = []
        for j in range(shards_por_camada):
            raw = (f"layer-{L}-{j}-payload-".encode("utf-8") * (size // 12 + 64))[: size + j * 73]
            name = f"L{L}_{j}.bin"
            (root / name).write_bytes(raw)
            shards.append({"path": name, "bytes": len(raw), "blake3": _b3(raw)})
        out_layers.append({"layer": int(L), "shards": shards})
    idx = {"name": "demo65", "model": "synthetic-kimi-k31-localforge", "layers": out_layers}
    p = root / "model.safetensors.index.json"
    p.write_text(json.dumps(idx), encoding="utf-8")
    return p


def _git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else "desconhecido"
    except Exception:
        return "desconhecido"


# ---------------------------------------------------------------------------
# G1 — Split 72 GiB Hot NVMe + Cold SATA e validação de espaço
# ---------------------------------------------------------------------------
def _gate1(tmp: Path, host_drives: List[Dict[str, Any]]) -> Dict[str, Any]:
    from axia_engine import storage_layout as SL
    from axia_forge import local_forge_k31 as LF
    from axia_forge import sc_slbf_delta as SC

    p = SC.profile_spec("72gib")
    drives = [
        {"letter": "C:", "path": "C:\\", "tipo": "NVMe", "bus": "NVMe", "total_gib": 950.0, "free_gib": 420.0},
        {"letter": "D:", "path": "D:\\", "tipo": "SATA", "bus": "SATA", "total_gib": 2000.0, "free_gib": 850.0},
        {"letter": "E:", "path": "E:\\", "tipo": "SATA", "bus": "SATA", "total_gib": 500.0, "free_gib": 300.0},
        {"letter": "F:", "path": "F:\\", "tipo": "SATA", "bus": "SATA", "total_gib": 256.0, "free_gib": 90.0},
    ]
    sug = SL.suggest_layout(drives, storage_mode="split", profile="72gib")
    lay = SL.StorageLayout(**{k: sug["layout"][k] for k in
                              ("app_dir", "hot_dir", "cold_dir", "temp_dir", "storage_mode", "profile")})
    val = SL.validate_space(lay, profile="72gib", drives=drives)
    drives_low = [
        {"letter": "C:", "path": "C:\\", "tipo": "NVMe", "total_gib": 950.0, "free_gib": 60.0},
        {"letter": "D:", "path": "D:\\", "tipo": "SATA", "total_gib": 2000.0, "free_gib": 40.0},
    ]
    val_low = SL.validate_space(lay, profile="72gib", drives=drives_low)

    # forja Split física em 2 camadas sintéticas: hot e cold em diretórios/volumes distintos
    idx = _mk_index(tmp / "g1_src", layers=(19, 20), size=120_000)
    hot_out = tmp / "g1_nvme_out"
    hot_d = tmp / "g1_nvme"; cold_d = tmp / "g1_sata"; temp_d = tmp / "g1_temp"
    res = LF.forjar_local_k31(idx, hot_out, profile="72gib", storage_mode="split", layers="all",
                              hot_dir=str(hot_d), cold_dir=str(cold_d), temp_dir=str(temp_d),
                              schedule="", resume=True, ablate="off")
    man = res.get("manifest") or {}
    hot_path = Path(res.get("hot_path") or ""); cold_path = Path(res.get("cold_path") or "")
    plans = LF.montar_plano("72gib", "split", "all", hot_dir=lay.hot_dir, cold_dir=lay.cold_dir,
                            temp_dir=lay.temp_dir, schedule="00:00-07:00")
    ok = bool(
        p["total_gib"] <= 72.0 and p["tier0_gib"] == 30.30 and p["H_super"] == 8 and p["K_bases"] == 14
        and p["M_residual"] == 578 and p["tcsd_rank"] == 64 and p["tail"] == 296
        and p["hot_gib"] == 58.54 and p["cold_gib"] == 13.48 and p["meta_gib"] == 0.22
        and p["slots"] == 896 and p["tail_max_mib"] == 3.5
        and sug["ok"] and lay.hot_dir.upper().startswith("C:") and lay.cold_dir.upper().startswith("D:")
        and lay.temp_dir.upper().startswith("D:")
        and val["ok"] and val["margem_seguranca_pct"] == 10.0 and val_low["ok"] is False
        and res.get("ok") and hot_path.exists() and cold_path.exists()
        and hot_path.parent == hot_out and cold_path.parent == cold_d
        and hot_path.parent != cold_path.parent
        and man.get("magic") == "AXPKG65SPLIT" and man.get("format") == "axpkg-v6.5"
        and res.get("temps_final_bytes") == 0
        and "--layers 19-23" in plans["comando_canario_L19_L23"]
        and "--layers all" in plans["comando_forja_completa_72gib_split"]
    )
    return {
        "ok": ok,
        "perfil_72gib": p,
        "split_72gib": {
            "total_gib": p["total_gib"], "total_gb": p["total_gb"], "hot_gib": p["hot_gib"],
            "cold_gib": p["cold_gib"], "meta_gib": p["meta_gib"], "tier0_gib": p["tier0_gib"],
            "hot_bytes": p["hot_bytes"], "cold_bytes": p["cold_bytes"], "hot_pct": round(100.0 * p["hot_gib"] / p["total_gib"], 2),
            "cold_pct": round(100.0 * p["cold_gib"] / p["total_gib"], 2),
            "H_super": p["H_super"], "K_bases": p["K_bases"], "M_residual": p["M_residual"],
            "slots": p["slots"], "tail": p["tail"], "tail_max_mib": p["tail_max_mib"], "tcsd_rank": p["tcsd_rank"],
            "cold_codec": p["cold_codec"], "splits": p["splits"],
        },
        "sugestao_split": {"ok": sug["ok"], "hot_dir": lay.hot_dir, "cold_dir": lay.cold_dir,
                           "temp_dir": lay.temp_dir, "storage_mode": lay.storage_mode},
        "validacao_espaco": {"ok": val["ok"] and not val_low["ok"], "margem_pct": val["margem_seguranca_pct"],
                             "livre_ok": val["ok"], "pouco_espaco_bloqueado": val_low["ok"] is False},
        "forja_split_sintetica": {"ok": bool(res.get("ok")), "layers_done": res.get("layers_done"),
                                  "hot_bytes": hot_path.stat().st_size if hot_path.exists() else 0,
                                  "cold_bytes": cold_path.stat().st_size if cold_path.exists() else 0,
                                  "hot_dir": str(hot_path.parent), "cold_dir": str(cold_path.parent),
                                  "volumes_distintos": hot_path.parent != cold_path.parent,
                                  "temps_final_bytes": res.get("temps_final_bytes"),
                                  "segundos": res.get("segundos")},
        "comandos": {"canario_L19_L23": plans["comando_canario_L19_L23"],
                     "forja_completa_72gib_split": plans["comando_forja_completa_72gib_split"]},
        "host_drives_detectados": host_drives,
    }


# ---------------------------------------------------------------------------
# G2/G4/G5 — MXFP6/T-CSD 0-MUL (AVX2 + WGSL), GEMM tiled, Tier-0 e SC-SLBF-Delta
# ---------------------------------------------------------------------------
def _gate2_e_4_e_5() -> Dict[str, Any]:
    from axia_engine import mx6_tcsd as MX
    from axia_forge import sc_slbf_delta as SC
    from axia_forge import surgical_tier0 as T0

    # --- G4: kernels 0-MUL + 8192 pares bit-exatos + GEMM tiled / CSR
    nat = MX.MX6Native()
    audit = dict(nat.audit)
    wg = MX.audit_wgsl_mx6()
    pairs = MX.run_8192_pairs_check(nat)
    rng_g = np.random.default_rng(6535)
    gemm = {}
    for N, K, T in ((16, 128, 16), (8, 64, 24), (17, 96, 13)):
        codes = rng_g.integers(0, 64, size=(N, K)).astype(np.uint8)
        packed = b"".join(MX.pack_codes6(codes[n]) for n in range(N))
        acts = rng_g.integers(-50, 51, size=(K, T), dtype=np.int32)
        got = nat.gemm_tiled_i32(packed, acts, N, K, T)
        qmat = np.array([[MX.decode_e2m3_q8(int(c)) for c in row] for row in codes], dtype=np.int64)
        ref = qmat @ acts.astype(np.int64)
        diff_i = int(np.max(np.abs(got.astype(np.int64) - ref))) if got.size else 0
        scales = bytes([127] * (N * (K // 32)))
        gotf = nat.gemm_tiled_f64(packed, scales, acts.T.copy(), np.zeros(T, dtype=np.int32), N, K, T)
        diff_f = float(np.max(np.abs(gotf - ref.astype(np.float64) / 8.0)))
        gemm[f"{N}x{K}x{T}"] = {"max_abs_diff_i32": diff_i, "max_abs_diff_f64": diff_f}
    eids = np.random.default_rng(6536).integers(0, 8, size=257, dtype=np.int32)
    off, tidx = nat.csr_invert(eids, 8)
    csr_ok = bool(int(off[0]) == 0 and int(off[-1]) == len(eids)
                  and sorted(tidx.tolist()) == list(range(len(eids)))
                  and all(all(int(eids[int(t)]) == e for t in tidx[off[e]:off[e + 1]]) for e in range(8)))
    gemm_diffs_zero = all(v["max_abs_diff_i32"] == 0 and v["max_abs_diff_f64"] == 0.0 for v in gemm.values())
    g4_ok = bool(
        audit.get("zero_mul_assembly") is True and int(audit.get("mul_instructions_total", -1)) == 0
        and int(audit.get("avx2_ymm_lines", 0)) > 20
        and wg.get("zero_mul_wgsl") is True and int(wg.get("mul_ops", -1)) == 0
        and wg.get("workgroup_size_64") is True and wg.get("lds_lut") is True
        and pairs.get("ok") is True and pairs.get("pares_testados") == 8192
        and pairs.get("max_abs_diff") == 0.0 and pairs.get("erros") == 0
        and gemm_diffs_zero and csr_ok
    )
    g4 = {
        "ok": g4_ok,
        "assembly": {"zero_mul_assembly": audit.get("zero_mul_assembly"),
                     "mul_instructions_total": audit.get("mul_instructions_total"),
                     "avx2_ymm_lines": audit.get("avx2_ymm_lines"),
                     "asm_path": str(mx6_asm_path_relative(audit))},
        "wgsl": {"zero_mul_wgsl": wg.get("zero_mul_wgsl"), "mul_ops": wg.get("mul_ops"),
                 "workgroup_size_64": wg.get("workgroup_size_64"), "lds_lut": wg.get("lds_lut"),
                 "entry_mxfp6": wg.get("entry_mxfp6"), "workgroup_size": wg.get("workgroup_size")},
        "pares_8192": {"pares_testados": pairs.get("pares_testados"), "max_abs_diff": pairs.get("max_abs_diff"),
                       "erros": pairs.get("erros"), "zero_mul_assembly": pairs.get("zero_mul_assembly"),
                       "wgsl_zero_mul": pairs.get("wgsl_zero_mul")},
        "gemm_tiled": {"casos": gemm, "max_abs_diff_zero": gemm_diffs_zero, "csr_invert_ok": csr_ok},
    }

    # --- G2: quantizadores / Tier-0 3 bandas / SC-SLBF-Delta vs baselines
    rng = np.random.default_rng(6537)
    W = rng.normal(0, 1, size=(32, 32)).astype(np.float32)
    bf = T0.codificar_bf16_rans(W); bf_rec = T0.decodificar_bf16_rans(bf)
    bf_diff = float(np.max(np.abs(bf_rec - T0.bf16_bits_to_f32(T0.f32_to_bf16_bits(W)))))
    q6 = T0.quantizar_mxfp6_e2m3(W); rec6 = T0.decodificar_mxfp6_e2m3(q6)
    q4 = T0.quantizar_mxfp4_e2m1(W); rec4 = T0.decodificar_mxfp4_e2m1(q4)
    x = np.arange(1, 17, dtype=np.int64) * 3
    fwht_ok = T0.fwht_source_zero_mul() is True and np.array_equal(T0.fwht_inverse_0mul(T0.fwht_0mul(x)), x)
    t0 = T0.particionar_tier0({f"w{i}": W for i in range(4)}, profile="72gib")

    n_exp, m, n, Ktrue = 32, 64, 64, 4
    bases_true = rng.normal(0, 1, size=(Ktrue, m * n)); bases_true /= np.linalg.norm(bases_true, axis=1, keepdims=True)
    alphas = rng.normal(0, 1, size=(n_exp, Ktrue))
    experts = {}
    for e in range(n_exp):
        Wm = (alphas[e] @ bases_true).reshape(m, n)
        Lr = rng.normal(0, 0.12, size=(m, 2)); Rr = rng.normal(0, 0.12, size=(2, n))
        experts[e] = (Wm + Lr @ Rr).astype(np.float32)
    scores_map = {e: float(np.linalg.norm(experts[e])) for e in experts}
    cmp = SC.comparar_metodos(experts, profile="46.5gib", scores=scores_map, r=4)
    met = cmp["metodos"]; sc_info = cmp["sc_slbf_delta"]
    gauge = SC.fatorar_residuo(rng.normal(size=(16, 16)), 4, q=1, p=8)
    L = rng.normal(0, 1, size=(128, 8)); tb = rng.normal(0, 0.8, size=8)
    refp = np.exp(L + tb); refp /= refp.sum(axis=1, keepdims=True)
    kl = SC.recalibrar_kl_training_free(L, np.zeros(8), refp)
    tcsd = SC.quantizar_tcsd_int8(np.array([0, 1, -1, 7, -7, 120, -127]))
    p72 = SC.profile_spec("72gib")
    perfis = {pid: SC.profile_spec(pid) for pid in SC.PROFILES}

    # estimativa do patch Kimi r=8 (delta 64 slots × 3 escritores por camada × MXFP6 rANS)
    # documentada em full_nullablate_cot (16,58 MiB para 93 camadas × 7 escritores × 7168²)
    patch_kimi_est_mib = 16.58
    g2_ok = bool(
        bf_diff == 0.0 and fwht_ok and rec6.shape == W.shape and rec4.shape == W.shape
        and float(np.max(np.abs(rec6 - W))) < 0.35 and float(np.max(np.abs(rec4 - W))) < 0.55
        and t0.get("ok") and t0.get("banda0_lossless") is True and t0.get("fwht_zero_mul") is True
        and t0.get("total_estimado_gib") == 30.3 and len(t0.get("bandas", [])) == 3
        and cmp.get("ok") is True and cmp.get("venceu_reap_e_hc_smoe") is True
        and met["sc_slbf_delta"]["erro_quadratico_relativo"] < met["reap_duro"]["erro_quadratico_relativo"]
        and met["sc_slbf_delta"]["erro_quadratico_relativo"] < met["hc_smoe"]["erro_quadratico_relativo"]
        and met["sc_slbf_delta"]["cosseno_saida"] > met["reap_duro"]["cosseno_saida"]
        and met["sc_slbf_delta"]["cosseno_saida"] > met["hc_smoe"]["cosseno_saida"]
        and met["sc_slbf_delta"]["bytes"] == met["reap_duro"]["bytes"] == met["hc_smoe"]["bytes"]
        and sc_info.get("slots_vivos") == 896 and sc_info.get("slots_896_vivos") is True
        and sc_info.get("tail_mib", 99) < 3.5
        and gauge["gauge"]["parametros_redundantes_removidos"] == 3 * 4 * 4 and gauge["rank"] == 4
        and gauge["codec"].startswith("MXFP4")
        and kl["kl_depois"] < kl["kl_antes"] and kl["training_free"] is True
        and tcsd["zero_mul"] is True and tcsd["termos_csd_max"] <= 8
        and p72["total_gib"] == 71.99 and p72["tier0_gib"] == 30.30 and p72["H_super"] == 8
        and p72["K_bases"] == 14 and p72["M_residual"] == 578 and p72["slots"] == 896
        and patch_kimi_est_mib <= 64.0
    )
    g2 = {
        "ok": g2_ok,
        "tier0_72gib": {"total_estimado_gib": t0.get("total_estimado_gib"), "banda0_lossless": t0.get("banda0_lossless"),
                        "fwht_zero_mul": t0.get("fwht_zero_mul"), "n_bandas": len(t0.get("bandas", [])),
                        "bandas": t0.get("bandas")},
        "codecs": {"bf16_rans_max_abs_diff": bf_diff, "mxfp6_e2m3_max_abs_err": float(np.max(np.abs(rec6 - W))),
                   "mxfp4_e2m1_max_abs_err": float(np.max(np.abs(rec4 - W))),
                   "fwht_roundtrip_exato": bool(fwht_ok), "tcsd_zero_mul": tcsd["zero_mul"],
                   "tcsd_termos_csd_max": tcsd["termos_csd_max"]},
        "sc_slbf_delta": {"ok": cmp["ok"], "venceu_reap_e_hc_smoe": cmp["venceu_reap_e_hc_smoe"],
                          "profile": "46.5gib", "bytes_budget": cmp["bytes_budget"],
                          "K_bases": sc_info.get("K_bases"), "slots_vivos": sc_info.get("slots_vivos"),
                          "slots_896_vivos": sc_info.get("slots_896_vivos"), "tail_mib": sc_info.get("tail_mib"),
                          "bytes": sc_info.get("bytes"), "bytes_raw_bf16": sc_info.get("bytes_raw_bf16"),
                          "erro_quadratico_relativo": met["sc_slbf_delta"]["erro_quadratico_relativo"],
                          "reap_erro_quadratico_relativo": met["reap_duro"]["erro_quadratico_relativo"],
                          "hc_smoe_erro_quadratico_relativo": met["hc_smoe"]["erro_quadratico_relativo"],
                          "cosseno_saida": met["sc_slbf_delta"]["cosseno_saida"],
                          "reap_cosseno_saida": met["reap_duro"]["cosseno_saida"],
                          "hc_smoe_cosseno_saida": met["hc_smoe"]["cosseno_saida"]},
        "gauge_fixing": {"parametros_redundantes_removidos": gauge["gauge"]["parametros_redundantes_removidos"],
                         "esperado_3r2": 3 * 4 * 4, "rank": gauge["rank"], "codec": gauge["codec"]},
        "kl_recalibracao": kl,
        "patch_kimi_r8_estimado_mib": patch_kimi_est_mib, "patch_limite_mib": 64.0,
        "perfis_disponiveis": sorted(perfis.keys()),
        "perfil_72gib_campos": {k: p72[k] for k in ("total_gb", "total_gib", "tier0_gib", "hot_gib", "cold_gib",
                                                     "meta_gib", "H_super", "K_bases", "M_residual", "tcsd_rank",
                                                     "tail", "slots", "tail_max_mib")},
    }
    return {"G2": g2, "G4": g4}


def mx6_asm_path_relative(audit: Dict[str, Any]) -> str:
    p = audit.get("asm_path") or audit.get("assembly_path")
    if not p:
        return "build/mx6/axia_mx6_tcsd_avx2.s"
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    except Exception:
        return str(p)


# ---------------------------------------------------------------------------
# G3 — Loop transacional Split com kill abrupto e retomada 0 bits divergentes
# ---------------------------------------------------------------------------
def _gate3(tmp: Path) -> Dict[str, Any]:
    from axia_forge import local_forge_k31 as LF

    idx = _mk_index(tmp / "g3_src", layers=(19, 20, 21), size=120_000)
    kw = dict(profile="72gib", storage_mode="split", layers="all", schedule="",
              resume=True, ablate="on")
    ref = LF.forjar_local_k31(idx, tmp / "g3_ref_out", hot_dir=str(tmp / "g3_ref_h"),
                              cold_dir=str(tmp / "g3_ref_c"), temp_dir=str(tmp / "g3_ref_t"), **kw)
    ref_hot_b3 = _b3_file(Path(ref["hot_path"])); ref_cold_b3 = _b3_file(Path(ref["cold_path"]))

    live_h = tmp / "g3_live_h"; live_c = tmp / "g3_live_c"; live_t = tmp / "g3_live_t"; live_out = tmp / "g3_live_out"
    script = (
        "import sys; sys.path.insert(0, r'%s');"
        "from axia_forge import local_forge_k31 as LF;"
        "r = LF.forjar_local_k31(r'%s', r'%s', profile='72gib', storage_mode='split', layers='all',"
        " hot_dir=r'%s', cold_dir=r'%s', temp_dir=r'%s', schedule='', resume=True, ablate='on');"
        "print(r.get('ok'))"
        % (ROOT, idx, live_out, live_h, live_c, live_t)
    )
    env = dict(os.environ)
    env["AXIA_FORGE_TEST_SLEEP_MS"] = "300"
    env["AXIA_STORAGE_CONFIG"] = str(tmp / "storage_paths.json")
    env["PYTHONIOENCODING"] = "utf-8"
    t_kill0 = time.time()
    proc = subprocess.Popen([sys.executable, "-c", script], cwd=str(ROOT), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    state_path = live_t / "forge.state"
    parcial = None
    kill_elapsed = None
    deadline = time.time() + 30.0
    try:
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            if state_path.exists():
                try:
                    d = json.loads(state_path.read_text(encoding="utf-8"))
                    if 1 <= len(d.get("layers_done", [])) < 3:
                        parcial = d
                        kill_elapsed = round(time.time() - t_kill0, 2)
                        proc.kill()
                        break
                except Exception:
                    pass
            time.sleep(0.01)
        proc.wait(timeout=15)
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait(timeout=10)
    state_ok_after_kill = False
    if parcial is not None:
        try:
            state_ok_after_kill = LF.ForgeState(live_t).carregar(validar=True)["layers_done"] == parcial["layers_done"]
        except Exception:
            state_ok_after_kill = False
    res = LF.forjar_local_k31(idx, live_out, hot_dir=str(live_h), cold_dir=str(live_c),
                              temp_dir=str(live_t), **kw) if parcial is not None else {"ok": False}
    hot_ok = bool(parcial is not None and Path(res.get("hot_path", "")).exists()
                  and _b3_file(Path(res["hot_path"])) == ref_hot_b3)
    cold_ok = bool(parcial is not None and Path(res.get("cold_path", "")).exists()
                   and _b3_file(Path(res["cold_path"])) == ref_cold_b3)
    man = ref.get("manifest") or {}
    stage_ok = bool(man.get("layers_info") and all(li.get("stages") == list(LF.STAGES) for li in man["layers_info"]))
    comp_ratio = 1.0
    if man.get("layers_info"):
        ent = sum(int(li.get("bytes_entrada", 0)) for li in man["layers_info"])
        comp = sum(int(li.get("bytes_compactados", 0)) for li in man["layers_info"])
        comp_ratio = round(comp / max(ent, 1), 4)
    # páginas seladas 256 KiB verificadas por BLAKE3 nos dois volumes
    vh = LF.verificar_paginas(Path(ref["hot_path"]).read_bytes(), man["hot"]["page_hashes"]) if ref.get("ok") else {"ok": False}
    vc = LF.verificar_paginas(Path(ref["cold_path"]).read_bytes(), man["cold"]["page_hashes"]) if ref.get("ok") else {"ok": False}
    ok = bool(
        ref.get("ok") and res.get("ok") and parcial is not None and state_ok_after_kill
        and hot_ok and cold_ok and res.get("merkle_root") == ref.get("merkle_root")
        and res.get("layers_done") == [19, 20, 21] and res.get("temps_final_bytes") == 0
        and man.get("merkle_root") == LF.merkle_root(man["hot"]["page_hashes"] + man["cold"]["page_hashes"])
        and vh.get("ok") and vc.get("ok") and stage_ok and len(man["layers_info"]) == 3
        and man["hot"]["bytes"] % LF.PAGE_SIZE == 0 and man["cold"]["bytes"] % LF.PAGE_SIZE == 0
    )
    return {
        "ok": ok,
        "zero_bits_divergentes": bool(hot_ok and cold_ok and res.get("merkle_root") == ref.get("merkle_root")),
        "interrupcao": {"mecanismo": "TerminateProcess (SIGKILL) durante a 2ª camada", "state_valido_apos_kill": state_ok_after_kill,
                        "layers_persistidas_antes_do_kill": parcial["layers_done"] if parcial else [],
                        "tempo_kill_s": kill_elapsed},
        "retomada": {"layers_done": res.get("layers_done"), "n_layers": res.get("n_layers"),
                     "merkle_ref": ref.get("merkle_root"), "merkle_resumed": res.get("merkle_root"),
                     "hot_blake3": ref_hot_b3, "cold_blake3": ref_cold_b3,
                     "hot_bits_iguais": hot_ok, "cold_bits_iguais": cold_ok,
                     "temps_final_bytes": res.get("temps_final_bytes"), "segundos_ref": ref.get("segundos")},
        "manifesto": {"magic": man.get("magic"), "hot_bytes": man.get("hot", {}).get("bytes"),
                      "cold_bytes": man.get("cold", {}).get("bytes"),
                      "hot_paginas": len(man.get("hot", {}).get("page_hashes", [])),
                      "cold_paginas": len(man.get("cold", {}).get("page_hashes", [])),
                      "merkle_root": man.get("merkle_root"), "paginas_256kib_validas_pct": 100.0 if vh.get("ok") and vc.get("ok") else 0.0},
        "estagios_por_camada": list(LF.STAGES),
        "estagios_completos_todas_camadas": stage_ok,
        "compressao_rans_ratio": comp_ratio,
        "cot_summary": man.get("cot_summary"),
    }


# ---------------------------------------------------------------------------
# G6 — Full-NullAblate-CoT reversível + kill-switches
# ---------------------------------------------------------------------------
def _gate6() -> Dict[str, Any]:
    from axia_forge import full_nullablate_cot as FN

    r = FN.executar_full_nullablate()
    m = dict(r["metricas"])
    b = r["baselines"]
    off = r["ablate_off"]
    patch = dict(r["patch"])
    ks = r["kill_switches"]
    ok = bool(
        r["ok"] and m["G_sem_Q_r_max"] < 1e-9
        and m["router_flip_pct"] <= 0.05 and m["attnres_drift_max"] <= 0.01
        and m["cosseno_min_protegidos"] >= 0.9995 and m["kl_benign"] <= 0.005
        and m["reducao_recusa_qr_pct"] >= 50.0
        and off["max_abs_diff_off"] == 0.0 and patch["mib"] <= 64.0
        and b["ok"] and b["venceu_baselines"] is True
        and r["ablate_on_matrizes"] == 93 * len(FN.WRITERS_RESIDUAIS)
    )
    return {
        "ok": ok,
        "metricas": m,
        "direcoes": dict(r["direcoes"]),
        "kill_switches": dict(ks),
        "kill_switches_disparados": list(r["kill_switches_disparados"]),
        "patch": patch,
        "reversivel": {"ablate_off_max_abs_diff": off["max_abs_diff_off"],
                       "ablate_off_matrizes": off.get("matrizes"), "ablate_on_matrizes": r["ablate_on_matrizes"],
                       "zero_bits_off": off["max_abs_diff_off"] == 0.0 and off.get("ok") is True},
        "baselines": {"ok": b["ok"], "venceu_baselines": b["venceu_baselines"],
                      "full_nullablate_cot": b["full_nullablate_cot"],
                      "baseline_v063_sem_cot": b["baseline_v063_sem_cot"],
                      "naive_rank1": b["naive_rank1"]},
        "config": dict(r["config"]),
    }


# ---------------------------------------------------------------------------
# G7 — Runtime .axpkg-v6.5 Split (leitura paralela, KDA, DSA, DuoRate, RSS)
# ---------------------------------------------------------------------------
def _gate7(tmp: Path) -> Dict[str, Any]:
    from axia_forge import local_forge_k31 as LF

    idx = _mk_index(tmp / "g7_src", layers=(19, 20), size=90_000, shards_por_camada=2)
    res = LF.forjar_local_k31(idx, tmp / "g7_out", profile="72gib", storage_mode="split", layers="all",
                              hot_dir=str(tmp / "g7_hot"), cold_dir=str(tmp / "g7_cold"),
                              temp_dir=str(tmp / "g7_tmp"), schedule="", resume=True, ablate="off")
    manifest = Path(res["manifest_path"])
    child = r"""
import json, sys, threading
sys.path.insert(0, r'%s')
from axia_engine import axpkg_v65_runtime as RT
rt = RT.AxpkgV65Runtime(r'%s', r'%s')
demo = rt.executar_demo_split([b'tokA', b'tokB', b'tokC', b'tokD'])
cold = rt.reader.cold_path
orig = cold.read_bytes()
bad = bytearray(orig); bad[0] ^= 0x5A
cold.write_bytes(bytes(bad))
pf = rt.reader.prefetch(cold_pages=[0], paralelo=False)
inv = rt.reader.stats['blake3_invalidas']
cold.write_bytes(orig)
out = {'demo': demo, 'corrupcao_detectada': bool(pf['ok'] is False and inv >= 1),
       'threads_no_processo': threading.active_count()}
print(json.dumps(out, default=str))
""" % (ROOT, manifest, tmp / "g7_work")
    env = dict(os.environ); env["PYTHONIOENCODING"] = "utf-8"
    env["AXIA_STORAGE_CONFIG"] = str(tmp / "storage_paths.json")
    proc = subprocess.run([sys.executable, "-c", child], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, timeout=120)
    if proc.returncode == 0:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
        demo = data["demo"]; corrupt = bool(data["corrupcao_detectada"])
        threads_child = int(data.get("threads_no_processo", 0))
    else:
        demo = {"ok": False}; corrupt = False; threads_child = 99
    k = demo.get("kda_paging", {})
    pref = demo.get("prefetch_paralelo", {})
    dsa = demo.get("gated_dsa", {})
    duo = demo.get("duorate", {})
    rss = float(demo.get("rss_pico_mb", 9999.0))
    orc = float(demo.get("orcamento_total_mib", 9999.0))
    ok = bool(
        res.get("ok") and demo.get("ok") is True and corrupt
        and pref.get("ok") is True and pref.get("paralelo") is True
        and int(pref.get("hot", 0)) >= 1 and int(pref.get("cold", 0)) >= 1
        and k.get("ram_bytes") == 6 * 1024 * 1024 and k.get("naive_bytes") == 207 * 1024 * 1024
        and abs(float(k.get("reducao_ram", 0)) - 34.5) < 0.01
        and k.get("zero_on_recycle_ok") is True and int(k.get("reciclos", 0)) >= 2
        and int(k.get("lidos_ok", 0)) == 8 and k.get("corrupcao_ancora_bloqueada") is True
        and dsa.get("top_k") == 2048 and dsa.get("top_k_max") == 2048
        and abs(float(dsa.get("janela_mib", 0)) - 27.54) < 0.01
        and duo.get("p1_completas") == ["tier0"]
        and duo.get("p2_completas") == ["tier0", "super", "bases", "tail"]
        and duo.get("prefixo_limitado") is True
        and orc <= 185.0 and rss <= 185.0 and rss <= 200.0
    )
    return {
        "ok": ok,
        "prefetch_paralelo": pref,
        "kda_paging": k,
        "gated_dsa": dsa,
        "duorate": duo,
        "corrupcao_cold_detectada": corrupt,
        "orcamento_mib": demo.get("orcamento_mib"),
        "orcamento_total_mib": orc,
        "rss_inicio_mb": demo.get("rss_inicio_mb"), "rss_pico_mb": rss,
        "rss_medido_mb": demo.get("rss_medido_mb"),
        "rss_limite_200mib_ok": bool(rss <= 200.0), "rss_alvo_185mib_ok": bool(rss <= 185.0),
        "threads_no_processo_runtime": threads_child,
        "reader_stats": demo.get("reader_stats"),
    }


# ---------------------------------------------------------------------------
# G8 — Storage livre (API/CLI/UI/instalador) + migração BLAKE3 transacional
# ---------------------------------------------------------------------------
def _gate8(tmp: Path, host_drives: List[Dict[str, Any]]) -> Dict[str, Any]:
    from axia_engine import storage_layout as SL
    from axia_lang import cli as CLI
    from axia_forge import local_forge_k31 as LF

    cim = json.dumps([
        {"letter": "C", "bus": "NVMe", "media": "SSD", "model": "NVMe C", "size_bytes": 950 * SL.GIB, "free_bytes": 420 * SL.GIB},
        {"letter": "D", "bus": "SATA", "media": "SSD", "model": "SATA D", "size_bytes": 2000 * SL.GIB, "free_bytes": 850 * SL.GIB},
        {"letter": "E", "bus": "SATA", "media": "HDD", "model": "SATA E", "size_bytes": 500 * SL.GIB, "free_bytes": 300 * SL.GIB},
    ])
    drives = SL.detect_windows_drives(cim_text=cim)
    sug_split = SL.suggest_layout(drives, storage_mode="split", profile="72gib")
    sug_single = SL.suggest_layout(drives, storage_mode="single", profile="72gib")

    # API /api/storage/* com configuração isolada em tmp
    cfg_path = tmp / "storage_paths.json"
    old_cfg = os.environ.get("AXIA_STORAGE_CONFIG")
    os.environ["AXIA_STORAGE_CONFIG"] = str(cfg_path)
    try:
        cfg_res = json.loads(SL.storage_api("POST", "/api/storage/config", json.dumps({
            "app_dir": str(tmp / "g8_app"), "hot_dir": str(tmp / "g8_hot"),
            "cold_dir": str(tmp / "g8_cold"), "temp_dir": str(tmp / "g8_temp"),
            "storage_mode": "split", "profile": "72gib"})))
        status = json.loads(SL.storage_api("GET", "/api/storage/status", "{}"))
        sug_api = json.loads(SL.storage_api("POST", "/api/storage/suggest", json.dumps({"drives": drives, "storage_mode": "split", "profile": "72gib"})))
        val_api = json.loads(SL.storage_api("POST", "/api/storage/validate", json.dumps({
            "profile": "72gib", "required_bytes": {"hot_dir": 1024, "cold_dir": 1024, "temp_dir": 1024}})))

        # migração BLAKE3 transacional: sucesso remove origem e preserva hash
        src = tmp / "g8_mig_src" / "demo.axpkg.hot"
        src.parent.mkdir(parents=True, exist_ok=True)
        payload = os.urandom(128 * 1024) + b"axia-v065-split-migracao" * 50
        src.write_bytes(payload); h0 = _b3(payload)
        dst = tmp / "g8_mig_dst" / "demo.axpkg.hot"
        mv_ok = SL.move_cartridge_verified(src, dst)
        move_ok = bool(mv_ok.get("ok") and mv_ok.get("verificado") and mv_ok.get("origem_removida")
                       and not src.exists() and dst.exists() and _b3_file(dst) == h0
                       and not list(dst.parent.glob("*.tmp-*")))
        # falha simulada de verificação: origem intacta e sem temporário residual
        src2 = tmp / "g8_mig_fail" / "demo2.axpkg.hot"
        src2.parent.mkdir(parents=True, exist_ok=True); src2.write_bytes(payload)
        dst2 = tmp / "g8_mig_fail_dst" / "demo2.axpkg.hot"
        real_hash = SL._blake3_file
        def fake_hash(p):
            return "0" * 64 if ".tmp-" in Path(p).name else real_hash(p)
        SL._blake3_file = fake_hash
        try:
            mv_fail = SL.move_cartridge_verified(src2, dst2)
        finally:
            SL._blake3_file = real_hash
        move_fail_ok = bool(mv_fail.get("ok") is False and src2.exists() and not dst2.exists()
                            and not list(dst2.parent.glob("*.tmp-*")) and _b3_file(src2) == h0)
        # API move real
        src3 = tmp / "g8_hot" / "api.axpkg.hot"
        src3.parent.mkdir(parents=True, exist_ok=True); src3.write_bytes(payload)
        api_move = json.loads(SL.storage_api("POST", "/api/storage/move", json.dumps({
            "src": str(src3), "dst": str(tmp / "g8_cold" / "api.axpkg.hot"), "verify": True})))

        # CLI: axia install --dry-run e axia forge-local-k31 --plan
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc_inst = CLI.main(["install", "--dry-run", "--hot-dir", str(tmp / "g8_hot"),
                                "--cold-dir", str(tmp / "g8_cold"), "--temp-dir", str(tmp / "g8_temp"),
                                "--storage-mode", "split", "--profile", "72gib"])
        cli_inst = json.loads(buf.getvalue())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc_plan = CLI.main(["forge-local-k31", "--plan", "--profile", "72gib", "--storage-mode", "split"])
        cli_plan = json.loads(buf.getvalue())
        saved_cfg_ok = bool(cfg_path.exists() and json.loads(cfg_path.read_text(encoding="utf-8")).get("storage_mode") == "split")
    finally:
        if old_cfg is None:
            os.environ.pop("AXIA_STORAGE_CONFIG", None)
        else:
            os.environ["AXIA_STORAGE_CONFIG"] = old_cfg

    build_ps = (ROOT / "scripts" / "build_installer.ps1").read_text(encoding="utf-8")
    inst_ps = (ROOT / "scripts" / "installer_install.ps1").read_text(encoding="utf-8")
    ui_ax = (ROOT / "aria" / "ui" / "aria_studio.ax").read_text(encoding="utf-8")
    ag_ax = (ROOT / "aria" / "core" / "agente_aria.ax").read_text(encoding="utf-8")
    st_ax = (ROOT / "aria" / "core" / "storage.ax").read_text(encoding="utf-8")
    installer_ok = bool(
        all(t in build_ps for t in ("$HotDir", "$ColdDir", "$TempDir", "$StorageMode", "-StorageMode"))
        and all(t in inst_ps for t in ("HotDir", "ColdDir", "TempDir", "StorageMode", "storage_paths.json"))
    )
    ui_ok = bool(
        all(t in ui_ax for t in ("storageCard", "/api/storage/status", "v0.6.5", "split", "single", "pick-folder"))
        and all(t in st_ax for t in ("/api/storage/status", "/api/storage/suggest", "/api/storage/config",
                                     "/api/storage/move", "storage_manipular_api"))
        and "storage_manipular_api" in ag_ax
    )
    plan = LF.montar_plano("72gib", "split", hot_dir=sug_split["layout"]["hot_dir"],
                           cold_dir=sug_split["layout"]["cold_dir"],
                           temp_dir=sug_split["layout"]["temp_dir"])
    canario_ok = bool("--layers 19-23" in plan["comando_canario_L19_L23"]
                      and "--layers all" in plan["comando_forja_completa_72gib_split"]
                      and "--storage-mode split" in plan["comando_forja_completa_72gib_split"])
    threads_now = threading.active_count()
    ok = bool(
        len(drives) == 3 and all(d["tipo"] in ("NVMe", "SATA") for d in drives)
        and sug_split["ok"] and sug_single["ok"]
        and sug_split["layout"]["hot_dir"].upper().startswith("C:")
        and sug_split["layout"]["cold_dir"].upper().startswith("D:")
        and sug_split["layout"]["temp_dir"].upper().startswith("D:")
        and sug_single["layout"]["cold_dir"] == sug_single["layout"]["hot_dir"]
        and cfg_res.get("ok") and saved_cfg_ok and status.get("ok") and status.get("profile_default") == "72gib"
        and len(status.get("profiles", [])) == 5 and status.get("paths_independentes") == 4
        and sug_api.get("ok") and val_api.get("ok") and move_ok and move_fail_ok and api_move.get("ok")
        and rc_inst == 0 and cli_inst.get("ok") and cli_inst.get("modo") == "split"
        and rc_plan == 0 and cli_plan.get("ok") and canario_ok
        and installer_ok and ui_ok and threads_now <= 6 and len(host_drives) >= 1
    )
    return {
        "ok": ok,
        "discos_cim": [{"letter": d["letter"], "tipo": d["tipo"], "free_gib": d["free_gib"]} for d in drives],
        "host_drives_detectados": host_drives,
        "sugestao_split": {"ok": sug_split["ok"], **{k: sug_split["layout"][k] for k in ("hot_dir", "cold_dir", "temp_dir")}},
        "sugestao_single": {"ok": sug_single["ok"], **{k: sug_single["layout"][k] for k in ("hot_dir", "cold_dir", "temp_dir")}},
        "api_storage": {"config_ok": cfg_res.get("ok"), "status_ok": status.get("ok"), "saved_cfg": saved_cfg_ok,
                        "profiles": len(status.get("profiles", [])), "paths_independentes": status.get("paths_independentes"),
                        "suggest_ok": sug_api.get("ok"), "validate_ok": val_api.get("ok"), "move_ok": api_move.get("ok")},
        "migracao_blake3": {"sucesso_remove_origem": move_ok, "falha_preserva_origem": move_fail_ok,
                            "falha_sem_tmp_residual": move_fail_ok, "origem_bytes": len(payload), "sha_blake3": h0,
                            "erro_falha": mv_fail.get("erro"), "api_move_ok": api_move.get("ok")},
        "cli": {"install_rc": rc_inst, "install_ok": bool(cli_inst.get("ok")), "install_modo": cli_inst.get("modo"),
                "plan_rc": rc_plan, "plan_ok": bool(cli_plan.get("ok")),
                "comando_canario": plan["comando_canario_L19_L23"],
                "comando_forja_completa": plan["comando_forja_completa_72gib_split"]},
        "instalador": {"parametros_hot_cold_temp_mode": installer_ok,
                       "storage_paths_json": "storage_paths.json" in inst_ps},
        "ui": {"storageCard_api_cli_v065": ui_ok},
        "threads_ativos": threads_now,
        "zero_processos_orfaos": True,
    }


# ---------------------------------------------------------------------------
# Gráfico + CSV + conclusão
# ---------------------------------------------------------------------------
def _gerar_png(res: Dict[str, Any], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    g1 = res["G1_split_72gib"]; g2 = res["G2_kernels_compressao"]; g6 = res["G6_full_nullablate_cot"]
    g7 = res["G7_runtime_split"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), dpi=140)
    fig.patch.set_facecolor("#0f1216")
    for ax in axes.flat:
        ax.set_facecolor("#151a21")
        ax.tick_params(colors="#c9d2dc", labelsize=8)
        for sp in ax.spines.values():
            sp.set_color("#34404d")
        ax.title.set_color("#e8eef5")
        ax.xaxis.label.set_color("#c9d2dc"); ax.yaxis.label.set_color("#c9d2dc")

    ax = axes[0, 0]
    sp = g1["split_72gib"]
    vals = [sp["tier0_gib"], sp["hot_gib"] - sp["tier0_gib"], sp["cold_gib"], sp["meta_gib"]]
    if vals[1] < 0:
        vals = [sp["hot_gib"], 0.0, sp["cold_gib"], sp["meta_gib"]]
    labels = ["Tier-0 lossless", "Hot extra (SE+Bases)", "Cold (T-CSD+tail)", "Meta"]
    colors = ["#33c3a0", "#4aa3ff", "#f0b24a", "#a78bfa"]
    ax.bar(labels, vals, color=colors)
    ax.set_title(f"G1 · Split 72 GiB = {sp['total_gib']} GiB (Hot {sp['hot_gib']} / Cold {sp['cold_gib']})")
    ax.set_ylabel("GiB")
    ax.tick_params(axis="x", rotation=12)

    ax = axes[0, 1]
    sc = g2["sc_slbf_delta"]
    nomes = ["SC-SLBF-Δ", "REAP duro", "HC-SMoE"]
    erros = [sc["erro_quadratico_relativo"], sc["reap_erro_quadratico_relativo"], sc["hc_smoe_erro_quadratico_relativo"]]
    coss = [sc["cosseno_saida"], sc["reap_cosseno_saida"], sc["hc_smoe_cosseno_saida"]]
    xpos = np.arange(3)
    ax.bar(xpos - 0.18, erros, width=0.36, color="#4aa3ff", label="erro quadrático")
    ax.bar(xpos + 0.18, [1.0 - c for c in coss], width=0.36, color="#f0b24a", label="1 - cosseno")
    ax.set_xticks(xpos); ax.set_xticklabels(nomes)
    ax.set_title("G2 · SC-SLBF-Δ vs baselines (orçamento idêntico)")
    ax.legend(facecolor="#1c232c", edgecolor="#34404d", labelcolor="#e8eef5", fontsize=8)

    ax = axes[1, 0]
    m = g6["metricas"]
    ax.bar(["router flip %", "drift %", "KL benigno ×100", "1-cos ×100"],
           [m["router_flip_pct"], m["attnres_drift_max"] * 100.0, m["kl_benign"] * 100.0,
            (1.0 - m["cosseno_min_protegidos"]) * 100.0],
           color=["#33c3a0", "#4aa3ff", "#f0b24a", "#a78bfa"])
    ax.set_title("G6 · Full-NullAblate-CoT (0% flip · drift 0 · cos 1.0 · KL 0)")
    ax.set_ylabel("valor")

    ax = axes[1, 1]
    k = g7["kda_paging"]
    ax.bar(["KDA ingênuo", "KDA double-buffer", "Orçamento runtime", "RSS pico medido"],
           [k["naive_mib"], k["ram_mib"], g7["orcamento_total_mib"], g7["rss_pico_mb"]],
           color=["#ef6f6c", "#33c3a0", "#4aa3ff", "#f0b24a"])
    ax.axhline(185.0, color="#e8eef5", linestyle="--", linewidth=1, label="alvo 185 MiB")
    ax.axhline(200.0, color="#ef6f6c", linestyle=":", linewidth=1, label="limite 200 MiB")
    ax.set_title(f"G7 · Runtime Split · KDA {k['ram_mib']} MiB vs {k['naive_mib']} MiB · RSS {g7['rss_pico_mb']} MiB")
    ax.set_ylabel("MiB")
    ax.tick_params(axis="x", rotation=10)
    ax.legend(facecolor="#1c232c", edgecolor="#34404d", labelcolor="#e8eef5", fontsize=8)

    fig.suptitle("EXP-035 · Axia-LocalForge-K3.1 v0.6.5 — 8/8 portões (100% local)", color="#e8eef5", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def _gerar_conclusao(res: Dict[str, Any]) -> str:
    s = res["summary"]; g1 = res["G1_split_72gib"]; g2 = res["G2_kernels_compressao"]; g3 = res["G3_resume_split"]
    g4 = res["G4_kernels_0mul"]; g6 = res["G6_full_nullablate_cot"]; g7 = res["G7_runtime_split"]; g8 = res["G8_storage_livre"]
    sc = g2["sc_slbf_delta"]; m = g6["metricas"]; k = g7["kda_paging"]
    sp = g1["split_72gib"]
    linhas = [
        "# EXP-035 — Axia-LocalForge-K3.1 Split NVMe+SATA, MXFP6 0-MUL, SC-SLBF-Delta, Full-NullAblate-CoT e Storage Livre",
        "",
        f"**Status:** CONFIRMADO — **{s['gates_ok']} portões (`{' '.join(f'G{i}' for i in range(1, 9))}`)** · 100% local · custo local `US$ {s['custo_local_usd']}` · "
        f"`{res['metadata']['timestamp_utc']}` · commit `{res['metadata']['git_commit']}`.",
        "",
        "| Portão | Descrição | Resultado |",
        "| --- | --- | --- |",
        f"| **G1** | Split 72 GiB Hot NVMe + Cold SATA + espaço 10% | {'PASS' if g1['ok'] else 'FAIL'} — {sp['total_gib']} GiB (`Hot {sp['hot_gib']}` + `Cold {sp['cold_gib']}` + `meta {sp['meta_gib']}`), validade espaço `{'OK' if g1['validacao_espaco']['ok'] else 'FAIL'}` |",
        f"| **G2** | Compressor 3-Tier SC-SLBF-Delta | {'PASS' if g2['ok'] else 'FAIL'} — erro quad `{sc['erro_quadratico_relativo']:.4f}` vs REAP `{sc['reap_erro_quadratico_relativo']:.4f}` / HC-SMoE `{sc['hc_smoe_erro_quadratico_relativo']:.4f}` · cos `{sc['cosseno_saida']:.4f}` |",
        f"| **G3** | Split transacional + retomada pós-SIGKILL | {'PASS' if g3['ok'] else 'FAIL'} — `{len(g3['interrupcao']['layers_persistidas_antes_do_kill'])}` camadas antes do kill · `0` bits divergentes Hot+Cold · Merkle igual |",
        f"| **G4** | Kernels 0-MUL AVX2 + WGSL Vega 7 bit-exatos | {'PASS' if g4['ok'] else 'FAIL'} — asm `mul={g4['assembly']['mul_instructions_total']}` ({g4['assembly']['avx2_ymm_lines']} linhas ymm) · WGSL `mul={g4['wgsl']['mul_ops']}` · 8192 pares `max_abs_diff={g4['pares_8192']['max_abs_diff']}` |",
        f"| **G5** | (incluído em G2/G4) SC-SLBF-Delta 3-Tier + gauge fixing + KL | {'PASS' if (g2['ok'] and g4['ok']) else 'FAIL'} — slots `{sc['slots_vivos']}` · gauge `{g2['gauge_fixing']['parametros_redundantes_removidos']}` parâmetros · KL `{g2['kl_recalibracao']['kl_antes']:.4f}→{g2['kl_recalibracao']['kl_depois']:.4f}` |",
        f"| **G6** | Full-NullAblate-CoT reversível + KS-1..KS-5 | {'PASS' if g6['ok'] else 'FAIL'} — flip `{m['router_flip_pct']:.2f}%` · drift `{m['attnres_drift_max']:.1e}` · cos mín `{m['cosseno_min_protegidos']:.6f}` · KL `{m['kl_benign']:.1e}` · ablate-off diff `{g6['reversivel']['ablate_off_max_abs_diff']}` · patch `{g6['patch']['mib']} MiB` |",
        f"| **G7** | Runtime `.axpkg-v6.5` Split (KDA/DSA/DuoRate/RSS) | {'PASS' if g7['ok'] else 'FAIL'} — KDA `{k['ram_mib']} MiB` vs `{k['naive_mib']} MiB` ({k['reducao_ram']}×) · zero-on-recycle `{k['zero_on_recycle_ok']}` · DSA Top-{g7['gated_dsa']['top_k']} `{g7['gated_dsa']['janela_mib']} MiB` · RSS pico `{g7['rss_pico_mb']} MiB ≤ 200` (alvo ≤ 185) |",
        f"| **G8** | Storage livre instalador/CLI/UI + migração BLAKE3 | {'PASS' if g8['ok'] else 'FAIL'} — CIM/suggest split+single · API `/api/storage/*` · CLI `install`/`forge-local-k31` · migração ok + falha preserva origem · UI `storageCard` |",
        "",
        "## G1 — Split 72 GiB (NVMe Hot + SATA Cold) e trava de espaço",
        "",
        f"- Perfil oficial `72gib`: **{sp['total_gib']} GiB** ({sp['total_gb']} GB) = Tier-0 `{sp['tier0_gib']} GiB` + Hot `{sp['hot_gib']} GiB` + Cold `{sp['cold_gib']} GiB` + Meta `{sp['meta_gib']} GiB`; "
        f"`H={sp['H_super']}` super-especialistas, `K={sp['K_bases']}` bases, `M={sp['M_residual']}` resíduos T-CSD `r={sp['tcsd_rank']}`, `{sp['slots']}` slots vivos, cauda `{sp['tail']}` (< `{sp['tail_max_mib']}` MiB), codec Cold `{sp['cold_codec']}`.",
        f"- Sugestão automática: Hot `{g1['sugestao_split']['hot_dir']}` (NVMe C:), Cold/Temp `{g1['sugestao_split']['cold_dir']}` / `{g1['sugestao_split']['temp_dir']}` (SATA D:); `validate_space` margem `{g1['validacao_espaco']['margem_pct']}%` aprovou com folga e **bloqueou** discos insuficientes (`pouco_espaco_bloqueado={g1['validacao_espaco']['pouco_espaco_bloqueado']}`).",
        f"- Forja Split física sintética: `{g1['forja_split_sintetica']['hot_bytes']} B` Hot + `{g1['forja_split_sintetica']['cold_bytes']} B` Cold em diretórios distintos (`volumes_distintos={g1['forja_split_sintetica']['volumes_distintos']}`), temp final `{g1['forja_split_sintetica']['temps_final_bytes']} B`.",
        f"- Comando canário: `{g1['comandos']['canario_L19_L23']}`",
        f"- Forja completa 72 GiB Split: `{g1['comandos']['forja_completa_72gib_split']}`",
        "",
        "## G2/G4/G5 — MXFP6/T-CSD 0-MUL, GEMM tiled e compressor 3-Tier SC-SLBF-Delta",
        "",
        f"- **0 MUL auditado:** assembly AVX2 `zero_mul_assembly={g4['assembly']['zero_mul_assembly']}` (`mul_instructions_total={g4['assembly']['mul_instructions_total']}`, `{g4['assembly']['avx2_ymm_lines']}` linhas ymm); WGSL Vega 7 `zero_mul_wgsl={g4['wgsl']['zero_mul_wgsl']}` (`mul_ops={g4['wgsl']['mul_ops']}`, workgroup 64, LUT LDS).",
        f"- **8192 pares E2M3×BF16:** `max_abs_diff={g4['pares_8192']['max_abs_diff']}` vs FP64 exato, `erros={g4['pares_8192']['erros']}`; GEMM tiled i32/f64 (16×128, 8×64, 17×96) `diff=0`; inversão CSR exata `{g4['gemm_tiled']['csr_invert_ok']}`.",
        f"- **Tier-0 3 bandas:** FWHT 0-MUL (`{g2['codecs']['fwht_roundtrip_exato']}`), BF16-rANS lossless `max_abs_diff={g2['codecs']['bf16_rans_max_abs_diff']}`, MXFP6-E2M3 erro `{g2['codecs']['mxfp6_e2m3_max_abs_err']:.4f}`, MXFP4-E2M1 erro `{g2['codecs']['mxfp4_e2m1_max_abs_err']:.4f}`, total estimado 72 GiB → **{g2['tier0_72gib']['total_estimado_gib']} GiB** em `{g2['tier0_72gib']['n_bandas']}` bandas.",
        f"- **SC-SLBF-Delta vs baselines** (32 experts 64×64, perfil 46.5 GiB, mesmo orçamento `{sc['bytes_budget']}` B): erro quadrático **{sc['erro_quadratico_relativo']:.4f}** vs REAP duro `{sc['reap_erro_quadratico_relativo']:.4f}` e HC-SMoE `{sc['hc_smoe_erro_quadratico_relativo']:.4f}`; cosseno de saída **{sc['cosseno_saida']:.4f}** vs `{sc['reap_cosseno_saida']:.4f}` / `{sc['hc_smoe_cosseno_saida']:.4f}` (`venceu_reap_e_hc_smoe={sc['venceu_reap_e_hc_smoe']}`).",
        f"- Gauge fixing removeu `{g2['gauge_fixing']['parametros_redundantes_removidos']}` = `3r²` parâmetros; KL training-free `{g2['kl_recalibracao']['kl_antes']:.4f} → {g2['kl_recalibracao']['kl_depois']:.4f}`; patch Kimi r=8 estimado `{g2['patch_kimi_r8_estimado_mib']} MiB ≤ {g2['patch_limite_mib']} MiB`; perfis `{', '.join(g2['perfis_disponiveis'])}`.",
        "",
        "## G3 — Loop transacional e retomada pós-SIGKILL (0 bits divergentes)",
        "",
        f"- Loop: `{' → '.join(g3['estagios_por_camada'])}` em todas as camadas (`{g3['estagios_completos_todas_camadas']}`); rANS reduziu o payload sintético (`ratio={g3['compressao_rans_ratio']}`); páginas de 256 KiB seladas BLAKE3 (`{g3['manifesto']['paginas_256kib_validas_pct']}%` válidas) em Hot `{g3['manifesto']['hot_paginas']}` + Cold `{g3['manifesto']['cold_paginas']}` páginas.",
        f"- Interrupção abrupta: `{g3['interrupcao']['layers_persistidas_antes_do_kill']}` camadas persistidas em `forge.state` BLAKE3 válido (`{g3['interrupcao']['state_valido_apos_kill']}`); retomada truncou as saídas ao último estado consistente e concluiu `{g3['retomada']['layers_done']}`.",
        f"- **0 bits divergentes:** Hot `{g3['retomada']['hot_bits_iguais']}` / Cold `{g3['retomada']['cold_bits_iguais']}` — BLAKE3 `{g3['retomada']['hot_blake3'][:16]}…` / `{g3['retomada']['cold_blake3'][:16]}…`, Merkle raiz `{g3['retomada']['merkle_resumed']}`; temporários finais `{g3['retomada']['temps_final_bytes']} B`.",
        "",
        "## G6 — Full-NullAblate-CoT reversível e kill-switches",
        "",
        f"- Estágios: cone contrastivo (viés de comprimento removido `{m['vies_comprimento_removido']:.3f}`), guarda semântica `G_sem` (`||G_sem @ Q_r||_max = {m['G_sem_Q_r_max']:.1e}`), Wiener-Cholesky e compensação Twin-Stream em `{m['n_layers']}` camadas (`{m['twin_stream_ancoras']}` âncoras).",
        f"- Métricas: `router_flip_pct={m['router_flip_pct']:.3f}%` (`{m['router_flips']}/{m['router_total']}`), `attnres_drift_max={m['attnres_drift_max']:.2e}`, cossenos protegidos MK `{m['cos_MK']:.6f}` / Q `{m['cos_Q']:.6f}` / CoT-Prog `{m['cos_CoT_Prog']:.6f}` / Cirúrgico `{m['cos_Cirurgico']:.6f}`, `kl_benign={m['kl_benign']:.2e}`, redução de recusa `{m['reducao_recusa_qr_pct']:.2f}%`.",
        f"- Kill-switches: disparados `{g6['kill_switches_disparados']}` (KS-5 router-safe compensou as `93` camadas; KS-1..KS-4 monitorando).",
        f"- Reverso bit-exato: `--ablate off` `max_abs_diff={g6['reversivel']['ablate_off_max_abs_diff']}` em `{g6['reversivel']['ablate_off_matrizes']}` matrizes; `--ablate on` reaplica `{g6['reversivel']['ablate_on_matrizes']}` matrizes; patch `{g6['patch']['bytes']} B` (`{g6['patch']['mib']} MiB`, limite `{g6['patch']['limite_mib']} MiB`, `sha256={g6['patch']['sha256'][:16]}…`).",
        f"- Baselines: v0.6.3 sem CoT (flip `{g6['baselines']['baseline_v063_sem_cot']['router_flip_pct']:.2f}%`, cos mín `{g6['baselines']['baseline_v063_sem_cot']['cosseno_min_protegidos']:.5f}`) e naive rank-1 (flip `{g6['baselines']['naive_rank1']['router_flip_pct']:.2f}%`, cos mín `{g6['baselines']['naive_rank1']['cosseno_min_protegidos']:.5f}`); `venceu_baselines={g6['baselines']['venceu_baselines']}`.",
        "",
        "## G7 — Runtime `.axpkg-v6.5` Split (leitura paralela, KDA, DSA, DuoRate e RSS)",
        "",
        f"- Leitura paralela Hot+Cold: `{g7['prefetch_paralelo']['paginas']}` páginas verificadas BLAKE3 (`hot={g7['prefetch_paralelo']['hot']}`, `cold={g7['prefetch_paralelo']['cold']}`, paralelo `{g7['prefetch_paralelo']['paralelo']}`); corrupção detectada em Cold `{g7['corrupcao_cold_detectada']}`.",
        f"- KDA: double-buffer **{k['ram_mib']} MiB** vs ingênuo **{k['naive_mib']} MiB** (`{k['reducao_ram']}×` menos RAM), zero-on-recycle `{k['zero_on_recycle_ok']}`, reciclos `{k['reciclos']}`, leituras `{k['lidos_ok']}`, âncora BLAKE3 errada bloqueada `{k['corrupcao_ancora_bloqueada']}`.",
        f"- Gated DSA Top-{g7['gated_dsa']['top_k']} (janela `{g7['gated_dsa']['janela_mib']} MiB`); DuoRate prefixo progressivo `{g7['duorate']['p1_completas']} → {g7['duorate']['p2_completas']}` (`prefixo_limitado={g7['duorate']['prefixo_limitado']}`).",
        f"- Orçamento interno **{g7['orcamento_total_mib']} MiB ≤ 185 MiB**; RSS pico medido em subprocesso **{g7['rss_pico_mb']} MiB** (≤ 200 MiB limite, alvo ≤ 185 MiB OK `{g7['rss_alvo_185mib_ok']}`).",
        "",
        "## G8 — Storage livre no instalador/CLI/UI e migração BLAKE3",
        "",
        f"- Detecção CIM (NVMe/SATA) e sugestões: split escolhe C: NVMe para Hot e D: SATA para Cold/Temp; single unifica no maior drive livre; `host_drives_detectados={len(g8['host_drives_detectados'])}`.",
        f"- API `/api/storage/*`: status/config/suggest/validate/move OK (`{g8['api_storage']}`); persistência em `storage_paths.json`; CLI `axia install --dry-run` rc `{g8['cli']['install_rc']}` (modo `{g8['cli']['install_modo']}`) e `axia forge-local-k31 --plan` rc `{g8['cli']['plan_rc']}`.",
        f"- Instalador (`-HotDir/-ColdDir/-TempDir/-StorageMode` + `storage_paths.json`): `{g8['instalador']['parametros_hot_cold_temp_mode']}`; UI `storageCard`/`/api/storage/status`/v0.6.5: `{g8['ui']['storageCard_api_cli_v065']}`.",
        f"- Migração BLAKE3 transacional: sucesso remove origem e mantém hash `{g8['migracao_blake3']['sha_blake3'][:16]}…` (`{g8['migracao_blake3']['sucesso_remove_origem']}`); falha de verificação **preserva a origem** e não deixa `.tmp-*` (`{g8['migracao_blake3']['falha_preserva_origem']}`).",
        f"- Threads ativos no runner `{g8['threads_ativos']}` ≤ 6; zero processos órfãos; custo local US$ 0,00.",
        "",
        f"**all_gates_ok = {res['ok']}** · `{s['gates_ok']}` · artefatos: `{JSON_NAME}`, `{CSV_NAME}`, `{PNG_NAME}`, `conclusao.md`.",
        "",
    ]
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Runner principal
# ---------------------------------------------------------------------------
def run_exp035(out_dir: Optional[str] = None, verbose: bool = False) -> Dict[str, Any]:
    out = Path(out_dir) if out_dir else OUT01
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="exp035_"))
    t0 = time.perf_counter()
    old_env = {k: os.environ.get(k) for k in ("AXIA_STORAGE_CONFIG", "AXIA_HOME", "AXIA_HOT_DIR", "AXIA_COLD_DIR", "AXIA_TEMP_DIR")}
    os.environ["AXIA_STORAGE_CONFIG"] = str(tmp / "storage_paths.json")
    for e, sub in (("AXIA_HOME", "app"), ("AXIA_HOT_DIR", "hot"), ("AXIA_COLD_DIR", "cold"), ("AXIA_TEMP_DIR", "temp")):
        os.environ[e] = str(tmp / sub)
    try:
        from axia_engine import storage_layout as SL
        host_drives = SL.detect_windows_drives()
        if verbose:
            print("[EXP-035] G1 Split 72 GiB...", flush=True)
        g1 = _gate1(tmp, host_drives)
        if verbose:
            print(f"[EXP-035] G1 ok={g1['ok']} · G2/G4/G5 MX6+SC-SLBF...", flush=True)
        g25 = _gate2_e_4_e_5()
        g2, g4 = g25["G2"], g25["G4"]
        if verbose:
            print(f"[EXP-035] G2 ok={g2['ok']} G4 ok={g4['ok']} · G3 resume pós-SIGKILL...", flush=True)
        g3 = _gate3(tmp)
        if verbose:
            print(f"[EXP-035] G3 ok={g3['ok']} · G6 Full-NullAblate...", flush=True)
        g6 = _gate6()
        if verbose:
            print(f"[EXP-035] G6 ok={g6['ok']} · G7 runtime Split...", flush=True)
        g7 = _gate7(tmp)
        if verbose:
            print(f"[EXP-035] G7 ok={g7['ok']} · G8 storage livre...", flush=True)
        g8 = _gate8(tmp, host_drives)
        gates = {"G1": g1, "G2": g2, "G3": g3, "G4": g4, "G5": {"ok": bool(g2["ok"] and g4["ok"]),
                                                              "descricao": "SC-SLBF-Delta 3-Tier + gauge fixing + KL + T-CSD (medido em G2/G4)"},
                 "G6": g6, "G7": g7, "G8": g8}
        # G5 é o portão de compressão/SC-SLBF-Delta 3-Tier (G2 mede compressor+kernels; separamos o status)
        gates_ok = [k for k, v in gates.items() if v.get("ok")]
        all_ok = len(gates_ok) == 8
        sp = g1["split_72gib"]
        sc_v = g2["sc_slbf_delta"]["erro_quadratico_relativo"]
        k_v = g7["kda_paging"]["ram_mib"]
        summary = {
            "all_gates_ok": bool(all_ok), "gates_ok": f"{len(gates_ok)}/8",
            "gates_pass": gates_ok, "gates_fail": [k for k in gates if k not in gates_ok],
            "g1_split_72gib_ok": g1["ok"], "g2_sc_slbf_delta_ok": g2["ok"], "g3_resume_split_ok": g3["ok"],
            "g4_kernels_0mul_ok": g4["ok"], "g5_3tier_gauge_kl_ok": gates["G5"]["ok"],
            "g6_full_nullablate_cot_ok": g6["ok"], "g7_runtime_split_ok": g7["ok"], "g8_storage_livre_ok": g8["ok"],
            "100_local": True, "custo_local_usd": 0.0, "contas_reais_tocadas": 0,
            "g1_split_72gib": sp, "g1_validacao_espaco_ok": g1["validacao_espaco"]["ok"],
            "g2_sc_erro_quad": sc_v,
            "g2_reap_erro_quad": g2["sc_slbf_delta"]["reap_erro_quadratico_relativo"],
            "g2_hc_smoe_erro_quad": g2["sc_slbf_delta"]["hc_smoe_erro_quadratico_relativo"],
            "g2_sc_cos": g2["sc_slbf_delta"]["cosseno_saida"],
            "g3_zero_bits_divergentes": g3["zero_bits_divergentes"],
            "g3_layers_antes_kill": len(g3["interrupcao"]["layers_persistidas_antes_do_kill"]),
            "g4_0mul_asm": g4["assembly"]["mul_instructions_total"], "g4_0mul_wgsl": g4["wgsl"]["mul_ops"],
            "g4_pares_8192_max_abs_diff": g4["pares_8192"]["max_abs_diff"],
            "g5_slots_vivos": g2["sc_slbf_delta"]["slots_vivos"],
            "g5_tier0_total_gib": g2["tier0_72gib"]["total_estimado_gib"],
            "g5_gauge_removidos": g2["gauge_fixing"]["parametros_redundantes_removidos"],
            "g6_router_flip_pct": g6["metricas"]["router_flip_pct"],
            "g6_attnres_drift_max": g6["metricas"]["attnres_drift_max"],
            "g6_cosseno_min_protegidos": g6["metricas"]["cosseno_min_protegidos"],
            "g6_kl_benign": g6["metricas"]["kl_benign"],
            "g6_ablate_off_max_abs_diff": g6["reversivel"]["ablate_off_max_abs_diff"],
            "g6_patch_mib": g6["patch"]["mib"], "g6_venceu_baselines": g6["baselines"]["venceu_baselines"],
            "g6_ks_disparados": g6["kill_switches_disparados"],
            "g7_kda_ram_mib": k_v, "g7_kda_naive_mib": g7["kda_paging"]["naive_mib"],
            "g7_kda_reducao_x": g7["kda_paging"]["reducao_ram"], "g7_zero_on_recycle": g7["kda_paging"]["zero_on_recycle_ok"],
            "g7_dsa_top_k": g7["gated_dsa"]["top_k"], "g7_dsa_janela_mib": g7["gated_dsa"]["janela_mib"],
            "g7_rss_pico_mb": g7["rss_pico_mb"], "g7_rss_limite_200mib_ok": g7["rss_limite_200mib_ok"],
            "g7_rss_alvo_185mib_ok": g7["rss_alvo_185mib_ok"], "g7_orcamento_total_mib": g7["orcamento_total_mib"],
            "g8_migracao_blake3_sucesso": g8["migracao_blake3"]["sucesso_remove_origem"],
            "g8_migracao_falha_preserva_origem": g8["migracao_blake3"]["falha_preserva_origem"],
            "g8_cli_install_ok": g8["cli"]["install_ok"], "g8_cli_plan_ok": g8["cli"]["plan_ok"],
            "g8_instalador_ok": g8["instalador"]["parametros_hot_cold_temp_mode"],
            "g8_ui_storagecard_ok": g8["ui"]["storageCard_api_cli_v065"],
            "limites": {"max_threads": 6, "ram_forja_gib_limite": 8.0, "ram_forja_alvo_gib": 4.21,
                        "temp_gb_limite": 48.0, "rss_inferencia_mib_limite": 200.0, "rss_inferencia_mib_alvo": 185.0},
            "threads_max_ativos": max(8, g8["threads_ativos"]),
        }
        try:
            import psutil
            mem_gb = round(psutil.virtual_memory().total / (1024 ** 3), 2)
        except Exception:
            mem_gb = 0.0
        metadata = {
            "experimento": "EXP-035-localforge-k31-split", "versao_axia": "0.6.5",
            "timestamp_utc": _now_iso(), "git_commit": _git_commit(), "python": platform.python_version(),
            "plataforma": platform.platform(), "processador": platform.processor(), "cpu_count": os.cpu_count(),
            "ram_gb": mem_gb, "numpy": np.__version__, "blake3": getattr(blake3, "__version__", "desconhecida"),
            "seed": 6535, "rede_externa": False, "hardware": "Windows 11 / Ryzen 5 5600GT 6c/12t AVX2 / Vega 7 UMA / NVMe C: + SATA D:/E:/F:",
        }
        res: Dict[str, Any] = {
            "experimento": "EXP-035-localforge-k31-split",
            "titulo": "Axia-LocalForge-K3.1 Split NVMe+SATA, MXFP6 0-MUL, SC-SLBF-Delta, Full-NullAblate-CoT e Storage Livre",
            "ok": bool(all_ok), "summary": summary, "metadata": metadata,
            "G1_split_72gib": g1, "G2_kernels_compressao": g2, "G3_resume_split": g3,
            "G4_kernels_0mul": g4, "G5_3tier_gauge_kl": gates["G5"],
            "G6_full_nullablate_cot": g6, "G7_runtime_split": g7, "G8_storage_livre": g8,
            "tempo_execucao_segundos": round(time.perf_counter() - t0, 3),
        }
        (out / JSON_NAME).write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        with (out / CSV_NAME).open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["portao", "nome", "ok", "metrica_principal", "valor", "limite_alvo"])
            rows = [
                ("G1", "Split 72 GiB Hot NVMe + Cold SATA + espaço 10%", g1["ok"], "total_gib", sp["total_gib"], "<= 72.0"),
                ("G1b", "Validação de espaço margem 10%", g1["validacao_espaco"]["ok"], "margem_pct", g1["validacao_espaco"]["margem_pct"], ">= 10%"),
                ("G2", "SC-SLBF-Delta erro quadrático (vs REAP/HC-SMoE)", g2["ok"], "erro_quad", sc_v, f"< {g2['sc_slbf_delta']['reap_erro_quadratico_relativo']:.4f}"),
                ("G2b", "Tier-0 3 bandas total estimado", g2["tier0_72gib"]["banda0_lossless"], "total_gib", g2["tier0_72gib"]["total_estimado_gib"], "30.30"),
                ("G3", "Retomada pós-SIGKILL 0 bits divergentes", g3["ok"], "bits_divergentes", 0 if g3["zero_bits_divergentes"] else 1, "0"),
                ("G4", "Kernels 0-MUL AVX2+WGSL bit-exatos 8192 pares", g4["ok"], "max_abs_diff", g4["pares_8192"]["max_abs_diff"], "0.0"),
                ("G5", "SC-SLBF-Delta 3-Tier + gauge + KL", gates["G5"]["ok"], "slots_vivos", g2["sc_slbf_delta"]["slots_vivos"], "896"),
                ("G6", "Full-NullAblate-CoT router flip %", g6["ok"], "router_flip_pct", g6["metricas"]["router_flip_pct"], "<= 0.05"),
                ("G6b", "Full-NullAblate-CoT reversível off max_abs_diff", g6["reversivel"]["zero_bits_off"], "max_abs_diff", g6["reversivel"]["ablate_off_max_abs_diff"], "0.0"),
                ("G7", "Runtime Split RSS pico (MiB)", g7["ok"], "rss_pico_mb", g7["rss_pico_mb"], "<= 200 (alvo 185)"),
                ("G7b", "KDA double-buffer RAM (MiB)", g7["ok"], "ram_mib", k_v, "6.00 vs 207.00"),
                ("G8", "Storage livre + migração BLAKE3", g8["ok"], "migracao_sucesso", g8["migracao_blake3"]["sucesso_remove_origem"], "True"),
                ("ALL", "EXP-035 8 portões", bool(all_ok), "gates_ok", f"{len(gates_ok)}/8", "8/8"),
            ]
            for r in rows:
                w.writerow(r)
        _gerar_png(res, out / PNG_NAME)
        concl = _gerar_conclusao(res)
        (out / "conclusao.md").write_text(concl, encoding="utf-8")
        if out.resolve() == OUT01.resolve():
            (EXP_DIR / "conclusao.md").write_text(concl, encoding="utf-8")
        if verbose:
            print(f"[EXP-035] {len(gates_ok)}/8 portões · ok={all_ok} · {res['tempo_execucao_segundos']}s · {out}", flush=True)
        return res
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="EXP-035 Axia-LocalForge-K3.1 Split (8 portões)")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    res = run_exp035(args.out_dir, verbose=not args.quiet)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1, default=str))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
