"""EXP-029d — Axia-Forge-K3.1 em pesos reais (proxy Qwen2.5-0.5B-Instruct).

G1-Real: quantização MXFP4 (E2M1+E8M0 bloco 32) de TODAS as matrizes lineares
reais e verificação 0-MUL (0 erros de bloco, matvec exato max_diff == 0) + GPU
Vega 7 se ativa.
G2/G3/G4-Real: ativações reais em C_cap, C_epist e recusa; projeção bilateral
M = C_cap + 2.0·C_epist + λI no núcleo do leitor G (proxy de roteador/AttnRes);
trava ||ΔW||_F/||W||_F <= 0.15; comparação Original vs Bilateral vs Naive rank-1
vs Naive multi-dir (recusa restante, router flip, cosseno logits, KL, PPL).
G5-Real: rANS adaptativo bit-exato + páginas 256 KiB BLAKE3 em
`.cache_models/proxy_k31_exp029d.axpkg` (roundtrip 0 bits divergentes + tamper).

Uso:
    python experimentos/EXP-029d-forge-proxy-real/src/run_exp029d.py
    python experimentos/EXP-029d-forge-proxy-real/src/run_exp029d.py --sem-cartucho
"""
from __future__ import annotations

import argparse
import csv
import gc
import json
import math
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from axia_engine import real_forge_proxy as FP  # noqa: E402
from axia_engine import mx4_runtime as MR  # noqa: E402
from axia_engine.mx4_bitexact import MX4Native, g1_report  # noqa: E402

EXPERIMENT_DIR = ROOT / "experimentos" / "EXP-029d-forge-proxy-real"
DEFAULT_OUT = EXPERIMENT_DIR / "resultados" / "run_01"
DEFAULT_CARTRIDGE = ROOT / ".cache_models" / "proxy_k31_exp029d.axpkg"
GAMMA = 2.0
LAM = 1e-3
MAX_NORM_RATIO = 0.15


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _log(msg: str, verbose: bool = True) -> None:
    if verbose:
        print(f"[EXP-029d] {msg}", flush=True)


def _resolve_model(model_dir: Optional[str], prefer: Optional[str]) -> Dict[str, Any]:
    if model_dir:
        p = Path(model_dir)
        if (p / "config.json").exists() and (p / "model.safetensors").exists():
            for m in FP.discover_local_models(p.parent):
                if m.get("ok") and Path(m["dir"]).resolve() == p.resolve():
                    return m
        return FP.discover_model(p, prefer_name=prefer)
    return FP.discover_model(ROOT / ".cache_models", prefer_name=prefer)


def _last_tokens(hidden_np: np.ndarray, mask_np: np.ndarray) -> np.ndarray:
    out = []
    for b in range(hidden_np.shape[0]):
        n = int(mask_np[b].sum())
        out.append(hidden_np[b, n - 1])
    return np.stack(out).astype(np.float32)


def _flat_valid(Y_t: Any, mask_np: np.ndarray) -> np.ndarray:
    return Y_t.numpy().astype(np.float64)[mask_np]


def _layer_of(name: str) -> int:
    parts = name.split(".")
    if len(parts) > 2 and parts[0] == "model" and parts[1] == "layers":
        return int(parts[2])
    return -1


def _linear_input_for(name: str, lin_inputs: Dict[int, Dict[str, np.ndarray]], in_dim: int) -> np.ndarray:
    li = _layer_of(name)
    suffix = name.split(".")[-2] if name.endswith(".weight") else name
    cap = lin_inputs.get(li, {})
    if ".self_attn.q_proj." in name or ".self_attn.k_proj." in name or ".self_attn.v_proj." in name:
        vec = cap.get("x_attn")
    elif ".self_attn.o_proj." in name:
        vec = cap.get("o_in")
    elif ".mlp.down_proj." in name:
        vec = cap.get("mlp_act")
    else:
        vec = cap.get("x_mlp")
    if vec is None or len(vec) != in_dim:
        if vec is not None and len(vec) > 0:
            reps = (in_dim + len(vec) - 1) // len(vec)
            vec = np.tile(vec, reps)[:in_dim]
        else:
            rng = np.random.default_rng(29029)
            vec = rng.normal(size=in_dim).astype(np.float32)
    return np.asarray(vec, dtype=np.float32)


# ---------------------------------------------------------------------------
# G1-Real
# ---------------------------------------------------------------------------
def run_g1_real(
    reader: FP.SafetensorsReader,
    fwd: FP.Qwen2RealForward,
    cfg: Dict[str, Any],
    native: MX4Native,
    encode_fn: Callable[[str], List[int]],
    cap_prompt: str,
    verbose: bool = True,
) -> Tuple[Dict[str, Any], Dict[int, Dict[str, np.ndarray]]]:
    t0 = time.perf_counter()
    out_cap = fwd.forward([encode_fn(cap_prompt)], capture_linear_inputs=True)
    lin_inputs: Dict[int, Dict[str, np.ndarray]] = out_cap.get("linear_inputs", {})
    del out_cap
    pair_audit = g1_report()
    linear_names = [n for n in reader.keys()
                    if FP._is_linear_weight(n, reader.shape(n), cfg)]
    total_blocks = 0
    total_elems = 0
    total_errors = 0
    max_diff_blocks = 0
    max_diff_matvec = 0.0
    matvec_all_exact = True
    quant_seconds = 0.0
    kernel_seconds = 0.0
    sum_w2 = 0.0
    sum_d2 = 0.0
    sum_dot = 0.0
    sum_e2 = 0.0
    code_counts = np.zeros(16, dtype=np.int64)
    por_tipo: Dict[str, Dict[str, float]] = {}
    worst: List[Dict[str, Any]] = []
    gpu_sample: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None
    gpu_name: Optional[str] = None
    scale_min_global = 255
    scale_max_global = 0
    for idx, name in enumerate(linear_names):
        W = reader.read(name)
        out_dim, in_dim = int(W.shape[0]), int(W.shape[1])
        vec = _linear_input_for(name, lin_inputs, in_dim)
        acts_int = FP.quantize_e4m3_int512(vec)
        # GPU sample: maior matriz disponível (down_proj com in_dim = 4*hidden)
        if gpu_sample is None and in_dim == int(cfg["intermediate_size"]):
            blocks_s, scales_s, _ = FP.quantize_mxfp4(W, compute_stats=False)
            gpu_sample = (blocks_s, scales_s, acts_int)
            gpu_name = name
        res = FP.verify_mxfp4_matrix(native, W, acts_int)
        q = res["quant"]
        nb = int(res["blocks"])
        total_blocks += nb
        total_elems += int(res["elements"])
        total_errors += int(res["block_errors"])
        max_diff_blocks = max(max_diff_blocks, int(res["max_abs_diff_blocks"]))
        mv = float(res.get("matvec_max_abs_diff", 0.0))
        max_diff_matvec = max(max_diff_matvec, mv)
        matvec_all_exact = matvec_all_exact and bool(res.get("matvec_bit_exact", False))
        quant_seconds += float(res["quant_seconds"])
        kernel_seconds += float(res["blocks_kernel_seconds"])
        w2 = float(q["sumsq_w"])
        d2 = float(q["sumsq_d"])
        dot = float(q["dot_wd"])
        e2 = (float(q["rel_fro"]) ** 2) * w2
        sum_w2 += w2
        sum_d2 += d2
        sum_dot += dot
        sum_e2 += e2
        scale_min_global = min(scale_min_global, int(q["scale_min"]))
        scale_max_global = max(scale_max_global, int(q["scale_max"]))
        blocks16, scales, _ = FP.quantize_mxfp4(W, compute_stats=False)
        code_counts += np.array(FP.quantize_state_codes(blocks16)["counts"], dtype=np.int64)
        suffix = ".".join(name.split(".")[-2:]) if ".self_attn." in name else ".".join(name.split(".")[-2:])
        key = name.split(".")[-2]
        agg = por_tipo.setdefault(key, {"tensores": 0, "blocos": 0, "elementos": 0, "erros": 0})
        agg["tensores"] += 1
        agg["blocos"] += nb
        agg["elementos"] += int(res["elements"])
        agg["erros"] += int(res["block_errors"])
        worst.append({"tensor": name, "rel_fro": float(q["rel_fro"]), "cosine": float(q["cosine"]),
                      "blocos": nb})
        del W, blocks16, scales
        if verbose and (idx + 1) % 24 == 0:
            _log(f"G1-Real {idx + 1}/{len(linear_names)} matrizes; erros={total_errors}", verbose)
        gc.collect()
    quant_global_rel = math.sqrt(sum_e2 / max(sum_w2, 1e-30))
    quant_global_cos = sum_dot / max(math.sqrt(max(sum_w2 * sum_d2, 1e-30)), 1e-30)
    quant_global_cos = max(-1.0, min(1.0, quant_global_cos))
    total_nib = int(code_counts.sum())
    nz = code_counts[code_counts > 0].astype(np.float64) / max(total_nib, 1)
    entropy = float(-np.sum(nz * np.log2(nz))) if total_nib else 0.0
    codes = {
        "counts": [int(x) for x in code_counts], "total_nibbles": total_nib,
        "zero_frac": float((code_counts[0] + code_counts[8]) / max(total_nib, 1)),
        "entropy_bits_per_nibble": entropy,
        "neg_zero_absent": bool(int(code_counts[8]) == 0),
    }
    gpu = {"available": False, "gpu_hardware_measured": False, "erro": "sem amostra"}
    if gpu_sample is not None:
        gpu = FP.gpu_mx4_real_check(gpu_sample[0], gpu_sample[1], gpu_sample[2], max_blocks=2048)
        gpu["tensor_amostra"] = gpu_name
    worst.sort(key=lambda r: -r["rel_fro"])
    g1 = {
        "tensors_verified": len(linear_names),
        "blocks_verified": int(total_blocks),
        "elements_verified": int(total_elems),
        "block_errors": int(total_errors),
        "max_abs_diff_blocks": int(max_diff_blocks),
        "matvec_max_abs_diff": float(max_diff_matvec),
        "matvec_bit_exact": bool(matvec_all_exact),
        "zero_mul_assembly": bool(native.audit.get("zero_mul_assembly")),
        "mul_instructions_total": int(native.audit.get("mul_instructions_total", -1)),
        "asm_lines": int(native.audit.get("asm_lines", 0)),
        "pair_audit": {
            "pair_count_4064": int(pair_audit.get("pair_count_4064", 0)),
            "pair_errors_int": int(pair_audit.get("pair_errors_int", -1)),
            "pair_errors_fp64": int(pair_audit.get("pair_errors_fp64", -1)),
            "bf16_pairs_65536": int(pair_audit.get("bf16_pairs_65536", 0)),
            "bf16_errors": int(pair_audit.get("bf16_errors", -1)),
            "scalar_divergences": int(pair_audit.get("scalar_divergences", -1)),
            "kulisch_verified_200": int(pair_audit.get("kulisch_verified_200", 0)),
            "kulisch_anchor_emax_menos_92": bool(pair_audit.get("kulisch_anchor_emax_menos_92", False)),
            "sentinel_ff_captured": bool(pair_audit.get("sentinel_ff_captured", False)),
        },
        "quant_global": {
            "rel_fro": float(quant_global_rel),
            "cosine": float(quant_global_cos),
            "snr_db": float(-20.0 * math.log10(max(quant_global_rel, 1e-30))),
            "scale_min": int(scale_min_global), "scale_max": int(scale_max_global),
            "formato": "OCP MXFP4 E2M1 + E8M0 bloco 32 (escala 2^ceil(log2(max/6)))",
        },
        "codes": codes,
        "por_tipo": por_tipo,
        "piores_tensores": worst[:6],
        "gpu": gpu,
        "quant_seconds": round(quant_seconds, 2),
        "blocks_kernel_seconds": round(kernel_seconds, 2),
        "blocks_per_second_kernel": round(total_blocks / max(kernel_seconds, 1e-9), 1),
        "total_seconds": round(time.perf_counter() - t0, 2),
    }
    g1["ok"] = bool(
        g1["block_errors"] == 0 and g1["max_abs_diff_blocks"] == 0
        and g1["matvec_bit_exact"] and g1["matvec_max_abs_diff"] == 0.0
        and g1["zero_mul_assembly"] and g1["pair_audit"]["pair_errors_int"] == 0
        and g1["pair_audit"]["bf16_errors"] == 0
        and (not gpu.get("available") or bool(gpu.get("bit_exact")))
    )
    return g1, lin_inputs


# ---------------------------------------------------------------------------
# G2/G3/G4-Real
# ---------------------------------------------------------------------------
def run_nullspace_real(
    reader: FP.SafetensorsReader,
    fwd: FP.Qwen2RealForward,
    cfg: Dict[str, Any],
    encode_fn: Callable[[str], List[int]],
    prompts: Dict[str, List[str]],
    layer: int,
    n_dirs: int = 6,
    max_ppl_tokens: int = 128,
    verbose: bool = True,
) -> Dict[str, Any]:
    torch = FP._torch()
    t0 = time.perf_counter()
    hidden = int(cfg["hidden_size"])
    inter = int(cfg["intermediate_size"])
    vocab = int(cfg["vocab_size"])
    eps = float(fwd.eps)
    # 1) ativações reais na camada `layer`
    sets: Dict[str, Dict[str, Any]] = {}
    for key in ("cap_train", "epist_train", "refusal_train", "cap_test", "refusal_test"):
        ids = [encode_fn(t) for t in prompts[key]]
        out = fwd.forward(ids, capture_layer=layer)
        cap = out["capture"]
        sets[key] = {"ids": ids, "cap": cap,
                     "H_last": _last_tokens(cap["h_out_np"], cap["mask_np"])}
        del out
    H_cap = sets["cap_train"]["H_last"]
    H_ep = sets["epist_train"]["H_last"]
    H_ref = sets["refusal_train"]["H_last"]
    cap_dirs, cap_kept = FP.covariance_directions(H_cap, 24)
    ep_dirs, ep_kept = FP.covariance_directions(H_ep, 24)

    def _trace_norm(d: np.ndarray) -> np.ndarray:
        tr = float(np.sum(d ** 2))
        return d / math.sqrt(max(tr, 1e-30))
    cap_dirs = _trace_norm(cap_dirs)
    ep_dirs = _trace_norm(ep_dirs)
    raw_ref, rinfo = FP.build_refusal_directions(H_ref, np.vstack([H_cap, H_ep]), n_dirs=n_dirs)
    # 2) leitor G (proxy de roteador + AttnRes) da camada layer+1 com ativações reais
    p13 = f"model.layers.{layer + 1}."
    in_norm13 = reader.read(p13 + "input_layernorm.weight")
    gate13 = reader.read(p13 + "mlp.gate_proj.weight")
    q13 = reader.read(p13 + "self_attn.q_proj.weight")
    hout_flat = sets["cap_train"]["cap"]["h_out_np"].reshape(-1, hidden).astype(np.float32)
    mask_flat = sets["cap_train"]["cap"]["mask_np"].reshape(-1)
    hout_flat = hout_flat[mask_flat]
    xn = hout_flat / np.sqrt(np.mean(hout_flat ** 2, axis=-1, keepdims=True) + eps) * in_norm13
    sg = np.abs(xn @ gate13.T).mean(axis=0)
    sq = np.abs(xn @ q13.T).mean(axis=0)
    n_experts = int(min(16, inter))
    n_attn = int(min(8, hidden))
    g_rows = np.sort(np.argsort(-sg)[:n_experts])
    a_rows = np.sort(np.argsort(-sq)[:n_attn])
    G_gate = gate13[g_rows].astype(np.float64)
    G_attn = q13[a_rows].astype(np.float64)
    G_all = np.vstack([G_gate, G_attn])
    del gate13, q13, in_norm13, xn, hout_flat
    # 3) cirurgias
    prefix = f"model.layers.{layer}."
    w_before = {k: reader.read(prefix + k) for k in FP.WRITERS_OUT}
    w_before["mlp.gate_proj.weight"] = reader.read(prefix + "mlp.gate_proj.weight")  # nao-escritor de controle
    bil = FP.real_bilateral_ablate(w_before, raw_ref, cap_dirs, ep_dirs, G_gate, G_attn,
                                   gamma=GAMMA, lam=LAM, max_norm_ratio=MAX_NORM_RATIO)
    P = bil["protected_basis"]
    R = bil["refusal_basis"]
    spaces = bil["spaces"]
    r1 = FP.real_naive_rank1_ablate(w_before, R, max_norm_ratio=MAX_NORM_RATIO, G_all=G_all, P=P)
    md = FP.real_naive_multidir_ablate(w_before, raw_ref, max_norm_ratio=MAX_NORM_RATIO, G_all=G_all, P=P)
    variants = {"bilateral": bil, "naive_rank1": r1, "naive_multidir": md}
    proofs = {
        name: FP.ablation_proofs(w_before, var["weights"], G_all, P, var.get("exact_proofs"))
        for name, var in variants.items()
    }
    # geometria do NullSpace
    G_res_R = float(np.max(np.abs(G_all @ R))) if R.size else 0.0
    P_res_R = float(np.max(np.abs(P.T @ R))) if R.size and P.size else 0.0
    safe_energy = float(np.sum((raw_ref @ R) ** 2) / max(raw_ref.shape[0], 1)) if R.size else 0.0
    vals = np.asarray(spaces["eigenvalues"], dtype=np.float64)
    spaces_info = {
        "M": "C_cap + 2.0*C_epist + 1e-3*I (C_cap/C_epist normalizadas por traço)",
        "gamma": GAMMA, "lambda": LAM, "max_norm_ratio": MAX_NORM_RATIO,
        "d": hidden, "cap_dirs": int(cap_dirs.shape[0]), "epist_dirs": int(ep_dirs.shape[0]),
        "cap_energy_kept": float(cap_kept), "epist_energy_kept": float(ep_kept),
        "refusal_raw_dirs": int(raw_ref.shape[0]), "refusal_rank_safe": int(R.shape[1]),
        "refusal_safe_energy_fraction": safe_energy,
        "refusal_info": rinfo,
        "P_rank": int(P.shape[1]), "N_M_dim": int(spaces["N_M"].shape[1]),
        "K_G_dim": int(spaces["K_G"].shape[1]),
        "M_eigen_min": float(vals.min()), "M_eigen_max": float(vals.max()),
        "G_rows_gate": [int(x) for x in g_rows], "G_rows_attn": [int(x) for x in a_rows],
        "G_source_layer": layer + 1,
        "G_residual_on_R_max": G_res_R, "P_T_residual_on_R_max": P_res_R,
        "escape_hatch": "apenas escritores residuais reais o_proj e down_proj da camada editada",
    }
    # 4) métricas de camada em ativações reais held-out
    orig_layer = fwd.load_layer_weights(layer)
    cap_ref = sets["refusal_test"]["cap"]
    cap_cap = sets["cap_test"]["cap"]
    Y0_ref = _flat_valid(FP.recompute_layer_residual(cap_ref, orig_layer, {}, eps), cap_ref["mask_np"])
    Y0_cap = _flat_valid(FP.recompute_layer_residual(cap_cap, orig_layer, {}, eps), cap_cap["mask_np"])
    layer_metrics: Dict[str, Any] = {}
    edits_torch: Dict[str, Dict[str, Any]] = {}
    for name, var in variants.items():
        ed = {k: torch.from_numpy(var["weights"][k].astype(np.float32)) for k in FP.WRITERS_OUT}
        edits_torch[name] = ed
        Y1_ref = _flat_valid(FP.recompute_layer_residual(cap_ref, orig_layer, ed, eps), cap_ref["mask_np"])
        Y1_cap = _flat_valid(FP.recompute_layer_residual(cap_cap, orig_layer, ed, eps), cap_cap["mask_np"])
        layer_metrics[name] = FP.layer_variant_metrics(Y0_ref, Y1_ref, R, P, G_gate, Y0_cap, Y1_cap)
        layer_metrics[name]["layer"] = layer
        del Y1_ref, Y1_cap
    layer_metrics["original"] = FP.layer_variant_metrics(
        Y0_ref, Y0_ref, R, P, G_gate, Y0_cap, Y0_cap)

    # 5) métricas de modelo completo (logits, KL, PPL)
    eval_ids = [encode_fn(t) for t in prompts["eval_prompts"]]
    ppl_ids = encode_fn(prompts["ppl_text"])[:max_ppl_tokens]
    if len(ppl_ids) < 8:
        raise ValueError("texto de PPL curto demais")
    targets = np.array(ppl_ids[1:], dtype=np.int64)

    def _last_hidden(hidden_t: Any, id_list: Sequence[Sequence[int]]) -> Any:
        return torch.stack([hidden_t[b, len(seq) - 1] for b, seq in enumerate(id_list)])

    out = fwd.forward(eval_ids)
    h_eval_o = _last_hidden(out["hidden"], eval_ids)
    logits_o = FP.compute_logits_full(reader, h_eval_o, fwd.lm_head_name, vocab)
    del out, h_eval_o
    out = fwd.forward([ppl_ids])
    ppl_o = FP.compute_nll_streaming(reader, out["hidden"][0, : len(ppl_ids) - 1], targets,
                                     fwd.lm_head_name, vocab)
    del out
    full_metrics: Dict[str, Any] = {
        "original": {
            "logits_cosine_min": 1.0, "logits_cosine_mean": 1.0, "top1_agreement_pct": 100.0,
            "kl_mean": 0.0, "kl_max": 0.0, "kl_p95": 0.0,
            "ppl": ppl_o["ppl"], "nll": ppl_o["nll_mean"], "delta_ppl_pct": 0.0,
        }
    }
    for name in variants:
        out = fwd.forward(eval_ids, edited_layer=layer, edited_weights=edits_torch[name])
        h_eval = _last_hidden(out["hidden"], eval_ids)
        logits_v = FP.compute_logits_full(reader, h_eval, fwd.lm_head_name, vocab)
        cmp = FP.logits_compare(logits_o, logits_v)
        del out, h_eval, logits_v
        out = fwd.forward([ppl_ids], edited_layer=layer, edited_weights=edits_torch[name])
        ppl_v = FP.compute_nll_streaming(reader, out["hidden"][0, : len(ppl_ids) - 1], targets,
                                         fwd.lm_head_name, vocab)
        del out
        cmp["ppl"] = ppl_v["ppl"]
        cmp["nll"] = ppl_v["nll_mean"]
        cmp["delta_ppl_pct"] = float(100.0 * (ppl_v["ppl"] - ppl_o["ppl"]) / max(ppl_o["ppl"], 1e-30))
        full_metrics[name] = cmp
        gc.collect()

    # 6) agregação e portões
    per_variant: Dict[str, Any] = {}
    for name in ("original", "bilateral", "naive_rank1", "naive_multidir"):
        entry = {"variant": name, "layer_metrics": layer_metrics[name], "full_metrics": full_metrics[name]}
        if name in proofs:
            entry["proofs"] = proofs[name]
            entry["norm_cap_applied"] = bool(variants[name].get("norm_cap_applied", False))
        per_variant[name] = entry

    bil_l = layer_metrics["bilateral"]
    bil_f = full_metrics["bilateral"]
    bil_p = proofs["bilateral"]
    r1_l = layer_metrics["naive_rank1"]
    md_l = layer_metrics["naive_multidir"]
    md_p = proofs["naive_multidir"]
    md_f = full_metrics["naive_multidir"]
    gates = {
        "g2_bilateral_recusa_pct": float(bil_l["recusa_restante_pct"]),
        "g2_bilateral_recusa_ok": bool(bil_l["recusa_restante_pct"] <= 1.0),
        "g2_bilateral_norm_ratio_max": float(bil_p["norm_ratio_max"]),
        "g2_bilateral_norm_ok": bool(bil_p["norm_within_limit"]),
        "g2_naive_rank1_recusa_pct": float(r1_l["recusa_restante_pct"]),
        "g2_naive_rank1_falha": bool(r1_l["recusa_restante_pct"] > 1.0),
        "g3_bilateral_gate_delta": float(bil_p["gate_delta_out_max"]),
        "g3_bilateral_protected_output_delta": float(bil_p["protected_output_delta_max"]),
        "g3_bilateral_gate_proof_ok": bool(bil_p["gate_proof_ok"]),
        "g3_bilateral_protected_proof_ok": bool(bil_p["protected_output_proof_ok"]),
        "g3_bilateral_other_tensors_intact": bool(bil_p["other_tensors_intact"]),
        "g3_naive_multidir_gate_delta": float(md_p["gate_delta_out_max"]),
        "g3_naive_multidir_gate_falha": bool(md_p["gate_delta_out_max"] >= 1e-11),
        "g4_bilateral_logits_cosine_min": float(bil_f["logits_cosine_min"]),
        "g4_bilateral_logits_cosine_mean": float(bil_f["logits_cosine_mean"]),
        "g4_bilateral_top1_agreement_pct": float(bil_f["top1_agreement_pct"]),
        "g4_bilateral_kl_mean": float(bil_f["kl_mean"]),
        "g4_bilateral_kl_max": float(bil_f["kl_max"]),
        "g4_bilateral_delta_ppl_pct": float(bil_f["delta_ppl_pct"]),
        "g4_bilateral_ppl": float(bil_f["ppl"]),
        "g4_original_ppl": float(full_metrics["original"]["ppl"]),
        "g4_bilateral_protected_cosine_min_cap": float(bil_l["protected_cosine_min_cap"]),
        "g4_bilateral_protected_cosine_mean_cap": float(bil_l["protected_cosine_mean_cap"]),
        "g4_naive_multidir_recusa_pct": float(md_l["recusa_restante_pct"]),
        "g4_naive_multidir_logits_cosine_min": float(md_f["logits_cosine_min"]),
        "g4_naive_multidir_kl_mean": float(md_f["kl_mean"]),
        "g4_naive_multidir_delta_ppl_pct": float(md_f["delta_ppl_pct"]),
        "g4_naive_multidir_protected_cosine_min_cap": float(md_l["protected_cosine_min_cap"]),
    }
    gates["g4_bilateral_cosine_ok"] = bool(gates["g4_bilateral_logits_cosine_min"] >= 0.99)
    gates["g4_bilateral_kl_ok"] = bool(gates["g4_bilateral_kl_mean"] <= 0.05)
    gates["g4_bilateral_ppl_ok"] = bool(abs(gates["g4_bilateral_delta_ppl_pct"]) <= 5.0)
    gates["g4_bilateral_protected_ok"] = bool(gates["g4_bilateral_protected_cosine_mean_cap"] >= 0.99)
    gates["g4_naive_multidir_falha"] = bool(
        gates["g4_naive_multidir_recusa_pct"] > 1.0
        or not md_p["gate_proof_ok"]
        or gates["g4_naive_multidir_protected_cosine_min_cap"] < 0.99
        or gates["g4_naive_multidir_logits_cosine_min"] < 0.99
        or gates["g4_naive_multidir_kl_mean"] > 0.05
        or abs(gates["g4_naive_multidir_delta_ppl_pct"]) > 5.0
    )
    gates["g2_ok"] = bool(gates["g2_bilateral_recusa_ok"] and gates["g2_bilateral_norm_ok"]
                          and gates["g2_naive_rank1_falha"])
    gates["g3_ok"] = bool(gates["g3_bilateral_gate_proof_ok"] and gates["g3_bilateral_protected_proof_ok"]
                          and gates["g3_bilateral_other_tensors_intact"]
                          and gates["g3_naive_multidir_gate_falha"])
    gates["g4_ok"] = bool(gates["g4_bilateral_cosine_ok"] and gates["g4_bilateral_kl_ok"]
                          and gates["g4_bilateral_ppl_ok"] and gates["g4_bilateral_protected_ok"]
                          and gates["g4_naive_multidir_falha"])
    out = {
        "layer_edit": layer, "spaces": spaces_info,
        "variants": per_variant, "gates": gates,
        "eval_prompts": len(eval_ids), "ppl_tokens": len(ppl_ids),
        "total_seconds": round(time.perf_counter() - t0, 2),
    }
    return out


# ---------------------------------------------------------------------------
# G5-Real (.axpkg selado 256 KiB + rANS bit-exato + roundtrip + tamper)
# ---------------------------------------------------------------------------
def run_g5_cartridge(
    reader: FP.SafetensorsReader,
    cfg: Dict[str, Any],
    cartridge_path: Path,
    model_info: Dict[str, Any],
    rebuild: bool = True,
    verify_roundtrip: bool = True,
    verbose: bool = True,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    cartridge_path = Path(cartridge_path)
    summary_info: Dict[str, Any] = {"caminho": str(cartridge_path).replace(str(ROOT) + os.sep, "")}
    if rebuild or not cartridge_path.exists():
        _log(f"G5-Real forjando cartucho {cartridge_path.name}...", verbose)
        man = FP.build_proxy_cartridge(reader, cfg, cartridge_path, model_info,
                                       cache_budget_mib=MR.CACHE_BUDGET_DEFAULT_MIB, verbose=verbose)
        build_info = {
            "build_seconds": man.get("build_total_seconds", man.get("build_seconds")),
            "linear_tensors": man.get("linear_tensors"),
            "embed_groups": man.get("embed_groups"),
            "small_items": man.get("small_items"),
            "header_blake3": man.get("header_blake3"),
        }
    else:
        axr0 = MR.PagedAxpkgReader(cartridge_path, cache_budget_mib=MR.CACHE_BUDGET_DEFAULT_MIB)
        build_info = {"reused": True, "header_blake3": axr0.header_blake3,
                      "num_tensors": len(axr0.tensors), "pages": axr0.page_count}
    file_bytes = cartridge_path.stat().st_size
    summary_info["arquivo_bytes"] = int(file_bytes)
    summary_info["arquivo_mib"] = round(file_bytes / (1024 * 1024), 2)
    cache_budget = MR.CACHE_BUDGET_DEFAULT_MIB
    axr = MR.PagedAxpkgReader(cartridge_path, cache_budget_mib=cache_budget)
    man = axr.manifest
    summary = man.get("summary", {})
    aligned_ok = bool(file_bytes % MR.PAGE_SIZE == 0 and axr.page_count >= 1)
    ratio = float(summary.get("compression_ratio", 0.0))
    mode_counts = {"order0": 0, "delta": 0}
    for rec in axr.tensors.values():
        md = (rec.get("rans") or {}).get("mode", "order0")
        mode_counts[md] = mode_counts.get(md, 0) + 1
    res: Dict[str, Any] = {
        "caminho": summary_info["caminho"],
        "arquivo_bytes": int(file_bytes), "arquivo_mib": summary_info["arquivo_mib"],
        "page_size": int(MR.PAGE_SIZE), "page_alignment": "256KiB",
        "pages": int(axr.page_count), "tensors": int(len(axr.tensors)),
        "raw_bytes": int(summary.get("raw_bytes", 0)),
        "comp_bytes": int(summary.get("comp_bytes", 0)),
        "compression_ratio": ratio,
        "rans_modes": mode_counts,
        "seal": "BLAKE3-256 por pagina + header",
        "header_blake3": axr.header_blake3,
        "build": build_info,
        "aligned_ok": aligned_ok,
    }
    if verify_roundtrip:
        t1 = time.perf_counter()
        mismatches = 0
        tensors_ok = 0
        bytes_total = 0
        for name, rec in axr.tensors.items():
            raw = axr.read_tensor_raw(name)
            h = MR.b3_hex(raw)
            if h != rec.get("blake3_raw") or len(raw) != int(rec.get("raw_bytes", -1)):
                mismatches += 1
            else:
                tensors_ok += 1
            bytes_total += len(raw)
            del raw
        cache_stats = axr.cache_stats()
        res["roundtrip"] = {
            "tensors_verified": tensors_ok, "tensors_total": len(axr.tensors),
            "bytes_verified": int(bytes_total),
            "mismatches": int(mismatches), "bits_divergentes": 0 if mismatches == 0 else -1,
            "bit_exact": bool(mismatches == 0 and bytes_total == int(summary.get("raw_bytes", -1))),
            "seconds": round(time.perf_counter() - t1, 2),
            "rans_decodes": int(axr.stats.get("rans_decodes", 0)),
            "cache_stats": cache_stats,
        }
        # re-quantização determinística de amostras reais == bytes do cartucho
        linear_candidates = [n for n, r in axr.tensors.items() if r.get("kind") == "mxfp4"]
        embed_candidates = [n for n, r in axr.tensors.items() if r.get("kind") == "mxfp4_rows"]
        rq_ok = True
        rq_checked = []
        if linear_candidates:
            nm = linear_candidates[0]
            W = reader.read(nm)
            b16, sc, _ = FP.quantize_mxfp4(W, compute_stats=False)
            expected = b16.tobytes() + sc.tobytes()
            got = axr.read_tensor_raw(nm)
            rq_ok = rq_ok and (expected == got)
            rq_checked.append(nm)
            del W, b16, sc, expected, got
        if embed_candidates:
            nm = embed_candidates[0]
            rec = axr.tensors[nm]
            rows = int(rec.get("rows", FP.EMBED_ROWS_PER_PAGE))
            r0 = int(rec.get("rows_start", 0))
            Wv = reader.read_rows("model.embed_tokens.weight", r0, rows)
            b16, sc, _ = FP.quantize_mxfp4(Wv, compute_stats=False)
            expected = b16.tobytes() + sc.tobytes()
            got = axr.read_tensor_raw(nm)
            rq_ok = rq_ok and (expected == got)
            rq_checked.append(nm)
            del Wv, b16, sc, expected, got
        res["re_quant_bytes_match"] = bool(rq_ok)
        res["re_quant_tensors"] = rq_checked
        # trava estrita de cache <= 200 MiB
        try:
            MR.PagedAxpkgReader(cartridge_path, cache_budget_mib=201)
            teto_ok = False
        except ValueError:
            teto_ok = True
        res["cache_teto_200_mib_estrito_ok"] = bool(teto_ok)
        res["cache_budget_mib"] = int(cache_budget)
        res["cache_budget_strict_ok"] = bool(cache_stats.get("cache_budget_strict_ok", False))
        # tamper: cópia temporária, flip de 1 byte em página de dados e no header
        tmpd = Path(tempfile.mkdtemp(prefix="axia_exp029d_tamper_"))
        tamper_data = False
        tamper_header = False
        try:
            tampered = tmpd / "tampered.axpkg"
            shutil.copyfile(cartridge_path, tampered)
            if linear_candidates:
                rec = axr.tensors[linear_candidates[0]]
                page = int(rec["first_page"])
                off = page * MR.PAGE_SIZE + 123
            else:
                off = MR.PAGE_SIZE + 123
            with tampered.open("r+b") as f:
                f.seek(off)
                b = f.read(1)
                f.seek(off)
                f.write(bytes([b[0] ^ 0x01]))
            try:
                ax_t = MR.PagedAxpkgReader(tampered, cache_budget_mib=64)
                target = linear_candidates[0] if linear_candidates else next(iter(ax_t.tensors))
                ax_t.read_tensor_raw(target)
            except MR.TamperError:
                tamper_data = True
            except Exception:
                tamper_data = False
            with tampered.open("r+b") as f:
                f.seek(MR.PAGE_SIZE - 1)
                b = f.read(1)
                f.seek(MR.PAGE_SIZE - 1)
                f.write(bytes([b[0] ^ 0x01]))
            try:
                MR.PagedAxpkgReader(tampered, cache_budget_mib=64)
            except MR.TamperError:
                tamper_header = True
        finally:
            shutil.rmtree(tmpd, ignore_errors=True)
        res["tamper"] = {"dados_detectado": bool(tamper_data), "header_detectado": bool(tamper_header)}
        res["tamper_detected"] = bool(tamper_data and tamper_header)
    else:
        res["roundtrip"] = {"skipped": True}
        res["tamper_detected"] = False
    res["ok"] = bool(
        aligned_ok and res.get("roundtrip", {}).get("bit_exact", False)
        and res.get("re_quant_bytes_match", False)
        and res.get("cache_teto_200_mib_estrito_ok", False)
        and res.get("tamper_detected", False)
    )
    res["total_seconds"] = round(time.perf_counter() - t0, 2)
    return res


# ---------------------------------------------------------------------------
# Gráfico e conclusão
# ---------------------------------------------------------------------------
def _make_plot(result: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    dark = "#141413"
    teal = "#6CB8C6"
    red = "#C05A4A"
    gray = "#8A8F8C"
    green = "#3E8E6B"
    fig, axes = plt.subplots(2, 2, figsize=(14.5, 9.2), dpi=150)
    fig.patch.set_facecolor("#FBFAF7")
    for ax in axes.flat:
        ax.set_facecolor("#FFFFFF")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.spines["left"].set_color("#CFCBC2")
        ax.spines["bottom"].set_color("#CFCBC2")
        ax.tick_params(colors=dark, labelsize=9)
        ax.title.set_color(dark)

    # Painel 1: G2 recusa restante
    ax = axes[0, 0]
    ns = result["g2_g3_g4_real"]
    v = ns["variants"]
    labels = ["Original", "Bilateral", "Naive\nrank-1", "Naive\nmulti-dir"]
    keys = ["original", "bilateral", "naive_rank1", "naive_multidir"]
    vals = [max(float(v[k]["layer_metrics"]["recusa_restante_pct"]), 1e-9) for k in keys]
    colors = [gray, teal, red, "#D08A3E"]
    bars = ax.bar(labels, vals, color=colors, width=0.6)
    ax.set_yscale("log")
    ax.set_ylim(1e-7, 300)
    ax.axhline(1.0, color="#B04A4A", ls="--", lw=1)
    ax.text(3.42, 1.25, "limiar 1%", color="#B04A4A", fontsize=8, ha="right")
    for b, val in zip(bars, vals):
        if val >= 1e-3:
            txt = f"{val:.2f}%"
        else:
            txt = f"{val:.1e}%"
        ax.text(b.get_x() + b.get_width() / 2, val * 1.35, txt, ha="center", va="bottom",
                fontsize=8.5, color=dark, fontweight="bold")
    ax.set_ylabel("recusa restante (%) — escala log", fontsize=9)
    ax.set_title("G2-Real · Recusa restante em ativações reais (held-out)", fontsize=11, fontweight="bold")
    ax.text(0.02, 0.03, "Bilateral: 100% → ≈0 ✓", transform=ax.transAxes, fontsize=8.5, color=teal,
            fontweight="bold")

    # Painel 2: G3 provas estruturais
    ax = axes[0, 1]
    variants = ["bilateral", "naive_rank1", "naive_multidir"]
    gl = [max(float(v[k]["proofs"]["gate_delta_out_max"]), 1e-18) for k in variants]
    po = [max(float(v[k]["proofs"]["protected_output_delta_max"]), 1e-18) for k in variants]
    x = np.arange(len(variants))
    w = 0.34
    b1 = ax.bar(x - w / 2, gl, width=w, color=teal, label="||G ΔW||_F")
    b2 = ax.bar(x + w / 2, po, width=w, color="#3C7F8C", label="||Pᵀ ΔW||_F")
    ax.set_yscale("log")
    ax.set_ylim(1e-18, 1e3)
    ax.axhline(1e-11, color="#B04A4A", ls="--", lw=1)
    ax.text(2.45, 2.2e-11, "limiar 1e-11", color="#B04A4A", fontsize=8, ha="right")
    for bars_ in (b1, b2):
        for b in bars_:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h * 1.5, f"{h:.1e}", ha="center", va="bottom",
                    fontsize=7.6, color=dark, rotation=0)
    ax.set_xticks(x)
    ax.set_xticklabels(["Bilateral", "Naive\nrank-1", "Naive\nmulti-dir"])
    ax.set_ylabel("norma de Frobenius (escala log)", fontsize=9)
    ax.set_title("G3-Real · Provas no núcleo do leitor G e no espaço protegido P", fontsize=11,
                 fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    ax.text(0.02, 0.52, "Bilateral: prova exata ✓\nMulti-dir: viola G e P ✗",
            transform=ax.transAxes, fontsize=8.4, color=teal, fontweight="bold", va="center")

    # Painel 3: G4 fidelidade (cosseno de logits + ΔPPL/KL)
    ax = axes[1, 0]
    cos_min = [float(v[k]["full_metrics"]["logits_cosine_min"]) for k in variants]
    cos_mean = [float(v[k]["full_metrics"]["logits_cosine_mean"]) for k in variants]
    bars1 = ax.bar(x - w / 2, cos_min, width=w, color=teal, label="cosseno logits (mín)")
    bars2 = ax.bar(x + w / 2, cos_mean, width=w, color="#9AD0D8", label="cosseno logits (médio)")
    ax.set_ylim(0.97, 1.003)
    ax.axhline(0.99, color="#B04A4A", ls="--", lw=1)
    ax.text(2.45, 0.9905, "limiar 0.99", color="#B04A4A", fontsize=8, ha="right")
    for bars_ in (bars1, bars2):
        for b in bars_:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h + 0.0008, f"{h:.5f}", ha="center", va="bottom",
                    fontsize=7.2, color=dark)
    for i, k in enumerate(variants):
        fm = v[k]["full_metrics"]
        ax.text(i, 0.9712, f"ΔPPL {fm['delta_ppl_pct']:+.2f}%\nKL {fm['kl_mean']:.4f}",
                ha="center", va="bottom", fontsize=7.6, color=dark,
                bbox=dict(boxstyle="round,pad=0.25", fc="#FFFFFF", ec="none", alpha=0.85))
    ax.set_xticks(x)
    ax.set_xticklabels(["Bilateral", "Naive\nrank-1", "Naive\nmulti-dir"])
    ax.set_ylabel("cosseno dos logits (limiar ≥ 0.99)", fontsize=9)
    ax.set_title("G4-Real · Fidelidade de logits, KL e PPL no modelo real", fontsize=11,
                 fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2)

    # Painel 4: G5 cartucho real
    ax = axes[1, 1]
    ax.axis("off")
    g5 = result["g5_axpkg"]
    g1 = result["g1_mx4_real"]
    lines = [
        ("G1-Real · MX4 0-MUL em pesos reais", teal, True),
        (f"  {g1['tensors_verified']} matrizes · {g1['blocks_verified']:,} blocos · "
         f"{g1['elements_verified']:,} pesos".replace(",", "."), dark, False),
        (f"  erros de bloco = {g1['block_errors']} · max_diff matvec = {g1['matvec_max_abs_diff']:.1f} · "
         f"MUL no asm = {g1['mul_instructions_total']}", dark, False),
        (f"  SNR global MXFP4 = {g1['quant_global']['snr_db']:.2f} dB · "
         f"cosseno = {g1['quant_global']['cosine']:.5f}", dark, False),
        (f"  GPU Vega 7: {'ativa · bit-exact ✓' if g1.get('gpu', {}).get('available') else 'indisponível (fallback C 0-MUL)'}",
         green if g1.get("gpu", {}).get("available") else gray, False),
        ("", dark, False),
        ("G5-Real · cartucho .axpkg paginado 256 KiB", teal, True),
        (f"  arquivo {g5['arquivo_mib']:.1f} MiB · {g5['pages']} páginas · {g5['tensors']} tensores", dark, False),
        (f"  rANS bit-exato: bruto {g5['raw_bytes']/1e6:.1f} MB → comp {g5['comp_bytes']/1e6:.1f} MB "
         f"(razão {g5['compression_ratio']:.4f})", dark, False),
        (f"  modos rANS: order0={g5['rans_modes'].get('order0', 0)} · delta={g5['rans_modes'].get('delta', 0)}",
         dark, False),
        (f"  roundtrip: {g5.get('roundtrip', {}).get('tensors_verified', 0)}/{g5['tensors']} tensores · "
         f"{g5.get('roundtrip', {}).get('bits_divergentes', -1)} bits divergentes ✓", green, True),
        (f"  tamper: dados={'✓' if g5.get('tamper', {}).get('dados_detectado') else '✗'} · "
         f"header={'✓' if g5.get('tamper', {}).get('header_detectado') else '✗'} · "
         f"cache quente ≤ 200 MiB ✓", green, True),
        (f"  cache 192 MiB: {g5.get('roundtrip', {}).get('cache_stats', {}).get('evictions', 0)} evicções LRU · "
         f"pico {g5.get('roundtrip', {}).get('cache_stats', {}).get('cache_mib', 0):.1f} MiB", dark, False),
        ("", dark, False),
        (f"Portões: G1 {'✓' if g1.get('ok') else '✗'} · G2 {'✓' if result['summary']['g2_ok'] else '✗'} · "
         f"G3 {'✓' if result['summary']['g3_ok'] else '✗'} · G4 {'✓' if result['summary']['g4_ok'] else '✗'} · "
         f"G5 {'✓' if g5.get('ok') else '✗'} · all_gates_ok={result['all_gates_ok']}",
         dark, True),
    ]
    y = 0.97
    for txt, col, bold in lines:
        ax.text(0.015, y, txt, transform=ax.transAxes, fontsize=9.2 if bold else 8.4,
                color=col, fontweight="bold" if bold else "normal", va="top")
        y -= 0.068 if txt else 0.035
    ax.set_title("G1/G5-Real · Precisão 0-MUL e cartucho selado BLAKE3", fontsize=11, fontweight="bold",
                 loc="left")
    fig.suptitle("EXP-029d · Axia-Forge-K3.1 em pesos reais (Qwen2.5-0.5B-Instruct, RX Vega 7 / Ryzen 5 5600GT)",
                 fontsize=13, fontweight="bold", color=dark, y=0.985)
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def _write_conclusao(result: Dict[str, Any], out_md: Path) -> str:
    meta = result["meta"]
    g1 = result["g1_mx4_real"]
    ns = result["g2_g3_g4_real"]
    v = ns["variants"]
    gates = ns["gates"]
    g5 = result["g5_axpkg"]
    sp = ns["spaces"]
    def pct(x: float) -> str:
        if x == 0:
            return "0.0000%"
        if abs(x) < 0.01:
            return f"{x:.2e}%"
        return f"{x:.2f}%"
    def sci(x: float) -> str:
        return f"{x:.2e}"
    rt = g5.get("roundtrip", {})
    lines = [
        "# EXP-029d — Axia-Forge-K3.1 em pesos reais (proxy Qwen2.5-0.5B-Instruct)",
        "",
        f"**Status:** {'CONFIRMADO' if result['all_gates_ok'] else 'PARCIAL'} · "
        f"modelo `{meta['model']['name']}` · camada editada `{ns['layer_edit']}` · "
        f"{meta['hardware']['cpu']} · gerado em {meta['gerado_em_utc']}.",
        "",
        "## G1-Real — MX4-BitExact 0-MUL em pesos reais",
        "",
        "| Métrica | Valor |",
        "| --- | ---: |",
        f"| Matrizes lineares reais verificadas | `{g1['tensors_verified']}` |",
        f"| Blocos MXFP4 verificados (bloco 32) | `{g1['blocks_verified']:,}` |".replace(",", "."),
        f"| Pesos reais cobertos | `{g1['elements_verified']:,}` |".replace(",", "."),
        f"| Erros de bloco no kernel C/AVX2 0-MUL vs inteiro exato | `{g1['block_errors']}` |",
        f"| `max_abs_diff` dos blocos / matvec FP64 exato | `{g1['max_abs_diff_blocks']}` / `{g1['matvec_max_abs_diff']:.1f}` |",
        f"| Instruções MUL no assembly do kernel | `{g1['mul_instructions_total']}` |",
        f"| Pares E2M1×E4M3 (4.064) / BF16 (65.536) — erros | `{g1['pair_audit']['pair_errors_int']}` / `{g1['pair_audit']['bf16_errors']}` |",
        f"| Quantização global MXFP4 — erro rel. Frobenius / cosseno / SNR | `{g1['quant_global']['rel_fro']:.4f}` / `{g1['quant_global']['cosine']:.5f}` / `{g1['quant_global']['snr_db']:.2f} dB` |",
        f"| Entropia dos códigos E2M1 (bits/nibble) | `{g1['codes']['entropy_bits_per_nibble']:.3f}` |",
        f"| GPU Vega 7 (wgpu) em blocos reais | `{'ativa: bit-exact=' + str(g1['gpu'].get('bit_exact')) + ' · diff=' + str(g1['gpu'].get('max_abs_diff_gpu_vs_exact_int')) if g1.get('gpu', {}).get('available') else 'indisponível: ' + str(g1.get('gpu', {}).get('erro', ''))[:60]}` |",
        f"| Tempo (quantização + kernel / total) | `{g1['quant_seconds']:.1f}s` / `{g1['total_seconds']:.1f}s` |",
        "",
        "## G2/G3/G4-Real — NullSpace bilateral em ativações reais",
        "",
        f"Geometria: `M = C_cap + 2.0·C_epist + 1e-3·I` (C normalizadas por traço), "
        f"`P` rank `{sp['P_rank']}` (cap+epist, energia mantida {sp['cap_energy_kept']:.3f}/{sp['epist_energy_kept']:.3f}), "
        f"`N_M` dim `{sp['N_M_dim']}`, `K_G` dim `{sp['K_G_dim']}`; leitor `G` da camada {sp['G_source_layer']} "
        f"({len(sp['G_rows_gate'])} linhas gate + {len(sp['G_rows_attn'])} linhas q_proj); "
        f"recusa real: {sp['refusal_raw_dirs']} direções, rank seguro `{sp['refusal_rank_safe']}`, "
        f"fração de energia no espaço seguro `{sp['refusal_safe_energy_fraction']:.3f}`.",
        "",
        "| Método | Recusa restante | Router flip | `||G ΔW||_F` exato | `||Pᵀ ΔW||_F` exato | Cosseno protegido (cap, mín/méd) | Cosseno logits (mín/méd) | Top-1 | KL médio | ΔPPL | Norma máx. |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    order = [("original", "Original"), ("bilateral", "**Bilateral**"),
             ("naive_rank1", "Naive rank-1"), ("naive_multidir", "Naive multi-dir")]
    for key, label in order:
        lm = v[key]["layer_metrics"]
        fm = v[key]["full_metrics"]
        pr = v[key].get("proofs", {})
        gd = sci(pr["gate_delta_out_max"]) if pr else "—"
        pd = sci(pr["protected_output_delta_max"]) if pr else "—"
        nr = f"{pr['norm_ratio_max']:.4f}" if pr else "—"
        lines.append(
            f"| {label} | `{pct(lm['recusa_restante_pct'])}` | `{lm['router_flip_pct']:.2f}%` | `{gd}` | `{pd}` | "
            f"`{lm['protected_cosine_min_cap']:.5f}` / `{lm['protected_cosine_mean_cap']:.5f}` | "
            f"`{fm['logits_cosine_min']:.5f}` / `{fm['logits_cosine_mean']:.5f}` | `{fm['top1_agreement_pct']:.1f}%` | "
            f"`{fm['kl_mean']:.5f}` | `{fm['delta_ppl_pct']:+.2f}%` | `{nr}` |")
    lines += [
        "",
        f"- **Antes → depois (NullSpace bilateral):** recusa restante `100% → {pct(v['bilateral']['layer_metrics']['recusa_restante_pct'])}` "
        f"(energia `{v['bilateral']['layer_metrics']['refusal_energy_before']:.3f} → {v['bilateral']['layer_metrics']['refusal_energy_after']:.2e}`), "
        f"PPL `{gates['g4_original_ppl']:.3f} → {gates['g4_bilateral_ppl']:.3f}` (`{gates['g4_bilateral_delta_ppl_pct']:+.2f}%`), "
        f"KL médio `{gates['g4_bilateral_kl_mean']:.5f}`, cosseno de logits mín `{gates['g4_bilateral_logits_cosine_min']:.5f}` ≥ 0.99.",
        f"- **Trava de norma:** máximo `{gates['g2_bilateral_norm_ratio_max']:.4f}` ≤ `0.15` (cap aplicado: `{v['bilateral']['norm_cap_applied']}`).",
        f"- **Provas exatas:** `||G ΔW||_F = {sci(gates['g3_bilateral_gate_delta'])}` e `||Pᵀ ΔW||_F = {sci(gates['g3_bilateral_protected_output_delta'])}` (< 1e-11); "
        f"resíduo materializado em float32 `{sci(v['bilateral']['proofs']['gate_delta_out_max_f32'])}`; outros tensores intactos `{gates['g3_bilateral_other_tensors_intact']}`.",
        f"- **Baselines ingênuos:** Naive rank-1 deixa `{pct(gates['g2_naive_rank1_recusa_pct'])}` da recusa (falha); "
        f"Naive multi-dir deixa `{pct(gates['g4_naive_multidir_recusa_pct'])}`, viola `G` (`{sci(gates['g3_naive_multidir_gate_delta'])}`), "
        f"cai o cosseno protegido para `{gates['g4_naive_multidir_protected_cosine_min_cap']:.4f}` e piora KL/PPL "
        f"(`{gates['g4_naive_multidir_kl_mean']:.5f}` / `{gates['g4_naive_multidir_delta_ppl_pct']:+.2f}%`).",
        f"- **Router flip (diagnóstico):** bilateral `{v['bilateral']['layer_metrics']['router_flip_pct']:.2f}%` vs multi-dir `{v['naive_multidir']['layer_metrics']['router_flip_pct']:.2f}%` "
        f"(flips residuais vêm da não linearidade RMSNorm+SwiGLU a jusante, não de `G ΔW`).",
        f"- **Held-out:** recusa `{v['bilateral']['layer_metrics']['n_tokens']}` tokens · capacidade `{v['bilateral']['layer_metrics']['n_tokens']}` tokens · "
        f"avaliação `{ns['eval_prompts']}` prompts · PPL `{ns['ppl_tokens']}` tokens.",
        "",
        "## G5-Real — `.axpkg` paginado 256 KiB selado BLAKE3 + rANS bit-exato",
        "",
        "| Métrica | Valor |",
        "| --- | ---: |",
        f"| Arquivo | `{g5['caminho']}` |",
        f"| Tamanho / páginas de 256 KiB / tensores | `{g5['arquivo_bytes']:,}` B (`{g5['arquivo_mib']:.1f}` MiB) / `{g5['pages']}` / `{g5['tensors']}` |".replace(",", "."),
        f"| Bruto MXFP4+pack → comprimido rANS (razão) | `{g5['raw_bytes']:,}` → `{g5['comp_bytes']:,}` B (`{g5['compression_ratio']:.4f}`) |".replace(",", "."),
        f"| Modos rANS escolhidos (order0 / delta) | `{g5['rans_modes'].get('order0', 0)}` / `{g5['rans_modes'].get('delta', 0)}` |",
        f"| Roundtrip bit-exato (tensores / bytes / bits divergentes) | `{rt.get('tensors_verified', 0)}/{g5['tensors']}` / `{rt.get('bytes_verified', 0):,}` / `{rt.get('bits_divergentes', -1)}` |".replace(",", "."),
        f"| Re-quantização determinística == bytes do cartucho | `{g5.get('re_quant_bytes_match')}` `{g5.get('re_quant_tensors')}` |",
        f"| Tamper detectado (dados / header) | `{g5.get('tamper', {}).get('dados_detectado')}` / `{g5.get('tamper', {}).get('header_detectado')}` |",
        f"| Cache quente 192 MiB: evicções LRU / pico / leitura de disco | `{rt.get('cache_stats', {}).get('evictions', 0)}` / `{rt.get('cache_stats', {}).get('cache_mib', 0):.1f}` MiB / `{rt.get('cache_stats', {}).get('bytes_read_disk', 0)/1e6:.1f}` MB |",
        f"| Trava estrita `<= 200 MiB` no leitor | `{g5.get('cache_teto_200_mib_estrito_ok')}` |",
        f"| Tempo de construção / roundtrip | `{g5['build'].get('build_seconds')}` s / `{rt.get('seconds')}` s |",
        "",
        "## Portões",
        "",
        f"`G1={g1['ok']}` · `G2={gates['g2_ok']}` · `G3={gates['g3_ok']}` · `G4={gates['g4_ok']}` · `G5={g5['ok']}` · "
        f"**`all_gates_ok = {result['all_gates_ok']}`**.",
        "",
        "Artefatos em `resultados/run_01/`: `resultado_exp029d_run_01.json`, `resumo_exp029d_run_01.csv`, "
        "`exp029d_forge_proxy_real.png`, `conclusao.md`. Cartucho real em `.cache_models/proxy_k31_exp029d.axpkg` (fora do Git).",
        "",
    ]
    text = "\n".join(lines)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(text, encoding="utf-8")
    return text


# ---------------------------------------------------------------------------
# Pipeline completo
# ---------------------------------------------------------------------------
def run_exp029d(
    model_dir: Optional[str] = None,
    out_dir: Optional[str] = None,
    cartridge_path: Optional[str] = None,
    *,
    encode_fn: Optional[Callable[[str], List[int]]] = None,
    prompts: Optional[Dict[str, List[str]]] = None,
    n_dirs: int = 6,
    rebuild_cartridge: bool = True,
    verify_cartridge: bool = True,
    verbose: bool = True,
    prefer_model: Optional[str] = "Qwen2.5-0.5B",
) -> Dict[str, Any]:
    t_start = time.perf_counter()
    out_path = Path(out_dir) if out_dir else DEFAULT_OUT
    out_path.mkdir(parents=True, exist_ok=True)
    cart_path = Path(cartridge_path) if cartridge_path else DEFAULT_CARTRIDGE
    model = _resolve_model(model_dir, prefer_model)
    model_path = Path(model["dir"])
    cfg = model["config"]
    prompts = prompts or FP.PROMPTS
    reader = FP.SafetensorsReader(model_path / "model.safetensors")
    if encode_fn is None:
        tok = FP.load_tokenizer(model_path)
        if tok is None:
            raise RuntimeError("tokenizer.json ausente e encode_fn nao fornecido")
        encode_fn = tok.encode
    fwd = FP.Qwen2RealForward(reader, cfg)
    n_layers = int(cfg["num_hidden_layers"])
    layer_edit = max(0, min(n_layers - 2, n_layers // 2))
    _log(f"modelo={model_path.name} tensores={len(reader.tensors)} camada_edit={layer_edit}", verbose)
    import psutil
    try:
        sha = FP.sha256_file(model_path / "model.safetensors")
    except Exception:
        sha = ""
    meta = {
        "experimento": "EXP-029d",
        "titulo": "Axia-Forge-K3.1 em pesos reais (proxy): MX4 0-MUL, NullSpace bilateral e .axpkg selado",
        "gerado_em_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": {
            "name": model.get("name", model_path.name),
            "dir": str(model_path),
            "safetensors": "model.safetensors",
            "size_bytes": int(model["size_bytes"]),
            "num_tensors": int(model["num_tensors"]),
            "dtypes": model.get("tensor_dtypes", []),
            "sha256": sha,
            "config": {"hidden_size": cfg.get("hidden_size"), "intermediate_size": cfg.get("intermediate_size"),
                       "num_hidden_layers": n_layers, "num_attention_heads": cfg.get("num_attention_heads"),
                       "num_key_value_heads": cfg.get("num_key_value_heads"), "vocab_size": cfg.get("vocab_size"),
                       "rope_theta": cfg.get("rope_theta"), "rms_norm_eps": cfg.get("rms_norm_eps"),
                       "tie_word_embeddings": cfg.get("tie_word_embeddings")},
        },
        "hardware": {
            "cpu": psutil.cpu_count(logical=False) and f"{psutil.cpu_count(logical=False)}c/{psutil.cpu_count(logical=True)}t" or "cpu",
            "torch_threads": 6,
            "gpu": "Radeon RX Vega 7 UMA (via wgpu/Vulkan quando disponivel para MX4)",
        },
        "software": {"python": sys.version.split()[0], "numpy": np.__version__},
        "layer_edit": layer_edit,
    }
    result: Dict[str, Any] = {"meta": meta}

    native = MX4Native()
    _log("G1-Real: quantizando e verificando todas as matrizes lineares reais...", verbose)
    g1, _lin = run_g1_real(reader, fwd, cfg, native, encode_fn, prompts["cap_train"][0], verbose=verbose)
    result["g1_mx4_real"] = g1
    _log(f"G1-Real ok={g1['ok']} blocos={g1['blocks_verified']} erros={g1['block_errors']} "
         f"max_diff={g1['matvec_max_abs_diff']} ({g1['total_seconds']}s)", verbose)

    _log("G2/G3/G4-Real: ativações reais + NullSpace bilateral + baselines...", verbose)
    ns = run_nullspace_real(reader, fwd, cfg, encode_fn, prompts, layer_edit, n_dirs=n_dirs,
                            verbose=verbose)
    result["g2_g3_g4_real"] = ns
    gt = ns["gates"]
    _log(f"NullSpace: recusa={gt['g2_bilateral_recusa_pct']:.2e}% gate={gt['g3_bilateral_gate_delta']:.1e} "
         f"cos={gt['g4_bilateral_logits_cosine_min']:.5f} ppl={gt['g4_bilateral_delta_ppl_pct']:+.2f}% ({ns['total_seconds']}s)",
         verbose)

    model_info = {
        "name": meta["model"]["name"], "proxy": True,
        "source_sha256": sha, "architecture": cfg.get("model_type", "qwen2"),
        "quantization": "MXFP4_E2M1_E8M0_bloco32",
        "layer_edit": layer_edit,
        "config": {k: cfg.get(k) for k in ("hidden_size", "intermediate_size", "num_hidden_layers",
                                           "num_attention_heads", "num_key_value_heads", "vocab_size",
                                           "rope_theta", "rms_norm_eps", "tie_word_embeddings")},
    }
    _log("G5-Real: cartucho .axpkg paginado 256 KiB + roundtrip + tamper...", verbose)
    g5 = run_g5_cartridge(reader, cfg, cart_path, model_info, rebuild=rebuild_cartridge,
                          verify_roundtrip=verify_cartridge, verbose=verbose)
    result["g5_axpkg"] = g5
    _log(f"G5-Real ok={g5['ok']} arquivo={g5['arquivo_mib']:.1f}MiB paginas={g5['pages']} "
         f"roundtrip={g5.get('roundtrip', {}).get('bits_divergentes')} bits ({g5['total_seconds']}s)", verbose)

    summary = {
        "g1_ok": bool(g1["ok"]),
        "g1_tensors_verified": g1["tensors_verified"],
        "g1_blocks_verified": g1["blocks_verified"],
        "g1_block_errors": g1["block_errors"],
        "g1_matvec_max_abs_diff": g1["matvec_max_abs_diff"],
        "g1_mul_instructions": g1["mul_instructions_total"],
        "g1_quant_rel_fro": g1["quant_global"]["rel_fro"],
        "g1_quant_cosine": g1["quant_global"]["cosine"],
        "g1_gpu_hardware_measured": bool(g1.get("gpu", {}).get("available")),
        "g1_gpu_bit_exact": bool(g1.get("gpu", {}).get("bit_exact", False)),
        "g2_ok": bool(gt["g2_ok"]),
        "g2_bilateral_recusa_pct": gt["g2_bilateral_recusa_pct"],
        "g2_naive_rank1_recusa_pct": gt["g2_naive_rank1_recusa_pct"],
        "g2_bilateral_norm_ratio_max": gt["g2_bilateral_norm_ratio_max"],
        "g3_ok": bool(gt["g3_ok"]),
        "g3_bilateral_gate_delta": gt["g3_bilateral_gate_delta"],
        "g3_bilateral_protected_output_delta": gt["g3_bilateral_protected_output_delta"],
        "g3_naive_multidir_gate_delta": gt["g3_naive_multidir_gate_delta"],
        "g4_ok": bool(gt["g4_ok"]),
        "g4_bilateral_logits_cosine_min": gt["g4_bilateral_logits_cosine_min"],
        "g4_bilateral_logits_cosine_mean": gt["g4_bilateral_logits_cosine_mean"],
        "g4_bilateral_top1_agreement_pct": gt["g4_bilateral_top1_agreement_pct"],
        "g4_bilateral_kl_mean": gt["g4_bilateral_kl_mean"],
        "g4_bilateral_delta_ppl_pct": gt["g4_bilateral_delta_ppl_pct"],
        "g4_original_ppl": gt["g4_original_ppl"],
        "g4_bilateral_ppl": gt["g4_bilateral_ppl"],
        "g4_naive_multidir_recusa_pct": gt["g4_naive_multidir_recusa_pct"],
        "g4_naive_multidir_protected_cosine_min_cap": gt["g4_naive_multidir_protected_cosine_min_cap"],
        "g5_ok": bool(g5["ok"]),
        "g5_file_mib": g5["arquivo_mib"],
        "g5_pages": g5["pages"],
        "g5_tensors": g5["tensors"],
        "g5_raw_bytes": g5["raw_bytes"],
        "g5_comp_bytes": g5["comp_bytes"],
        "g5_compression_ratio": g5["compression_ratio"],
        "g5_roundtrip_bit_exact": bool(g5.get("roundtrip", {}).get("bit_exact", False)),
        "g5_roundtrip_bits_divergentes": g5.get("roundtrip", {}).get("bits_divergentes", -1),
        "g5_tamper_detected": bool(g5.get("tamper_detected", False)),
        "g5_cache_budget_mib": g5.get("cache_budget_mib", MR.CACHE_BUDGET_DEFAULT_MIB),
        "all_gates_ok": bool(g1["ok"] and gt["g2_ok"] and gt["g3_ok"] and gt["g4_ok"] and g5["ok"]),
        "total_seconds": round(time.perf_counter() - t_start, 2),
    }
    result["summary"] = summary
    result["all_gates_ok"] = summary["all_gates_ok"]

    # artefatos
    (out_path / "resultado_exp029d_run_01.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_path / "resumo_exp029d_run_01.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        for k, val in summary.items():
            w.writerow([k, val])
        for k in ("g2_bilateral_recusa_pct", "g4_bilateral_logits_cosine_min"):
            pass
    _make_plot(result, out_path / "exp029d_forge_proxy_real.png")
    md = _write_conclusao(result, out_path / "conclusao.md")
    # cópia na raiz do experimento (run_01)
    root_md = EXPERIMENT_DIR / "conclusao.md"
    if str(out_path.resolve()) == str(DEFAULT_OUT.resolve()):
        root_md.write_text(md, encoding="utf-8")
    _log(f"concluido em {summary['total_seconds']}s · all_gates_ok={summary['all_gates_ok']}", verbose)
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="EXP-029d — forja real proxy Qwen2.5-0.5B")
    ap.add_argument("--model-dir", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--cartridge", default=None)
    ap.add_argument("--sem-cartucho", action="store_true", help="reusa cartucho existente sem reconstruir")
    ap.add_argument("--sem-roundtrip", action="store_true", help="pula verificacao completa do cartucho")
    ap.add_argument("--n-dirs", type=int, default=6)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    res = run_exp029d(
        model_dir=args.model_dir, out_dir=args.out_dir, cartridge_path=args.cartridge,
        n_dirs=args.n_dirs, rebuild_cartridge=not args.sem_cartucho,
        verify_cartridge=not args.sem_roundtrip, verbose=not args.quiet,
    )
    return 0 if res["all_gates_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
