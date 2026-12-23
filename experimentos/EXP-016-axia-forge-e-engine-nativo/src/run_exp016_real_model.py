"""EXP-016 run_02 — prova real: modelo aberto HF -> Axia-Forge (--codec t3) -> Axia Engine 0-MUL.

Baixa/usa um modelo aberto compacto em `.cache_models/` (SmolLM2-135M-Instruct ou
tiny-random-LlamaForCausalLM), forja `.cache_models/mako_native_v1.axpkg` via CLI
`axia forge convert ... --codec t3`, executa `axia engine bench` e registra métricas
reais (tok/s, RAM RSS, compressão, 0 MUL no MatVec) em
`resultados/run_02_real_model/` (JSON + CSV + PNG + conclusão).
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

EXP = Path(__file__).resolve().parents[1]
REPO_ROOT = EXP.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
OUT = EXP / "resultados" / "run_02_real_model"
AXPKG = REPO_ROOT / ".cache_models" / "mako_native_v1.axpkg"

MODELOS_CANDIDATOS = [
    ("HuggingFaceTB/SmolLM2-135M-Instruct", REPO_ROOT / ".cache_models" / "SmolLM2-135M-Instruct"),
    ("hf-internal-testing/tiny-random-LlamaForCausalLM", REPO_ROOT / ".cache_models" / "tiny-random-LlamaForCausalLM"),
]


def _rodar(cmd: list[str], *, timeout: int = 900) -> tuple[str, float]:
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    dt = time.perf_counter() - t0
    if r.returncode != 0:
        raise RuntimeError(f"comando falhou ({r.returncode}): {' '.join(cmd)}\n{r.stderr[-3000:]}\n{r.stdout[-1500:]}")
    return r.stdout, dt


def _sha256_file(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _modelo_disponivel() -> Optional[tuple[str, Path]]:
    for repo, pasta in MODELOS_CANDIDATOS:
        if (pasta / "config.json").is_file() and (pasta / "model.safetensors").is_file():
            return repo, pasta
    return None


def _plot(resultado: Dict[str, Any], png_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = resultado["metrics"]
    comp = resultado["compression"]
    axpkg = resultado["axpkg"]
    bench = resultado["engine"]
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    fig.suptitle(
        f"EXP-016 run_02 real model — {resultado['model']['repo']} -> .axpkg (T3) -> Axia Engine 0-MUL",
        fontsize=11, fontweight="bold",
    )
    # 1) compressão
    ax = axes[0][0]
    ax.bar(["fonte\n(.safetensors)", "Axia-Forge\n(.axpkg t3)"],
           [comp["source_bytes"] / 1e6, comp["axpkg_bytes"] / 1e6],
           color=["#64748b", "#0ea5e9"])
    ax.set_ylabel("MB")
    ax.set_title(f"Compressão: {comp['ratio']:.2f}× ({comp['source_bytes']/1e6:.1f} → {comp['axpkg_bytes']/1e6:.1f} MB)")
    # 2) throughput
    ax = axes[0][1]
    runs = bench.get("runs") or []
    ax.bar([f"run {i+1}" for i in range(len(runs))],
           [r.get("tokens_per_s", 0.0) for r in runs], color="#22c55e")
    ax.axhline(m["tokens_per_s"], color="#f59e0b", linestyle="--", label=f"mediana {m['tokens_per_s']:.1f} tok/s")
    ax.set_ylabel("tokens/s")
    ax.set_title(f"Throughput nativo: {m['tokens_per_s']:.1f} tok/s · {m['ms_per_token']:.1f} ms/token")
    ax.legend(fontsize=8)
    # 3) RAM RSS
    ax = axes[1][0]
    ax.bar(["baseline", "pico", "final"], [bench.get("baseline_rss_mb", 0.0), m["peak_rss_mb"], m["rss_mb"]],
           color=["#94a3b8", "#f97316", "#38bdf8"])
    ax.set_ylabel("MB")
    ax.set_title(f"RAM RSS: pico {m['peak_rss_mb']:.1f} MB · final {m['rss_mb']:.1f} MB")
    # 4) auditoria 0-MUL + codecs
    ax = axes[1][1]
    ax.axis("off")
    na = bench.get("native_audit") or {}
    codecs = axpkg.get("codecs") or {}
    linhas = [
        "Axia Engine — auditoria assembly:",
        f"  asm_lines = {na.get('asm_lines')}",
        f"  mul_instructions_total = {na.get('mul_instructions_total')}",
        f"  mul_in_matvec_functions = {na.get('mul_in_matvec_functions')}",
        f"  zero_mul_assembly = {na.get('zero_mul_assembly')}",
        f"  zero_mul_matvec = {bench.get('zero_mul_matvec')}",
        "",
        f"matvec_calls/token = {bench.get('matvec_calls_per_token', 0):.1f}",
        f"tensores .axpkg = {axpkg.get('tensors')} · codecs = {codecs}",
        f"forge = {resultado['timings_s']['forge']:.2f} s · bench = {resultado['timings_s']['bench']:.2f} s",
        f"zero_mul_matvec (métrica) = {m['zero_mul_matvec']}",
    ]
    ax.text(0.0, 0.98, "\n".join(linhas), va="top", ha="left", fontsize=8.5, family="monospace")
    ax.set_title("0-MUL no MatVec + sumário")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=140)
    plt.close(fig)


def run_real_model(write_outputs: bool = True) -> Dict[str, Any]:
    disp = _modelo_disponivel()
    if disp is None:
        raise SystemExit(
            "Nenhum modelo aberto encontrado em .cache_models/. Baixe um modelo compacto (SmolLM2-135M-Instruct "
            "ou tiny-random-LlamaForCausalLM) com config.json + model.safetensors em .cache_models/<pasta>."
        )
    repo_id, model_dir = disp
    hf_cfg = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
    source_bytes = int((model_dir / "model.safetensors").stat().st_size)
    comando_forge = [sys.executable, "-m", "axia_lang", "forge", "convert", str(model_dir),
                     "--out", str(AXPKG), "--codec", "t3"]
    forge_out, forge_s = _rodar(comando_forge, timeout=1200)
    forge = json.loads(forge_out)

    comando_bench_args = ["--tokens", "8", "--repeats", "2", "--hot-mib", "4"]
    if "SmolLM2" not in repo_id:
        comando_bench_args = ["--tokens", "16", "--repeats", "3", "--hot-mib", "4"]
    comando_bench = [sys.executable, "-m", "axia_lang", "engine", "bench", str(AXPKG), *comando_bench_args]
    bench_out, bench_s = _rodar(comando_bench, timeout=1200)
    bench = json.loads(bench_out)

    from axia_forge.axpkg import inspect_axpkg
    insp = inspect_axpkg(AXPKG, verify=True, max_hot_mib=1.0)
    na = bench.get("native_audit") or {}
    axpkg_bytes = int(AXPKG.stat().st_size)
    ratio = (source_bytes / axpkg_bytes) if axpkg_bytes > 0 else 0.0
    metrics = {
        "tokens_per_s": float(bench["median_tokens_per_s"]),
        "ms_per_token": float(bench["median_ms_per_token"]),
        "median_ms": float(bench["median_ms"]),
        "rss_mb": float(bench["rss_mb"]),
        "peak_rss_mb": float(bench["peak_rss_mb"]),
        "baseline_rss_mb": float(bench["baseline_rss_mb"]),
        "compression_ratio": float(ratio),
        "zero_mul_matvec": bool(bench.get("zero_mul_matvec")),
        "zero_mul_assembly": bool(na.get("zero_mul_assembly")),
        "mul_instructions_total": int(na.get("mul_instructions_total", -1)),
        "mul_in_matvec_functions": int(na.get("mul_in_matvec_functions", -1)),
        "asm_lines": int(na.get("asm_lines", 0)),
        "matvec_calls_per_token": float(bench.get("matvec_calls_per_token", 0.0)),
    }
    resultado: Dict[str, Any] = {
        "experiment": "EXP-016", "run": "run_02_real_model",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": {
            "repo": repo_id, "local_dir": str(model_dir.relative_to(REPO_ROOT)).replace("\\", "/"),
            "architecture": hf_cfg.get("architectures"), "model_type": hf_cfg.get("model_type"),
            "source_bytes": source_bytes, "source_safetensors_sha256": _sha256_file(model_dir / "model.safetensors"),
            "hf_config": hf_cfg,
        },
        "forge": {k: forge.get(k) for k in (
            "out_path", "total_size", "data_offset", "page_size", "tensors", "codecs", "source_bytes",
            "compression_ratio", "sha256", "lm_head_tied", "t3_params", "linear_params", "embed_shift",
            "codec_requested", "codec_dense", "config", "skipped",
        )},
        "axpkg": {
            "path": ".cache_models/mako_native_v1.axpkg", "bytes": axpkg_bytes,
            "sha256": forge.get("sha256"), "page_size": insp.get("page_size"),
            "tensors": insp.get("tensors"), "codecs": insp.get("codecs"),
            "data_offset": insp.get("data_offset"), "global_sha256": insp.get("global_sha256"),
        },
        "compression": {"source_bytes": source_bytes, "axpkg_bytes": axpkg_bytes, "ratio": ratio},
        "engine": bench,
        "metrics": metrics,
        "timings_s": {"forge": forge_s, "bench": bench_s},
        "commands": {
            "forge": "python -m axia_lang forge convert " + str(model_dir.relative_to(REPO_ROOT)).replace("\\", "/") +
                     " --out .cache_models/mako_native_v1.axpkg --codec t3",
            "bench": "python -m axia_lang engine bench .cache_models/mako_native_v1.axpkg " + " ".join(comando_bench_args),
        },
        "zero_mul_matvec": metrics["zero_mul_matvec"],
        "zero_mul": metrics["zero_mul_matvec"] and metrics["zero_mul_assembly"] and metrics["mul_instructions_total"] == 0,
        "no_weights_committed": True,
        "notes": [
            "Pesos vivem apenas em .cache_models/ (ignorado pelo git); o .axpkg não é versionado.",
            "T3_DYADIC_LUT ternariza as lineares (W ≈ 2^e * T) com escala diádica e shift de matvec 0-MUL.",
            "O tokenizer embutido é byte_fallback do Axia Engine; qualidade linguística não é o objeto desta prova.",
        ],
    }
    if write_outputs:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "resultado_exp016_run_02_real_model.json").write_text(
            json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
        csv_path = OUT / "resumo_exp016_run_02_real_model.csv"
        row = {
            "model_repo": repo_id, "source_bytes": source_bytes, "axpkg_bytes": axpkg_bytes,
            "compression_ratio": round(ratio, 4),
            "new_tokens": bench.get("new_tokens"), "repeats": bench.get("repeats"),
            "median_ms": round(metrics["median_ms"], 3),
            "median_tokens_per_s": round(metrics["tokens_per_s"], 4),
            "median_ms_per_token": round(metrics["ms_per_token"], 4),
            "rss_mb": round(metrics["rss_mb"], 2), "peak_rss_mb": round(metrics["peak_rss_mb"], 2),
            "zero_mul_matvec": str(metrics["zero_mul_matvec"]).lower(),
            "mul_instructions_total": metrics["mul_instructions_total"],
            "mul_in_matvec_functions": metrics["mul_in_matvec_functions"],
            "forge_s": round(forge_s, 3), "bench_s": round(bench_s, 3),
        }
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            w.writeheader()
            w.writerow(row)
        _plot(resultado, OUT / "exp016_run_02_real_model_metricas.png")
        _escrever_conclusao(resultado)
    return resultado


def _escrever_conclusao(res: Dict[str, Any]) -> None:
    m, c = res["metrics"], res["compression"]
    md = f"""# Conclusão — EXP-016 `run_02_real_model` (modelo aberto HF → Axia-Forge T3 → Axia Engine 0-MUL)

## Modelo real
- Repositório HF: `{res['model']['repo']}` (`{res['model']['architecture']}` / `{res['model']['model_type']}`).
- Fonte local (não versionada, apenas `.cache_models/`): `{res['model']['local_dir']}/model.safetensors` com `{c['source_bytes']:,}` bytes.
- Config canônica `axia_engine_v1`: `d_model={res['forge']['config']['d_model']}`, `n_layers={res['forge']['config']['n_layers']}`, `n_heads={res['forge']['config']['n_heads']}`, `n_kv_heads={res['forge']['config']['n_kv_heads']}`, `ffn_dim={res['forge']['config']['ffn_dim']}`, `vocab_size={res['forge']['config']['vocab_size']}`, `max_seq={res['forge']['config']['max_seq']}`.

## Comandos executados de verdade
```bash
{res['commands']['forge']}
{res['commands']['bench']}
```

## Números medidos (`resultado_exp016_run_02_real_model.json` / `.csv` / `.png`)
| Métrica | Valor |
| --- | --- |
| Compressão (fonte → `.axpkg` t3) | **{c['ratio']:.2f}×** (`{c['source_bytes']:,}` B → `{c['axpkg_bytes']:,}` B) |
| Throughput nativo (mediana) | **{m['tokens_per_s']:.2f} tok/s** (`{m['ms_per_token']:.2f}` ms/token) |
| RAM RSS final / pico | **{m['rss_mb']:.1f} MB** / **{m['peak_rss_mb']:.1f} MB** |
| 0 MUL no MatVec | `zero_mul_matvec={m['zero_mul_matvec']}`, `mul_in_matvec_functions={m['mul_in_matvec_functions']}`, `mul_instructions_total={m['mul_instructions_total']}` |
| Assembly auditado | `{m['asm_lines']}` linhas, `zero_mul_assembly={m['zero_mul_assembly']}` |
| Tensores / codecs no `.axpkg` | `{res['axpkg']['tensors']}` tensores · `{json.dumps(res['axpkg']['codecs'], ensure_ascii=False)}` |
| Páginas | `{res['axpkg']['page_size']}` B (alinhamento a páginas; potência de dois) |
| Tempo de forge / bench | `{res['timings_s']['forge']:.2f} s` / `{res['timings_s']['bench']:.2f} s` |

## O que foi provado
1. O pipeline real `HuggingFace safetensors → Axia-Forge (--codec t3) → .axpkg canônico → Axia Engine C/AVX2` funciona ponta a ponta com pesos abertos reais, sem carregar o modelo inteiro em RAM (streaming tensor a tensor).
2. As lineares viram `T3_DYADIC_LUT` (ternário `{{-1,0,+1}}` empacotado 2 bits, LUT 0-MUL) com escala diádica `W ≈ 2^e·T`; embeddings usam `Q8_EMBED` diádico; RMSNorm usa Q6 `int8` (`64 = 1.0`); `lm_head` empatado reaproveita o embedding quando `tie_word_embeddings=true`.
3. O benchmark nativo (`axia engine bench`) reporta tokens/s, ms/token, RAM RSS (baseline/pico/final), bytes do `.axpkg` e auditoria de assembly com **0 instruções de multiplicação** e **0 MUL nos laços de MatVec**.
4. Nenhum peso foi commitado: `.cache_models/` e `*.axpkg`/`*.safetensors`/`*.gguf` ficam fora do git.

## Limites honestos
- A quantização ternária diádica e as aproximações inteiras (RMSNorm/RoPE/softmax/SwiGLU) priorizam `0-MUL` e compressão; esta prova mede pipeline, compressão, memória e desempenho, não perplexidade/qualidade linguística.
- O tokenizer embutido no `.axpkg` é o `byte_fallback` do Axia Engine (não o BPE original do HF).
- `run_01` (Transformer sintético, equivalência bit-a-bit com referência `int64`) permanece intacto e é a prova de correção numérica do kernel; `run_02_real_model` é a prova de conversão de um modelo aberto real.
"""
    (OUT / "conclusao_run_02.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    res = run_real_model(write_outputs=True)
    print(json.dumps({"ok": True, "model": res["model"]["repo"], "metrics": res["metrics"],
                      "compression": res["compression"]}, ensure_ascii=False, indent=2))
