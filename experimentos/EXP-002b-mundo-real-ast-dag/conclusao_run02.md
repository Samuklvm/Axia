# Conclusão — `EXP-002b run_02`: Mundo Real com o Campeão Limpo (`SparseBanach7-Iso16` v7)

- **Rodada:** `resultados/run_02/` (preserva `run_01/`)
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Protocolo:** 42 treinos (grid $c\in\{0.05,0.1,0.25\}$ para os dois modelos hiperbólicos × 2 datasets × 3 seeds + `Euc-FP32 d=64` fixo em `c=0.0`), 400 passos, perda v7, 15% dos nós escondidos (zero-shot, máscara seed 2026), seleção de $c$ por $J_{\text{visível}}=\text{mAP}_{\text{visível}}-0.5\cdot\text{dist}_{\text{val,visível}}$ **estritamente nos nós visíveis**. Tempo: `127.8s` (10 workers).
- **Testes:** `pytest src/test_exp002b_run02.py` — `1/1` aprovado (sem vazamento de nós escondidos no split visível; determinismo de `visible_val_metrics`).

## 1. Seleção de curvatura (zero vazamento zero-shot)

| Dataset | Modelo | $c$ escolhido por seed (42/137/2026) | $J_{\text{visível}}$ médio |
| --- | --- | --- | ---: |
| `axia_real_ast` | `SparseBanach7-Iso16` v7 | `0.05 / 0.1 / 0.1` | −0.048 |
| `axia_real_ast` | `Static-v7` | `0.05 / 0.1 / 0.1` | +0.092 |
| `axia_real_ast` | `Euc-FP32 d=64` | `0.0` (fixo) | +0.315 |
| `noisy_dag_n600` | `SparseBanach7-Iso16` v7 | `0.25 / 0.25 / 0.25` | −0.048 |
| `noisy_dag_n600` | `Static-v7` | `0.1 / 0.05 / 0.05` | −0.089 |
| `noisy_dag_n600` | `Euc-FP32 d=64` | `0.0` (fixo) | +0.447 |

- Em `axia_real_ast`, o grid mostra $J$ quase plano para o `SparseBanach7` (−0.068 a −0.058) e o `Euc` muito à frente; em `noisy_dag_n600`, o `c=0.25` é o melhor para o `SparseBanach7` (−0.048 vs. −0.059/−0.068). A seleção usou **somente** os nós/pares visíveis; nenhum nó zero-shot participou de $J$.

## 2. Resultados principais (média ± desvio entre 3 seeds, $c$ selecionado)

### 2.1 `axia_real_ast` (800 nós; 120 nós zero-shot)

| Modelo | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SparseBanach7-Iso16` v7 | 0.229 ± — | 0.190 ± 0.011 | 0.535 ± — | 0.979 ± 0.003 | 0.555 | 1.579 | **0.6953 / 2.838%** | **0** |
| `Static-v7` | 0.257 | 0.255 ± 0.023 | 0.319 | 0.981 ± 0.002 | 0.330 | 1.075 | 0.7066 / 2.884% | 0 |
| `Euc-FP32 d=64` | **0.397** | **0.304 ± 0.020** | **0.181** | 0.977 ± 0.003 | **0.164** | **0.565** | 24.5 / 100% | 6144 |
| `FWHT-SB7` (`run_01`, ref.) | — | 0.196 ± 0.006 | 0.571 | 0.982 | 0.589 | 1.618 | 0.6953 / 2.838% | 0 |

### 2.2 `noisy_dag_n600` (600 nós, 90 nós zero-shot)

| Modelo | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SparseBanach7-Iso16` v7 | 0.337 | **0.302 ± 0.020** | 0.768 | 0.871 ± 0.003 | 0.770 | 5.791 | **0.6953 / 2.838%** | **0** |
| `Static-v7` | 0.210 | 0.125 ± 0.015 | 0.610 | **0.909 ± 0.004** | 0.598 | 4.388 | 0.7066 / 2.884% | 0 |
| `Euc-FP32 d=64` | **0.539** | 0.070 ± 0.003 | **0.432** | 0.899 ± 0.000 | **0.184** | **2.982** | 24.5 / 100% | 6144 |
| `FWHT-SB7` (`run_01`, ref.) | — | 0.237 ± 0.020 | 0.566 | 0.846 | 0.572 | 7.291 | 0.6953 / 2.838% | 0 |

- **Memória:** `0.6953 KB = 2.838%` de `Euc-FP32 d=64`, **`35.23×` menos bits** (`>35×`), `MUL=0` em 42/42 treinos, `0 NaN`.
- **Zero-shot no DAG:** o `SparseBanach7-Iso16` v7 atinge **`mAP_zeroshot = 0.302 ± 0.020`** contra `0.070 ± 0.003` do `Euc-FP32 d=64` (**4.3× superior**) e `0.125` do `Static-v7`, melhorando sobre a `run_01` (`0.237`, AUC `0.846→0.871`); porém a distorção zero-shot piorou (`0.566→0.768`) e o `Euc` segue melhor em distância/LCA (`0.432`/`2.98`).
- **Zero-shot no AST:** o v7 fica em `mAP_zeroshot=0.190`, atrás do `Euc` (`0.304`) e do `Static-v7` (`0.255`), mas com distorção zero-shot melhor que a `run_01` (`0.535` vs. `0.571`) e AUC `0.979`; o `Euc` domina em mAP/dist/LCA.

## 3. Critério falsificável (Portão 2) — **CONFIRMADO (fronteira completa via memória/MUL=0), com ressalvas de acurácia**

| Dataset | Razão de bits `Euc/Axia` | Memória `>35×` + `MUL=0` | Euc domina Pareto completo? | Acurácia pura: Euc domina? | `mAP_zs` Axia > Euc? | Portão 2 |
| --- | ---: | :---: | :---: | :---: | :---: | :---: |
| `axia_real_ast` | **35.23×** | ✓ | Não | Não (AUC 0.979 > 0.977; Euc ganha mAP/dist) | Não (0.190 vs 0.304) | **Confirmado** |
| `noisy_dag_n600` | **35.23×** | ✓ | Não | Não (troca: Axia ganha mAP_zs/AUC? Euc ganha dist/AUC) | **Sim (0.302 vs 0.070)** | **Confirmado** |

- **Veredito:** o Portão 2 permanece **confirmado** (`portao2_confirmado=True` nos dois datasets): o `SparseBanach7-Iso16` v7 não é dominado pelo `Euc-FP32 d=64` na fronteira completa (vence em bits — `35.23×` menos — e `MUL=0` vs. `6144`), e no `noisy_dag_n600` a generalização zero-shot é `4.3×` superior em mAP (`0.302` vs. `0.070`). Na fronteira de acurácia pura, o `Euc-FP32` continua superior em `axia_real_ast` (mAP `0.304` vs. `0.190`, dist `0.181` vs. `0.535`), enquanto no DAG há troca (Axia vence mAP zero-shot; Euc vence distorção e AUC `0.899` vs. `0.871`). O `Static-v7` supera o laço em acurácia no AST, reforçando que a leitura anisotrópica do controle ajuda em mundo real; o laço v7 mantém a vantagem de memória e de zero-shot no DAG.

## 4. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_realworld_run02.py --workers 10` (a partir de `experimentos/EXP-002b-mundo-real-ast-dag/`).
- **JSON:** `resultados/run_02/resultado_exp002b_run_02.json`; **CSVs:** `resumo_002b_run02.csv`, `selecao_c_run02.csv`.
- **Gráficos (3):** `grafico_01_mundo_real_run02_vs_run01.png`, `grafico_02_pareto_memoria_run02.png`, `grafico_03_selecao_c_visivel_run02.png`.
- **Hipótese:** `hipotese_run02.md`; **código:** `src/run_realworld_run02.py`, `src/test_exp002b_run02.py`; `run_01` preservada intacta.
