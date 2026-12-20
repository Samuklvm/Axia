# EXP-029d `run_03` — Fix `G_rms` RMSNorm-aware + Aceleração Real do `MX4Engine`

**Status:** CONFIRMADO · `run_01` e `run_02` preservados bit-a-bit (`True`) · gerado em 2026-12-20T22:20:55+00:00.

## 1) Fix RMSNorm-aware `G_rms` em pesos reais (`Qwen2.5-0.5B-Instruct`, camada 12, 185 tokens held-out)

- `G_rms = G * γ_next[None, :]` (`γ` da `input_layernorm` da camada 13); `||G_rms R||_max = 2.12e-16`, `||Pᵀ R||_max = 1.04e-16`.
- **Router flip RMSNorm-aware:** `0.00%` (0 flips em 185 tokens; modo `rmsnorm_aware_full_residual`) — `run_02` registrava `3,24%` na métrica antiga linear em ΔY; diagnóstico ΔY com `G_rms` = `3.78%`.
- **Recusa restante / provas / fidelidade:** `1.95e-05%` (run_02: `1.98e-05%`), `||ΔW||/||W|| = 0.0853`, `||G_rms ΔW||_F = 9.82e-16`, `||Pᵀ ΔW||_F = 7.57e-16`, cosseno logits mín `0.99979`, KL médio `0.00151`, ΔPPL `+0.49%`.
- **Kernel 0-MUL:** assembly auditado com `0` MUL (`zero_mul_assembly = True`), `matmat_qfix_f64 == matvec_qfix_f64` bit-exato = `True`.

## 2) Engine MX4 paginado 256 KiB (`run_03` vs `run_02`, mesmas 2 amostras + Tri-Guarda)

| Amostra | Prefill run_02 → run_03 (speedup) | tok/s decode run_02 → run_03 (speedup) | bytes_read_disk run_02 → run_03 (razão) | Respostas idênticas |
| --- | ---: | ---: | ---: | --- |
| `capital_franca` | `63.194s → 2.954s` (**21.393×**) | `0.2224 → 0.5908` (**2.656×**) | `4735.1 MB → 2001.2 MB` (**2.366×**) | `True` |
| `aritmetica_2mais2` | `67.776s → 3.319s` (**20.421×**) | `0.2210 → 0.5972` (**2.702×**) | `4643.1 MB → 1715.5 MB` (**2.707×**) | `True` |

- **Memória:** RSS pico **`191.50 MiB ≤ 200 MiB`**; cache quente `135.98` MiB (orçamento `136` MiB), **pinos `272/272` (50.0% ≤ 50%)**, `272` páginas para LRU dinâmica + prefetch.
- **Cache/prefetch:** page hits/misses `17830/14178` (hit rate médio `55.75%`), prefetch `13464` páginas em `408` threads leves (1 camada à frente); evicções LRU reais **`13635`** (soma dos deltas por amostra; último acumulado `13635`, sem dupla contagem = `True`).
- **Amostras reais:** `"A capital da França é Paris."` e `"2 + 2 = 4"` — idênticas ao `run_02` (`True`), Tri-Guarda `@cirurgico` ok (`True`).
- **Gates run_03:** prefill mín `20.421× ≥ 4×`; decode mín `2.656× ≥ 2,5×`; redução de bytes mín `2.366×`; `all_gates_ok = True`.

Artefatos: `resultado_exp029d_run_03.json`, `resumo_exp029d_run_03.csv`, `exp029d_engine_run03_g_rms.png`, `conclusao.md`.
