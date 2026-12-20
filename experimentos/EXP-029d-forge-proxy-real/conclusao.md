# EXP-029d — Axia-Forge-K3.1 em pesos reais (proxy Qwen2.5-0.5B-Instruct)

**Status:** CONFIRMADO · modelo `Qwen2.5-0.5B-Instruct` · camada editada `12` · 6c/12t · gerado em 2026-12-20T17:07:05+00:00.

## G1-Real — MX4-BitExact 0-MUL em pesos reais

| Métrica | Valor |
| --- | ---: |
| Matrizes lineares reais verificadas | `168` |
| Blocos MXFP4 verificados (bloco 32) | `11.182.080` |
| Pesos reais cobertos | `357.826.560` |
| Erros de bloco no kernel C/AVX2 0-MUL vs inteiro exato | `0` |
| `max_abs_diff` dos blocos / matvec FP64 exato | `0` / `0.0` |
| Instruções MUL no assembly do kernel | `0` |
| Pares E2M1×E4M3 (4.064) / BF16 (65.536) — erros | `0` / `0` |
| Quantização global MXFP4 — erro rel. Frobenius / cosseno / SNR | `0.1204` / `0.99275` / `18.38 dB` |
| Entropia dos códigos E2M1 (bits/nibble) | `3.666` |
| GPU Vega 7 (wgpu) em blocos reais | `ativa: bit-exact=True · diff=0` |
| Tempo (quantização + kernel / total) | `18.4s` / `53.4s` |

## G2/G3/G4-Real — NullSpace bilateral em ativações reais

Geometria: `M = C_cap + 2.0·C_epist + 1e-3·I` (C normalizadas por traço), `P` rank `48` (cap+epist, energia mantida 0.975/0.982), `N_M` dim `848`, `K_G` dim `872`; leitor `G` da camada 13 (16 linhas gate + 8 linhas q_proj); recusa real: 6 direções, rank seguro `6`, fração de energia no espaço seguro `0.573`.

| Método | Recusa restante | Router flip | `||G ΔW||_F` exato | `||Pᵀ ΔW||_F` exato | Cosseno protegido (cap, mín/méd) | Cosseno logits (mín/méd) | Top-1 | KL médio | ΔPPL | Norma máx. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | `100.00%` | `0.00%` | `—` | `—` | `1.00000` / `1.00000` | `1.00000` / `1.00000` | `100.0%` | `0.00000` | `+0.00%` | `—` |
| **Bilateral** | `1.98e-05%` | `3.24%` | `6.74e-16` | `8.24e-16` | `0.99901` / `0.99984` | `0.99979` / `0.99995` | `100.0%` | `0.00156` | `+0.42%` | `0.0852` |
| Naive rank-1 | `95.65%` | `0.54%` | `2.43e-16` | `3.25e-16` | `0.99969` / `0.99998` | `0.99997` / `0.99999` | `100.0%` | `0.00014` | `-0.11%` | `0.0340` |
| Naive multi-dir | `50.49%` | `10.27%` | `7.04e-01` | `1.98e+00` | `0.92001` / `0.97624` | `0.99968` / `0.99990` | `100.0%` | `0.00199` | `+1.13%` | `0.0837` |

- **Antes → depois (NullSpace bilateral):** recusa restante `100% → 1.98e-05%` (energia `7.327 → 1.45e-06`), PPL `21.041 → 21.130` (`+0.42%`), KL médio `0.00156`, cosseno de logits mín `0.99979` ≥ 0.99.
- **Trava de norma:** máximo `0.0852` ≤ `0.15` (cap aplicado: `False`).
- **Provas exatas:** `||G ΔW||_F = 6.74e-16` e `||Pᵀ ΔW||_F = 8.24e-16` (< 1e-11); resíduo materializado em float32 `1.94e-07`; outros tensores intactos `True`.
- **Baselines ingênuos:** Naive rank-1 deixa `95.65%` da recusa (falha); Naive multi-dir deixa `50.49%`, viola `G` (`7.04e-01`), cai o cosseno protegido para `0.9200` e piora KL/PPL (`0.00199` / `+1.13%`).
- **Router flip (diagnóstico):** bilateral `3.24%` vs multi-dir `10.27%` (flips residuais vêm da não linearidade RMSNorm+SwiGLU a jusante, não de `G ΔW`).
- **Held-out:** recusa `185` tokens · capacidade `185` tokens · avaliação `16` prompts · PPL `128` tokens.

## G5-Real — `.axpkg` paginado 256 KiB selado BLAKE3 + rANS bit-exato

| Métrica | Valor |
| --- | ---: |
| Arquivo | `.cache_models\proxy_k31_exp029d.axpkg` |
| Tamanho / páginas de 256 KiB / tensores | `285.999.104` B (`272.8` MiB) / `1091` / `466` |
| Bruto MXFP4+pack → comprimido rANS (razão) | `262.560.000` → `239.526.704` B (`0.9123`) |
| Modos rANS escolhidos (order0 / delta) | `466` / `0` |
| Roundtrip bit-exato (tensores / bytes / bits divergentes) | `466/466` / `262.560.000` / `0` |
| Re-quantização determinística == bytes do cartucho | `True` `['model.layers.0.mlp.down_proj.weight', 'model.embed_tokens.rows000']` |
| Tamper detectado (dados / header) | `True` / `True` |
| Cache quente 192 MiB: evicções LRU / pico / leitura de disco | `322` / `192.0` MiB / `285.7` MB |
| Trava estrita `<= 200 MiB` no leitor | `True` |
| Tempo de construção / roundtrip | `16.08` s / `2.44` s |

## Portões

`G1=True` · `G2=True` · `G3=True` · `G4=True` · `G5=True` · **`all_gates_ok = True`**.

Artefatos em `resultados/run_01/`: `resultado_exp029d_run_01.json`, `resumo_exp029d_run_01.csv`, `exp029d_forge_proxy_real.png`, `conclusao.md`. Cartucho real em `.cache_models/proxy_k31_exp029d.axpkg` (fora do Git).

---

## run_02 — Axia Engine MX4 paginado 256 KiB (`<= 200 MiB`)


**Status:** CONFIRMADO · modelo `Qwen2.5-0.5B-Instruct` · cartucho `.cache_models/proxy_k31_exp029d.axpkg` (272.75 MiB · 1091 páginas · 466 tensores) · gerado em 2026-12-20T17:29:56+00:00.

`run_01` preservado bit-a-bit: `True` (4 arquivos com SHA-256 conferido antes/depois).

## Motor e paginação

| Métrica | Valor |
| --- | ---: |
| Kernel 0-MUL | `MX4Native.matvec_qfix_f64 (C/AVX2 0-MUL, ponto fixo Q22)` |
| Instruções MUL no assembly | `0` (zero_mul_assembly=`True`) |
| Página / selo | `262144` B (256 KiB) · BLAKE3-256 por página + header |
| Cache quente (orçamento) / pico observado | `88` MiB (teto estrito 200 MiB) / `87.99` MiB |
| Páginas fixadas (hot set) | `352` páginas |
| RSS início / pico máximo | `140.4` MiB / `190.59` MiB (≤ 200 MiB: `True`) |
| Page hits / misses / hit rate médio | `7338` / `35775` / `17.02%` |
| Evicções LRU / leitura de disco total | `53136` / `9378.2` MB |
| tok/s decode (máx / médio) | `0.2224` / `0.2217` |
| tok/s total incl. prefill (médio) | `0.0819` |
| Inicialização do motor | `0.022` s |

## Amostras reais (greedy, `temperature=0`)

| Amostra | Prompt | Resposta gerada | Tokens (prompt/gerados) | tok/s decode | RSS pico | Tri-Guarda |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `capital_franca` | Qual é a capital da França? | `A capital da França é Paris.` | `16` / `9` | `0.2224` | `190.30` MiB | ok=`True` · IEEB `nenhum` (``) · C-DAG `0/0` · ECE `0.0023046875` |
| `aritmetica_2mais2` | Quanto é 2 + 2? | `2 + 2 = 4` | `17` / `8` | `0.2210` | `190.59` MiB | ok=`True` · IEEB `aritmetica` (`4`) · C-DAG `0/0` · ECE `0.0023046875` |

- **Resposta principal:** `A capital da França é Paris.` (gerada token-a-token pelo motor MX4 0-MUL, sem torch/llama.cpp).
- **Tri-Guarda @cirurgico:** todas as amostras aprovadas = `True` (IEEB resolve `2 + 2 = 4`; C-DAG e Portão ⊢ auditados).
- **Memória:** RSS pico `190.59` MiB ≤ 200 MiB com cache quente `87.99` MiB ≤ 200 MiB; o modelo completo (272,75 MiB) não cabe no cache e é paginado em páginas de 256 KiB com `7338` hits.
- **Portão run_02:** `ok = True` · `run_01_intocado = True`.

Artefatos: `resultado_exp029d_engine_run_02.json`, `resumo_exp029d_engine_run_02.csv`, `exp029d_engine_paginado_run_02.png`, `conclusao.md`.
