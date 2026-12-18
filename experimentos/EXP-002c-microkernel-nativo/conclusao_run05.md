# Conclusão — `EXP-002c run_05`: Busca Exata L1 Top-10 em AVX2 Inteiro (`0` MULs)

- **Rodada:** `resultados/run_05/` (`resultado_exp002c_run_05.json`, `latencia_microkernel_run05.csv`, `grafico_01_run05_busca_avx2_vs_run04_euc.png`)
- **Data:** 2026-12-18
- **Tempo:** `11,6s`
- **Testes:** `pytest src/test_exp002c_run05.py` — **3/3 aprovados** (auditoria fonte/assembly 0-MUL + presença AVX2; v5 vs `q16_ref_v4` bit-exato em estático/adaptativo/one/zero-delta; top-10 exato contra referência L1 bruta em índice real de 2.600 nós e casos com empates/duplicatas, `recall@10=1.0`).
- **Veredito:** **Meta da `run_05` ATINGIDA** (`meta_run05_atingida=True`): a busca exata L1 top-10 vetorizada em AVX2 inteiro derruba o Regime D de `0,1125 ms` (`run_04`) para **`0,00767 ms` p50** (`7,67 µs`), **`9,76×` mais rápida que `Euc-C + L2`** (`0,0749 ms`) e **`14,65×` mais rápida que a `run_04`**, com `recall@10 = 1.0` e equivalência exata `100%`.

## 1. Implementação

- **`src/kernel_axia_q16_v5.c`**: kernel v4 integral (codificação `AnisoCSD2-16`, `DualSparse`, `p_i`, parada Δ, `CoordFreeze`, Zero-Delta, batch AVX2 64) + `axia_q16_topk_l1_avx2`:
  - distância L1 em `int32` Q16.16 sobre `d=32` com **4 vetores `__m256i`** por nó (`vpsubd` + `vpabsd` + `vpaddd` + soma horizontal);
  - buffer top-k (até 64) em C puro ordenado por `(distância, índice)`, inserção por deslocamento, **`0` multiplicações**;
  - desempate exato por menor índice (idêntico a `np.lexsort((arange(N), dist))`).
- **`src/build_native_v5.py`**: compila apenas `build/axia_q16_v5.dll` e `build/kernel_axia_q16_v5.s` com `ziglang cc` (clang 22.1.8, `-O3 -march=native -shared/-S`), **sem tocar nas DLLs/resultados v3/v4** (os parâmetros vêm de `resultados/run_04/model_params_v4.npz`, leitura apenas).
- **`src/axia_v5_runtime.py`**: runtime `ctypes` (`AxiaQ16V5`) com codificação estática/adaptativa, busca `topk_l1`/`topk_l1_batch` e referência L1 bruta `raw_l1_topk_reference`.

## 2. Auditoria `0` MULs e validação

| Item | Resultado |
| --- | --- |
| Região auditável da fonte (`BEGIN/END_NO_MUL_INFERENCE`) | `0` `*`, `0` tokens `mul*`; `axia_q16_topk_l1_avx2` presente |
| Assembly `kernel_axia_q16_v5.s` | **27.328 linhas**, **`mul_instructions_total = 0`** em toda a DLL (codificação + busca) |
| Trecho da função top-k | 710 linhas, `vpabsd=4`, `vpsubd=4`, `vpaddd=10`, `topk_uses_avx2_int=True` |
| v5 vs `q16_ref_v4` (estático) | erro máximo **`0.0`** (bit-exato) |
| v5 vs `q16_ref_v4` (adaptativo+CF) | erro máximo **`0.0`**, passos `165 == 165`, `rows_full/rows_eff` idênticos |
| Top-10 vs referência L1 bruta (64 queries + 8 queries codificadas no córtex, índice de 2.600 nós) | `exact_match_rate = 1.0`, **`recall@10 = 1.0`** |
| `euc_fp32_c` vs PyTorch (sanidade) | `1,19e-7 < 1e-3` |

## 3. Benchmarks (100k consultas; A/B 1 thread; C multi-thread batch=64)

| Regime | Modelo | Latência média (µs/consulta) / Throughput |
| --- | --- | ---: |
| **A — batch=1** | Euc FP32 C | `2,4179 µs` |
| | Euc FP32 PyTorch | `22,6113 µs` |
| | Axia v5 static R8 | `0,5713 µs` |
| | **Axia v5 Adapt+CF** | **`0,4525 µs`** |
| | Axia v5 Zero-Delta | `0,3419 µs` |
| **B — batch=64** | Euc FP32 C | `2,0584 µs` |
| | Euc FP32 PyTorch | `0,5660 µs` |
| | Axia v5 static R8 | `0,2086 µs` |
| | **Axia v5 Adapt+CF** | **`0,1077 µs`** |
| | Axia v5 Zero-Delta | `0,0442 µs` |

| Regime C (batch=64) | 1T | 4T | 8T |
| --- | ---: | ---: | ---: |
| Axia v5 Adapt+CF | `9,21M q/s` | **`23,38M q/s`** | `15,98M q/s` |
| Euc FP32 C | `0,49M q/s` | `1,93M q/s` | `3,09M q/s` |

## 4. Regime D — Ponta-a-ponta em 2.600 nós reais (`axia_full_ast_large`)

| Pipeline | p50 | p95 | Throughput | Speedup p50 |
| --- | ---: | ---: | ---: | ---: |
| `Axia v4 run_04` (busca L1 em NumPy) | `0,11245 ms` | `0,12161 ms` | `8.746 q/s` | — |
| **`Axia v5` Adapt+CF + top-10 AVX2 (C)** | **`0,00767 ms`** (`7,67 µs`) | **`0,00813 ms`** | **`128.985 q/s`** | **`14,65×` vs run_04** |
| `Euc-C` + busca L2 (`run_05` re-medida) | `0,07486 ms` | `0,07578 ms` | `13.422 q/s` | — |

- **Axia v5 vs Euc-C + L2:** **`9,76×` mais rápido** em p50; atinge com folga a meta `< 0,069 ms` p50.
- **Índice:** 2.600 nós reais de `axia_full_ast_large`, construção `0,00095s`; consulta = codificação adaptativa em lote + top-10 exato AVX2, `recall@10 = 1.0`.

## 5. Reprodutibilidade

- **Build:** `python src/build_native_v5.py` (somente v5; preserva v3/v4).
- **Benchmark:** `python src/run_microkernel_run05.py`.
- **Testes:** `python -m pytest src/test_exp002c_run05.py -q` (3/3).
- **Dependência:** lê `resultados/run_04/model_params_v4.npz` sem alterar nenhum arquivo das rodadas `run_01..run_04`.
