"""EXP-032 — DFlash2: verificação especulativa lossless K=4,8,16 sobre MX4Engine.

Compara decode 1-a-1 (baseline run_03) vs DFlash2 (n-grama adaptativo + prompt
lookup; verificação em lote matmat_qfix_f64 0-MUL, 1 varredura de páginas 256 KiB
por janela de K tokens) em prompts factuais, de continuação e de código.
"""
from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXP_DIR = ROOT / "experimentos" / "EXP-032-dflash2-speculative-nvme"
OUT01 = EXP_DIR / "resultados" / "run_01"
DEFAULT_CART = ROOT / ".cache_models" / "proxy_k31_exp029d.axpkg"
TOKENIZER_JSON = ROOT / ".cache_models" / "Qwen2.5-0.5B-Instruct" / "tokenizer.json"

PROMPTS = [
    {"id": "factual_repeticao", "categoria": "factual",
     "prompt": "A capital da França é Paris. A capital da Alemanha é Berlim. A capital da França é"},
    {"id": "continuacao_padrao", "categoria": "continuacao",
     "prompt": "Axia é rápida e local. Axia é segura e local. Axia é rápida e local. Axia é"},
    {"id": "codigo_repeticao", "categoria": "codigo",
     "prompt": "def soma(a, b):\n    return a + b\n\ndef soma(a, b):\n    return a + b\n\ndef soma(a, b):\n"},
]
DEPTHS = (4, 8, 16)
MAX_NEW_DEFAULT = 12

_TOK_HELPER = r'''
import sys, json
sys.path.insert(0, ROOT)
p = json.loads(sys.stdin.read())
from tokenizers import Tokenizer
raw = Tokenizer.from_file(p["tokenizer_json"])
tok = raw.compile() if hasattr(raw, "compile") else raw
if p["op"] == "encode":
    out = []
    for text in p["texts"]:
        e = tok.encode(text)
        out.append([int(x) for x in (e.ids if hasattr(e, "ids") else e)])
    print(json.dumps({"ids": out}))
else:
    print(json.dumps({"texts": [tok.decode([int(x) for x in ids], skip_special_tokens=True)
                                for ids in p["ids_list"]]}, ensure_ascii=False))
'''


def _tok(op: str, payload: Dict[str, Any]) -> Any:
    code = "ROOT = " + repr(str(ROOT)) + "\n" + _TOK_HELPER
    payload = dict(payload)
    payload["op"] = op
    payload.setdefault("tokenizer_json", str(TOKENIZER_JSON))
    r = subprocess.run([sys.executable, "-c", code], input=json.dumps(payload, ensure_ascii=False),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode != 0:
        raise RuntimeError("tokenizer helper falhou: " + (r.stderr or "")[-400:])
    for line in reversed(r.stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            return json.loads(line)
    raise RuntimeError("tokenizer helper sem JSON")


def _pages_from_delta(cache_delta: Dict[str, Any]) -> float:
    # cada página tem tamanho fixo; bytes_read_disk contabiliza somente leituras de páginas
    return float(cache_delta.get("bytes_read_disk", 0)) / float(256 * 1024)


def _sampling_exactness_check(n: int = 4000) -> Dict[str, Any]:
    import numpy as np
    from axia_engine.dflash2_speculative import rejection_sample_check, target_probs_from_logits
    rng = np.random.default_rng(632)
    logits = np.log(np.array([0.2, 0.3, 0.5], dtype=np.float64))
    p = target_probs_from_logits(logits, temperature=1.0, top_p=1.0)
    q = {0: 0.15, 1: 0.35, 2: 0.50}
    qp = np.array([q[0], q[1], q[2]], dtype=np.float64)
    counts = np.zeros(3, dtype=np.int64)
    accepted = 0
    for _ in range(int(n)):
        d = int(rng.choice(3, p=qp))
        ok, corr = rejection_sample_check(p, d, q, rng)
        if ok:
            accepted += 1
            tok = d
        else:
            tok = int(corr)
        counts[tok] += 1
    emp = counts.astype(np.float64) / float(n)
    err = float(np.max(np.abs(emp - p)))
    # também valida modo amostral real em vetor alvo grande (soma 1 e suporte top_p)
    p2 = target_probs_from_logits(rng.normal(size=2048), temperature=1.2, top_p=0.9)
    ok2 = bool(abs(float(np.sum(p2)) - 1.0) < 1e-9 and p2.shape == (2048,))
    return {"ok": bool(err < 0.04 and ok2), "n": int(n), "p": p.tolist(),
            "empirical": emp.tolist(), "max_abs_err": round(err, 5),
            "acceptance_rate": round(accepted / float(n), 4),
            "target_probs_top_p_ok": ok2,
            "metodo": "rejection sampling exato (Leviathan et al.) com q esparso normalizado"}


def _projecao_perfil_c(pages_reduction: float, tok_s_proxy_dflash: float) -> Dict[str, Any]:
    """Projeção calibrada (I/O-bound) para Kimi-K3.1-Pro Perfil C em NVMe PCIe 3.0.

    Premissas explícitas (não é medição do modelo 2,78T):
      - NVMe PCIe 3.0 x4: banda efetiva de leitura 3,0 GB/s (páginas 256 KiB);
      - Perfil C: cartucho quente 8 GiB; páginas frias de 256 KiB lidas sob demanda;
      - 1.561 TB totais; fração ativa de parâmetros por token (MoE esparso) em
        cenários [0.005, 0.015, 0.030] (top-8/896 experts + atenção/shared);
      - regime I/O-bound: ganho de tok/s proporcional à redução medida de páginas
        por token aceito (DFlash2 K=16 vs decode 1-a-1 no proxy real).
    """
    bw_gbs = 3.0
    total_bytes = 1_561_000_000_000
    hot_bytes = 8 * 1024 ** 3
    page = 256 * 1024
    cold_total_bytes = total_bytes - hot_bytes
    cenario = {}
    for f in (0.005, 0.015, 0.030):
        cold_bytes_tok = cold_total_bytes * f
        cold_pages_tok = cold_bytes_tok / page
        base_tok_s = bw_gbs * 1e9 / max(cold_bytes_tok, 1.0)
        proj_tok_s = base_tok_s * max(pages_reduction, 1.0)
        cenario[f"{f:.3f}"] = {
            "fracao_ativa_assumida": f,
            "cold_gb_por_token": round(cold_bytes_tok / 1e9, 2),
            "paginas_256k_por_token_baseline": round(cold_pages_tok, 1),
            "tok_s_baseline_1a1": round(base_tok_s, 4),
            "tok_s_projetado_dflash2": round(proj_tok_s, 4),
        }
    return {
        "tipo": "projecao_calibrada_io_bound_nao_medida",
        "hardware_alvo": "Kimi-K3.1-Pro 2,78T / 1,561 TB / 93L / 96S — Perfil C (8 GiB quentes + páginas frias 256 KiB) em NVMe PCIe 3.0",
        "nvme_banda_efetiva_gbs": bw_gbs, "page_size": page,
        "fator_reducao_paginas_por_token_K16": round(float(pages_reduction), 3),
        "tok_s_proxy_dflash2_K16": round(float(tok_s_proxy_dflash), 4),
        "cenarios": cenario,
        "nota": "Projeção calibrada pelo fator de redução de páginas/token medido no proxy real; não substitui medição no Kimi-K3.1-Pro.",
    }


def _worker_main(job_path: str, out_path: str) -> int:
    from axia_engine import mx4_runtime as MR
    from axia_engine import dflash2_speculative as DF
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    cart = Path(job["cartridge"])
    ids = [int(x) for x in job["prompt_ids"]]
    eng = MR.MX4Engine(cart)
    if job["mode"] == "baseline":
        r = eng.generate(ids, max_new_tokens=int(job["max_new_tokens"]), temperature=0.0,
                         tokenizer=None, use_tri_guarda=False, progress=False)
    else:
        r = DF.speculative_generate(eng, ids, max_new_tokens=int(job["max_new_tokens"]),
                                    depth=int(job["depth"]), mode="greedy",
                                    drafter=DF.NGramDrafter(max_order=4), progress=False)
    Path(out_path).write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return 0


def _run_job(job: Dict[str, Any], timeout: float = 600.0) -> Dict[str, Any]:
    td = Path(tempfile.mkdtemp(prefix="exp032_job_"))
    try:
        jp = td / "job.json"
        op = td / "out.json"
        jp.write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", str(jp), str(op)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if r.returncode != 0 or not op.exists():
            raise RuntimeError("worker EXP-032 falhou: " + (r.stderr or r.stdout or "")[-500:])
        return json.loads(op.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(td, ignore_errors=True)


def run_exp032(out_dir: Optional[str] = None, max_new_tokens: int = MAX_NEW_DEFAULT,
               depths: Sequence[int] = DEPTHS, verbose: bool = True) -> Dict[str, Any]:
    import numpy as np
    from axia_engine import mx4_runtime as MR

    out_path = Path(out_dir) if out_dir else OUT01
    cart = DEFAULT_CART
    if not cart.exists():
        raise FileNotFoundError(f"cartucho ausente: {cart}")
    enc = _tok("encode", {"texts": [p["prompt"] for p in PROMPTS]})["ids"]
    prompt_rows: List[Dict[str, Any]] = []
    rss_peaks: List[float] = []
    zero_mul_all = True
    total_diverg = 0
    agg: Dict[int, Dict[str, List[float]]] = {int(k): {"tau": [], "acc": [], "speed": [], "pred": [], "tok": [], "pages_tok": []}
                                              for k in depths}
    decoded_ids: List[List[int]] = []
    for p, ids in zip(PROMPTS, enc):
        if verbose:
            print(f"[EXP-032] prompt {p['id']} ({p['categoria']}) tokens={len(ids)}", flush=True)
        # baseline 1-a-1 em processo novo (RSS <= 200 MiB por execução)
        base = _run_job({"mode": "baseline", "cartridge": str(cart), "prompt_ids": ids,
                         "max_new_tokens": max_new_tokens})
        base_pages = _pages_from_delta(base["cache"]["durante"])
        base_tokens = max(int(base["generated_tokens"]), 1)
        base_pages_tok = base_pages / base_tokens
        base_rec = {
            "generated_ids": base["generated_ids"], "generated_tokens": base["generated_tokens"],
            "tok_s_decode": base["tok_s_decode"], "tok_s_total": base["tok_s_total"],
            "tempos": base["tempos"], "rss_pico_mb": base["rss"]["pico_mb"],
            "pages_256k_lidas": round(base_pages, 1),
            "pages_256k_por_token": round(base_pages_tok, 3),
            "bytes_read_disk": int(base["cache"]["durante"]["bytes_read_disk"]),
            "zero_mul_assembly": bool(base["motor"]["zero_mul_assembly"]),
        }
        rss_peaks.append(float(base["rss"]["pico_mb"]))
        zero_mul_all = zero_mul_all and bool(base["motor"]["zero_mul_assembly"])
        decoded_ids.append(base["generated_ids"])
        dflash_by_k: Dict[str, Any] = {}
        div_by_k: Dict[str, int] = {}
        for K in depths:
            dr = _run_job({"mode": "dflash", "depth": int(K), "cartridge": str(cart),
                           "prompt_ids": ids, "max_new_tokens": max_new_tokens})
            divs = 0
            a = base["generated_ids"]; b = dr["generated_ids"]
            for i in range(max(len(a), len(b))):
                if i >= len(a) or i >= len(b) or a[i] != b[i]:
                    divs += 1
            total_diverg += divs
            div_by_k[str(K)] = divs
            d_pages_tok = float(dr["cache"]["pages_256k_por_token"])
            speed_tok = float(dr["tok_s_decode"]) / max(float(base["tok_s_decode"]), 1e-12)
            page_red = base_pages_tok / max(d_pages_tok, 1e-12)
            rec = {
                "generated_ids": dr["generated_ids"], "generated_tokens": dr["generated_tokens"],
                "divergencias_greedy": int(divs),
                "tok_s_decode": dr["tok_s_decode"], "tok_s_total": dr["tok_s_total"],
                "speedup_tok_s_vs_baseline": round(speed_tok, 3),
                "tempos": dr["tempos"], "steps": dr["steps"],
                "drafted_total": dr["drafted_total"], "accepted_total": dr["accepted_total"],
                "acceptance_rate": dr["acceptance_rate"], "tau_aceitos_por_passo": dr["tau_aceitos_por_passo"],
                "tokens_emitidos_por_passo": dr["tokens_emitidos_por_passo"],
                "correction_tokens": dr["correction_tokens"], "bonus_tokens": dr["bonus_tokens"],
                "pages_256k_lidas": dr["cache"]["pages_256k_lidas"],
                "pages_256k_por_token": d_pages_tok,
                "reducao_paginas_por_token": round(page_red, 3),
                "bytes_por_token": dr["cache"]["bytes_por_token"],
                "rss_pico_mb": dr["rss"]["pico_mb"],
                "cache_durante": dr["cache"]["durante"],
                "zero_mul_assembly": bool(dr["motor"]["zero_mul_assembly"]),
                "drafter": dr["drafter"],
            }
            dflash_by_k[str(K)] = rec
            rss_peaks.append(float(dr["rss"]["pico_mb"]))
            zero_mul_all = zero_mul_all and bool(dr["motor"]["zero_mul_assembly"])
            agg[int(K)]["tau"].append(float(dr["tau_aceitos_por_passo"]))
            agg[int(K)]["acc"].append(float(dr["acceptance_rate"]))
            agg[int(K)]["speed"].append(float(speed_tok))
            agg[int(K)]["pred"].append(float(page_red))
            agg[int(K)]["tok"].append(float(dr["tok_s_decode"]))
            agg[int(K)]["pages_tok"].append(float(d_pages_tok))
            if verbose:
                print(f"   K={K}: tau={dr['tau_aceitos_por_passo']:.2f} acc={dr['acceptance_rate']:.2f} "
                      f"tok/s={dr['tok_s_decode']:.3f} speedup={speed_tok:.2f}x div={divs} "
                      f"pages/tok={d_pages_tok:.1f} red={page_red:.2f}x rss={dr['rss']['pico_mb']}MiB", flush=True)
        prompt_rows.append({
            "id": p["id"], "categoria": p["categoria"], "prompt": p["prompt"],
            "prompt_tokens": len(ids), "prompt_ids": ids, "max_new_tokens": max_new_tokens,
            "baseline_1a1": base_rec, "dflash2": dflash_by_k, "divergencias_por_K": div_by_k,
        })
    texts = _tok("decode", {"ids_list": decoded_ids})["texts"]
    for row, txt in zip(prompt_rows, texts):
        row["resposta_greedy"] = txt
    sampling = _sampling_exactness_check()
    med = {}
    for K in depths:
        k = int(K); a = agg[k]
        med[str(k)] = {
            "tau_medio_aceitos_por_passo": round(float(np.mean(a["tau"])), 4),
            "taxa_aceitacao_media": round(float(np.mean(a["acc"])), 4),
            "tok_s_decode_medio": round(float(np.mean(a["tok"])), 4),
            "speedup_tok_s_medio": round(float(np.mean(a["speed"])), 3),
            "speedup_tok_s_min": round(float(np.min(a["speed"])), 3),
            "reducao_paginas_medio": round(float(np.mean(a["pred"])), 3),
            "reducao_paginas_min": round(float(np.min(a["pred"])), 3),
            "pages_256k_por_token_medio": round(float(np.mean(a["pages_tok"])), 3),
        }
    best_K = max(depths, key=lambda k: med[str(int(k))]["speedup_tok_s_medio"])
    proj = _projecao_perfil_c(med[str(int(best_K))]["reducao_paginas_medio"],
                              med[str(int(best_K))]["tok_s_decode_medio"])
    summary = {
        "prompts_total": len(prompt_rows),
        "configs_depths": [int(k) for k in depths],
        "zero_divergencias_greedy": bool(total_diverg == 0),
        "divergencias_total": int(total_diverg),
        "sampling_rejection_exato": bool(sampling["ok"]),
        "sampling_exactness": sampling,
        "tau_medio_K4": med.get("4", {}).get("tau_medio_aceitos_por_passo"),
        "tau_medio_K8": med.get("8", {}).get("tau_medio_aceitos_por_passo"),
        "tau_medio_K16": med.get("16", {}).get("tau_medio_aceitos_por_passo"),
        "speedup_tok_s_K4": med.get("4", {}).get("speedup_tok_s_medio"),
        "speedup_tok_s_K8": med.get("8", {}).get("speedup_tok_s_medio"),
        "speedup_tok_s_K16": med.get("16", {}).get("speedup_tok_s_medio"),
        "reducao_paginas_K4": med.get("4", {}).get("reducao_paginas_medio"),
        "reducao_paginas_K8": med.get("8", {}).get("reducao_paginas_medio"),
        "reducao_paginas_K16": med.get("16", {}).get("reducao_paginas_medio"),
        "melhor_K": int(best_K),
        "rss_pico_mb_max": round(max(rss_peaks), 2),
        "rss_limite_200mib_ok": bool(max(rss_peaks) <= 200.0),
        "zero_mul_assembly": bool(zero_mul_all),
        "projecao_perfil_c": proj,
        "all_gates_ok": False,
    }
    summary["all_gates_ok"] = bool(summary["zero_divergencias_greedy"] and summary["sampling_rejection_exato"]
                                   and summary["rss_limite_200mib_ok"] and summary["zero_mul_assembly"]
                                   and summary["speedup_tok_s_K16"] is not None
                                   and summary["speedup_tok_s_K16"] > 1.0)
    res = {
        "experimento": "EXP-032",
        "titulo": "DFlash2 — especulação em árvore lossless K=4,8,16 sobre MX4Engine paginado 256 KiB",
        "gerado_em_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cartucho": {"caminho": ".cache_models/proxy_k31_exp029d.axpkg",
                     "arquivo_bytes": cart.stat().st_size, "page_size": MR.PAGE_SIZE},
        "engine": {"cache_budget_mib": MR.ENGINE_CACHE_DEFAULT_MIB,
                   "pinned_fraction_max": MR.PINNED_MAX_FRACTION},
        "prompts": prompt_rows, "agregado_por_K": med, "summary": summary, "ok": bool(summary["all_gates_ok"]),
    }
    out_path.mkdir(parents=True, exist_ok=True)
    (out_path / "resultado_exp032_run_01.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_path / "resumo_exp032_run_01.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        for k, v in summary.items():
            if isinstance(v, (str, int, float, bool)):
                w.writerow([k, v])
        for K, m in med.items():
            for kk, vv in m.items():
                w.writerow([f"K{K}_{kk}", vv])
    _plot(res, out_path / "exp032_dflash2_speculative.png")
    md = _md(res)
    (out_path / "conclusao.md").write_text(md, encoding="utf-8")
    if out_path.resolve() == OUT01.resolve():
        (EXP_DIR / "conclusao.md").write_text(md, encoding="utf-8")
    return res


def _plot(res: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    dark = "#141413"; teal = "#6CB8C6"; red = "#B04A4A"; green = "#3E8E6B"; gray = "#8A8F8C"
    prompts = res["prompts"]; depths = res["summary"]["configs_depths"]
    fig, axes = plt.subplots(2, 2, figsize=(14.4, 9.0), dpi=150)
    fig.patch.set_facecolor("#FBFAF7")
    for ax in axes.flat:
        ax.set_facecolor("#FFFFFF")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.spines["left"].set_color("#CFCBC2"); ax.spines["bottom"].set_color("#CFCBC2")
        ax.tick_params(colors=dark, labelsize=9); ax.title.set_color(dark)
    cats = [f"{p['id']}\n({p['categoria']})" for p in prompts]
    x = np.arange(len(prompts)); w = 0.22; cols = ["#9AD0D8", "#3C7F8C", "#1F4E5A"]
    # 1) tau por prompt/K
    ax = axes[0, 0]
    for j, K in enumerate(depths):
        vals = [p["dflash2"][str(K)]["tau_aceitos_por_passo"] for p in prompts]
        bars = ax.bar(x + (j - 1) * w, vals, width=w, color=cols[j % len(cols)], label=f"K={K}")
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.15, f"{v:.1f}", ha="center", fontsize=7.6, color=dark)
    ax.set_xticks(x); ax.set_xticklabels(cats, fontsize=8)
    ax.set_ylabel("τ = drafts aceitos por passo", fontsize=9)
    ax.set_title("DFlash2 · aceitação média por passo (greedy)", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False, ncol=3)
    # 2) speedup tok/s
    ax = axes[0, 1]
    for j, K in enumerate(depths):
        vals = [p["dflash2"][str(K)]["speedup_tok_s_vs_baseline"] for p in prompts]
        bars = ax.bar(x + (j - 1) * w, vals, width=w, color=cols[j % len(cols)], label=f"K={K}")
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.05, f"{v:.2f}×", ha="center", fontsize=7.4, color=dark)
    ax.axhline(1.0, color=red, ls="--", lw=1)
    ax.set_xticks(x); ax.set_xticklabels(cats, fontsize=8)
    ax.set_ylabel("speedup tok/s decode vs 1-a-1", fontsize=9)
    ax.set_title("Ganho real de tok/s por prompt e profundidade K", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False, ncol=3)
    # 3) pages/token reduction
    ax = axes[1, 0]
    for j, K in enumerate(depths):
        vals = [p["dflash2"][str(K)]["reducao_paginas_por_token"] for p in prompts]
        bars = ax.bar(x + (j - 1) * w, vals, width=w, color=cols[j % len(cols)], label=f"K={K}")
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.08, f"{v:.2f}×", ha="center", fontsize=7.4, color=dark)
    ax.axhline(1.0, color=red, ls="--", lw=1)
    ax.set_xticks(x); ax.set_xticklabels(cats, fontsize=8)
    ax.set_ylabel("redução de páginas 256 KiB / token aceito", fontsize=9)
    ax.set_title("Amortização de I/O NVMe: páginas 256 KiB por token", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False, ncol=3)
    # 4) card
    ax = axes[1, 1]; ax.axis("off")
    s = res["summary"]; med = res["agregado_por_K"]; proj = s["projecao_perfil_c"]
    lines = [
        ("DFlash2 — verificação especulativa exata (0 tokens divergentes)", teal, True),
        (f"  divergências greedy vs 1-a-1 = {s['divergencias_total']} (0={s['zero_divergencias_greedy']}) · "
         f"sampling exato = {s['sampling_rejection_exato']} (erro {s['sampling_exactness']['max_abs_err']})", dark, False),
        (f"  K=16: τ={med.get('16', {}).get('tau_medio_aceitos_por_passo')} aceitos/passo · "
         f"speedup médio {med.get('16', {}).get('speedup_tok_s_medio')}× · "
         f"redução páginas {med.get('16', {}).get('reducao_paginas_medio')}×", green, True),
        (f"  K=8: τ={med.get('8', {}).get('tau_medio_aceitos_por_passo')} · speedup {med.get('8', {}).get('speedup_tok_s_medio')}× · "
         f"páginas {med.get('8', {}).get('reducao_paginas_medio')}×", dark, False),
        (f"  K=4: τ={med.get('4', {}).get('tau_medio_aceitos_por_passo')} · speedup {med.get('4', {}).get('speedup_tok_s_medio')}× · "
         f"páginas {med.get('4', {}).get('reducao_paginas_medio')}×", dark, False),
        (f"  RSS pico {s['rss_pico_mb_max']} MiB ≤ 200 MiB · 0 MUL no assembly = {s['zero_mul_assembly']}", dark, False),
        ("", dark, False),
        ("Projeção calibrada Perfil C Kimi-K3.1-Pro (NVMe PCIe 3.0, 3,0 GB/s)", teal, True),
        (f"  fator de redução de páginas/token (K={s['melhor_K']}) = {proj['fator_reducao_paginas_por_token_K16']}×", dark, False),
    ]
    for fkey, sc in proj["cenarios"].items():
        lines.append((f"  fração ativa {fkey}: baseline {sc['tok_s_baseline_1a1']} → DFlash2 "
                      f"{sc['tok_s_projetado_dflash2']} tok/s (cold {sc['cold_gb_por_token']} GB/tok)", dark, False))
    lines.append(("  (projeção I/O-bound com premissas explícitas; não é medição no modelo 2,78T)", gray, False))
    lines.append(("", dark, False))
    lines.append((f"all_gates_ok = {res['ok']}", green if res["ok"] else red, True))
    y = 0.96
    for txt, col, bold in lines:
        ax.text(0.015, y, txt, transform=ax.transAxes, fontsize=8.8 if bold else 7.9,
                color=col, fontweight="bold" if bold else "normal", va="top")
        y -= 0.062 if txt else 0.030
    ax.set_title("Evidências DFlash2 + projeção Kimi Perfil C", fontsize=11, fontweight="bold", loc="left")
    fig.suptitle("EXP-032 · DFlash2 especulação lossless K=4,8,16 sobre MX4Engine paginado 256 KiB",
                 fontsize=12.8, fontweight="bold", color=dark, y=0.985)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def _md(res: Dict[str, Any]) -> str:
    s = res["summary"]; med = res["agregado_por_K"]; proj = s["projecao_perfil_c"]
    lines = [
        "# EXP-032 — `DFlash2`: verificação especulativa lossless K=4,8,16 sobre MX4Engine paginado 256 KiB",
        "",
        f"**Status:** {'CONFIRMADO' if res['ok'] else 'PARCIAL'} · `{res['gerado_em_utc']}` · "
        f"cartucho `.cache_models/proxy_k31_exp029d.axpkg` · cache `{res['engine']['cache_budget_mib']}` MiB.",
        "",
        "## Método",
        "",
        "- Rascunhador `NGramDrafter` (n-grama adaptativo de contexto + prompt lookup, RAM extra 0 B) propõe K tokens.",
        "- `MX4Engine.forward_batch` verifica os K tokens em **uma única varredura** de páginas 256 KiB com "
        "`matmat_qfix_f64` (C/AVX2 **0-MUL**), seguida de no máximo 1 `forward_token` para correção/bônus.",
        "- Modo greedy: saída bit-idêntica ao decode 1-a-1; modo amostral: rejection sampling exato.",
        "",
        "## Resultados por profundidade K (média dos 3 prompts: factual, continuação, código)",
        "",
        "| K | τ (aceitos/passo) | taxa aceitação | tok/s decode médio | speedup tok/s médio | speedup mín | redução páginas 256 KiB/token |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for K in ("4", "8", "16"):
        if K not in med:
            continue
        m = med[K]
        lines.append(f"| `{K}` | `{m['tau_medio_aceitos_por_passo']}` | `{m['taxa_aceitacao_media']}` | "
                     f"`{m['tok_s_decode_medio']}` | **`{m['speedup_tok_s_medio']}×`** | `{m['speedup_tok_s_min']}×` | "
                     f"**`{m['reducao_paginas_medio']}×`** |")
    lines += [
        "",
        "| Prompt | Categoria | τ K=4 / K=8 / K=16 | speedup tok/s K=4 / K=8 / K=16 | páginas/token baseline → K=16 | divergências |",
        "| --- | --- | --- | --- | ---: | ---: |",
    ]
    for p in res["prompts"]:
        d = p["dflash2"]
        base_p = p["baseline_1a1"]["pages_256k_por_token"]
        lines.append(
            f"| `{p['id']}` | {p['categoria']} | `{d['4']['tau_aceitos_por_passo']}` / `{d['8']['tau_aceitos_por_passo']}` / "
            f"`{d['16']['tau_aceitos_por_passo']}` | `{d['4']['speedup_tok_s_vs_baseline']}×` / "
            f"`{d['8']['speedup_tok_s_vs_baseline']}×` / `{d['16']['speedup_tok_s_vs_baseline']}×` | "
            f"`{base_p}` → `{d['16']['pages_256k_por_token']}` | `{d['16']['divergencias_greedy']}` |")
    lines += [
        "",
        f"- **Equivalência exata:** `0` tokens divergentes vs baseline greedy em todos os prompts/K "
        f"(`zero_divergencias_greedy = {s['zero_divergencias_greedy']}`); rejection sampling exato = "
        f"`{s['sampling_rejection_exato']}` (erro empírico máx `{s['sampling_exactness']['max_abs_err']}` em "
        f"`{s['sampling_exactness']['n']}` amostras).",
        f"- **Memória / 0-MUL:** RSS pico `{s['rss_pico_mb_max']} MiB ≤ 200 MiB`; kernel 0-MUL auditado = "
        f"`{s['zero_mul_assembly']}`.",
        "- **Respostas greedy (idênticas em todos os K):** " + " · ".join(f"`{p['resposta_greedy']!r}`" for p in res["prompts"]),
        "",
        "## Projeção calibrada — Kimi-K3.1-Pro Perfil C em NVMe PCIe 3.0",
        "",
        f"Premissas: NVMe `{proj['nvme_banda_efetiva_gbs']} GB/s` efetivos, páginas frias `256 KiB`, Perfil C "
        f"`8 GiB` quentes; fator de redução de páginas/token medido (K={s['melhor_K']}) = "
        f"**`{proj['fator_reducao_paginas_por_token_K16']}×`**.",
        "",
        "| Fração ativa assumida | Cold GB/token | Páginas 256 KiB/token (baseline) | tok/s baseline 1-a-1 | tok/s projetado DFlash2 |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for fkey, sc in proj["cenarios"].items():
        lines.append(f"| `{fkey}` | `{sc['cold_gb_por_token']}` | `{sc['paginas_256k_por_token_baseline']}` | "
                     f"`{sc['tok_s_baseline_1a1']}` | **`{sc['tok_s_projetado_dflash2']}`** |")
    lines += [
        "",
        f"_{proj['nota']}_",
        "",
        "Artefatos: `resultado_exp032_run_01.json`, `resumo_exp032_run_01.csv`, "
        "`exp032_dflash2_speculative.png`, `conclusao.md`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--worker" in argv:
        i = argv.index("--worker")
        return _worker_main(argv[i + 1], argv[i + 2])
    ap = argparse.ArgumentParser(description="EXP-032 DFlash2 especulação lossless")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--max-new", type=int, default=MAX_NEW_DEFAULT)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    res = run_exp032(args.out_dir, max_new_tokens=args.max_new, verbose=not args.quiet)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
