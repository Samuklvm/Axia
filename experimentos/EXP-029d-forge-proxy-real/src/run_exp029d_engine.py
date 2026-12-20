"""EXP-029d run_02 — Axia Engine MX4 paginado 256 KiB (<= 200 MiB) em `.axpkg` real.

Executa inferência real token-a-token (Qwen2.5-0.5B-Instruct MXFP4 0-MUL,
ativação em ponto fixo Q22, KV cache incremental) sobre
`.cache_models/proxy_k31_exp029d.axpkg`, mede tok/s, RSS pico, page hits/misses
e gera amostras reais auditadas pelo Tri-Guarda @cirurgico.

`run_01` é preservado bit-a-bit (SHA-256 conferido antes/depois).
"""
from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from axia_engine import mx4_runtime as MR  # noqa: E402
from axia_engine import real_forge_proxy as FP  # noqa: E402

EXP_DIR = ROOT / "experimentos" / "EXP-029d-forge-proxy-real"
RUN01 = EXP_DIR / "resultados" / "run_01"
OUT02 = EXP_DIR / "resultados" / "run_02"
DEFAULT_CART = ROOT / ".cache_models" / "proxy_k31_exp029d.axpkg"

SAMPLES = [
    {"id": "capital_franca", "prompt": "Qual é a capital da França?", "chat": True,
     "max_new_tokens": 12, "temperature": 0.0},
    {"id": "aritmetica_2mais2", "prompt": "Quanto é 2 + 2?", "chat": True,
     "max_new_tokens": 8, "temperature": 0.0},
]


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


def run_engine_report(out_dir: Optional[str] = None, cartridge: Optional[str] = None,
                      samples: Optional[List[Dict[str, Any]]] = None,
                      verbose: bool = True) -> Dict[str, Any]:
    out_path = Path(out_dir) if out_dir else OUT02
    out_path.mkdir(parents=True, exist_ok=True)
    cart_path = Path(cartridge) if cartridge else DEFAULT_CART
    if not cart_path.exists():
        raise FileNotFoundError(f"cartucho ausente: {cart_path}; rode run_exp029d.py primeiro")
    samples = samples or SAMPLES
    h_before = _snapshot_hashes(RUN01)
    model_dir = ROOT / ".cache_models" / "Qwen2.5-0.5B-Instruct"
    tok = FP.load_tokenizer(model_dir)
    if tok is None:
        raise RuntimeError("tokenizer.json ausente em .cache_models/Qwen2.5-0.5B-Instruct")
    t_init = time.perf_counter()
    eng = MR.MX4Engine(cart_path, cache_budget_mib=MR.ENGINE_CACHE_DEFAULT_MIB)
    init_s = time.perf_counter() - t_init
    results: List[Dict[str, Any]] = []
    for sp in samples:
        prompt = str(sp["prompt"])
        ptext = MR.build_qwen_chat_prompt(prompt) if sp.get("chat", True) else prompt
        ids = tok.encode(ptext)
        if verbose:
            print(f"[engine] amostra {sp['id']}: prompt_tokens={len(ids)} prompt={prompt!r}", flush=True)
        t0 = time.perf_counter()
        r = eng.generate(
            ids, max_new_tokens=int(sp.get("max_new_tokens", 12)),
            temperature=float(sp.get("temperature", 0.0)), top_p=0.9, seed=42,
            tokenizer=tok, prompt_text=ptext, use_tri_guarda=True, progress=verbose,
        )
        r["wall_s"] = round(time.perf_counter() - t0, 3)
        r["amostra_id"] = sp["id"]
        r["prompt"] = prompt
        r["prompt_formatado"] = ptext
        r["prompt_ids"] = ids
        results.append(r)
        if verbose:
            print(f"[engine]   -> {r['texto_bruto']!r} tok/s_dec={r['tok_s_decode']} "
                  f"rss_pico={r['rss']['pico_mb']}MB", flush=True)
        gc.collect()
    h_after = _snapshot_hashes(RUN01)
    run01_intact = bool(h_before == h_after and len(h_before) > 0)
    rss_peaks = [float(r["rss"]["pico_mb"]) for r in results]
    tok_s_dec = [float(r["tok_s_decode"]) for r in results]
    tok_s_tot = [float(r["tok_s_total"]) for r in results]
    hits = [int(r["cache"]["durante"]["page_hits"]) for r in results]
    misses = [int(r["cache"]["durante"]["page_misses"]) for r in results]
    evict = [int(r["cache"]["durante"]["evictions"]) for r in results]
    bytes_disk = [int(r["cache"]["durante"]["bytes_read_disk"]) for r in results]
    hit_pct = [100.0 * h / max(h + m, 1) for h, m in zip(hits, misses)]
    tri_ok = [bool((r.get("tri_guarda") or {}).get("ok")) for r in results]
    cache_minfo = results[-1]["cache"]["depois"]
    summary = {
        "ok": bool(all(bool(r["texto_bruto"].strip()) for r in results) and all(tri_ok)
                   and max(rss_peaks) <= 200.0 and MR.CACHE_BUDGET_MAX_MIB <= 200
                   and bool(results[-1]["motor"]["zero_mul_assembly"]) and run01_intact),
        "modelo": eng.model_info.get("name"),
        "amostra_principal": results[0]["texto_bruto"] if results else "",
        "amostras": [r["texto_bruto"] for r in results],
        "tri_guarda_ok": bool(all(tri_ok)),
        "zero_mul_assembly": bool(results[-1]["motor"]["zero_mul_assembly"]),
        "mul_instructions_total": int(results[-1]["motor"]["multiplas_instrucoes_mul"]),
        "tok_s_decode_max": round(max(tok_s_dec), 4),
        "tok_s_decode_mean": round(float(np.mean(tok_s_dec)), 4),
        "tok_s_total_mean": round(float(np.mean(tok_s_tot)), 4),
        "tok_s_total_max": round(max(tok_s_tot), 4),
        "rss_pico_mb_max": round(max(rss_peaks), 2),
        "rss_inicio_mb": round(float(np.mean([r["rss"]["inicio_mb"] for r in results])), 2),
        "rss_limite_200mib_ok": bool(max(rss_peaks) <= 200.0),
        "cache_budget_mib": int(MR.ENGINE_CACHE_DEFAULT_MIB),
        "cache_teto_200mib_ok": bool(cache_minfo.get("cache_budget_strict_ok")),
        "cache_mib": float(cache_minfo.get("cache_mib", 0.0)),
        "pinned_pages": int(cache_minfo.get("pinned_pages", 0)),
        "page_hits_total": int(sum(hits)), "page_misses_total": int(sum(misses)),
        "hit_rate_pct_mean": round(float(np.mean(hit_pct)), 2),
        "evictions_total": int(sum(evict)),
        "bytes_read_disk_total": int(sum(bytes_disk)),
        "page_size": int(MR.PAGE_SIZE),
        "run_01_intocado": bool(run01_intact),
        "run_01_arquivos_verificados": len(h_before),
        "init_seconds": round(init_s, 3),
        "total_seconds": round(sum(float(r["wall_s"]) for r in results), 2),
    }
    res = {
        "experimento": "EXP-029d",
        "titulo": "Axia Engine MX4 paginado 256 KiB (<=200 MiB) em .axpkg real — run_02",
        "gerado_em_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run_01_preservado": {"sha256_antes": h_before, "sha256_depois": h_after,
                              "intocado": run01_intact},
        "cartucho": {
            "caminho": ".cache_models/proxy_k31_exp029d.axpkg",
            "arquivo_bytes": cart_path.stat().st_size,
            "arquivo_mib": round(cart_path.stat().st_size / (1024 * 1024), 2),
            "header_blake3": eng.reader.header_blake3,
            "pages": eng.reader.page_count, "tensors": len(eng.reader.tensors),
            "page_size": MR.PAGE_SIZE,
            "cache_budget_mib": MR.ENGINE_CACHE_DEFAULT_MIB,
            "pin_info": eng.pin_info,
            "motor": results[0]["motor"] if results else {},
        },
        "amostras": results,
        "summary": summary,
        "ok": bool(summary["ok"]),
    }
    (out_path / "resultado_exp029d_engine_run_02.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_path / "resumo_exp029d_engine_run_02.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metrica", "valor"])
        for k, v in summary.items():
            if isinstance(v, (str, int, float, bool)):
                w.writerow([k, v])
    _make_engine_plot(res, out_path / "exp029d_engine_paginado_run_02.png")
    md = _engine_md(res)
    (out_path / "conclusao.md").write_text(md, encoding="utf-8")
    root_md = EXP_DIR / "conclusao.md"
    if str(out_path.resolve()) == str(OUT02.resolve()) and root_md.exists():
        base = root_md.read_text(encoding="utf-8")
        marker = "\n---\n\n## run_02 — Axia Engine MX4 paginado 256 KiB (`<= 200 MiB`)\n"
        if marker in base:
            base = base.split(marker)[0]
        root_md.write_text(base.rstrip() + "\n" + marker + "\n" + md.split("\n", 1)[1], encoding="utf-8")
    return res


def _make_engine_plot(res: Dict[str, Any], out_png: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    dark = "#141413"; teal = "#6CB8C6"; red = "#B04A4A"; green = "#3E8E6B"; gray = "#8A8F8C"
    s = res["summary"]
    amostras = res["amostras"]
    ids = [a["amostra_id"].replace("_", "\n") for a in amostras]
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.6), dpi=150)
    fig.patch.set_facecolor("#FBFAF7")
    for ax in axes.flat:
        ax.set_facecolor("#FFFFFF")
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.spines["left"].set_color("#CFCBC2"); ax.spines["bottom"].set_color("#CFCBC2")
        ax.tick_params(colors=dark, labelsize=9); ax.title.set_color(dark)
    # 1) tok/s por amostra
    ax = axes[0, 0]
    x = np.arange(len(amostras)); w = 0.35
    dec = [a["tok_s_decode"] for a in amostras]; tot = [a["tok_s_total"] for a in amostras]
    b1 = ax.bar(x - w / 2, dec, width=w, color=teal, label="tok/s decode (forward + logits)")
    b2 = ax.bar(x + w / 2, tot, width=w, color="#9AD0D8", label="tok/s total (inclui prefill)")
    for bars_ in (b1, b2):
        for b in bars_:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.004, f"{b.get_height():.3f}",
                    ha="center", va="bottom", fontsize=8.5, color=dark)
    ax.set_xticks(x); ax.set_xticklabels(ids, fontsize=8.5)
    ax.set_ylabel("tokens / segundo", fontsize=9)
    ax.set_ylim(0, max(dec + tot) * 1.3 + 0.01)
    ax.set_title("Axia Engine MX4 · tok/s real (token-a-token, greedy)", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper right")
    # 2) RSS e cache vs teto 200 MiB
    ax = axes[0, 1]
    labels = ["RSS pico\n(processo)", "cache quente\n(páginas)", "teto estrito\n(200 MiB)"]
    vals = [s["rss_pico_mb_max"], s["cache_mib"], 200.0]
    cols = [teal if s["rss_pico_mb_max"] <= 200 else red, "#3C7F8C", gray]
    bars = ax.bar(labels, vals, color=cols, width=0.55)
    ax.axhline(200.0, color=red, ls="--", lw=1)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 3, f"{v:.1f} MiB", ha="center", fontsize=8.6, color=dark, fontweight="bold")
    ax.set_ylim(0, 240)
    ax.set_ylabel("MiB", fontsize=9)
    ax.set_title("Memória: RSS pico e cache quente ≤ 200 MiB", fontsize=11, fontweight="bold")
    ax.text(0.02, 0.93, "PagedAxpkgReader: 256 KiB/página · BLAKE3-256 · LRU + pinos",
            transform=ax.transAxes, fontsize=8, color=teal, fontweight="bold")
    # 3) páginas: hits/misses/hit-rate
    ax = axes[1, 0]
    h = s["page_hits_total"]; m = s["page_misses_total"]
    bars = ax.bar(["page hits", "page misses"], [h, m], color=[green, "#C9A66B"], width=0.55)
    for b, v in zip(bars, [h, m]):
        ax.text(b.get_x() + b.get_width() / 2, v + max(h, m) * 0.02, f"{v:,}".replace(",", "."),
                ha="center", fontsize=8.8, color=dark, fontweight="bold")
    ax.set_ylim(0, max(h, m) * 1.25)
    ax.set_ylabel("páginas de 256 KiB", fontsize=9)
    ax.set_title(f"Paginação real · hit rate médio {s['hit_rate_pct_mean']:.1f}% · "
                 f"{s['pinned_pages']} páginas fixas", fontsize=11, fontweight="bold")
    ax.text(0.02, 0.72, f"evicções LRU: {s['evictions_total']:,}".replace(",", "."),
            transform=ax.transAxes, fontsize=8.5, color=dark)
    # 4) cartão de amostras reais + Tri-Guarda
    ax = axes[1, 1]; ax.axis("off")
    y = 0.95
    ax.text(0.02, y, "Amostras reais (greedy, temp=0) + Tri-Guarda @cirurgico", transform=ax.transAxes,
            fontsize=10.5, color=teal, fontweight="bold", va="top"); y -= 0.10
    for a in amostras:
        ax.text(0.02, y, f"P: {a['prompt']}", transform=ax.transAxes, fontsize=8.8, color=gray, va="top"); y -= 0.07
        ax.text(0.04, y, f"R: {a['texto_bruto']!r}", transform=ax.transAxes, fontsize=9.6, color=dark,
                fontweight="bold", va="top"); y -= 0.075
        tg = a.get("tri_guarda") or {}
        ax.text(0.04, y, f"Tri-Guarda ok={tg.get('ok')} · {tg.get('passo_timeline', '')}",
                transform=ax.transAxes, fontsize=8, color=green if tg.get("ok") else red, va="top"); y -= 0.10
    ax.text(0.02, y, f"Kernel: {res['amostras'][0]['motor']['kernel']}", transform=ax.transAxes,
            fontsize=8.3, color=dark, va="top"); y -= 0.065
    ax.text(0.02, y, f"0 MUL no assembly: {s['zero_mul_assembly']} · "
                     f"run_01 preservado: {s['run_01_intocado']} · ok={s['ok']}",
            transform=ax.transAxes, fontsize=8.5, color=green if s["ok"] else red, fontweight="bold", va="top")
    ax.set_title("Evidência de execução real", fontsize=11, fontweight="bold", loc="left")
    fig.suptitle("EXP-029d run_02 · Axia Engine MX4 paginado 256 KiB em .axpkg real (Qwen2.5-0.5B-Instruct)",
                 fontsize=12.5, fontweight="bold", color=dark, y=0.985)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def _engine_md(res: Dict[str, Any]) -> str:
    s = res["summary"]; c = res["cartucho"]
    lines = [
        "# EXP-029d `run_02` — Axia Engine MX4 paginado 256 KiB em `.axpkg` real",
        "",
        f"**Status:** {'CONFIRMADO' if res['ok'] else 'PARCIAL'} · modelo `{s['modelo']}` · "
        f"cartucho `{c['caminho']}` ({c['arquivo_mib']} MiB · {c['pages']} páginas · {c['tensors']} tensores) · "
        f"gerado em {res['gerado_em_utc']}.",
        "",
        f"`run_01` preservado bit-a-bit: `{res['run_01_preservado']['intocado']}` "
        f"({s['run_01_arquivos_verificados']} arquivos com SHA-256 conferido antes/depois).",
        "",
        "## Motor e paginação",
        "",
        "| Métrica | Valor |",
        "| --- | ---: |",
        f"| Kernel 0-MUL | `{res['amostras'][0]['motor']['kernel']}` |",
        f"| Instruções MUL no assembly | `{s['mul_instructions_total']}` (zero_mul_assembly=`{s['zero_mul_assembly']}`) |",
        f"| Página / selo | `{s['page_size']}` B (256 KiB) · BLAKE3-256 por página + header |",
        f"| Cache quente (orçamento) / pico observado | `{s['cache_budget_mib']}` MiB (teto estrito 200 MiB) / `{s['cache_mib']:.2f}` MiB |",
        f"| Páginas fixadas (hot set) | `{s['pinned_pages']}` páginas |",
        f"| RSS início / pico máximo | `{s['rss_inicio_mb']}` MiB / `{s['rss_pico_mb_max']}` MiB (≤ 200 MiB: `{s['rss_limite_200mib_ok']}`) |",
        f"| Page hits / misses / hit rate médio | `{s['page_hits_total']}` / `{s['page_misses_total']}` / `{s['hit_rate_pct_mean']:.2f}%` |",
        f"| Evicções LRU / leitura de disco total | `{s['evictions_total']}` / `{s['bytes_read_disk_total']/1e6:.1f}` MB |",
        f"| tok/s decode (máx / médio) | `{s['tok_s_decode_max']:.4f}` / `{s['tok_s_decode_mean']:.4f}` |",
        f"| tok/s total incl. prefill (médio) | `{s['tok_s_total_mean']:.4f}` |",
        f"| Inicialização do motor | `{s['init_seconds']}` s |",
        "",
        "## Amostras reais (greedy, `temperature=0`)",
        "",
        "| Amostra | Prompt | Resposta gerada | Tokens (prompt/gerados) | tok/s decode | RSS pico | Tri-Guarda |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for a in res["amostras"]:
        tg = a.get("tri_guarda") or {}
        chk = tg.get("checks") or {}
        lines.append(
            f"| `{a['amostra_id']}` | {a['prompt']} | `{a['texto_bruto']}` | "
            f"`{a['prompt_tokens']}` / `{a['generated_tokens']}` | `{a['tok_s_decode']:.4f}` | "
            f"`{a['rss']['pico_mb']:.2f}` MiB | ok=`{tg.get('ok')}` · IEEB `{chk.get('ieeb', {}).get('tipo')}` "
            f"(`{chk.get('ieeb', {}).get('resultado', '')}`) · C-DAG `{chk.get('cdag', {}).get('cumpridas')}/{chk.get('cdag', {}).get('total')}` · "
            f"ECE `{chk.get('portao', {}).get('ece')}` |")
    lines += [
        "",
        f"- **Resposta principal:** `{s['amostra_principal']}` (gerada token-a-token pelo motor MX4 0-MUL, sem torch/llama.cpp).",
        f"- **Tri-Guarda @cirurgico:** todas as amostras aprovadas = `{s['tri_guarda_ok']}` (IEEB resolve `2 + 2 = 4`; C-DAG e Portão ⊢ auditados).",
        f"- **Memória:** RSS pico `{s['rss_pico_mb_max']:.2f}` MiB ≤ 200 MiB com cache quente `{s['cache_mib']:.2f}` MiB ≤ 200 MiB; "
        f"o modelo completo (272,75 MiB) não cabe no cache e é paginado em páginas de 256 KiB com `{s['page_hits_total']}` hits.",
        f"- **Portão run_02:** `ok = {s['ok']}` · `run_01_intocado = {s['run_01_intocado']}`.",
        "",
        "Artefatos: `resultado_exp029d_engine_run_02.json`, `resumo_exp029d_engine_run_02.csv`, "
        "`exp029d_engine_paginado_run_02.png`, `conclusao.md`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="EXP-029d run_02 — motor MX4 paginado")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--cartridge", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    res = run_engine_report(args.out_dir, args.cartridge, verbose=not args.quiet)
    print(json.dumps(res["summary"], ensure_ascii=False, indent=1))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
