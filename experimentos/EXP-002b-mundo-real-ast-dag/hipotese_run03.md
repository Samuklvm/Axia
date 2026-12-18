# Hipótese — `EXP-002b run_03`: Mundo Real + Escala Grande (`axia_full_ast_large`) com o Campeão v8

- **ID:** `EXP-002b-mundo-real-ast-dag` (`run_03`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..08`, `EXP-002b/resultados/run_01..02`, `EXP-002c/resultados/run_01..02`
- **Seeds:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Motivação

A `run_02` confirmou o **Portão 2** com o campeão v7 em dois datasets (`axia_real_ast` e `noisy_dag_n600`): `0.6953 KB = 2.838%` (`35.23×` menos bits que `Euc-FP32 d=64`), `MUL=0`, `mAP_zeroshot` no DAG `0.302±0.020` contra `0.070±0.003` do Euc (`4.3×`) e `0.125` do Static. A `run_03` leva o **melhor campeão da `run_08`** (`DualSparse + IsoCSD-16 v8 + p_i + tau0=4.0`, `5728.16 bits = 0.6992 KB = 2.854%`, `MUL=0`) ao mundo real e adiciona o dataset de escala grande **`axia_full_ast_large`** (≥2.500 nós extraídos de toda a base `.py` do repositório Axia), verificando se a fronteira de memória/zero-shot se mantém e se há ganho sobre a `run_02`.

## 2. Formulações

- **Datasets:** `axia_real_ast` (~800 nós) e `noisy_dag_n600` (600 nós, DAG ruidoso) idênticos à `run_01/run_02`; novo `axia_full_ast_large` montado deterministicamente a partir dos ASTs de **todos** os arquivos `.py` do repositório (sem `.venv`/`__pycache__`), com raiz virtual `AxiaRoot` → `File` → nós AST reais em pré-ordem, alvo `2.500–2.600` nós (implementação atual: `2600` nós, `2599` arestas, profundidade `13`, `b_effective≈1.80`), features reais hasheadas (tipo AST, arquivo, profundidade, grau, pai) normalizadas para RMS `2.0`; nós indexados em ordem topológica (pai < filho).
- **Zero-shot:** 15% dos nós (raiz excluída, máscara determinística seed `2026`) escondidos de todos os pares de treino/validação (`build_visible_splits` 80/20 apenas entre visíveis); métricas zero-shot avaliadas somente nesses nós nunca vistos.
- **Modelos comparados:** melhor campeão da `run_08` (selecionado pelo resumo real da `run_08`), controle `Hyp-T3-Shift-Static-v8` (`d=32`) e baseline `Euc-FP32-Static` (`d=64`, `c=0.0`), todos com a perda v8 e `450` passos.
- **Seleção de `c`:** para cada `(dataset, modelo, seed)` e `c ∈ {0.05, 0.1, 0.25}`, escolhe-se o `c` de maior `J_visible = mAP_visible - 0.5*distortion_val_visible` usando **apenas** nós/pares visíveis (zero vazamento); métricas zero-shot são reportadas para o `c` escolhido sem participar da seleção. `Euc-FP32 d=64` é fixo em `c=0.0`.
- **Grade:** 3 datasets × [(2 modelos hiperbólicos × 3 curvaturas × 3 seeds) + (3 seeds Euc)] = **63 treinos**.
- **Métricas:** `mAP_zeroshot`, `distortion_zeroshot`, `ancestry_auc_zeroshot`, `mAP_visible`, `distortion_val_visible`, `J_visible`, `effective_kb`, `bits_pct_vs_euc64`, `MUL=0`, `0 NaN`, além de comparação direta com `run_02`.

## 3. Critérios e alvos falsificáveis (Portão 2 + metas run_03)

1. **Portão 2 (fronteira de memória/eficiência):** em cada dataset, o campeão v8 mantém `>35×` menos bits que `Euc-FP32 d=64` (`<2.9%`), `MUL=0`, e não é dominado pelo Euc na fronteira completa (mAP, distorção, AUC, bits).
2. **Generalização zero-shot:** reportar mAP/distorção/AUC zero-shot nos três datasets, com comparação explícita contra `run_02` (mesmo protocolo).
3. **Metas quantitativas run_03:** (i) medir a queda de distorção zero-shot vs `run_02` em cada dataset; (ii) manter no DAG ruidoso liderança zero-shot `>4×` sobre `Euc-FP32 d=64`; (iii) confirmar que `axia_full_ast_large` (≥2.500 nós) é viável no orçamento (`450` passos, `0 NaN`) e reportar a fronteira completa.

Veredito honesto em `conclusao_run03.md` com os números reais de `resultados/run_03/`.
