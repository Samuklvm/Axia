# Conclusão — `EXP-002b run_04`: Mundo Real + Escala 2.600 Nós com `AnisoCSD2-16` (Portão 2 **refutado na fronteira `>35×`**; ganho DAG parcial)

- **Rodada:** `resultados/run_04/` (preserva `run_01..03/`)
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Modelos:** `Hyp-T3-SB5-Dual10-AnisoCSD2-R8`, `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` (dois melhores em laço indicados pela `run_09`) vs `Hyp-T3-Shift-Static-v9` vs `Euc-FP32-Static d=64`.
- **Protocolo:** 90 treinos = 3 datasets × [(3 modelos hiperbólicos × 3 curvaturas `{0.05,0.1,0.25}` × 3 seeds) + 3 seeds Euc], `600` passos, perda v9, seleção de `c` por `J_visible` estritamente nos nós visíveis (zero vazamento zero-shot), 15% dos nós ocultos (seed 2026).
- **Tempo:** `492,6s` (~8,2 min) em 10 workers.
- **Estabilidade:** `0 NaN` em **90/90**; `MUL=0` em **81/81** treinos hiperbólicos (Euc tem 6.144 MULs por desenho); `MUL=0` nas 36 execuções selecionadas.
- **Testes:** `pytest src/test_exp002b_run02.py src/test_exp002b_run03.py src/test_exp002b_run04.py` — **5/5 aprovados** (run04: configuração usa `AnisoCSD2-16` e 3 datasets; `axia_full_ast_large` 2.600 nós, 15% ocultos sem vazamento e `visible_val_metrics` determinístico).
- **Integridade:** resultados `run_01..03` intocados (SHA-256 verificado antes/depois).

## 1. Resultados principais (média ± desvio entre 3 seeds, `c` selecionado por seed)

### 1.1 `axia_real_ast` (800 nós; 120 ocultos)

| Modelo | `c` por seed (42/137/2026) | `J_visible` | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-AnisoCSD2` | `0.25 / 0.1 / 0.1` | −0.121 | 0.158 | 0.1295 ± 0.0025 | 0.5398 ± 0.0057 | 0.9763 ± 0.0036 | 0.5587 | 1.614 | 0.7144 / 2.916% | **0** |
| `SB7-Dual12-AnisoCSD2` | `0.05 / 0.05 / 0.25` | −0.139 | 0.144 | **0.1322 ± 0.0181** | 0.5470 ± 0.0157 | 0.9747 ± 0.0040 | 0.5672 | 1.606 | 0.7144 / 2.916% | **0** |
| `Hyp-T3-Shift-Static-v9` | `0.05 / 0.05 / 0.05` | +0.089 | 0.246 | 0.2455 ± 0.0161 | 0.3043 ± 0.0136 | **0.9825 ± 0.0005** | 0.3125 | 0.976 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static d=64` | `0.0` fixo | **+0.300** | **0.377** | **0.2732 ± 0.0065** | **0.1729 ± 0.0017** | 0.9809 ± 0.0027 | **0.1547** | **0.539** | 24.5 / 100% | 6144 |
| `SB5-Dual10` v8 (`run_03`, ref.) | `0.1 / 0.05 / 0.1` | −0.136 | 0.147 | 0.1326 ± 0.0112 | 0.5457 | 0.9739 | 0.5668 | 1.595 | 0.6992 / 2.854% | 0 |
| `SB7-Iso16` v7 (`run_02`, ref.) | `0.05 / 0.1 / 0.1` | −0.048 | 0.229 | 0.1899 ± 0.011 | 0.5349 | 0.9790 | 0.555 | 1.579 | 0.6953 / 2.838% | 0 |

### 1.2 `noisy_dag_n600` (600 nós, 814 arestas; 90 ocultos)

| Modelo | `c` por seed (42/137/2026) | `J_visible` | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-AnisoCSD2` | `0.05 / 0.25 / 0.25` | **−0.034** | 0.354 | **0.3218 ± 0.0254** | 0.7749 ± 0.0144 | 0.8529 ± 0.0131 | 0.7751 | 5.416 | 0.7144 / 2.916% | **0** |
| `SB7-Dual12-AnisoCSD2` | `0.1 / 0.1 / 0.1` | −0.041 | 0.349 | **0.3249 ± 0.0206** | 0.7798 ± 0.0035 | 0.8553 ± 0.0021 | 0.7805 | 5.501 | 0.7144 / 2.916% | **0** |
| `Hyp-T3-Shift-Static-v9` | `0.05 / 0.05 / 0.05` | −0.079 | 0.209 | 0.1264 ± 0.0062 | 0.5841 ± 0.0194 | **0.9124 ± 0.0042** | 0.5753 | 4.078 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static d=64` | `0.0` fixo | **+0.480** | **0.570** | 0.0900 ± 0.0031 | **0.4526 ± 0.0137** | 0.8830 ± 0.0030 | **0.1798** | **2.779** | 24.5 / 100% | 6144 |
| `SB5-Dual10` v8 (`run_03`, ref.) | `0.25 / 0.05 / 0.1` | −0.041 | 0.343 | 0.3065 ± 0.0097 | 0.7662 | 0.8439 | 0.7677 | 5.558 | 0.6992 / 2.854% | 0 |
| `SB7-Iso16` v7 (`run_02`, ref.) | `0.25 / 0.25 / 0.25` | −0.048 | 0.337 | 0.3025 ± 0.020 | 0.7682 | 0.8706 | 0.770 | 5.791 | 0.6953 / 2.838% | 0 |

### 1.3 `axia_full_ast_large` (2.600 nós, 2.599 arestas, prof. 13; 390 ocultos)

| Modelo | `c` por seed (42/137/2026) | `J_visible` | mAP visível | mAP zero-shot | Distorção zero-shot | AUC zero-shot | Dist. val. visível | MAE LCA | KB / % bits | MULs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-AnisoCSD2` | `0.25 / 0.1 / 0.1` | −0.251 | 0.073 | **0.0716 ± 0.0143** | 0.6468 ± 0.0114 | 0.9737 ± 0.0008 | 0.6480 | 1.358 | 0.7144 / 2.916% | **0** |
| `SB7-Dual12-AnisoCSD2` | `0.05 / 0.1 / 0.1` | −0.260 | 0.065 | 0.0627 ± 0.0065 | 0.6468 ± 0.0094 | 0.9761 ± 0.0016 | 0.6485 | 1.365 | 0.7144 / 2.916% | **0** |
| `Hyp-T3-Shift-Static-v9` | `0.05 / 0.1 / 0.05` | −0.082 | 0.106 | 0.0951 ± 0.0050 | **0.3836 ± 0.0256** | **0.9864 ± 0.0013** | 0.3776 | 0.758 | 0.7066 / 2.884% | 0 |
| `Euc-FP32-Static d=64` | `0.0` fixo | **+0.116** | **0.237** | **0.2052 ± 0.0057** | **0.2443 ± 0.0027** | **0.9941 ± 0.0001** | **0.2419** | **0.537** | 24.5 / 100% | 6144 |
| `SB5-Dual10` v8 (`run_03`, ref.) | `0.25 / 0.1 / 0.05` | −0.269 | 0.066 | 0.0641 ± 0.0065 | 0.6673 | 0.9698 | 0.6693 | 1.362 | 0.6992 / 2.854% | 0 |

- **Leitura:** o `SB7-Dual12-AnisoCSD2` melhora o mAP zero-shot no DAG vs `run_03` (`0.3065→0.3249`, `+0.0184`) e `SB5-Dual10` também (`0.3065→0.3218`), com distorção ligeiramente pior (`0.7662→0.7749/0.7798`); em `axia_real_ast` o mAP zero-shot fica praticamente empatado com a `run_03` (`0.1326→0.1322` no `SB7`; `0.1295` no `SB5`) e ainda muito atrás de `Static-v9` (`0.2455`) e `Euc` (`0.2732`). Em `axia_full_ast_large`, o `SB5-Dual10` sobe `0.0641→0.0716` e reduz distorção `0.6673→0.6468`, mas o `SB7` fica em `0.0627` e ambos continuam muito atrás do `Static-v9` (`0.0951/0.3836`) e do `Euc` (`0.2052/0.2443`). O `Static-v9` também sofre mAP baixo (`0.757` na `run_09`), mas domina o laço nas ASTs em distorção/LCA/AUC.

## 2. Critério falsificável (Portão 2) — **REFUTADO na `run_04`**

| Dataset | Razão de bits `Euc/Axia` | Memória `>35×` + `MUL=0` | Euc domina Pareto completo? | Acurácia pura: Euc domina? | `mAP_zs` Axia > Euc? | Portão 2 |
| --- | ---: | :---: | :---: | :---: | :---: | :---: |
| `axia_real_ast` | **34.296×** | ✗ (`<35×`, `MUL=0` ✓) | Não | Sim | Não (`0.1322` vs `0.2732`) | **Não** |
| `noisy_dag_n600` | **34.296×** | ✗ (`<35×`, `MUL=0` ✓) | Não | Não (troca) | **Sim (`0.3249` vs `0.0900`) → `3.61×`** | **Não** |
| `axia_full_ast_large` | **34.296×** | ✗ (`<35×`, `MUL=0` ✓) | Não | Sim | Não (`0.0716` vs `0.2052`) | **Não** |

- **Veredito:** **Portão 2 refutado na `run_04`** pelo critério estrito `>35×` de economia de bits: `AnisoCSD2-16` usa `4 bits/coord = 128 bits` (`5852.16 bits = 0.714375 KB = 2.9158%`), o que ainda cumpre `<3.0%` mas reduz a razão `Euc/Axia` de `35.038×` (`run_03`) para **`34.296×`**. Os modelos seguem `MUL=0` e não são dominados pelo Euc na fronteira completa (bits), mas falham o limiar `>35×`. Além disso, a liderança zero-shot no DAG caiu de `4.40×` para **`3.61×`** (apesar do ganho absoluto `0.3249` vs `0.3065`, o `Euc` treinado com a perda v9 subiu de `0.0697` para `0.0900`), e nas ASTs o ganho do `AnisoCSD2` foi marginal/negativo.

## 3. Diagnóstico

1. **Custo em bits da anisotropia:** `AnisoCSD2-16` adiciona `+124 bits` sobre o `Iso16` (`4` bits globais → `128` bits por coordenada), empurrando `2.854%→2.9158%` e cruzando o limiar de `35×` (`2.862%` máximo para >35× com `24.5 KB`). Para recuperar `>35×` mantendo anisotropia seria necessário armazenar a tabela em menos bits (ex.: `AnisoShift` de 3 bits/coord = `2.900%`, ainda `34.47×` >? não, `2.900%` também <35× pois `100/2.9=34.48`; o limite `>35×` exige `bits_pct < 2.857%`, ou seja, `effective_kb < 0.70` KB — o `Iso16` da `run_03` tinha `0.6992 KB` e passou por margem mínima; qualquer readout por coordenada com ≥96 bits excede `0.7000 KB`? `5728.16-4+96=5820.16 bits=0.7105 KB`, sim excede. Logo `AnisoCSD2`/`AnisoShift` são incompatíveis com `>35×` no orçamento atual; seria preciso reduzir bias/expoentes ou usar leitura híbrida comprimida).
2. **Eficácia em AST/DAG:** a anisotropia por coordenada melhorou `ancestry_auc_val` e `LCA` em `bal_b2_L8` no `run_09`, mas não se traduziu em ganho zero-shot nas ASTs reais; o DAG melhorou mAP zero-shot, mas o `Euc` também melhorou com a perda v9, reduzindo a razão para `3.61×`.
3. **Campeão para as próximas fases:** `SB7-Dual12-AnisoCSD2` tem o maior mAP zero-shot no DAG (`0.3249`), mas `SB5-Dual10-AnisoCSD2` tem melhor mAP em `axia_full_ast_large` (`0.0716`); a Fase 3 usa o campeão da `run_09` (`SB7-Dual12-AnisoCSD2`) na curvatura `c*_J` real.

## 4. Reprodutibilidade e Arquivos

- **Comando:** `python src/run_realworld_run04.py --workers 10` (a partir de `experimentos/EXP-002b-mundo-real-ast-dag/`).
- **JSON:** `resultados/run_04/resultado_exp002b_run_04.json`; **CSVs:** `resumo_002b_run04.csv`, `selecao_c_run04.csv`.
- **Gráficos (3):** `grafico_01_mundo_real_run04_vs_run03_run02.png`, `grafico_02_pareto_memoria_run04.png`, `grafico_03_selecao_c_visivel_run04.png`.
- **Hipótese:** `hipotese_run04.md`; **código:** `src/run_realworld_run04.py`, `src/test_exp002b_run04.py`; `run_01..03` preservadas intactas.
