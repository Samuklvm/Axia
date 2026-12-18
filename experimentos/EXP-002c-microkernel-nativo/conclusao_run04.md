# Conclusão — `EXP-002c run_04`: Micro-Kernel v4 (`AnisoCSD2-16` + AVX2 Inteiro + Multi-Thread + Busca 2.600 Nós)

- **Rodada:** `resultados/run_04/` (preserva `run_01..03/`)
- **Data de Execução:** 2026-12-18
- **Tempo:** `36,0s`
- **Compilador:** `ziglang==0.17.1` / clang 22.1.8, `-O3 -march=native -shared` (assembly `-S`); DLL `build/axia_q16_v4.dll`, assembly `build/kernel_axia_q16_v4.s` (26.245 linhas); kernels v3/legado v7 preservados.
- **Correção de seleção (bug da `run_03`):** `run_microkernel_run04.py` lê automaticamente o campeão da `EXP-002 run_09` na curvatura `c*_J` real selecionada para `bal_b2_L8` (`resultados_selecionados`, seed 42): **`Hyp-T3-SB7-Dual12-AnisoCSD2-R8`, `c*=0.05`**, treinado em 600 passos com `mAP_hard = 0,9569 ≥ 0,90` (smoke bloqueante confirmado; `distortion_val_hard=0,2944`, `5852,16 bits = 0,714375 KB = 2,9158%`, `p_i=2` em `4/32` coordenadas, `s2<0` em 5, `s2=0` em 8, `s2>0` em 19, `fixed_adds=512`, `adds_subs_R8=4088`, `MUL=0`).
- **Testes:** `pytest src/test_exp002c.py src/test_exp002c_run02.py src/test_exp002c_run03.py src/test_exp002c_run04.py` — **11/11 aprovados** (4 novos: fonte/assembly v4 sem multiplicações; equivalência exata de `AnisoCSD2-16` com `s2∈{-1,0,+1}` e `AnisoShift-8` `s2=0`; lote quebrado `n=50`, `p_i=2`, consulta única e Zero-Delta).

## 1. Auditoria dupla de `MUL=0` e validação numérica

- **Fonte (`kernel_axia_q16_v4.c`, região de inferência):** `0` `*`, `0` tokens `mul`.
- **Assembly (`kernel_axia_q16_v4.s`, 26.245 linhas):** **`0` instruções `mul/imul/pmul*/vpmul*/mulss/mulsd/vmul*`**; funções `axia_q16_load_params_v4`, `axia_q16_*_batch` e `axia_q16_*_one` presentes; instruções inteiras AVX2: `vpaddd=230`, `vpsubd=123`, `vpminsd=49`, `vpmaxsd=105`, `vpsravd=43`, `vpsllvd=41`, `vpabsd=29`, `vpblendvb=42`, `vblendvps=14`, `vpsignd=16`, `vpcmpgtd=28`.
- **DLL v4 vs PyTorch FP32 (256 consultas):** erro máx. `7,176e-5 < 1e-3`; **vs `q16_ref_v4`:** `0.0` bit-exato no estático e no adaptativo+`CoordFreeze` (`steps_sum=456` em ambos); Zero-Delta hit/miss ok; Euc C vs PyTorch `8,94e-8`.

## 2. Benchmark real (100.000 consultas, 1 thread, via `ctypes`)

| Modo | Regime A (batch=1) µs/consulta | Regime B (batch=64) µs/consulta |
| --- | ---: | ---: |
| `Euc-FP32 d=64` (C `-O3`) | 2,4225 | 2,0570 |
| `Euc-FP32 d=64` (PyTorch 1T) | 22,3383 | 0,5750 |
| `Axia-Q16 v4` R=8 fixo | 0,5760 | 0,2012 |
| **`Axia-Q16 v4` Adapt+CF** | **0,4343** | **0,1087** |
| **`Axia-Q16 v4` Zero-Delta** | **0,3484** | **0,0441** |

- **Comparação histórica:** Adapt+CF `0,4343 µs` (A) e `0,1087 µs` (B) vs `run_03` `0,4460/0,1110` e `run_02` `0,7513/0,3351`; Zero-Delta `0,3484/0,0441 µs` vs `run_03` `0,3433/0,0446`; Euc estável. O ganho vs `run_03` é modesto em A/B porque o campeão agora é `SB7-Dual12` (`K=7`, `core_nnz=223`) na curvatura real `c*=0.05` e `mAP=0,9569`, e não o modelo mais leve.
- **Portão 3:** `adaptive_beats_euc_c/pytorch` e `zero_beats_euc_c/pytorch` verdadeiros nos dois regimes (`portao3_confirmado=True`).
- **Adaptativo (2048 consultas):** `mean_steps=1,786`, `rows_full=117024`, `rows_effective=106760` (`8,77%` de linhas poupadas em $\varepsilon=0,15,\eta=0,05$), `converged_frac=1.0`.

## 3. Regime C — Escala Multi-Thread (`batch=64`)

| Threads | Axia v4 Adapt+CF (M q/s) | Axia µs/consulta equiv. | Euc-FP32 C (M q/s) | Euc µs/consulta equiv. |
| ---: | ---: | ---: | ---: | ---: |
| 1T | 9,18 | 0,1090 | 0,49 | 2,0470 |
| 4T | **21,49** | **0,0465** | 1,93 | 0,5192 |
| 8T | 15,41 | 0,0649 | **3,14** | **0,3190** |

- O Axia v4 escala de `9,18M` (1T) para **`21,49M q/s` em 4T** (ganho `2,34×`), mas **recua para `15,41M` em 8T** (contenção de memória/SMT em 12 threads lógicas e overhead de threads Python; o Euc escalou até 8T `3,14M`). Em 8T o Axia v4 ainda é `4,9×` mais rápido que o Euc C; o pico real medido é `21,49M q/s` (4T).

## 4. Regime D — Ponta-a-Ponta com Busca em Índice de 2.600 Nós

- Índice real: features do `axia_full_ast_large` (2.600 nós) codificadas offline em Q16 pelo kernel v4; consulta codificada com **Adapt+CF v4** + recuperação exata top-10 (L1 inteiro no espaço tangente, `add/sub only`, `recall@10=1.0` por definição) sobre o índice; 1.024 consultas em lotes de 64.
- **Axia v4 + busca L1:** p50 **`0,1125 ms`**, p95 **`0,1216 ms`**, throughput **`8.746 q/s`**.
- **Euc C + busca L2 float32:** p50 `0,0693 ms`, p95 `0,0793 ms`, throughput `14.067 q/s`.
- **Veredito honesto:** o pipeline ponta-a-ponta do Axia foi **mais lento** que o Euc neste protótipo porque o tempo é dominado pela varredura Python/NumPy por consulta (`2600×32` por linha) e não pela codificação Q16 (<0,05 µs/consulta); a codificação nativa é rápida, mas a busca em memória precisa ser vetorizada em C/AVX2 inteiro (e sem realocação Python por consulta) para realizar o ganho. Registrado como lacuna de engenharia para a Fase 4/5.

## 5. Reprodutibilidade e Arquivos

- **Comandos:** `python src/build_native.py`; `python src/run_microkernel_run04.py` (a partir de `experimentos/EXP-002c-microkernel-nativo/`).
- **JSON:** `resultados/run_04/resultado_exp002c_run_04.json`; **CSV:** `latencia_microkernel_run04.csv`; **gráficos:** `grafico_01_latencia_metal_run04.png`, `grafico_02_multithread_busca2600_run04.png`; **parâmetros exportados:** `resultados/run_04/model_params_v4.npz` (consumido pelo roteador `Axia-Q16 v4` da Fase 4/5).
- **Código:** `src/kernel_axia_q16_v4.c`, `src/q16_ref_v4.py`, `src/run_microkernel_run04.py`, `src/test_exp002c_run04.py`, `src/build_native.py`, `build.ps1`, `Makefile`; `run_01..03` preservadas intactas.
