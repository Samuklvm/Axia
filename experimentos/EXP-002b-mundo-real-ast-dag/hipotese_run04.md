# Hipótese — `EXP-002b run_04`: Mundo Real + Escala 2.600 Nós com `AnisoCSD2-16`

- **ID:** `EXP-002b-mundo-real-ast-dag` (`run_04`)
- **Dependências imutáveis:** `EXP-001/resultados/*`, `EXP-002/resultados/run_01..09`, `EXP-002b/resultados/run_01..03`, `EXP-002c/resultados/run_01..03`
- **Seeds:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-18

## 1. Motivação

A `run_03` confirmou o Portão 2 na fronteira completa de memória/`MUL=0` (`35,038×`, `0,6992 KB = 2,854%`) e manteve `4,40×` de liderança zero-shot no DAG (`0,3065` vs `0,0697` do `Euc`), mas não reduziu a distorção vs `run_02` (AST `0,5349→0,5457`; DAG `0,7682→0,7662`) e o campeão v8 ficou atrás de `Static-v8`/`Euc` em acurácia nas ASTs. A `run_09` mostrou que a leitura anisotrópica `AnisoCSD2-16` corta ADDs e melhora ancestralidade (`red80 37–43%`, erro base `8–8,7%`), confirmando C9. A `run_04` leva ao mundo real os **dois** melhores modelos em laço indicados pela `run_09` — `Hyp-T3-SB5-Dual10-AnisoCSD2-R8` e `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` — contra `Hyp-T3-Shift-Static-v9` e `Euc-FP32 d=64` nos 3 grafos, com `600` passos e seleção de $c\in\{0.05,0.1,0.25\}$ estritamente por $J_{\text{visible}}$.

## 2. Formulações

- **Datasets:** `axia_real_ast` (800 nós, 120 ocultos), `noisy_dag_n600` (600 nós, prof. 44, 90 ocultos) e `axia_full_ast_large` (2.600 nós, 2.599 arestas, prof. 13, `b=1,8446`, 390 ocultos = 15%), máscara seed 2026; zero vazamento nos splits visíveis.
- **Modelos:** `SB5-Dual10-AnisoCSD2` (`5852,16 bits = 2,9158%`), `SB7-Dual12-AnisoCSD2` (`5852,16 bits = 2,9158%`), `Hyp-T3-Shift-Static-v9` e `Euc-FP32-Static d=64` (`24,5 KB`).
- **Treino:** `600` passos, `lr=0.04`, perda v9 (`λ_dist=1.65`, `λ_anc=1.15`, `λ_rad_anc=0.18`, `m_rad=0.10`, `λ_gromov=0.22`, casca `[0.72,0.96]`, `tau0=4.0`, `p_i∈{1,2}`), batch 2048 (65/15/20; 768 anc; 256 arestas).
- **Seleção de `c`:** por `(dataset, modelo, seed)` maximizando `J_visible = mAP_visible − 0.5·distortion_val_visible` usando somente nós/pares visíveis; métricas zero-shot reportadas para o `c` escolhido sem participar da seleção; Euc fixo em `c=0.0`.
- **Grade:** 3 datasets × [(3 modelos hiperbólicos × 3 curvaturas × 3 seeds = 27) + 3 seeds Euc] = **90 treinos**; gráficos comparativos incluindo `run_02` e `run_03`.

## 3. Critérios e alvos

1. **Portão 2 (fronteira completa):** em cada dataset, os modelos em laço mantêm `>35×` menos bits que `Euc-FP32 d=64`, `MUL=0`, e não são dominados pelo Euc na fronteira completa (mAP, distorção, AUC, bits).
2. **Salto `AnisoCSD2-16` nas ASTs e no DAG:** medir `ΔmAP_zs` e `Δdist_zs` vs `run_03` (v8) e `run_02` (v7) nos 3 datasets; verificar se a anisotropia recupera a acurácia perdida em `axia_real_ast`/`axia_full_ast_large` e mantém a liderança zero-shot no DAG.
3. **Integridade:** `0 NaN`, `MUL=0` em todos os treinos hiperbólicos, resultados `run_01..03` intocados.

Veredito honesto em `conclusao_run04.md` com os números reais de `resultados/run_04/`.
