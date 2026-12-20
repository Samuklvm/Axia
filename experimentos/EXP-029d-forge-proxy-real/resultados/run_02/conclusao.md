# EXP-029d `run_02` — Axia Engine MX4 paginado 256 KiB em `.axpkg` real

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
