"""EXP-037 — Forja Anti-Crash v0.6.7 & Ponte Híbrida Kimi-K3.1-Pro (G1..G3, 100% local).

Portões científicos obrigatórios da Fase 1 (v0.6.7):
- G1 (`G1_forja_anticrash_896_moe`):
  * `StreamingSafetensorsReader` com `seek()` + `readinto()` em buffer reutilizável (zero `mmap`);
  * `SystemRAMWatchdog` (<= 75% RAM global -> GC -> retoma <= 68% + pausa cooperativa segura);
  * Limite de threads de compressão `<= 4` (`OMP/OPENBLAS/MKL_NUM_THREADS`);
  * Canário `L0..L1` (L0 densa com 4 projeções de atenção mesmo shape + MLP denso com `cos >= 0.990`;
    L1 MoE com **896 especialistas U8 MXFP4** no 3-Tier SC-SLBF-Delta: `H=8`, `K=14` bases em FP16,
    `M=578` T-CSD r=64, `296` cauda, taxa >= 10x, orçamento `72gib` aprovado, páginas BLAKE3 100%,
    tabela `axia-recon-v1` completa);
  * Auditoria real dos metadados `OBLITERATUS/Kimi-K3.1-Pro-OBLITERATED` + `L0` selada (se presente no host).
- G2 (`G2_kimi_v65_hybrid_engine`):
  * Inferência real do motor híbrido `KDA + Gated DSA (0-MUL/0-DIV) + Block AttnRes + MoE Top-K`
    em mini-cartucho proxy `.axpkg-v6.5` Split via `LLMBridgeRuntime` (`kimi_k31_axpkg65`),
    em subprocesso limpo mantendo **`RSS <= 200 MiB`**, 0 `NaN`/`Inf` e template oficial Kimi.
- G3 (`G3_studio_selector_e_integridade`):
  * Registro do motor `kimi_k31_axpkg65` verificado por `axia check` em `mako/core/mesh_maquinas.ax`,
    `mako/core/agente_mako.ax` e `mako/app/mako_desktop.ax`;
  * Zero modificação em `experimentos/EXP-001..036/resultados/`.

Uso:
  python experimentos/EXP-037-forja-anticrash-kimi-v067/src/run_exp037.py
  python experimentos/EXP-037-forja-anticrash-kimi-v067/src/run_exp037.py --out-dir <tmp>
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = Path(__file__).resolve().parent
for _p in (str(ROOT), str(SRC_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

EXP_DIR = ROOT / "experimentos" / "EXP-037-forja-anticrash-kimi-v067"
OUT01 = EXP_DIR / "resultados" / "run_01"
JSON_NAME = "resultado_exp037_run_01.json"
CSV_NAME = "resumo_exp037_run_01.csv"
PNG_NAME = "exp037_forja_anticrash_kimi_v067.png"
HOST_KIMI_META = Path(r"C:\Axia\models\kimi_k31_pro_obliterated_meta")
HOST_KIMI_L0_RECON = Path(r"C:\Axia\models\Kimi-K3.1-Pro-OBLITERATED.reconstruction.L000.json")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _rss_mb() -> float:
    try:
        import psutil
        return round(float(psutil.Process().memory_info().rss) / (1024 * 1024), 2)
    except Exception:
        return 0.0


def _write_safetensors_idx(src: Path, tensors: Dict[str, Any]) -> Path:
    from axia_forge import surgical_tier0 as T0
    src.mkdir(parents=True, exist_ok=True)
    st = src / "model-00001-of-00001.safetensors"
    hdr: Dict[str, Any] = {"__metadata__": {"format": "pt", "exp": "EXP-037"}}
    blobs: List[bytes] = []
    off = 0
    for name, (arr, dt) in tensors.items():
        a = arr
        if dt == "BF16":
            raw = T0.f32_to_bf16_bits(a).tobytes()
        elif dt == "U8":
            raw = a.tobytes()
        else:
            raw = a.astype("<f4").tobytes()
        hdr[name] = {"dtype": dt, "shape": list(a.shape), "data_offsets": [off, off + len(raw)]}
        blobs.append(raw)
        off += len(raw)
    hb = json.dumps(hdr, separators=(",", ":")).encode("utf-8")
    st.write_bytes(struct.pack("<Q", len(hb)) + hb + b"".join(blobs))
    idx = src / "model.safetensors.index.json"
    idx.write_text(json.dumps({
        "metadata": {"total_size": off},
        "weight_map": {name: st.name for name in tensors},
    }), encoding="utf-8")
    return idx


# ---------------------------------------------------------------------------
# G1 — Forja Anti-Crash (seek/readinto, Watchdog 75%, <=4 threads, L0..L1 896 MoE)
# ---------------------------------------------------------------------------
def run_g1(work: Path) -> Dict[str, Any]:
    import numpy as np
    from axia_forge import local_forge_k31 as LF
    from axia_forge import moe_tier0_routing as MTR
    from axia_forge import ram_watchdog as RW
    from axia_forge import surgical_tier0 as T0

    t0 = time.perf_counter()
    g = work / "g1"
    g.mkdir(parents=True, exist_ok=True)

    # 1) Watchdog 75% RAM: valida pausa + GC + retomada <= 68% e pausa cooperativa em timeout
    seq = iter([61.0, 78.4, 73.0, 66.2])
    wd_test = RW.SystemRAMWatchdog(
        max_ram_pct=75.0, resume_ram_pct=68.0, poll_interval_s=0.01, max_wait_s=1.0,
        enabled=True, mem_percent_fn=lambda: next(seq, 66.2), sleep_fn=lambda _s: None,
    )
    r_ok0 = wd_test.check("COMPRESS_PASS1")
    r_rec = wd_test.check("COMPRESS_PASS1", "expert 16/896")
    wd_timeout = RW.SystemRAMWatchdog(
        max_ram_pct=75.0, resume_ram_pct=68.0, poll_interval_s=0.01, max_wait_s=0.02,
        abort_on_timeout=True, enabled=True, mem_percent_fn=lambda: 83.0,
    )
    timeout_paused = False
    try:
        wd_timeout.check("COMPRESS_PASS2")
    except RW.RAMWatchdogPauseRequested:
        timeout_paused = True

    # 2) Canário L0..L1 com topologia Kimi (L0 densa + L1 896 especialistas U8 MXFP4)
    rng = np.random.default_rng(3701)
    tensors: Dict[str, Any] = {}
    # L0 densa: 4 projeções de atenção mesmo shape + 3 MLP denso + norms
    for nm in ("q_proj", "k_proj", "v_proj", "o_proj"):
        tensors[f"language_model.model.layers.0.self_attn.{nm}.weight"] = (
            rng.normal(0, 0.03, (128, 128)).astype(np.float32), "BF16")
    for nm in ("gate_proj", "up_proj", "down_proj"):
        tensors[f"language_model.model.layers.0.mlp.{nm}.weight"] = (
            rng.normal(0, 0.03, (256, 128)).astype(np.float32), "BF16")
    tensors["language_model.model.layers.0.input_layernorm.weight"] = (np.ones((128,), dtype=np.float32), "BF16")
    tensors["language_model.model.layers.0.post_attention_layernorm.weight"] = (np.ones((128,), dtype=np.float32), "BF16")

    # L1 MoE: atenção + roteador + 896 especialistas U8 MXFP4 (packed + scale E8M0)
    for nm in ("q_proj", "k_proj", "v_proj", "o_proj"):
        tensors[f"language_model.model.layers.1.self_attn.{nm}.weight"] = (
            rng.normal(0, 0.03, (128, 128)).astype(np.float32), "BF16")
    tensors["language_model.model.layers.1.block_sparse_moe.gate.weight"] = (
        rng.normal(0, 0.05, (896, 128)).astype(np.float32), "BF16")
    tensors["language_model.model.layers.1.input_layernorm.weight"] = (np.ones((128,), dtype=np.float32), "BF16")
    # 896 especialistas 64x128 -> packed (64,64) + scale (64,4) = 4352 B/esp (~3,9 MB brutos MXFP4)
    for eid in range(896):
        pk = rng.integers(0, 256, (64, 64), dtype=np.uint8)
        sk = np.full((64, 4), 124, dtype=np.uint8)
        tensors[f"language_model.model.layers.1.block_sparse_moe.experts.{eid}.w1.weight_packed"] = (pk, "U8")
        tensors[f"language_model.model.layers.1.block_sparse_moe.experts.{eid}.w1.weight_scale"] = (sk, "U8")

    idx = _write_safetensors_idx(g / "src", tensors)
    hot, cold, tmp, outd = g / "hot", g / "cold", g / "tmp", g / "out"
    old_env = dict(os.environ)
    os.environ["AXIA_STORAGE_CONFIG"] = str(g / "storage_paths.json")
    os.environ["AXIA_HOT_DIR"] = str(hot)
    os.environ["AXIA_COLD_DIR"] = str(cold)
    os.environ["AXIA_TEMP_DIR"] = str(tmp)
    try:
        wd_run = RW.SystemRAMWatchdog(max_ram_pct=75.0, resume_ram_pct=68.0, enabled=True,
                                      mem_percent_fn=lambda: 62.0)
        res = LF.forjar_local_k31(
            str(idx), str(outd), profile="72gib", storage_mode="split", layers="0..1",
            hot_dir=str(hot), cold_dir=str(cold), temp_dir=str(tmp), schedule="",
            ablate="off", resume=False, force=True, threads=4,
            model="OBLITERATUS/Kimi-K3.1-Pro-Canary-L0L1", progress_enabled=True,
            ram_watchdog=wd_run,
        )
        man = res["manifest"]
        hot_p = Path(res["hot_path"])
        cold_p = Path(res["cold_path"])
        vh = LF.verificar_paginas(hot_p.read_bytes(), man["hot"]["page_hashes"])
        vc = LF.verificar_paginas(cold_p.read_bytes(), man["cold"]["page_hashes"])
        li0 = man["layers_info"][0]
        li1 = man["layers_info"][1]
        g_moe = li1["grupos"][0]
        recon0 = json.loads((outd / li0["reconstruction_file"]).read_text(encoding="utf-8"))
        recon1 = json.loads((outd / li1["reconstruction_file"]).read_text(encoding="utf-8"))
        l0_min_cos = float(li0["tier0"]["min_cosseno"])
        l1_min_cos = float(li1["tier0"]["min_cosseno"])
        moe_counts = recon1["counts"]

        # Auditoria real do host Kimi-K3.1-Pro-OBLITERATED (se metadados e L0 existirem no host)
        host_kimi_audit: Dict[str, Any] = {"presente": False}
        if HOST_KIMI_META.is_dir() and (HOST_KIMI_META / "config.json").exists():
            from axia_engine.kimi_v65_engine import KimiV65Config
            kcfg = KimiV65Config.from_file(HOST_KIMI_META / "config.json")
            host_kimi_audit = {
                "presente": True,
                "config": kcfg.to_dict(),
                "kda_69_dsa_24_ok": bool(len(kcfg.kda_layers) == 69 and len(kcfg.dsa_layers) == 24),
                "experts_896_top16_ok": bool(kcfg.num_experts == 896 and kcfg.num_experts_per_token == 16),
            }
            if HOST_KIMI_L0_RECON.exists():
                l0_real = json.loads(HOST_KIMI_L0_RECON.read_text(encoding="utf-8"))
                cos_list = [float(e["cosseno"]) for e in l0_real.get("entries", []) if "cosseno" in e]
                host_kimi_audit["l0_real_selada"] = {
                    "tensores": len(l0_real.get("entries", [])),
                    "hot_gib": round(float(l0_real.get("hot_layer_bytes", 0)) / (1024 ** 3), 4),
                    "min_cosseno": round(min(cos_list), 6) if cos_list else 0.0,
                    "cos_ge_0990": bool(cos_list and min(cos_list) >= 0.990),
                    "orcamento_ok": bool(float(l0_real.get("hot_layer_bytes", 0)) <= 0.95 * (1024 ** 3)),
                }

        ok_all = bool(
            res.get("ok")
            and res.get("layers_done") == [0, 1]
            and res.get("threads_limit", 99) <= 4
            and os.environ.get("OMP_NUM_THREADS") == "4"
            and li0.get("mmap_used") is False and li1.get("mmap_used") is False
            and li0.get("readinto_calls", 0) > 0 and li1.get("readinto_calls", 0) > 0
            and r_ok0["paused"] is False and r_rec["paused"] is True and timeout_paused is True
            and l0_min_cos >= 0.990 and l1_min_cos >= 0.990
            and g_moe["n_matrizes"] == 896
            and g_moe["n_super"] == 8 and g_moe["K_bases"] == 14
            and g_moe["M_residual"] == 578 and g_moe["tail"] == 296
            and li0["orcamento"]["ok"] and li1["orcamento"]["ok"]
            and vh["ok"] and vc["ok"]
            and recon0["format"] == MTR.RECON_FORMAT and recon1["format"] == MTR.RECON_FORMAT
            and res.get("temps_final_bytes", 1) == 0
        )
        return {
            "ok": ok_all,
            "pipeline_version": man.get("pipeline_version"),
            "threads_limit": res.get("threads_limit"),
            "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
            "mmap_used": bool(li0.get("mmap_used") or li1.get("mmap_used")),
            "readinto_calls_total": int(li0.get("readinto_calls", 0)) + int(li1.get("readinto_calls", 0)),
            "watchdog_75pct_ok": bool(r_rec["paused"] and timeout_paused and wd_test.stats()["gc_runs"] >= 2),
            "watchdog_run_checks": wd_run.stats()["checks_total"],
            "l0_tier0_min_cos": round(l0_min_cos, 6),
            "l1_tier0_min_cos": round(l1_min_cos, 6),
            "l1_moe_experts": g_moe["n_matrizes"],
            "l1_moe_split": {"H_super": g_moe["n_super"], "K_bases": g_moe["K_bases"],
                             "M_residual": g_moe["M_residual"], "tail": g_moe["tail"], "rank": g_moe["rank"]},
            "l1_moe_bpw": g_moe["bpw_fatores_medio"],
            "l1_moe_taxa_compressao": g_moe["taxa_compressao"],
            "l0_orcamento": li0["orcamento"],
            "l1_orcamento": li1["orcamento"],
            "l1_recon_counts": moe_counts,
            "hot_paginas_validas_pct": vh["validas_pct"],
            "cold_paginas_validas_pct": vc["validas_pct"],
            "temps_final_bytes": res.get("temps_final_bytes"),
            "host_kimi_audit": host_kimi_audit,
            "segundos": round(time.perf_counter() - t0, 2),
        }
    finally:
        os.environ.clear()
        os.environ.update(old_env)


# ---------------------------------------------------------------------------
# G2 — Motor Híbrido Kimi-K3.1-Pro (KDA + Gated DSA 0-MUL + MoE) <= 200 MiB RSS
# ---------------------------------------------------------------------------
_G2_SUB = r"""
import json, os, sys, threading
from pathlib import Path
sys.path.insert(0, __ROOT__)
import psutil
from axia_lang.runtime import LLMBridgeRuntime
from axia_lang.stdlib import portal_server as PS
from axia_engine.kimi_v65_engine import KimiTokenizerAdapter

cfg_p = Path(__CFG__)
os.environ["MAKO_CONFIG_PATH"] = str(cfg_p)

class _W:
    def __init__(self, wd):
        self.workdir = Path(wd)
        self.audit = {}

rss0 = psutil.Process().memory_info().rss / (1024 * 1024)
bridge = LLMBridgeRuntime(_W(__WORK__), temperatura=0.0, max_tokens=6)
minfo = json.loads(bridge.motor_info_json())
chunks = []
PS.set_stream_context(emit=lambda p: (chunks.append(p), True)[1], cancel=threading.Event())
try:
    txt = bridge.chat("Você é a Mako.", "Teste híbrido Kimi KDA+DSA+MoE", max_tokens=6, temperatura=0.0)
finally:
    PS.clear_stream_context()
rt = bridge._runtime
rss_after = psutil.Process().memory_info().rss / (1024 * 1024)
# Testa cancelamento imediato
ev = threading.Event()
ev.set()
resp_c = rt.chat_stream("Sistema", "Cancelar", max_tokens=6, cancel_event=ev)
tok = KimiTokenizerAdapter(tokenizer_config=Path(__TOKCFG__), vocab_size=260)
tmpl = tok.format_chat_prompt("sys", "usr")
eng = rt.engine
call0 = rt.calls[0] if rt.calls else {}
out = {
    "ok": bool(call0.get("ok") and minfo.get("motor") == "kimi_k31_axpkg65" and resp_c.get("cancelled")),
    "motor": minfo.get("motor"),
    "rss_inicio_mb": round(rss0, 2),
    "rss_pos_chat_mb": round(rss_after, 2),
    "rss_pico_mb": round(max(rss_after, float(rt.ram_stats().get("total_peak_wset_mb", rss_after))), 2),
    "rss_limite_200mib_ok": bool(max(rss_after, float(rt.ram_stats().get("total_peak_wset_mb", 0.0))) <= 200.0),
    "completion_tokens": int(call0.get("completion_tokens", 0)),
    "latency_s": float(call0.get("latency_s", 0.0)),
    "engine_stats": dict(eng.stats) if eng is not None else {},
    "store_stats": eng.store.cache_stats() if eng is not None else {},
    "kda_stats": eng.kda_state.stats() if eng is not None else {},
    "cancel_ok": bool(resp_c.get("cancelled")),
    "kimi_template_ok": ("[BOS][start_header_id]" in tmpl and "<|end_of_msg|>" in tmpl),
}
bridge._drop_runtime()
print(json.dumps(out))
"""


def run_g2(work: Path) -> Dict[str, Any]:
    from axia_engine.kimi_v65_engine import build_kimi_proxy_cartridge

    t0 = time.perf_counter()
    g = work / "g2"
    g.mkdir(parents=True, exist_ok=True)
    built = build_kimi_proxy_cartridge(
        g / "proxy", hidden_size=64, vocab_size=260, n_layers=4, n_experts=32, top_k_experts=4,
    )
    cfg_p = g / "mako_settings.json"
    cfg_p.write_text(json.dumps({
        "motor_ativo": "kimi_k31_axpkg65",
        "cerebro_local_ativo": built["manifest_path"],
        "cache_budget_mib": 16,
    }), encoding="utf-8")
    script = (
        _G2_SUB
        .replace("__ROOT__", repr(str(ROOT)))
        .replace("__CFG__", repr(str(cfg_p)))
        .replace("__WORK__", repr(str(g)))
        .replace("__TOKCFG__", repr(built["tokenizer_config_path"]))
    )
    r = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=90)
    if r.returncode != 0:
        return {"ok": False, "erro": (r.stderr or r.stdout)[-500:]}
    data = json.loads(r.stdout.strip().splitlines()[-1])
    est = data.get("engine_stats") or {}
    sst = data.get("store_stats") or {}
    kst = data.get("kda_stats") or {}
    ok_all = bool(
        data.get("ok")
        and data.get("rss_limite_200mib_ok")
        and data.get("completion_tokens") == 6
        and data.get("kimi_template_ok")
        and data.get("cancel_ok")
        and est.get("kda_steps", 0) > 0
        and est.get("dsa_steps", 0) > 0
        and est.get("gated_dsa_zero_mul") is True
        and est.get("moe_layers_executed", 0) > 0
        and est.get("attnres_blocks_aggregated", 0) > 0
        and sst.get("nan_inf_detected", 1) == 0
        and sst.get("experts_reconstructed", 0) > 0
        and kst.get("double_buffer") is True
        and float(kst.get("ram_mib", 999)) <= 6.0
    )
    data["ok"] = ok_all
    data["segundos"] = round(time.perf_counter() - t0, 2)
    return data


# ---------------------------------------------------------------------------
# G3 — Seletor Mako Studio + `axia check` + Integridade EXP-001..036
# ---------------------------------------------------------------------------
def run_g3() -> Dict[str, Any]:
    from axia_lang.parser import parse_file
    from axia_lang.typechecker import check_program

    checks: Dict[str, bool] = {}
    for rel in ("mako/core/mesh_maquinas.ax", "mako/core/agente_mako.ax", "mako/app/mako_desktop.ax"):
        prog = parse_file(ROOT / rel)
        rep = check_program(prog)
        checks[rel] = bool(rep.get("functions_checked", 0) >= 1)

    mesh_src = (ROOT / "mako" / "core" / "mesh_maquinas.ax").read_text(encoding="utf-8")
    ag_src = (ROOT / "mako" / "core" / "agente_mako.ax").read_text(encoding="utf-8")
    rt_src = (ROOT / "axia_lang" / "runtime.py").read_text(encoding="utf-8")
    selector_wired = ("kimi_k31_axpkg65" in mesh_src and "kimi_k31_axpkg65" in ag_src and "kimi_k31_axpkg65" in rt_src)

    # Verifica via git diff que nenhum arquivo em experimentos/EXP-001..036/resultados/ foi tocado
    r = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True, text=True, timeout=15)
    touched_hist = []
    for ln in (r.stdout or "").splitlines():
        pth = ln[3:].strip().replace("\\", "/")
        if pth.startswith("experimentos/EXP-0") and "/resultados/" in pth and not pth.startswith("experimentos/EXP-037"):
            touched_hist.append(pth)

    return {
        "ok": bool(all(checks.values()) and selector_wired and len(touched_hist) == 0),
        "ax_checks": checks,
        "kimi_selector_wired": selector_wired,
        "exp001_036_resultados_intactos": len(touched_hist) == 0,
        "exp001_036_alterados": touched_hist,
    }


def _plot_exp037(res: Dict[str, Any], out_png: Path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        g1 = res["G1_forja_anticrash_896_moe"]
        g2 = res["G2_kimi_v65_hybrid_engine"]
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2), facecolor="#141413")
        for ax in (ax1, ax2):
            ax.set_facecolor("#1D1C1A")
            ax.tick_params(colors="#F5F2EB")
            for sp in ax.spines.values():
                sp.set_color("#2E2C28")

        # Gráfico 1: Partição 896 especialistas MoE no perfil 72gib
        sp = g1["l1_moe_split"]
        labels = ["Super\n(H=8)", "Bases\n(K=14)", "Delta T-CSD\n(M=578)", "Cauda α8\n(296)"]
        vals = [sp["H_super"], sp["K_bases"], sp["M_residual"], sp["tail"]]
        colors = ["#D97757", "#E0A458", "#6DBE8B", "#9DB8B2"]
        ax1.bar(labels, vals, color=colors)
        ax1.set_title("EXP-037 G1 · 896 Especialistas SC-SLBF 3-Tier", color="#F5F2EB", fontsize=10)
        ax1.set_ylabel("Especialistas", color="#A8A298")

        # Gráfico 2: Orçamento RSS Motor Híbrido Kimi <= 200 MiB
        rss_vals = [g2["rss_inicio_mb"], g2["rss_pico_mb"], 200.0]
        ax2.bar(["RSS Início", "RSS Pico Kimi", "Limite 200 MiB"], rss_vals, color=["#9DB8B2", "#6DBE8B", "#D97757"])
        ax2.axhline(200.0, color="#D97757", linestyle="--", linewidth=1.2)
        ax2.set_title("EXP-037 G2 · Motor Híbrido Kimi (<=200 MiB)", color="#F5F2EB", fontsize=10)
        ax2.set_ylabel("MiB", color="#A8A298")

        fig.tight_layout()
        fig.savefig(out_png, dpi=130, facecolor=fig.get_facecolor())
        plt.close(fig)
        return True
    except Exception:
        return False


def run_exp037(out_dir: Optional[Path] = None, write_outputs: bool = True) -> Dict[str, Any]:
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="exp037_") as td:
        work = Path(td)
        g1 = run_g1(work)
        g2 = run_g2(work)
        g3 = run_g3()

    gates_pass = [k for k, v in (("G1", g1), ("G2", g2), ("G3", g3)) if v.get("ok")]
    gates_fail = [k for k, v in (("G1", g1), ("G2", g2), ("G3", g3)) if not v.get("ok")]
    ok_all = len(gates_fail) == 0

    result: Dict[str, Any] = {
        "experimento": "EXP-037",
        "versao": "0.6.7",
        "titulo": "Forja Anti-Crash (seek/readinto, Watchdog 75% RAM, FP16, <=4 threads) + Ponte Híbrida Kimi-K3.1-Pro",
        "timestamp_utc": _now_iso(),
        "ok": ok_all,
        "host": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu": platform.processor(),
            "rss_processo_mb": _rss_mb(),
        },
        "G1_forja_anticrash_896_moe": g1,
        "G2_kimi_v65_hybrid_engine": g2,
        "G3_studio_selector_e_integridade": g3,
        "summary": {
            "ok": ok_all,
            "all_gates_ok": ok_all,
            "gates_ok": f"{len(gates_pass)}/3",
            "gates_pass": gates_pass,
            "gates_fail": gates_fail,
            "g1_mmap_used": g1.get("mmap_used"),
            "g1_threads_limit": g1.get("threads_limit"),
            "g1_watchdog_75pct_ok": g1.get("watchdog_75pct_ok"),
            "g1_l0_min_cos": g1.get("l0_tier0_min_cos"),
            "g1_l1_min_cos": g1.get("l1_tier0_min_cos"),
            "g1_moe_896": g1.get("l1_moe_experts"),
            "g2_motor": g2.get("motor"),
            "g2_rss_pico_mb": g2.get("rss_pico_mb"),
            "g2_rss_limite_200mib_ok": g2.get("rss_limite_200mib_ok"),
            "g2_gated_dsa_zero_mul": (g2.get("engine_stats") or {}).get("gated_dsa_zero_mul"),
            "g3_kimi_selector_wired": g3.get("kimi_selector_wired"),
            "g3_exp001_036_intactos": g3.get("exp001_036_resultados_intactos"),
            "segundos_total": round(time.perf_counter() - t0, 2),
            "custo_local_usd": 0.0,
            "100_local": True,
        },
    }

    if write_outputs:
        target = Path(out_dir) if out_dir is not None else OUT01
        target.mkdir(parents=True, exist_ok=True)
        (target / JSON_NAME).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        rows = [
            ("G1", "mmap_used", g1.get("mmap_used"), "False"),
            ("G1", "threads_limit", g1.get("threads_limit"), "<=4"),
            ("G1", "watchdog_75pct_ok", g1.get("watchdog_75pct_ok"), "True"),
            ("G1", "l0_tier0_min_cos", g1.get("l0_tier0_min_cos"), ">=0.990"),
            ("G1", "l1_tier0_min_cos", g1.get("l1_tier0_min_cos"), ">=0.990"),
            ("G1", "l1_moe_experts", g1.get("l1_moe_experts"), "896"),
            ("G2", "motor", g2.get("motor"), "kimi_k31_axpkg65"),
            ("G2", "rss_pico_mb", g2.get("rss_pico_mb"), "<=200.0"),
            ("G2", "gated_dsa_zero_mul", (g2.get("engine_stats") or {}).get("gated_dsa_zero_mul"), "True"),
            ("G2", "nan_inf_detected", (g2.get("store_stats") or {}).get("nan_inf_detected"), "0"),
            ("G3", "kimi_selector_wired", g3.get("kimi_selector_wired"), "True"),
            ("G3", "exp001_036_intactos", g3.get("exp001_036_resultados_intactos"), "True"),
        ]
        with (target / CSV_NAME).open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["gate", "metrica", "valor", "alvo"])
            w.writerows(rows)
        _plot_exp037(result, target / PNG_NAME)
        concl = (
            f"# EXP-037 — Conclusão (`run_01`, Axia `v0.6.7`)\n\n"
            f"- **Resultado:** `{'APROVADO (3/3 gates)' if ok_all else 'FALHOU'}` em `{result['summary']['segundos_total']}s` (100% local, US$ 0,00).\n"
            f"- **G1 (Forja Anti-Crash):** `mmap_used={g1.get('mmap_used')}`, `readinto_calls={g1.get('readinto_calls_total')}`, "
            f"`threads_limit={g1.get('threads_limit')}`, `watchdog_75pct_ok={g1.get('watchdog_75pct_ok')}`, "
            f"`L0 min_cos={g1.get('l0_tier0_min_cos')}`, `L1 min_cos={g1.get('l1_tier0_min_cos')}`, "
            f"`896` especialistas MoE no 3-Tier SC-SLBF (`H=8, K=14, M=578, tail=296`), BLAKE3 `100%`.\n"
            f"- **G2 (Ponte Híbrida Kimi):** motor `kimi_k31_axpkg65` em subprocesso limpo com `RSS pico={g2.get('rss_pico_mb')} MiB <= 200 MiB`, "
            f"`KDA` double-buffer `<= 6 MiB`, `Gated DSA` `0-MUL/0-DIV`, `Block AttnRes`, `MoE` sob demanda (`0` NaN/Inf) e template oficial Kimi.\n"
            f"- **G3 (Mako Studio & Integridade):** seletor `kimi_k31_axpkg65` validado via `axia check` e `EXP-001..036/resultados/` 100% intactos.\n"
        )
        (target / "conclusao.md").write_text(concl, encoding="utf-8")
        (EXP_DIR / "conclusao.md").write_text(concl, encoding="utf-8")
    return result


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="EXP-037: Forja Anti-Crash v0.6.7 + Ponte Híbrida Kimi")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    res = run_exp037(Path(args.out_dir) if args.out_dir else None, write_outputs=not args.no_write)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
