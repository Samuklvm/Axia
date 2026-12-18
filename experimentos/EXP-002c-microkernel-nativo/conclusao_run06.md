# Conclusão — `EXP-002c run_06`: Escala Multi-Thread Nativa Sem GIL (Win32) + Busca Top-10 em Lote AVX2 (`0` MULs)

- **Rodada:** `resultados/run_06/` (`resultado_exp002c_run_06.json`, `latencia_run06.csv`, `grafico_01_escala_mt_e_busca_lote_run06.png`)
- **Tempo de execução:** `17,1s`
- **Testes:** `pytest src/test_exp002c_run06.py` — **4/4 aprovados** (assembly 0 MUL + símbolos nativos Win32/aligned(64); v6 bit-exato vs `q16_ref_v4` e MT exato vs 1T em 1/2/4/6/8/12T para `n=1000` não divisível; top-10 em lote exato vs raw L1 e single-query em 2.600 nós com `top_k=10` e `top_k=5`; critérios do JSON da `run_06`).
- **Veredito:** **Meta da `run_06` ATINGIDA** (`meta_run06_atingida=True`): o despachante **nativo Win32 `CreateThread`/`WaitForMultipleObjects` sem GIL**, com contextos alinhados a **cache-line de 64 bytes** e ordenação de CPUs **física-primeiro, SMT-depois**, leva a codificação a **`39,83M q/s` em 8T** e **`41,94M q/s` em 12T** (vs `21,47M` em 4T; `>25M q/s`), e a busca top-10 em lote a **`786,2k q/s` em 8T** e **`1.046,7k q/s` em 12T** (`>400k q/s`) com **`recall@10=1.0`** e `100%` de equivalência exata.

## 1. Implementação (`kernel_axia_q16_v6.c`, preservando v3/v4/v5 e `run_01..05`)

- **Base:** kernel v5 integral (codificação `AnisoCSD2-16`, `DualSparse`, `p_i`, parada Δ, `CoordFreeze`, Zero-Delta, `topk_l1_avx2`) + `#include <windows.h>` fora da região aritmética auditável.
- **Despachante nativo:** `axia_q16_adaptive_mt(...)` e `axia_q16_topk_l1_batch_avx2(...)` em C puro usando `CreateThread` + `WaitForMultipleObjects` (sem GIL/threads Python), com `AxMtCtx` `__attribute__((aligned(64)))` (64 bytes por contexto, elimina *false sharing*) e `AX_MAX_THREADS 16`.
- **Topologia/afinidade:** `GetLogicalProcessorInformationEx(RelationProcessorCore)` monta a ordem de CPUs **núcleos físicos primeiro** (`0,2,4,6,8,10`) e **irmãos SMT depois** (`1,3,5,7,9,11`); cada worker fixa afinidade com `SetThreadAffinityMask`, evitando que 8T caia em apenas 4 núcleos físicos com SMT.
- **Distribuição de trabalho:** partição contígua com `chunk = ceil(n / nt)` (cobre `n` não divisível por 3/6/8/12 sem perder consultas), ponteiros de saída avançados por incremento (sem multiplicação por `top_k`), somas parciais por thread agregadas pelo mestre.
- **Auditoria `0` MULs:** assembly `build/kernel_axia_q16_v6.s` com **`34.368` linhas** e **`mul_instructions_total = 0`** em toda a DLL (codificação + `topk_l1_avx2` + despachante MT + top-k em lote). O único `imulq` gerado pelo compilador na otimização do laço de ponteiros foi eliminado com passo `volatile`.
- **Validação de exatidão:** `axia_q16_adaptive_mt` (1/2/4/6/8/12T) produz `Y`, `steps`, `totais`, `rows_full`, `rows_eff` idênticos ao modo single-thread e bit-exatos vs `q16_ref_v4`; `axia_q16_topk_l1_batch_avx2` produz `out_indices`/`out_distances` idênticos em todas as threads (hash SHA-256) e 100% equivalentes à referência L1 bruta (`int64`, desempate por menor índice) em 64 consultas do índice real de 2.600 nós.

## 2. Benchmark — Codificação adaptativa+CF (`axia_q16_adaptive_mt`, 1.000.000 consultas, 5 trials)

| Threads | Throughput best (M q/s) | Throughput mean (M q/s) | µs/consulta (best) | Exato vs 1T |
| ---: | ---: | ---: | ---: | :---: |
| 1T | `11,03` | `10,80` | `0,0907` | ✓ |
| 4T | `21,47` | `21,39` | `0,0466` | ✓ |
| 6T | `31,28` | `30,68` | `0,0320` | ✓ |
| **8T** | **`39,83`** | `38,92` | **`0,0251`** | ✓ |
| **12T** | **`41,94`** | `41,24` | **`0,0238`** | ✓ |

- **Meta 8T/12T:** 8T e 12T superam 4T e o alvo `>25M q/s` (`39,83M` e `41,94M`); 12T é o ótimo global (`41,94M q/s`). Comparação com a `run_05` (Python threads 4T `23,38M`/8T `15,98M`): **8T `2,49×`**, **12T `2,62×`** (4T nativo medido `21,47M`, abaixo do Python 4T da `run_05`, registrado honestamente).

## 3. Benchmark — Busca top-10 L1 em lote AVX2 (`axia_q16_topk_l1_batch_avx2`, 2.600 nós reais, 131.072 consultas, 3 trials)

| Threads | Throughput best (q/s) | k q/s | µs/consulta | Recall@10 | Exato vs 1T |
| ---: | ---: | ---: | ---: | :---: | :---: |
| 1T | `176.217` | `176,2` | `5,674` | `1,0` | ✓ |
| 4T | `398.747` | `398,7` | `2,508` | `1,0` | ✓ |
| 6T | `599.520` | `599,5` | `1,668` | `1,0` | ✓ |
| **8T** | **`786.215`** | **`786,2`** | **`1,272`** | `1,0` | ✓ |
| **12T** | **`1.046.706`** | **`1.046,7`** | **`0,955`** | `1,0` | ✓ |

- **Meta:** 8T `786,2k q/s` e 12T `1.046,7k q/s` > `400k q/s`; 12T é `5,94×` o 1T e `2,62×` o 4T; `recall@10=1.0`, `exact_match_rate_vs_raw_l1=1.0`, todas as threads idênticas ao 1T.
- **Comparação histórica (`run_05`):** busca E2E single-thread v5 `0,00767 ms` (`128.985 q/s`) e `Euc-C+L2` `0,07486 ms` (`13.422 q/s`); o lote 12T v6 atinge **`1.046.706 q/s`** (`~8,1×` o E2E v5 single-thread e `78×` o Euc-C+L2 arquivado).

## 4. Reprodutibilidade e arquivos

- **Build:** `python src/build_native_v6.py` (gera `src/kernel_axia_q16_v6.c` a partir de `make_v6_source.py`, compila apenas `build/axia_q16_v6.dll` e `build/kernel_axia_q16_v6.s`; preserva v3/v4/v5 e `run_01..05`).
- **Benchmark:** `python src/run_microkernel_run06.py` (17,1s; 1M consultas de codificação + 131.072 consultas de busca em 2.600 nós reais).
- **Testes:** `python -m pytest src/test_exp002c_run06.py -q` — **4/4**.
- **Dependências:** lê `resultados/run_04/model_params_v4.npz` e `resultados/run_05/resultado_exp002c_run_05.json` (leitura apenas); `axia_v6_runtime.py` carrega somente a DLL v6.
