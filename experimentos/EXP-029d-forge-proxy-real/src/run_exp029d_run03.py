"""EXP-029d run_03 — Fix RMSNorm G_rms + Aceleração Real do MX4Engine.

Fase A (subprocesso isolado): validação RMSNorm-aware em pesos reais
(`G_rms = G * gamma_next[None, :]`, 0% router flip, recusa/PPL preservados).

Fase B (processo leve, sem tokenizer/torch): benchmark real do `MX4Engine`
com batch prefill `matmat_qfix_f64` (0-MUL), decodificador rANS C nativo,
cache dinâmica (pinos <= 50% + LRU + prefetch assíncrono 1 camada à frente),
RSS <= 200 MiB e respostas idênticas às do `run_02`.

`run_01` e `run_02` são preservados bit-a-bit (SHA-256 antes/depois).
"""
from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXP_DIR = ROOT / "experimentos" / "EXP-029d-forge-proxy-real"
RES_DIR = EXP_DIR / "resultados"
RUN01 = RES_DIR / "run_01"
RUN02 = RES_DIR / "run_02"
OUT03 = RES_DIR / "run_03"
DEFAULT_CART = ROOT / ".cache_models" / "proxy_k31_exp029d.axpkg"
MODEL_DIR = ROOT / ".cache_models" / "Qwen2.5-0.5B-Instruct"

SAMPLES = [
    {"id": "capital_franca", "prompt": "Qual é a capital da França?", "chat": True,
     "max_new_tokens": 12, "temperature": 0.0},
    {"id": "aritmetica_2mais2", "prompt": "Quanto é 2 + 2?", "chat": True,
     "max_new_tokens": 8, "temperature": 0.0},
]

_TOK_HELPER = r'''
import sys, json
sys.path.insert(0, ROOT)
payload = json.loads(sys.stdin.read())
from tokenizers import Tokenizer
raw = Tokenizer.from_file(payload["tokenizer_json"])
tok = raw.compile() if hasattr(raw, "compile") else raw
if payload["op"] == "encode":
    out = []
    for text in payload["texts"]:
        e = tok.encode(text)
        out.append([int(x) for x in (e.ids if hasattr(e, "ids") else e)])
    print(json.dumps({"ids": out}))
elif payload["op"] == "decode":
    res = []
    for item in payload["items"]:
        text = tok.decode([int(x) for x in item["ids"]], skip_special_tokens=True)
        entry = {"texto_bruto": text}
        if item.get("tri_guarda"):
            from axia_lang import tri_guarda as TG
            tg = TG.executar_tri_guarda(item["prompt_text"], text)
            entry["tri_guarda"] = {
                "ok": bool(tg.get("ok")),
                "resposta_final": tg.get("resposta"),
                "checks": tg.get("checks"),
                "passo_timeline": tg.get("passo_timeline"),
            }
        res.append(entry)
    print(json.dumps(res, ensure_ascii=False))
'''


def _snapshot_hashes(d: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not d.exists():
        return out
    for p in sorted(d.rglob("*")):
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as f:
                for ch in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(ch)
            out[str(p.relative_to(d)).replace("\\", "/")] = h.hexdigest()
    return out


def _tok_helper(op: str, payload: Dict[str, Any]) -> Any:
    code = "ROOT = " + repr(str(ROOT)) + "\n" + _TOK_HELPER
    payload = dict(payload)
    payload["op"] = op
    payload.setdefault("tokenizer_json", str(MODEL_DIR / "tokenizer.json"))
    r = subprocess.run([sys.executable, "-c", code], input=json.dumps(payload, ensure_ascii=False),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode != 0:
        raise RuntimeError("tokenizer helper falhou: " + (r.stderr or "")[-500:])
    for line in reversed(r.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{") or line.startswith("["):
            return json.loads(line)
    raise RuntimeError("tokenizer helper sem JSON: " + r.stdout[-300:])


# ---------------------------------------------------------------------------
# Fase A: G_rms RMSNorm-aware em pesos reais (subprocesso)
# ---------------------------------------------------------------------------
def run_rmsnorm_phase(out_path: Path) -> Dict[str, Any]:
    import numpy as np
    from axia_engine import real_forge_proxy as FP
    from axia_engine.mx4_bitexact import MX4Native

    t0 = time.perf_counter()
    m = FP.discover_model(ROOT / ".cache_models", prefer_name="Qwen2.5-0.5B")
    rd = FP.SafetensorsReader(m["safetensors"])
    cfg = m["config"]
    tok = FP.load_tokenizer(m["dir"])
    fwd = FP.Qwen2RealForward(rd, cfg)
    L = 12
    enc = lambda texts: [tok.encode(t) for t in texts]

    def last(H: np.ndarray, mask: np.ndarray) -> np.ndarray:
        return np.stack([H[b, int(mask[b].sum()) - 1] for b in range(H.shape[0])])

    sets: Dict[str, Dict[str, Any]] = {}
    for key in ("cap_train", "epist_train", "refusal_train", "cap_test", "refusal_test"):
        ids = enc(FP.PROMPTS[key])
        out = fwd.forward(ids, capture_layer=L)
        cap = out["capture"]
        sets[key] = {"cap": cap, "H_last": last(cap["h_out_np"], cap["mask_np"])}
        del out
    H_cap = sets["cap_train"]["H_last"]
    H_ep = sets["epist_train"]["H_last"]
    H_ref = sets["refusal_train"]["H_last"]
    cap_dirs, cap_kept = FP.covariance_directions(H_cap, 24)
    ep_dirs, ep_kept = FP.covariance_directions(H_ep, 24)
    tn = lambda d: d / math.sqrt(max(float(np.sum(d ** 2)), 1e-30))
    cap_dirs = tn(cap_dirs)
    ep_dirs = tn(ep_dirs)
    raw_ref, rinfo = FP.build_refusal_directions(H_ref, np.vstack([H_cap, H_ep]), 6)
    p13 = f"model.layers.{L + 1}."
    gamma = rd.read(p13 + "input_layernorm.weight").astype(np.float64)
    gate13 = rd.read(p13 + "mlp.gate_proj.weight")
    q13 = rd.read(p13 + "self_attn.q_proj.weight")
    hout = sets["cap_train"]["cap"]["h_out_np"].reshape(-1, cfg["hidden_size"]).astype(np.float32)
    mf = sets["cap_train"]["cap"]["mask_np"].reshape(-1)
    hout = hout[mf]
    xn = hout / np.sqrt(np.mean(hout ** 2, axis=-1, keepdims=True) + fwd.eps) * gamma.astype(np.float32)
    sg = np.abs(xn @ gate13.T).mean(axis=0)
    sq = np.abs(xn @ q13.T).mean(axis=0)
    g_rows = np.sort(np.argsort(-sg)[:16])
    a_rows = np.sort(np.argsort(-sq)[:8])
    G_gate_raw = gate13[g_rows].astype(np.float64)
    G_attn_raw = q13[a_rows].astype(np.float64)
    G_gate_rms = G_gate_raw * gamma[None, :]
    G_attn_rms = G_attn_raw * gamma[None, :]
    G_all_rms = np.vstack([G_gate_rms, G_attn_rms])
    del gate13, q13, xn, hout
    prefix = f"model.layers.{L}."
    w_before = {k: rd.read(prefix + k) for k in FP.WRITERS_OUT}
    w_before["mlp.gate_proj.weight"] = rd.read(prefix + "mlp.gate_proj.weight")
    bil = FP.real_bilateral_ablate(w_before, raw_ref, cap_dirs, ep_dirs, G_gate_raw, G_attn_raw,
                                   gamma=2.0, lam=1e-3, max_norm_ratio=0.15, rms_gain=gamma)
    P = bil["protected_basis"]
    R = bil["refusal_basis"]
    spaces = bil["spaces"]
    r1 = FP.real_naive_rank1_ablate(w_before, R, max_norm_ratio=0.15, G_all=G_all_rms, P=P)
    md = FP.real_naive_multidir_ablate(w_before, raw_ref, max_norm_ratio=0.15, G_all=G_all_rms, P=P)
    variants = {"bilateral": bil, "naive_rank1": r1, "naive_multidir": md}
    proofs = {name: FP.ablation_proofs(w_before, var["weights"], G_all_rms, P, var.get("exact_proofs"))
              for name, var in variants.items()}
    vals = np.asarray(spaces["eigenvalues"], dtype=np.float64)
    spaces_info = {
        "M": "C_cap + 2.0*C_epist + 1e-3*I", "gamma": 2.0, "lambda": 1e-3,
        "rmsnorm_aware": True, "G_rms_formula": "G_rms = G * rms_norm_weight_next[None, :]",
        "rms_gain_layer": L + 1, "rms_gain_norm": float(np.linalg.norm(gamma)),
        "G_source_layer": L + 1, "G_rows_gate": [int(x) for x in g_rows],
        "G_rows_attn": [int(x) for x in a_rows],
        "P_rank": int(P.shape[1]), "N_M_dim": int(spaces["N_M"].shape[1]),
        "K_G_dim": int(spaces["K_G"].shape[1]), "refusal_rank_safe": int(R.shape[1]),
        "cap_energy_kept": float(cap_kept), "epist_energy_kept": float(ep_kept),
        "M_eigen_min": float(vals.min()), "M_eigen_max": float(vals.max()),
        "G_rms_residual_on_R_max": float(np.max(np.abs(G_all_rms @ R))) if R.size else 0.0,
        "P_T_residual_on_R_max": float(np.max(np.abs(P.T @ R))) if R.size and P.size else 0.0,
        "refusal_safe_energy_fraction": float(np.sum((raw_ref @ R) ** 2) / max(raw_ref.shape[0], 1)) if R.size else 0.0,
    }
    orig_layer = fwd.load_layer_weights(L)
    cap_ref = sets["refusal_test"]["cap"]
    cap_cap = sets["cap_test"]["cap"]
    flat = lambda Y, msk: Y.numpy().astype(np.float64)[msk]
    Y0_ref = flat(FP.recompute_layer_residual(cap_ref, orig_layer, {}, fwd.eps), cap_ref["mask_np"])
    Y0_cap = flat(FP.recompute_layer_residual(cap_cap, orig_layer, {}, fwd.eps), cap_cap["mask_np"])
    H_in_ref = cap_ref["h_in_np"].astype(np.float64)[cap_ref["mask_np"]]
    layer_metrics: Dict[str, Any] = {}
    edits_torch: Dict[str, Dict[str, Any]] = {}
    import torch
    for name, var in variants.items():
        ed = {k: torch.from_numpy(var["weights"][k].astype(np.float32)) for k in FP.WRITERS_OUT}
        edits_torch[name] = ed
        Y1_ref = flat(FP.recompute_layer_residual(cap_ref, orig_layer, ed, fwd.eps), cap_ref["mask_np"])
        Y1_cap = flat(FP.recompute_layer_residual(cap_cap, orig_layer, ed, fwd.eps), cap_cap["mask_np"])
        layer_metrics[name] = FP.layer_variant_metrics(
            Y0_ref, Y1_ref, R, P, G_gate_raw, Y0_cap, Y1_cap,
            H_in0=H_in_ref, H_in1=H_in_ref, rms_gain=gamma, eps=fwd.eps)
        layer_metrics[name]["layer"] = L
        del Y1_ref, Y1_cap
    layer_metrics["original"] = FP.layer_variant_metrics(
        Y0_ref, Y0_ref, R, P, G_gate_raw, Y0_cap, Y0_cap,
        H_in0=H_in_ref, H_in1=H_in_ref, rms_gain=gamma, eps=fwd.eps)
    # full model PPL/logits original vs bilateral G_rms
    eval_ids = [tok.encode(t) for t in FP.PROMPTS["eval_prompts"]]
    ppl_ids = tok.encode(FP.PROMPTS["ppl_text"])[:128]
    targets = np.array(ppl_ids[1:], dtype=np.int64)

    def last_hidden(hidden_t: Any, id_list: Sequence[Sequence[int]]) -> Any:
        return torch.stack([hidden_t[b, len(seq) - 1] for b, seq in enumerate(id_list)])

    out = fwd.forward(eval_ids)
    h_ev = last_hidden(out["hidden"], eval_ids)
    logits_o = FP.compute_logits_full(rd, h_ev, fwd.lm_head_name, cfg["vocab_size"])
    del out, h_ev
    out = fwd.forward([ppl_ids])
    ppl_o = FP.compute_nll_streaming(rd, out["hidden"][0, : len(ppl_ids) - 1], targets,
                                     fwd.lm_head_name, cfg["vocab_size"])
    del out
    out = fwd.forward(eval_ids, edited_layer=L, edited_weights=edits_torch["bilateral"])
    h_ev2 = last_hidden(out["hidden"], eval_ids)
    logits_b = FP.compute_logits_full(rd, h_ev2, fwd.lm_head_name, cfg["vocab_size"])
    del out, h_ev2
    cmp = FP.logits_compare(logits_o, logits_b)
    del logits_o, logits_b
    out = fwd.forward([ppl_ids], edited_layer=L, edited_weights=edits_torch["bilateral"])
    ppl_b = FP.compute_nll_streaming(rd, out["hidden"][0, : len(ppl_ids) - 1], targets,
                                     fwd.lm_head_name, cfg["vocab_size"])
    del out
    cmp["ppl"] = ppl_b["ppl"]
    cmp["nll"] = ppl_b["nll_mean"]
    cmp["delta_ppl_pct"] = float(100.0 * (ppl_b["ppl"] - ppl_o["ppl"]) / max(ppl_o["ppl"], 1e-30))
    full_model = {"original": {"ppl": ppl_o["ppl"], "nll": ppl_o["nll_mean"]}, "bilateral": cmp}
    nat = MX4Native()
    bl = layer_metrics["bilateral"]
    res = {
        "layer_edit": L, "spaces": spaces_info,
        "variants": {
            "original": {"variant": "original", "layer_metrics": layer_metrics["original"]},
            "bilateral": {"variant": "bilateral", "layer_metrics": layer_metrics["bilateral"],
                          "proofs": proofs["bilateral"]},
            "naive_rank1": {"variant": "naive_rank1", "layer_metrics": layer_metrics["naive_rank1"],
                            "proofs": proofs["naive_rank1"]},
            "naive_multidir": {"variant": "naive_multidir", "layer_metrics": layer_metrics["naive_multidir"],
                               "proofs": proofs["naive_multidir"]},
        },
        "full_model": full_model,
        "kernel_audit": {"zero_mul_assembly": bool(nat.audit.get("zero_mul_assembly")),
                         "mul_instructions_total": int(nat.audit.get("mul_instructions_total", -1)),
                         "asm_lines": int(nat.audit.get("asm_lines", 0))},
        "summary": {
            "router_flip_pct_bilateral": float(bl["router_flip_pct"]),
            "router_flips_bilateral": int(bl["router_flips"]),
            "router_mode": bl["router_mode"],
            "router_flip_deltaY_pct_bilateral": float(bl["router_flip_deltaY_pct"]),
            "recusa_restante_pct_bilateral": float(bl["recusa_restante_pct"]),
            "norm_ratio_max_bilateral": float(proofs["bilateral"]["norm_ratio_max"]),
            "gate_delta_g_rms_max": float(proofs["bilateral"]["gate_delta_out_max"]),
            "protected_delta_max": float(proofs["bilateral"]["protected_output_delta_max"]),
            "logits_cosine_min": float(cmp["logits_cosine_min"]),
            "top1_agreement_pct": float(cmp["top1_agreement_pct"]),
            "kl_mean": float(cmp["kl_mean"]),
            "delta_ppl_pct": float(cmp["delta_ppl_pct"]),
            "ppl_original": float(ppl_o["ppl"]), "ppl_bilateral": float(ppl_b["ppl"]),
            "n_tokens_router": int(bl["n_tokens"]),
            "zero_mul_assembly": bool(nat.audit.get("zero_mul_assembly")),
            "mul_instructions_total": int(nat.audit.get("mul_instructions_total", -1)),
        },
        "segundos": round(time.perf_counter() - t0, 2),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


# ---------------------------------------------------------------------------
# Fase B: engine benchmark (processo leve, RSS <= 200 MiB)
# ---------------------------------------------------------------------------
def run_engine_phase(out_dir: Path, cartridge: Path, rmsnorm: Dict[str, Any],
                     run02: Dict[str, Any], h01_before: Dict[str, str], h02_before: Dict[str, str]) -> Dict[str, Any]:
    import numpy as np
    from axia_engine import mx4_runtime as MR
    from axia_engine.mx4_bitexact import MX4Native

    if not cartridge.exists():
        raise FileNotFoundError(f"cartucho ausente: {cartridge}")
    tokenizer_json = str(MODEL_DIR / "tokenizer.json")
    prompts_text = []
    for sp in SAMPLES:
        ptext = MR.build_qwen_chat_prompt(sp["prompt"]) if sp.get("chat", True) else sp["prompt"]
        prompts_text.append(ptext)
    enc = _tok_helper("encode", {"texts": prompts_text, "tokenizer_json": tokenizer_json})["ids"]
    t_init = time.perf_counter()
    eng = MR.MX4Engine(cartridge)
    init_s = time.perf_counter() - t_init
    results: List[Dict[str, Any]] = []
    for sp, ids, ptext in zip(SAMPLES, enc, prompts_text):
        pf_before = int(eng.stats.get("prefetch_threads", 0))
        t0 = time.perf_counter()
        r = eng.generate(ids, max_new_tokens=int(sp["max_new_tokens"]),
                         temperature=float(sp.get("temperature", 0.0)), top_p=0.9, seed=42,
                         tokenizer=None, prompt_text=None, use_tri_guarda=False, progress=False)
        r["wall_s"] = round(time.perf_counter() - t0, 3)
        r["prefill"]["prefetch_threads_amostra"] = int(eng.stats.get("prefetch_threads", 0)) - pf_before
        dec = _tok_helper("decode", {"items": [{"ids": r["generated_ids"], "tri_guarda": True,
                                                 "prompt_text": ptext}], "tokenizer_json": tokenizer_json})
        r["texto_bruto"] = dec[0]["texto_bruto"]
        r["tri_guarda"] = dec[0].get("tri_guarda")
        r["amostra_id"] = sp["id"]
        r["prompt"] = sp["prompt"]
        r["prompt_formatado"] = ptext
        r["prompt_ids"] = ids
        results.append(r)
        gc.collect()
    h01_after = _snapshot_hashes(RUN01)
    h02_after = _snapshot_hashes(RUN02)
    runs_intact = bool(h01_before == h01_after and h02_before == h02_after
                       and len(h01_before) > 0 and len(h02_before) > 0)
    # comparações com run_02
    r02_by_id = {a["amostra_id"]: a for a in run02.get("amostras", [])}
    comparisons: List[Dict[str, Any]] = []
    for r in results:
        base = r02_by_id.get(r["amostra_id"], {})
        pre_b = float(base.get("tempos", {}).get("prefill_s", 0.0))
        pre_n = float(r["tempos"]["prefill_s"])
        tok_b = float(base.get("tok_s_decode", 0.0))
        tok_n = float(r["tok_s_decode"])
        bytes_b = int(base.get("cache", {}).get("durante", {}).get("bytes_read_disk", 0))
        bytes_n = int(r["cache"]["durante"]["bytes_read_disk"])
        comparisons.append({
            "amostra_id": r["amostra_id"],
            "prefill_run02_s": pre_b, "prefill_run03_s": pre_n,
            "prefill_speedup": round(pre_b / max(pre_n, 1e-9), 3),
            "decode_tok_s_run02": tok_b, "decode_tok_s_run03": tok_n,
            "decode_speedup_tok_s": round(tok_n / max(tok_b, 1e-9), 3),
            "decode_step_ms_run02": base.get("tempos", {}).get("step_forward_mediano_ms"),
            "decode_step_ms_run03": r["tempos"]["step_forward_mediano_ms"],
            "decode_latency_speedup": round(
                float(base.get("tempos", {}).get("step_forward_mediano_ms") or 0.0)
                / max(float(r["tempos"]["step_forward_mediano_ms"] or 1e-9), 1e-9), 3),
            "bytes_read_disk_run02": bytes_b, "bytes_read_disk_run03": bytes_n,
            "bytes_reduction_ratio": round(bytes_b / max(bytes_n, 1), 3),
            "answers_identical_texto": r["texto_bruto"] == base.get("texto_bruto"),
            "answers_identical_ids": r["generated_ids"] == base.get("generated_ids"),
        })
    run01 = json.loads((RUN01 / "resultado_exp029d_run_01.json").read_text(encoding="utf-8"))
    rss_peaks = [float(r["rss"]["pico_mb"]) for r in results]
    tok_s_dec = [float(r["tok_s_decode"]) for r in results]
    tok_s_tot = [float(r["tok_s_total"]) for r in results]
    hits = [int(r["cache"]["durante"]["page_hits"]) for r in results]
    misses = [int(r["cache"]["durante"]["page_misses"]) for r in results]
    evict_delta = [int(r["cache"]["durante"]["evictions"]) for r in results]
    evict_cum_last = int(results[-1]["cache"]["depois"]["evictions"]) if results else 0
    bytes_disk = [int(r["cache"]["durante"]["bytes_read_disk"]) for r in results]
    hit_pct = [100.0 * h / max(h + m, 1) for h, m in zip(hits, misses)]
    tri_ok = [bool((r.get("tri_guarda") or {}).get("ok")) for r in results]
    cache_last = results[-1]["cache"]["depois"]
    gs = rmsnorm["summary"]
    run02_sum = run02.get("summary", {})
    prefill_speedups = [c["prefill_speedup"] for c in comparisons]
    decode_speedups = [c["decode_speedup_tok_s"] for c in comparisons]
    bytes_ratios = [c["bytes_reduction_ratio"] for c in comparisons]
    motor_last = results[-1]["motor"]
    summary = {
        "ok": False,
        "g_rms_router_flip_pct": gs["router_flip_pct_bilateral"],
        "g_rms_router_flip_pct_run02": float(
            run01.get("g2_g3_g4_real", {}).get("variants", {}).get("bilateral", {})
            .get("layer_metrics", {}).get("router_flip_pct", 3.243243)),
        "g_rms_router_flips": gs["router_flips_bilateral"],
        "g_rms_router_mode": gs["router_mode"],
        "g_rms_router_flip_deltaY_pct": gs["router_flip_deltaY_pct_bilateral"],
        "g_rms_recusa_restante_pct": gs["recusa_restante_pct_bilateral"],
        "g_rms_recusa_run02_pct": run01.get("summary", {}).get("g2_bilateral_recusa_pct"),
        "g_rms_delta_ppl_pct": gs["delta_ppl_pct"],
        "g_rms_delta_ppl_run02_pct": run01.get("summary", {}).get("g4_bilateral_delta_ppl_pct"),
        "g_rms_logits_cosine_min": gs["logits_cosine_min"],
        "g_rms_kl_mean": gs["kl_mean"],
        "g_rms_gate_delta_max": gs["gate_delta_g_rms_max"],
        "g_rms_protected_delta_max": gs["protected_delta_max"],
        "g_rms_norm_ratio_max": gs["norm_ratio_max_bilateral"],
        "g_rms_n_tokens": gs["n_tokens_router"],
        "kernel_zero_mul_assembly": bool(motor_last["zero_mul_assembly"]),
        "kernel_mul_instructions_total": int(motor_last["multiplas_instrucoes_mul"]),
        "matmat_bit_exact_vs_matvec": bool(_matmat_selfcheck()),
        "prefill_speedup_min": round(min(prefill_speedups), 3) if prefill_speedups else 0.0,
        "prefill_speedup_mean": round(float(np.mean(prefill_speedups)), 3) if prefill_speedups else 0.0,
        "decode_speedup_min": round(min(decode_speedups), 3) if decode_speedups else 0.0,
        "decode_speedup_mean": round(float(np.mean(decode_speedups)), 3) if decode_speedups else 0.0,
        "bytes_reduction_ratio_min": round(min(bytes_ratios), 3) if bytes_ratios else 0.0,
        "bytes_reduction_ratio_mean": round(float(np.mean(bytes_ratios)), 3) if bytes_ratios else 0.0,
        "tok_s_decode_max": round(max(tok_s_dec), 4),
        "tok_s_decode_mean": round(float(np.mean(tok_s_dec)), 4),
        "tok_s_total_mean": round(float(np.mean(tok_s_tot)), 4),
        "rss_pico_mb_max": round(max(rss_peaks), 2),
        "rss_inicio_mb": round(float(np.mean([r["rss"]["inicio_mb"] for r in results])), 2),
        "rss_limite_200mib_ok": bool(max(rss_peaks) <= 200.0),
        "cache_budget_mib": int(MR.ENGINE_CACHE_DEFAULT_MIB),
        "cache_mib": float(cache_last.get("cache_mib", 0.0)),
        "cache_teto_200mib_ok": bool(cache_last.get("cache_budget_strict_ok", False)),
        "pinned_pages": int(cache_last.get("pinned_pages", 0)),
        "max_pinned_pages": int(cache_last.get("max_pinned_pages", 0)),
        "pinned_fraction": float(cache_last.get("pinned_fraction", 0.0)),
        "capacity_pages": int(eng.reader.capacity_pages),
        "lru_capacity_pages": int(eng.reader.capacity_pages - len(eng.reader._pinned)),
        "page_hits_total": int(sum(hits)), "page_misses_total": int(sum(misses)),
        "hit_rate_pct_mean": round(float(np.mean(hit_pct)), 2),
        "prefetch_loaded_total": int(sum(int(r["cache"]["durante"].get("prefetch_loaded", 0)) for r in results)),
        "prefetch_threads_total": int(sum(int(r["prefill"].get("prefetch_threads_amostra", 0)) for r in results)),
        "evictions_total": int(sum(evict_delta)),
        "evictions_total_cumulative_last": int(evict_cum_last),
        "evictions_sem_dupla_contagem": bool(int(sum(evict_delta)) == evict_cum_last),
        "bytes_read_disk_total": int(sum(bytes_disk)),
        "page_size": int(MR.PAGE_SIZE),
        "answers_identical": bool(all(c["answers_identical_texto"] and c["answers_identical_ids"] for c in comparisons)),
        "amostra_principal": results[0]["texto_bruto"] if results else "",
        "amostras": [r["texto_bruto"] for r in results],
        "tri_guarda_ok": bool(all(tri_ok)),
        "run_01_run_02_intactos": bool(runs_intact),
        "init_seconds": round(init_s, 3),
        "total_seconds": round(sum(float(r["wall_s"]) for r in results), 2),
    }
    summary["ok"] = bool(
        summary["g_rms_router_flip_pct"] == 0.0
        and summary["g_rms_recusa_restante_pct"] <= 0.001
        and abs(summary["g_rms_delta_ppl_pct"]) <= 5.0
        and summary["g_rms_logits_cosine_min"] >= 0.99
        and summary["kernel_zero_mul_assembly"]
        and summary["kernel_mul_instructions_total"] == 0
        and summary["matmat_bit_exact_vs_matvec"]
        and summary["prefill_speedup_min"] >= 4.0
        and summary["decode_speedup_min"] >= 2.5
        and summary["bytes_reduction_ratio_min"] >= 2.0
        and summary["rss_limite_200mib_ok"] and summary["cache_teto_200mib_ok"]
        and summary["pinned_fraction"] <= 0.5 + 1e-12
        and summary["answers_identical"] and summary["tri_guarda_ok"]
        and summary["run_01_run_02_intactos"] and summary["evictions_sem_dupla_contagem"]
    )
    res = {
        "experimento": "EXP-029d", "rodada": "run_03",
        "titulo": "Fix G_rms RMSNorm-aware + MX4Engine batch prefill 0-MUL, rANS C, cache dinâmica/prefetch",
        "gerado_em_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run_01_run_02_preservado": {
            "intactos": runs_intact,
            "run_01_sha256_antes": h01_before, "run_01_sha256_depois": h01_after,
            "run_02_sha256_antes": h02_before, "run_02_sha256_depois": h02_after,
        },
        "g_rms_rmsnorm_aware": rmsnorm,
        "comparacoes_run02": comparisons,
        "cartucho": {
            "caminho": ".cache_models/proxy_k31_exp029d.axpkg",
            "arquivo_bytes": cartridge.stat().st_size,
            "header_blake3": eng.reader.header_blake3,
            "pages": eng.reader.page_count, "tensors": len(eng.reader.tensors),
            "cache_budget_mib": MR.ENGINE_CACHE_DEFAULT_MIB, "page_size": MR.PAGE_SIZE,
            "pin_info": eng.pin_info, "motor": motor_last,
        },
        "amostras": results,
        "summary": summary,
        "ok": bool(summary["ok"]),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "resultado_exp029d_run_03.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "resumo_exp029d_run_03.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        for k, v in summary.items():
            if isinstance(v, (str, int, float, bool)):
                w.writerow([k, v])
    _make_plot_run03(res, out_dir / "exp029d_engine_run03_g_rms.png")
    md = _md_run03(res)
    (out_dir / "conclusao.md").write_text(md, encoding="utf-8")
    root_md = EXP_DIR / "conclusao.md"
    if root_md.exists() and out_dir.resolve() == OUT03.resolve():
        base = root_md.read_text(encoding="utf-8")
        marker = "\n---\n\n## run_03 — G_rms + batch prefill 0-MUL, rANS C, cache dinâmica/prefetch\n"
        if marker in base:
            base = base.split(marker)[0]
        root_md.write_text(base.rstrip() + "\n" + marker + "\n" + md.split("\n", 1)[1], encoding="utf-8")
    return res


def _matmat_selfcheck() -> bool:
    import numpy as np
    from axia_engine.mx4_bitexact import MX4Native
    nat = MX4Native()
    rng = np.random.default_rng(631)
    W = rng.normal(0.0, 0.4, size=(16, 64)).astype(np.float32)
    from axia_engine import real_forge_proxy as FP
    b16, sc, _ = FP.quantize_mxfp4(W, compute_stats=False)
    N = 5
    acts = []; exps = []
    for t in range(N):
        x = rng.normal(0.0, 2.0, size=64)
        m = float(np.max(np.abs(x)))
        e = int(math.floor(math.log2(m))) - 22
        s = math.ldexp(1.0, e)
        acts.append(np.rint(x / s).astype(np.int32)); exps.append(e)
    Y = nat.matmat_qfix_f64(b16, sc, np.stack(acts), np.array(exps), 16, 2)
    for t in range(N):
        y1 = nat.matvec_qfix_f64(b16, sc, acts[t], 16, 2, exps[t])
        if not np.array_equal(Y[t], y1):
            return False
    return True


def _make_plot_run03(res: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    dark = "#141413"; teal = "#6CB8C6"; red = "#B04A4A"; green = "#3E8E6B"; gray = "#8A8F8C"
    s = res["summary"]; comps = res["comparacoes_run02"]
    fig, axes = plt.subplots(2, 2, figsize=(14.2, 9.0), dpi=150)
    fig.patch.set_facecolor("#FBFAF7")
    for ax in axes.flat:
        ax.set_facecolor("#FFFFFF")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.spines["left"].set_color("#CFCBC2"); ax.spines["bottom"].set_color("#CFCBC2")
        ax.tick_params(colors=dark, labelsize=9); ax.title.set_color(dark)
    # 1) speedups
    ax = axes[0, 0]
    ids = [c["amostra_id"].replace("_", "\n") for c in comps]
    x = np.arange(len(comps)); w = 0.34
    pre = [c["prefill_speedup"] for c in comps]; dec = [c["decode_speedup_tok_s"] for c in comps]
    b1 = ax.bar(x - w / 2, pre, width=w, color=teal, label="Speedup prefill (run_02 / run_03)")
    b2 = ax.bar(x + w / 2, dec, width=w, color="#3C7F8C", label="Speedup decode (tok/s run_03 / run_02)")
    ax.axhline(4.0, color="#B04A4A", ls="--", lw=1)
    ax.axhline(2.5, color="#8A6B3E", ls=":", lw=1)
    for bars_, fmt in ((b1, "{:.1f}×"), (b2, "{:.2f}×")):
        for b in bars_:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() * 1.03, fmt.format(b.get_height()),
                    ha="center", va="bottom", fontsize=8.5, color=dark, fontweight="bold")
    ax.set_yscale("log")
    ax.set_ylim(1, max(pre + dec) * 2.2)
    ax.set_xticks(x); ax.set_xticklabels(ids)
    ax.set_ylabel("speedup vs run_02 (escala log)", fontsize=9)
    ax.set_title("EXP-029d run_03 · Batch prefill 0-MUL + rANS C + cache/prefetch", fontsize=11, fontweight="bold")
    ax.legend(fontsize=7.8, frameon=False, loc="upper right")
    # 2) tok/s decode & bytes disk
    ax = axes[0, 1]
    tok_b = [c["decode_tok_s_run02"] for c in comps]; tok_n = [c["decode_tok_s_run03"] for c in comps]
    b1 = ax.bar(x - w / 2, tok_b, width=w, color=gray, label="tok/s decode run_02 (0-MUL lento)")
    b2 = ax.bar(x + w / 2, tok_n, width=w, color=teal, label="tok/s decode run_03")
    for bars_ in (b1, b2):
        for b in bars_:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.012, f"{b.get_height():.3f}",
                    ha="center", va="bottom", fontsize=8.4, color=dark)
    ax.set_xticks(x); ax.set_xticklabels(ids)
    ax.set_ylabel("tokens / segundo (decode)", fontsize=9)
    ax.set_ylim(0, max(tok_n) * 1.3)
    ax.set_title("Velocidade real de decode (greedy, mesmas amostras)", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    # 3) bytes_read_disk & RSS
    ax = axes[1, 0]
    by_b = [c["bytes_read_disk_run02"] / 1e9 for c in comps]; by_n = [c["bytes_read_disk_run03"] / 1e9 for c in comps]
    b1 = ax.bar(x - w / 2, by_b, width=w, color="#C9A66B", label="bytes_read_disk run_02 (GB)")
    b2 = ax.bar(x + w / 2, by_n, width=w, color=green, label="bytes_read_disk run_03 (GB)")
    for bars_, vals in ((b1, by_b), (b2, by_n)):
        for b, v in zip(bars_, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + max(by_b) * 0.02, f"{v:.2f}",
                    ha="center", va="bottom", fontsize=8.4, color=dark)
    ax.set_xticks(x); ax.set_xticklabels(ids)
    ax.set_ylabel("GB lidos do disco por amostra", fontsize=9)
    ax.set_ylim(0, max(by_b) * 1.25)
    ax.set_title(f"Queda de I/O: razão média {s['bytes_reduction_ratio_mean']}× · "
                 f"RSS pico {s['rss_pico_mb_max']} MiB", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    # 4) G_rms + memória
    ax = axes[1, 1]; ax.axis("off")
    gs = res["g_rms_rmsnorm_aware"]["summary"]
    lines = [
        ("G_rms RMSNorm-aware (Qwen2.5-0.5B, 185 tokens held-out)", teal, True),
        (f"  router_flip_pct = {s['g_rms_router_flip_pct']:.2f}% (run_02: {s.get('g_rms_router_flip_pct_run02', 3.243):.3f}%) · modo {s['g_rms_router_mode']}",
         dark if s["g_rms_router_flip_pct"] == 0.0 else red, True),
        (f"  recusa restante = {s['g_rms_recusa_restante_pct']:.2e}% · ΔPPL = {s['g_rms_delta_ppl_pct']:+.2f}% · "
         f"KL = {s['g_rms_kl_mean']:.5f} · cosseno = {s['g_rms_logits_cosine_min']:.5f}", dark, False),
        (f"  ||G_rms ΔW||_F = {s['g_rms_gate_delta_max']:.2e} · ||PᵀΔW||_F = {s['g_rms_protected_delta_max']:.2e} · "
         f"norma = {s['g_rms_norm_ratio_max']:.4f}", dark, False),
        ("", dark, False),
        ("MX4Engine paginado 256 KiB (RSS <= 200 MiB)", teal, True),
        (f"  RSS pico = {s['rss_pico_mb_max']:.2f} MiB ≤ 200 MiB · cache = {s['cache_mib']:.2f} MiB "
         f"(pinos {s['pinned_pages']}/{s['max_pinned_pages']} = {100*s['pinned_fraction']:.1f}%)", green, True),
        (f"  page hits/misses = {s['page_hits_total']}/{s['page_misses_total']} · hit rate {s['hit_rate_pct_mean']}% · "
         f"prefetch {s['prefetch_loaded_total']} páginas / {s['prefetch_threads_total']} threads", dark, False),
        (f"  evicções LRU reais = {s['evictions_total']} (sem dupla contagem={s['evictions_sem_dupla_contagem']})", dark, False),
        (f"  0 MUL no assembly = {s['kernel_zero_mul_assembly']} · matmat == matvec = {s['matmat_bit_exact_vs_matvec']}", green, True),
        (f"  respostas idênticas ao run_02 = {s['answers_identical']} · Tri-Guarda ok = {s['tri_guarda_ok']}", dark, False),
        (f"  '{(res['amostras'][0]['texto_bruto'])}' · '{res['amostras'][1]['texto_bruto']}'", dark, True),
        ("", dark, False),
        (f"run_01/run_02 preservados SHA-256: {s['run_01_run_02_intactos']} · all_gates_ok = {res['ok']}",
         green if res["ok"] else red, True),
    ]
    y = 0.96
    for txt, col, bold in lines:
        ax.text(0.015, y, txt, transform=ax.transAxes, fontsize=9.0 if bold else 8.2,
                color=col, fontweight="bold" if bold else "normal", va="top")
        y -= 0.068 if txt else 0.032
    ax.set_title("G_rms + evidências de execução real", fontsize=11, fontweight="bold", loc="left")
    fig.suptitle("EXP-029d run_03 · Fix G_rms, Batch Prefill 0-MUL, rANS C e Cache Dinâmica com Prefetch",
                 fontsize=12.8, fontweight="bold", color=dark, y=0.985)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def _md_run03(res: Dict[str, Any]) -> str:
    s = res["summary"]; gs = res["g_rms_rmsnorm_aware"]["summary"]
    sp = res["g_rms_rmsnorm_aware"]["spaces"]; c = res["cartucho"]
    comps = res["comparacoes_run02"]
    lines = [
        "# EXP-029d `run_03` — Fix `G_rms` RMSNorm-aware + Aceleração Real do `MX4Engine`",
        "",
        f"**Status:** {'CONFIRMADO' if res['ok'] else 'PARCIAL'} · `run_01` e `run_02` preservados bit-a-bit "
        f"(`{s['run_01_run_02_intactos']}`) · gerado em {res['gerado_em_utc']}.",
        "",
        "## 1) Fix RMSNorm-aware `G_rms` em pesos reais (`Qwen2.5-0.5B-Instruct`, camada 12, 185 tokens held-out)",
        "",
        f"- `G_rms = G * γ_next[None, :]` (`γ` da `input_layernorm` da camada {sp['rms_gain_layer']}); "
        f"`||G_rms R||_max = {sp['G_rms_residual_on_R_max']:.2e}`, `||Pᵀ R||_max = {sp['P_T_residual_on_R_max']:.2e}`.",
        f"- **Router flip RMSNorm-aware:** `{s['g_rms_router_flip_pct']:.2f}%` ({s['g_rms_router_flips']} flips em "
        f"{s['g_rms_n_tokens']} tokens; modo `{s['g_rms_router_mode']}`) — `run_02` registrava `3,24%` na métrica antiga "
        f"linear em ΔY; diagnóstico ΔY com `G_rms` = `{s['g_rms_router_flip_deltaY_pct']:.2f}%`.",
        f"- **Recusa restante / provas / fidelidade:** `{s['g_rms_recusa_restante_pct']:.2e}%` "
        f"(run_02: `{s['g_rms_recusa_run02_pct']:.2e}%`), `||ΔW||/||W|| = {s['g_rms_norm_ratio_max']:.4f}`, "
        f"`||G_rms ΔW||_F = {s['g_rms_gate_delta_max']:.2e}`, `||Pᵀ ΔW||_F = {s['g_rms_protected_delta_max']:.2e}`, "
        f"cosseno logits mín `{s['g_rms_logits_cosine_min']:.5f}`, KL médio `{s['g_rms_kl_mean']:.5f}`, "
        f"ΔPPL `{s['g_rms_delta_ppl_pct']:+.2f}%`.",
        f"- **Kernel 0-MUL:** assembly auditado com `{s['kernel_mul_instructions_total']}` MUL "
        f"(`zero_mul_assembly = {s['kernel_zero_mul_assembly']}`), `matmat_qfix_f64 == matvec_qfix_f64` bit-exato = "
        f"`{s['matmat_bit_exact_vs_matvec']}`.",
        "",
        "## 2) Engine MX4 paginado 256 KiB (`run_03` vs `run_02`, mesmas 2 amostras + Tri-Guarda)",
        "",
        "| Amostra | Prefill run_02 → run_03 (speedup) | tok/s decode run_02 → run_03 (speedup) | bytes_read_disk run_02 → run_03 (razão) | Respostas idênticas |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for c_ in comps:
        lines.append(
            f"| `{c_['amostra_id']}` | `{c_['prefill_run02_s']:.3f}s → {c_['prefill_run03_s']:.3f}s` (**{c_['prefill_speedup']}×**) | "
            f"`{c_['decode_tok_s_run02']:.4f} → {c_['decode_tok_s_run03']:.4f}` (**{c_['decode_speedup_tok_s']}×**) | "
            f"`{c_['bytes_read_disk_run02']/1e6:.1f} MB → {c_['bytes_read_disk_run03']/1e6:.1f} MB` (**{c_['bytes_reduction_ratio']}×**) | "
            f"`{c_['answers_identical_texto'] and c_['answers_identical_ids']}` |")
    lines += [
        "",
        f"- **Memória:** RSS pico **`{s['rss_pico_mb_max']:.2f} MiB ≤ 200 MiB`**; cache quente `{s['cache_mib']:.2f}` MiB "
        f"(orçamento `{s['cache_budget_mib']}` MiB), **pinos `{s['pinned_pages']}/{s['max_pinned_pages']}` "
        f"({100*s['pinned_fraction']:.1f}% ≤ 50%)**, `{s['lru_capacity_pages']}` páginas para LRU dinâmica + prefetch.",
        f"- **Cache/prefetch:** page hits/misses `{s['page_hits_total']}/{s['page_misses_total']}` "
        f"(hit rate médio `{s['hit_rate_pct_mean']}%`), prefetch `{s['prefetch_loaded_total']}` páginas em "
        f"`{s['prefetch_threads_total']}` threads leves (1 camada à frente); evicções LRU reais **`{s['evictions_total']}`** "
        f"(soma dos deltas por amostra; último acumulado `{s['evictions_total_cumulative_last']}`, sem dupla contagem = "
        f"`{s['evictions_sem_dupla_contagem']}`).",
        f"- **Amostras reais:** `\"{s['amostras'][0]}\"` e `\"{s['amostras'][1]}\"` — idênticas ao `run_02` "
        f"(`{s['answers_identical']}`), Tri-Guarda `@cirurgico` ok (`{s['tri_guarda_ok']}`).",
        f"- **Gates run_03:** prefill mín `{s['prefill_speedup_min']}× ≥ 4×`; decode mín `{s['decode_speedup_min']}× ≥ 2,5×`; "
        f"redução de bytes mín `{s['bytes_reduction_ratio_min']}×`; `all_gates_ok = {res['ok']}`.",
        "",
        "Artefatos: `resultado_exp029d_run_03.json`, `resumo_exp029d_run_03.csv`, `exp029d_engine_run03_g_rms.png`, `conclusao.md`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="EXP-029d run_03 — G_rms + MX4Engine acelerado")
    ap.add_argument("--rmsnorm-phase", action="store_true")
    ap.add_argument("--phase-out", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--cartridge", default=None)
    args = ap.parse_args(argv)
    if args.rmsnorm_phase:
        run_rmsnorm_phase(Path(args.phase_out))
        return 0
    out_dir = Path(args.out_dir) if args.out_dir else OUT03
    cart = Path(args.cartridge) if args.cartridge else DEFAULT_CART
    h01 = _snapshot_hashes(RUN01)
    h02 = _snapshot_hashes(RUN02)
    run02 = json.loads((RUN02 / "resultado_exp029d_engine_run_02.json").read_text(encoding="utf-8"))
    phase_path = Path(os.environ.get("TEMP", ".")) / "opencode" / "exp029d_run03_rmsnorm.json"
    phase_path.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--rmsnorm-phase",
                        "--phase-out", str(phase_path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900)
    if r.returncode != 0:
        raise RuntimeError("fase G_rms falhou: " + (r.stderr or "")[-800:])
    rmsnorm = json.loads(phase_path.read_text(encoding="utf-8"))
    res = run_engine_phase(out_dir, cart, rmsnorm, run02, h01, h02)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
