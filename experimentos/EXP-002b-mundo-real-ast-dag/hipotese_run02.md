# Hipótese — `EXP-002b run_02`: Mundo Real com o Campeão Limpo (`SparseBanach7-Iso16` v7)

- **ID:** `EXP-002b-mundo-real-ast-dag` (`run_02`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..07`, `EXP-002b/resultados/run_01`, `EXP-002c/resultados/run_01..02`
- **Seeds:** `[42, 137, 2026]`

## 1. Motivação

A `run_01` sofreu com o ciclo de período 2 da `FWHT-16` e a curvatura fixa `c=0.25`; em `noisy_dag_n600` o modelo `0.695 KB` (`MUL=0`) já cravou `mAP_zeroshot = 0.237` contra `0.058` do `Euc-FP32 d=64` (`4.1×` com `35.2×` menos memória). A `run_02` reavalia o campeão limpo da `run_07` (`SparseBanach7-Iso16-R8`, autônomo no tempo, sem FWHT/g_spec) contra `Hyp-T3-Shift-Static-v7` e `Euc-FP32 d=64`, selecionando a curvatura `c ∈ {0.05, 0.1, 0.25}` pelo escore composto $J$ **estritamente na validação visível** (zero vazamento dos nós zero-shot).

## 2. Formulações

- **Datasets:** `axia_real_ast` (ASTs reais do repo Axia, 800 nós, 799 arestas, profundidade 11) e `noisy_dag_n600` (600 nós, 814 arestas, profundidade 44, ~25% multi-pai, 10% ruído gaussiano), idênticos à `run_01`.
- **Zero-shot:** 15% dos nós (raiz excluída, máscara determinística seed 2026) escondidos de todos os pares de treino/validação (`build_visible_splits` 80/20 visível); métricas zero-shot avaliadas nesses nós nunca vistos.
- **Seleção de $c$:** para cada `(dataset, modelo, seed)` e $c\in\{0.05,0.1,0.25\}$, treina-se 400 passos com a perda v7 e calcula-se $J_{\text{visível}}=\text{mAP}_{\text{visível}}-0.5\cdot\text{dist}_{\text{val,visível}}$ usando **somente** nós/pares visíveis; escolhe-se o $c$ de maior $J_{\text{visível}}$. As métricas zero-shot são reportadas para o modelo escolhido sem participar da seleção. `Euc-FP32 d=64` é fixo em `c=0.0` (baseline clássico).

## 3. Critério falsificável (Portão 2)

Em `axia_real_ast` e `noisy_dag_n600`, o campeão `Hyp-T3-SparseBanach7-Iso16-R8` (`0.6953 KB = 2.838%`, `35.23×` menos bits que `Euc-FP32 d=64`, `MUL=0`) mantém ou supera a confirmação da `run_01` na fronteira de memória/eficiência (`>35×` menos memória, `MUL=0`) e na generalização zero-shot (especialmente `mAP_zeroshot` no DAG), reportando separadamente a fronteira completa (mAP/distorção/ancestralidade/bits/MULs) e a fronteira apenas de acurácia. Veredito honesto em `conclusao_run02.md`.
