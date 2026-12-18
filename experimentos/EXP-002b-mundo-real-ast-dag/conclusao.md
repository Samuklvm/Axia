# Conclusão — `EXP-002b`: Choque de Mundo Real (ASTs da Axia + DAG Ruidoso + Zero-Shot)

- **Rodada:** `resultados/run_01/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Protocolo:** 18 treinos (2 datasets × 3 modelos × 3 seeds), 400 passos, `AdamW lr=0.04`, perda v6 (`λ_dist=1.15`, `λ_anc=0.90`, `λ_rad_anc=0.25`, `m_rad=0.10`, `λ_gromov=0.15`), `c=0.25` hiperbólico fixo (Euc `c=0.0`), batch v6 60/20/20 apenas nos nós visíveis (80/20), 15% dos nós (raiz excluída) escondidos de treino/validação para avaliação **zero-shot**.
- **Tempo:** `153.5s` em 4 workers.
- **Integridade:** `EXP-001/resultados/*` e `EXP-002/resultados/run_01..05` não foram tocados por esta rodada (nenhum arquivo desses diretórios é escrito pelo código da `EXP-002b`).
- **Testes:** `pytest src/test_exp002b.py` — `1/1` aprovado (shapes/features reais, DAG com >25% multi-pai, raiz visível, zero vazamento nos splits, métricas zero-shot finitas e determinísticas).

## 1. Datasets

| Dataset | Nós | Arestas | Profundidade máx. | $b_{\text{ef}}$ | Nós escondidos (zero-shot) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `axia_real_ast` (ASTs reais do repo Axia) | 800 | 799 | 11 | 1.954 | 120 (15%) |
| `noisy_dag_n600` (DAG com ~25% multi-pai, 10% ruído gaussiano) | 600 | 814 | 44 | 1.801 | 90 (15%) |

## 2. Resultados principais (média ± desvio entre 3 seeds)

### 2.1 `axia_real_ast`

| Modelo | mAP (todos) | mAP zero-shot | Distorção zero-shot | AUC anc. zero-shot | Distorção val. visível | MAE LCA | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `FWHT-SparseBanach7-Iso16-R8` | 0.2020 ± 0.0073 | 0.1963 ± 0.0056 | 0.5710 ± 0.0271 | 0.9815 ± 0.0013 | 0.5890 ± 0.0282 | 1.618 ± 0.011 | **0.6953 / 2.838%** | **0** |
| `Hyp-T3-Shift-Static-v6` (controle) | 0.2329 ± 0.0243 | 0.2305 ± 0.0280 | 0.4057 ± 0.0368 | 0.9812 ± 0.0026 | 0.4136 ± 0.0381 | 1.206 ± 0.052 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static` ($d=64$) | **0.3640 ± 0.0160** | **0.2838 ± 0.0088** | **0.1858 ± 0.0025** | **0.9828 ± 0.0024** | **0.1719 ± 0.0030** | **0.568 ± 0.025** | 24.5 / 100% | 6144 |

### 2.2 `noisy_dag_n600`

| Modelo | mAP (todos) | mAP zero-shot | Distorção zero-shot | AUC anc. zero-shot | Distorção val. visível | MAE LCA | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `FWHT-SparseBanach7-Iso16-R8` | 0.2576 ± 0.0159 | **0.2366 ± 0.0195** | 0.5662 ± 0.0011 | 0.8456 ± 0.0037 | 0.5719 ± 0.0035 | 7.291 ± 0.247 | **0.6953 / 2.838%** | **0** |
| `Hyp-T3-Shift-Static-v6` (controle) | 0.2041 ± 0.0151 | 0.1826 ± 0.0244 | 0.6921 ± 0.0101 | 0.9142 ± 0.0042 | 0.6892 ± 0.0124 | 4.233 ± 0.127 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static` ($d=64$) | **0.4282 ± 0.0148** | 0.0581 ± 0.0118 | **0.4353 ± 0.0111** | **0.8984 ± 0.0098** | **0.1934 ± 0.0026** | **2.889 ± 0.048** | 24.5 / 100% | 6144 |

- **Memória:** o `FWHT-SparseBanach7-Iso16-R8` ocupa `5696.16 bits = 0.6953 KB = 2.838%` de `Euc-FP32 d=64` (`24.5 KB`), isto é, **35.23× menos bits** (`>25×`), com `total_layer_muls=0` em 18/18 execuções e `0 NaN`.
- **Zero-shot de nós inteiros:** no `axia_real_ast`, a degradação zero-shot é pequena em mAP (`0.2020→0.1963`) e AUC (`0.9815`), mas a distorção continua alta (`0.571`). No `noisy_dag_n600`, o `Euc-FP32` **colapsa em zero-shot** (mAP `0.4282→0.0581`), enquanto o `FWHT` mantém `0.2366` (melhor mAP zero-shot dos três) e `AUC 0.846`; porém o `Euc-FP32` continua muito melhor em distorção (`0.435` vs `0.566`), LCA (`2.89` vs `7.29`) e no split visível (`0.193` vs `0.572`).
- **Controle `Static-v6`:** supera o `FWHT` em `axia_real_ast` (mAP `0.233` vs `0.202`, dist `0.406` vs `0.571`, LCA `1.21` vs `1.62`) e fica atrás no `noisy_dag_n600` (mAP `0.204` vs `0.258`, dist `0.692` vs `0.566`, AUC `0.914` vs `0.846`). Ou seja, não há dominância consistente entre os dois modelos ternários.

## 3. Critério falsificável (Portão 2) — **CONFIRMADO APENAS NA FRONTEIRA COMPLETA (MEMÓRIA/MUL=0), COM RESSALVAS SEVERAS DE ACURÁCIA**

O critério pré-registrado separa duas fronteiras:

1. **Fronteira completa (mAP, distorção, ancestralidade, bits, MULs):** `FWHT-SparseBanach7-Iso16-R8` **não é dominado** pelo `Euc-FP32 d=64` em nenhum dos dois datasets, pois vence em bits (`35.23×` menos) e MULs (`0` vs `6144`), apesar de perder em acurácia/distorção no `axia_real_ast` e em distorção/LCA no DAG; no `noisy_dag_n600` vence também em mAP zero-shot e AUC zero-shot. Critério formal do orquestrador: `portao2_confirmado=True` para ambos os datasets.
2. **Fronteira apenas de acurácia (mAP, distorção, AUC):**
   - `axia_real_ast`: **`Euc-FP32` domina** o `FWHT` nas três métricas zero-shot e nas métricas visíveis (`mAP_zs 0.284 > 0.196`, `dist_zs 0.186 < 0.571`, `AUC_zs 0.983 > 0.981`). O `FWHT` também perde para o `Static-v6` em todas as métricas de acurácia/distorção.
   - `noisy_dag_n600`: **sem dominância pura nas métricas zero-shot** — `FWHT` vence em mAP zero-shot (`0.237` vs `0.058`), enquanto `Euc` vence em distorção zero-shot (`0.435` vs `0.566`) e AUC zero-shot (`0.898` vs `0.846`); no split visível e em LCA, `Euc` vence (`dist 0.193` vs `0.572`, `LCA 2.89` vs `7.29`, `mAP 0.428` vs `0.258`).

**Veredito honesto:** o Portão 2 é confirmado **somente sob o critério multi-objetivo completo** (o modelo é Pareto-não-dominado por consumir `2.838%` dos bits e `MUL=0`, com `35.23×` menos bits que o `Euc-FP32 d=64`). Na fronteira de acurácia pura, o `FWHT-SparseBanach7-Iso16-R8` **não empata nem supera** o `Euc-FP32 d=64`: perde em `axia_real_ast` de forma clara e vence apenas em mAP zero-shot no `noisy_dag_n600`. Além disso, o resultado é confundido por um **colapso de treino da perda v6** (ver §4): o modelo FWHT treinado sob a perda v6 apresenta mAP/distorção/LCA degradados em relação ao que a mesma arquitetura atinge sob a perda v5 em árvores sintéticas.

## 4. Diagnóstico: a perda v6 colapsa parcialmente o treino também nos datasets reais

- O modelo `FWHT` treinado com a perda v6 terminou com `r_tilde` baixo, `alpha` na faixa mínima da tabela `IsoCSD-16` e distorção `0.57–0.59` nos dois datasets; o controle `Static-v6` sofreu menos, mas também ficou abaixo do baseline euclidiano.
- Diagnósticos controlados na `EXP-002 run_06` (ver `conclusao_run06.md`) mostram que o mesmo colapso ocorre com o modelo da `run_05` (sem FWHT, sem `g_spec`, leitura `IsoCSD` de 3 termos) quando treinado com a perda v6, e **não ocorre** com a perda v5 (`λ_dist=1.5`, `λ_anc=0.55`, batch 70/15/15). Portanto, a causa dominante é o peso elevado de ancestralidade (`λ_anc=0.90` + `λ_rad_anc=0.25`, 60/20/20) sobre a geometria, e não a arquitetura FWHT/IsoCSD-16 em si.
- Como a `EXP-002b` usa exatamente a perda v6 pré-registrada, os números acima são reportados sem retreino; uma reavaliação futura com a perda estabilizada (ex.: `λ_dist≥1.5`, `λ_anc≤0.6` ou margem radial calibrada) é necessária antes de considerar o Portão 2 fechado em acurácia.

## 5. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_realworld.py --workers 4` (a partir de `experimentos/EXP-002b-mundo-real-ast-dag/`).
- **JSON oficial:** `resultados/run_01/resultado_exp002b_run_01.json`
- **CSV:** `resultados/run_01/resumo_002b.csv`
- **Gráficos (2):** `resultados/run_01/grafico_01_mundo_real_zero_shot.png`, `resultados/run_01/grafico_02_pareto_memoria_zero_shot.png`
- **Código:** `src/datasets_real.py` (`build_axia_real_ast`, `build_noisy_dag_n600`, `make_hidden_mask`, `build_visible_splits`), `src/run_realworld.py` (`zero_shot_metrics`, grade, agregação, critério Portão 2), `src/test_exp002b.py`.
- **Hipótese:** `hipotese.md`.
