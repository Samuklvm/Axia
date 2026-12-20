# EXP-032 — `DFlash2`: verificação especulativa lossless K=4,8,16 sobre MX4Engine paginado 256 KiB

**Status:** CONFIRMADO · `2026-12-20T22:51:31+00:00` · cartucho `.cache_models/proxy_k31_exp029d.axpkg` · cache `136` MiB.

## Método

- Rascunhador `NGramDrafter` (n-grama adaptativo de contexto + prompt lookup, RAM extra 0 B) propõe K tokens.
- `MX4Engine.forward_batch` verifica os K tokens em **uma única varredura** de páginas 256 KiB com `matmat_qfix_f64` (C/AVX2 **0-MUL**), seguida de no máximo 1 `forward_token` para correção/bônus.
- Modo greedy: saída bit-idêntica ao decode 1-a-1; modo amostral: rejection sampling exato.

## Resultados por profundidade K (média dos 3 prompts: factual, continuação, código)

| K | τ (aceitos/passo) | taxa aceitação | tok/s decode médio | speedup tok/s médio | speedup mín | redução páginas 256 KiB/token |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `4` | `3.3333` | `0.8333` | `1.1718` | **`2.053×`** | `2.042×` | **`1.948×`** |
| `8` | `5.5` | `0.6875` | `1.8681` | **`3.274×`** | `3.265×` | **`2.847×`** |
| `16` | `9.8333` | `0.6146` | `3.072` | **`5.38×`** | `2.594×` | **`4.475×`** |

| Prompt | Categoria | τ K=4 / K=8 / K=16 | speedup tok/s K=4 / K=8 / K=16 | páginas/token baseline → K=16 | divergências |
| --- | --- | --- | --- | ---: | ---: |
| `factual_repeticao` | factual | `3.3333` / `5.5` / `12.0` | `2.042×` / `3.271×` / `6.783×` | `840.583` → `158.9167` | `0` |
| `continuacao_padrao` | continuacao | `3.3333` / `5.5` / `5.5` | `2.064×` / `3.265×` / `2.594×` | `840.583` → `295.25` | `0` |
| `codigo_repeticao` | codigo | `3.3333` / `5.5` / `12.0` | `2.054×` / `3.284×` / `6.764×` | `840.583` → `158.9167` | `0` |

- **Equivalência exata:** `0` tokens divergentes vs baseline greedy em todos os prompts/K (`zero_divergencias_greedy = True`); rejection sampling exato = `True` (erro empírico máx `0.008` em `4000` amostras).
- **Memória / 0-MUL:** RSS pico `192.25 MiB ≤ 200 MiB`; kernel 0-MUL auditado = `True`.
- **Respostas greedy (idênticas em todos os K):** `' Paris. A capital da Alemanha é Berlim.'` · `' segura e local. Axia é rápida e local.'` · `'    return a + b\n\ndef soma(a, b):\n'`

## Projeção calibrada — Kimi-K3.1-Pro Perfil C em NVMe PCIe 3.0

Premissas: NVMe `3.0 GB/s` efetivos, páginas frias `256 KiB`, Perfil C `8 GiB` quentes; fator de redução de páginas/token medido (K=16) = **`4.475×`**.

| Fração ativa assumida | Cold GB/token | Páginas 256 KiB/token (baseline) | tok/s baseline 1-a-1 | tok/s projetado DFlash2 |
| ---: | ---: | ---: | ---: | ---: |
| `0.005` | `7.76` | `29609.9` | `0.3865` | **`1.7296`** |
| `0.015` | `23.29` | `88829.6` | `0.1288` | **`0.5765`** |
| `0.030` | `46.57` | `177659.2` | `0.0644` | **`0.2883`** |

_Projeção calibrada pelo fator de redução de páginas/token medido no proxy real; não substitui medição no Kimi-K3.1-Pro._

Artefatos: `resultado_exp032_run_01.json`, `resumo_exp032_run_01.csv`, `exp032_dflash2_speculative.png`, `conclusao.md`.
