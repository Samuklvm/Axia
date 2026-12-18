# Hipótese — `EXP-002b`: Choque de Mundo Real (ASTs da Axia + DAG Ruidoso + Zero-Shot)

- **ID:** `EXP-002b-mundo-real-ast-dag` (`run_01`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..05`
- **Seeds:** `[42, 137, 2026]`

## 1. Datasets reais

1. **`axia_real_ast`:** parse nativo (`ast`) dos arquivos `.py` do próprio repositório `axia` (recorte determinístico de ~600–800 nós, profundidade irregular e ramificação heterogênea), com features estruturais reais (tipo de nó AST, profundidade, grau, contexto local e caminho acumulado).
2. **`noisy_dag_n600`:** DAG com 600 nós, ~25% dos nós com 2–3 pais (herança múltipla) e 10% de ruído gaussiano nas features de entrada; ancestralidade por alcançabilidade transitiva e distância geodésica no grafo subjacente.

## 2. Zero-shot de nós inteiros

Em cada dataset, 15% dos nós (conjunto fixo determinístico, raiz excluída) são escondidos de todos os pares de treino/validação (`build_visible_splits`). Avalia-se nesses nós inéditos:
- `mAP_zeroshot` (recuperação da vizinhança nas linhas dos nós escondidos),
- `distortion_zeroshot` (distorção relativa em pares que envolvem nós escondidos),
- `ancestry_auc_zeroshot` (AUROC do escore de cone em pares de ancestralidade que envolvem nós escondidos).

## 3. Modelos comparados

- `FWHT-SparseBanach7-Iso16-R8` ($d=32$, `<3%` bits, `MUL=0`),
- `Hyp-T3-Shift-Static-v6` ($d=32$, controle justo),
- `Euc-FP32-Static` ($d=64$, 100% bits, baseline clássico).

Treino com o protocolo v6 (`steps=400`, loss v6 balanceada, amostragem 60/20/20 estrita no split visível), 3 seeds.

## 4. Critério falsificável (Portão 2)

Em `axia_real_ast` e `noisy_dag_n600`, incluindo Zero-Shot, o campeão `FWHT-SparseBanach-Iso16-R8` deve superar ou empatar `Euc-FP32 d=64` na fronteira Pareto de memória/eficiência (`>25×` menos bits, `MUL=0`), reportando separadamente a fronteira completa (mAP/distorção/ancestralidade/bits/MULs) e a fronteira apenas de acurácia. Veredito honesto em `conclusao.md`.
