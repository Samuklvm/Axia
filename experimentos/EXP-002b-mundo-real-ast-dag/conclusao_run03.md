# Conclusão — `EXP-002b run_03`: Mundo Real + Escala Grande (`axia_full_ast_large`, 2.600 nós) com o Campeão v8

- **Rodada:** `resultados/run_03/` (preserva `run_01/` e `run_02/`)
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Modelo campeão:** `Hyp-T3-SB5-Dual10-Iso16-R8` (melhor da `EXP-002 run_08`: maior mAP `0.9521`, melhor `J=mAP−0.5·dist=0.7927`, `0.6992 KB = 2.854%` bits, `MUL=0`); controle `Hyp-T3-Shift-Static-v8`; baseline `Euc-FP32-Static` (`d=64`, `24.5 KB`).
- **Protocolo:** 63 treinos = 3 datasets × [(2 modelos hiperbólicos × 3 curvaturas `{0.05,0.1,0.25}` × 3 seeds = 18) + 3 seeds `Euc`] = 63; 450 passos, perda v8 (`λ_dist=1.50, λ_anc=0.90, λ_rad_anc=0.15, m_rad=0.08, λ_gromov=0.18, casca [0.74,0.96], tau0=4.0, p_i∈{1,2}`), `15%` dos nós escondidos (máscara seed `2026`, raiz excluída), seleção de `c` por `J_visible = mAP_visible − 0.5·distortion_val_visible` estritamente nos nós visíveis (zero vazamento zero-shot).
- **Tempo:** `254.4s` (~4,2 min) em 10 workers.
- **Estabilidade:** `0 NaN` em **63/63**; `MUL=0` em **54/54** treinos hiperbólicos (Euc tem 6.144 MULs por desenho); `MUL=0` em **9/9** execuções selecionadas do campeão (3 datasets × 3 seeds).
- **Testes:** `pytest src/test_exp002b_run02.py src/test_exp002b_run03.py` — **3/3 aprovados** (novos: `axia_full_ast_large` com `2.600 ≥2.500` nós, árvore conexa `2.599` arestas, topologia pai<filho, `15%` ocultos sem vazamento em treino/validação; configuração run_03 usa campeão v8 + 3 datasets).
- **Integridade:** SHA-256 de todos os resultados anteriores inalterado (`180/180` no snapshot da sessão); `run_01/run_02` preservados.

## 1. Dataset novo `axia_full_ast_large`

- Construído deterministicamente a partir dos ASTs de **todos** os arquivos `.py` do repositório Axia (excluindo `.venv`, `__pycache__`, `.pytest_cache`), em ordem alfabética, com raiz virtual `AxiaRoot → File → nós AST reais` em pré-ordem até o alvo de `2.500–2.600` nós.
- **Métricas:** `2.600` nós, `2.599` arestas (árvore conexa), profundidade máxima `13`, `b_effective=1.8446`, `390` nós ocultos (`15,0%`), features reais hasheadas por tipo AST/arquivo/profundidade/grau/pai, RMS `2.0`.
- Viabilidade: as 21 execuções no dataset grande (18 hiperbólicas + 3 Euc) completaram em `450` passos com `0 NaN` dentro do orçamento total de `254.4s`.

## 2. Resultados principais (média ± desvio entre 3 seeds, `c` selecionado por seed)

### 2.1 `axia_real_ast` (800 nós; 120 ocultos)

| Modelo | `c` por seed (42/137/2026) | `J_visible` | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-Iso16-R8` (v8) | `0.1 / 0.05 / 0.1` | −0.136 | 0.147 | **0.1326 ± 0.0112** | 0.5457 ± 0.0164 | 0.9739 ± 0.0051 | 0.5668 | 1.595 | **0.6992 / 2.854%** | **0** |
| `Hyp-T3-Shift-Static-v8` | `0.05 / 0.05 / 0.1` | +0.115 | 0.268 | 0.2594 ± 0.0057 | **0.2958 ± 0.0119** | **0.9807 ± 0.0011** | 0.307 | 1.044 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static d=64` | `0.0` fixo | **+0.312** | **0.392** | **0.2956 ± 0.0292** | **0.1757 ± 0.0044** | 0.9755 ± 0.0051 | **0.159** | **0.547** | 24.5 / 100% | 6144 |
| `SparseBanach7-Iso16` v7 (`run_02`, ref.) | `0.05 / 0.1 / 0.1` | −0.048 | 0.229 | 0.1899 ± 0.011 | 0.5349 | 0.9790 | 0.555 | 1.579 | 0.6953 / 2.838% | 0 |
| `Static-v7` (`run_02`, ref.) | `0.05 / 0.1 / 0.1` | +0.092 | 0.257 | 0.2552 ± 0.023 | 0.3194 | 0.9811 | 0.330 | 1.075 | 0.7066 / 2.884% | 0 |

### 2.2 `noisy_dag_n600` (600 nós, 814 arestas; 90 ocultos)

| Modelo | `c` por seed (42/137/2026) | `J_visible` | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-Iso16-R8` (v8) | `0.25 / 0.05 / 0.1` | **−0.041** | 0.343 | **0.3065 ± 0.0097** | 0.7662 ± 0.0023 | 0.8439 ± 0.0023 | 0.768 | 5.558 | **0.6992 / 2.854%** | **0** |
| `Hyp-T3-Shift-Static-v8` | `0.1 / 0.05 / 0.1` | −0.084 | 0.200 | 0.1347 ± 0.0085 | 0.5850 ± 0.0246 | **0.9063 ± 0.0038** | 0.569 | 4.132 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static d=64` | `0.0` fixo | **+0.457** | **0.549** | 0.0697 ± 0.0091 | **0.4445 ± 0.0115** | 0.8938 ± 0.0034 | **0.184** | **2.854** | 24.5 / 100% | 6144 |
| `SparseBanach7-Iso16` v7 (`run_02`, ref.) | `0.25 / 0.25 / 0.25` | −0.048 | 0.337 | 0.3025 ± 0.020 | 0.7682 | 0.8706 | 0.770 | 5.791 | 0.6953 / 2.838% | 0 |
| `Static-v7` (`run_02`, ref.) | `0.1 / 0.05 / 0.05` | −0.089 | 0.210 | 0.1255 ± 0.015 | 0.6097 | 0.9085 | 0.598 | 4.388 | 0.7066 / 2.884% | 0 |

### 2.3 `axia_full_ast_large` (2.600 nós, 2.599 arestas, prof. 13; 390 ocultos)

| Modelo | `c` por seed (42/137/2026) | `J_visible` | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-Iso16-R8` (v8) | `0.25 / 0.1 / 0.05` | −0.269 | 0.066 | **0.0641 ± 0.0065** | 0.6673 ± 0.0204 | 0.9698 ± 0.0013 | 0.669 | 1.362 | **0.6992 / 2.854%** | **0** |
| `Hyp-T3-Shift-Static-v8` | `0.05 / 0.05 / 0.1` | −0.095 | 0.092 | 0.0825 ± 0.0127 | 0.3797 ± 0.0202 | 0.9846 ± 0.0015 | 0.374 | 0.741 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static d=64` | `0.0` fixo | **+0.111** | **0.234** | **0.2003 ± 0.0029** | **0.2479 ± 0.0016** | **0.9932 ± 0.0006** | **0.245** | **0.553** | 24.5 / 100% | 6144 |

- **Leitura dos resultados:** no AST real e no AST grande o campeão v8 fica atrás do `Static-v8` e do `Euc` em mAP/distorção/LCA; no DAG ruidoso o v8 mantém a inversão zero-shot (mAP zero-shot muito acima do Euc), com ligeiro ganho sobre a `run_02` (`0.3025→0.3065`, `+0.0040`) e AUC menor (`0.8706→0.8439`). No dataset grande (`2.600` nós), o v8 atinge AUC zero-shot `0.9698`, mas mAP `0.0641` e distorção `0.6673` ficam atrás do controle (`0.0825/0.3797`) e do Euc (`0.2003/0.2479`).

## 3. Critério falsificável (Portão 2) — **CONFIRMADO** na fronteira completa (memória/`MUL=0`) + alvos `run_03`

| Dataset | Razão de bits `Euc/Axia` | Memória `>35×` + `MUL=0` | Euc domina Pareto completo? | Acurácia pura: Euc domina? | `mAP_zs` Axia > Euc? | Portão 2 |
| --- | ---: | :---: | :---: | :---: | :---: | :---: |
| `axia_real_ast` | **35.038×** | ✓ | Não | Sim (mAP/dist/LCA/AUC) | Não (`0.1326` vs `0.2956`) | **Confirmado** |
| `noisy_dag_n600` | **35.038×** | ✓ | Não | Não (troca: Axia ganha mAP_zs; Euc ganha dist/LCA/AUC) | **Sim (`0.3065` vs `0.0697`) → `4.40×`** | **Confirmado** |
| `axia_full_ast_large` | **35.038×** | ✓ | Não | Sim (mAP/dist/LCA/AUC) | Não (`0.0641` vs `0.2003`) | **Confirmado** |

- **Portão 2 (`portao2_confirmado=True` nos 3 datasets):** o campeão v8 mantém `0.6992 KB = 2.854%` (`35.038×` menos bits que `Euc-FP32 d=64`, acima de `35×` por margem estreita), `MUL=0` em 54/54 treinos hiperbólicos e não é dominado pelo Euc na fronteira completa (bits extremos). Na fronteira de acurácia pura, o Euc domina em `axia_real_ast` e `axia_full_ast_large`; no `noisy_dag_n600` há troca (Axia vence mAP zero-shot; Euc vence dist/AUC/LCA).
- **Alvo “liderança zero-shot >4× no DAG”:** **ATINGIDO** — `0.3065 / 0.0697 = 4.40×` (contra `4.3×` da `run_02`).
- **Alvo “queda de distorção zero-shot vs `run_02`”:** **NÃO ATINGIDO de forma relevante** — em `axia_real_ast` a distorção subiu `0.5349 → 0.5457` (`+0.0108`, +2,0%); em `noisy_dag_n600` caiu apenas `0.7682 → 0.7662` (`−0.0020`, −0,26%, praticamente empate); o dataset novo não tem baseline `run_02` e registra `0.6673`, pior que `Static-v8` (`0.3797`) e `Euc` (`0.2479`). O `DualSparse`+v8, portanto, **não** trouxe a redução de distorção esperada em mundo real — o padrão é o mesmo da `run_08` (geometria radial do laço isotrópico ainda deslocada e sem contraste radial por profundidade).

## 4. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_realworld_run03.py --workers 10` (a partir de `experimentos/EXP-002b-mundo-real-ast-dag/`).
- **JSON:** `resultados/run_03/resultado_exp002b_run_03.json`.
- **CSVs:** `resumo_002b_run03.csv`, `selecao_c_run03.csv`.
- **Gráficos (3):** `grafico_01_mundo_real_run03_vs_run02.png`, `grafico_02_pareto_memoria_run03.png`, `grafico_03_selecao_c_visivel_run03.png`.
- **Hipótese:** `hipotese_run03.md`; **código:** `src/run_realworld_run03.py`, `src/datasets_real.py` (`build_axia_full_ast_large`), `src/test_exp002b_run03.py`; `run_01/run_02` preservadas intactas.
