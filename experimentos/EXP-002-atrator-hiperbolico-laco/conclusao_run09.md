# Conclusão — `EXP-002` `run_09`: Readout Anisotrópico `AnisoCSD2-16` / `AnisoShift-8` — `B9` e `C9` Confirmados; `A9` e `D9` Refutados

- **Rodada:** `resultados/run_09/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **32/32 aprovados** (29 anteriores + 3 novos: tabela `AnisoCSD2-16` com ≤2 termos CSD, erro relativo ≤11,12%, bounds `[0.125,1.5]`, bits/ADD/MUL=0; STE anisotrópico + `p_i` forward `p_hard`; smoke de treino 600 passos com convergência 128× e `CoordFreeze`/Zero-Delta).
- **Estabilidade numérica:** `0` NaN em **192** treinos; `MUL=0` em **192/192**; certificados de Banach `144/144` em laço; reprodutibilidade pós-treino `mAP_diff_max=0.0` e `distortion_diff_max=0.0` em **48/48**.
- **Tempo:** `1288.4s` (~21,5 min) em 10 workers (`960.3s` treino + `327.7s` pós-treino).
- **Integridade:** snapshot SHA-256 externo **`209/209`** arquivos anteriores inalterados; JSON interno `209/209` `inalterado=True`.
- **Escopo:** **192 treinos** (144 novos `Hyp-T3-SB5-Dual10-AnisoCSD2-R8`, `Hyp-T3-SB5-Dual12-AnisoShift-R8`, `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` + 48 controle `Hyp-T3-Shift-Static-v9`, $d=32$) + **48 pós-treinos** em $c^*_J$; auditoria estatística bootstrap 10k + Wilcoxon pareado + análise formal de $\tilde r$ e $\hat\lambda$.
- **Veredito do Portão 1:** **NÃO FECHADO (2/4)** — `A9=False`, `B9=True`, `C9=True`, `D9=False`, `PORTAO_1_4_4=False`. A rodada **fechou C9 em todos os 3 modelos novos** (ADDs/SUBs adaptativos + `CoordFreeze` `1165.7–1319.0` < `Static-v9 1359.4`, economia `72.6–75.8%`, raiz `1–3` passos em $\varepsilon=0.15$), confirmou **B9 `36/36`**, manteve `mAP≥0.91`/`std≤0.06` nos 3 modelos (`0.9156±0.0549`, `0.9230±0.0412`, `0.9332±0.0478`) e melhorou ancestralidade (`erro base 8,0–8,7%` vs `11,3–13,1%` da `run_08`; `red80 37,4–42,8%` vs `15–22%`). Ainda falham `dist≤0.23` (`0.307–0.313`), `LCA≤0.65` (`0.99–1.02`) e `erro base≤0.05`, e D9 fica em `red80 37,4–42,8% <45%`.

---

## 1. Implementação (Adendo v9)

- **`AnisoCSD2-16` (4 bits/coord = 128 bits):** tabela de 16 escalas em `[0.125,1.5]` com **≤2 termos CSD em 16/16 entradas** (4/16 potências puras com `0` ADDs e 12/16 com `1` ADD/SUB; média `24` ADDs, máximo `32`, contra `64` do `CSD-3` v7); erro relativo máximo de quantização `11,11%`. Parametrização unimodular por coordenada `alpha_soft_i = 0.125 + 1.375*sigmoid(u_i)` (init `0.50`, `wd=0`, STE desde passo `80`). Memória: **`5852,16 bits = 0,714375 KB = 2,9158%`**; `fixed_adds = 448/512/512`; `adds_R8 = 3520/3584/4096`.
- **`AnisoShift-8` (3 bits/coord = 96 bits):** potências puras por coordenada `[0.125,0.25,0.5,1.0,2.0]`; **`0` ADDs/SUBs no readout**, 1 shift por coordenada; memória **`5820,16 bits = 0,710469 KB = 2,8999%`**; `fixed_adds = 480` em `SB5-Dual12`; `adds_R8 = 3552`.
- **Núcleo e treino:** `DualSparse` (`W_in` Top-$K_{\text{in}}$ `10/12` + `W_core` Top-$K_{\text{core}}$ `5/7`), `p_i∈{1,2}` STE (32 bits), `tau0=4.0` + equilíbrio extra na raiz; perda v9 (`λ_dist=1.65`, `λ_anc=1.15`, `λ_rad_anc=0.18` com `m_rad=0.10`, `λ_gromov=0.22`, `λ_root=0.12`, `λ_rad=0.15` casca `[0.72,0.96]`, `λ_eq=0.25`), 600 passos, `lr=0.04`, warmup 30, cosseno `0.002`, `quant_warmup=80`, batch 2048 (65/15/20, anc 768, arestas 256).

## 2. Resultados Principais — $d=32$ (selecionados em $c^*_J$, inferência dura)

| Modelo | mAP_hard | Distorção (val) | MAE LCA | ROC-AUC (val) | $\tilde r$ | KB / % bits | `adds_R8` fixo | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-AnisoCSD2` | 0.9156 ± 0.0549 | 0.3133 ± 0.034 | 1.013 ± 0.468 | 0.9724 ± 0.015 | 0.745 | 0.7144 / 2.916% | 3520 | **0** |
| `SB5-Dual12-AnisoShift` | 0.9230 ± 0.0412 | 0.3103 ± 0.045 | 0.992 ± 0.446 | 0.9700 ± 0.018 | 0.782 | 0.7105 / 2.900% | 3552 | **0** |
| `SB7-Dual12-AnisoCSD2` (campeão) | **0.9332 ± 0.0478** | **0.3075 ± 0.039** | 1.015 ± 0.450 | **0.9726 ± 0.014** | 0.744 | 0.7144 / 2.916% | 4095 | **0** |
| `Hyp-T3-Shift-Static-v9` (controle) | 0.7570 ± 0.0745 | **0.2099 ± 0.034** | **0.448 ± 0.058** | **0.9964 ± 0.002** | 0.822 | 0.7066 / 2.884% | 1359 | **0** |

**Por árvore (`c*_J` médio por seed; mAP / distorção / LCA):**

| Modelo | `bal_b2_L8` | `bal_b3_L6` | `bal_b4_L5` | `irregular_n600` |
| --- | --- | --- | --- | --- |
| `SB5-Dual10-AnisoCSD2` | $c=0.05$: `0.9335/0.2815/0.507` | $c=0.5$: `0.9511/0.3865/1.630` | $c=0.5$: `0.9205/0.2953/1.281` | $c=0.05$: `0.8574/0.2899/0.632` |
| `SB5-Dual12-AnisoShift` | $c=0.1$: `0.9517/0.2801/0.500` | $c=0.5$: `0.9442/0.3954/1.626` | $c=0.5$: `0.9383/0.2898/1.286` | $c=0.05$: `0.8580/0.2761/0.555` |
| `SB7-Dual12-AnisoCSD2` | $c=0.05$: `0.9638/0.2874/0.531` | $c=0.5$: `0.9529/0.3723/1.641` | $c=0.5$: `0.9560/0.2885/1.295` | $c=0.05$: `0.8600/0.2819/0.592` |
| `Static-v9` | $c=0.1$: `0.8403/0.2430/0.453` | $c=0.25$: `0.7729/0.2333/0.510` | $c=0.25$: `0.6453/0.2068/0.491` | $c=0.1$: `0.7694/0.1565/0.336` |

- **Campeão:** `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` — maior mAP (`0.9332`), melhor `J = mAP − 0.5·dist = 0.7794` (vs `0.7678` de `SB5-Dual12-AnisoShift` e `0.7589` de `SB5-Dual10-AnisoCSD2`), `2,916%` bits, `MUL=0`; segue para a `EXP-002c run_04`.
- **Ganhos vs `run_08`:** `dist` `0.315–0.328 → 0.307–0.313`; AUC val `0.935–0.951 → 0.970–0.973`; erro base `11,3–13,1% → 8,0–8,7%`; `red80` `15,0–22,0% → 37,4–42,8%`; LCA piora nas árvores balanceadas e melhora em `irregular_n600` (`0.555–0.632`). O controle `Static-v9` mantém `dist 0.210`, `LCA 0.448`, `erro base 2,7%`, `red80 85,6%`, mas mAP baixo (`0.757`).

## 3. Critério A9 (Vitória Geométrica) — **REFUTADO**

| Modelo ($d=32$) | bits | `MUL=0` | mAP $\ge0.91$ | std $\le0.06$ | Dist. $\le0.23$ | LCA $\le0.65$ | Erro base $\le0.05$ | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `SB5-Dual10-AnisoCSD2` | 2.916% ✓ | Sim ✓ | **0.9156 ✓** | **0.0549 ✓** | 0.3133 ✗ | 1.013 ✗ | 8.17% ✗ | **Não** |
| `SB5-Dual12-AnisoShift` | 2.900% ✓ | Sim ✓ | **0.9230 ✓** | **0.0412 ✓** | 0.3103 ✗ | 0.992 ✗ | 8.72% ✗ | **Não** |
| `SB7-Dual12-AnisoCSD2` | 2.916% ✓ | Sim ✓ | **0.9332 ✓** | **0.0478 ✓** | 0.3075 ✗ | 1.015 ✗ | 8.01% ✗ | **Não** |

- **Veredito:** **A9 refutado.** Os 3 modelos fecham `mAP≥0.91`, `std≤0.06`, `bits<3%` e `MUL=0`; a ancestralidade melhora substancialmente vs `run_08`, mas `dist` (`0.307–0.313`), LCA médio (`0.99–1.02`, puxado por `bal_b3_L6`/`bal_b4_L5` >1.6) e erro base (`8,0–8,7%`) permanecem fora dos alvos. O `Static-v9` sob a mesma perda mostra que a leitura anisotrópica por si só não basta no laço com `λ_anc=1.15`.

## 4. Critério B9 (Convergência 16× até `<1e-6`) — **CONFIRMADO (36/36)**

| Modelo | $\hat\lambda$ médio ± desvio | $\hat\lambda<0$ | $\max\|h_{128}\|_\infty$ | Queda mAP $t8\to32/128$ | $\Delta h_{128}$ médio (máx.) | $\Delta h_{128}<10^{-6}$ | Passam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-AnisoCSD2` | **−0.16384 ± 0.00510** | 12/12 | `3.9449` | `0.00306 / 0.00313` | `3.84e-9` (`1.14e-8`) | 12/12 | **12/12** |
| `SB5-Dual12-AnisoShift` | **−0.16185 ± 0.00404** | 12/12 | `3.0551` | `0.00360 / 0.00363` | `4.64e-9` (`9.70e-9`) | 12/12 | **12/12** |
| `SB7-Dual12-AnisoCSD2` | **−0.16495 ± 0.00382** | 12/12 | `3.1298` | `0.00198 / 0.00198` | `2.72e-9` (`6.01e-9`) | 12/12 | **12/12** |

- `36/36` em ambos os horizontes, `36/36` com $\|\Delta h_{128}\|_1<10^{-6}$, norma $\le4.0$, queda $\le0.0037$. **B9 confirmado.**

## 5. Critério C9 (Economia $\Delta$, `CoordFreeze` e Ops) — **CONFIRMADO (3/3 modelos; `SB5-Dual10` e `SB7-Dual12` com folga)**

| Modelo | $\varepsilon=0.10$ (sav / drop / adds) | $\varepsilon=0.15$ (sav / drop / adds) | `root_max` (ε=.01/.03/.05/.10/.15) | Zero-delta | Melhor `CoordFreeze` (`ε=.15, η=.05`) | ADDs efetivos | `Static-v9` | Competitivo? |
| --- | --- | --- | --- | :---: | --- | ---: | ---: | :---: |
| `SB5-Dual10-AnisoCSD2` | `59,8% / −0.003 / 1715` | **`71,6% / −0.010 / 1319`** | `8/8/8/3/2` | 12/12 | sav `72,6%`, drop `−0.009`, congelado `25,1%`, linhas salvas `14,2%` | **1222.42** | **1359.42** | **✓** |
| `SB5-Dual12-AnisoShift` | `61,9% / +0.001 / 1713` | **`74,4% / −0.017 / 1267`** | `8/8/5/3/1` | 12/12 | sav `75,8%`, drop `−0.017`, congelado `25,9%`, linhas salvas `14,3%` | **1165.68** | 1359.42 | **✓** |
| `SB7-Dual12-AnisoCSD2` | `64,7% / −0.003 / 1809` | **`73,7% / −0.015 / 1454`** | `8/8/5/3/2` | 12/12 | sav `75,6%`, drop `−0.016`, congelado `22,2%`, linhas salvas `12,4%` | **1319.03** | 1359.42 | **✓** |

- **Veredito:** **C9 confirmado** — todos os 3 modelos têm configurações elegíveis ($\varepsilon=0.10,0.15$ e também $0.05$ no `SB5-Dual12`/`SB7-Dual12`) com economia `72,6–75,8%`, queda de mAP negativa (mAP adaptativo melhora), `root_max 1–3`, Zero-Delta `36/36` (`0` passos, `0` ops, `y` idêntico) e ADDs/SUBs adaptativos + `CoordFreeze` estritamente abaixo do `Static-v9` (`1165.7–1319.0 < 1359.4`). A leitura anisotrópica CSD-2 resolveu o C8/C9 ao cortar o custo fixo do readout.

## 6. Critério D9 (Anti-Alucinação + Portão Relacional) — **REFUTADO**

| Modelo | AUROC UltraHard | Erro base anc. (100%) | Redução anc. 80% | Redução LCA 80% | Passam (indiv.) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-AnisoCSD2` | **1.0000** | 8.17% | **37.37%** | 5.31% | 3/12 |
| `SB5-Dual12-AnisoShift` | **1.0000** | 8.72% | **42.77%** | 6.57% | 4/12 |
| `SB7-Dual12-AnisoCSD2` | **1.0000** | 8.01% | **41.65%** | 7.10% | 2/12 |
| `Hyp-T3-Shift-Static-v9` (controle) | 1.0000 | **2.70%** | **85.60%** | 12.33% | 12/12 |

- **Veredito:** **D9 refutado.** AUROC UltraHard saturada em `1.0000`; a redução seletiva a 80% subiu para `37,4–42,8%` (perto de `45%` no `AnisoShift`, mas ainda abaixo) com erro base `8,0–8,7%`; o controle `Static-v9` atinge `2,70%` e `85,60%`.

## 7. Auditoria Estatística (bootstrap 10.000, Wilcoxon pareado $n=12$, $\tilde r$/$\hat\lambda$)

- **IC95% bootstrap (mAP / dist / LCA / AUC):** `SB7-Dual12-AnisoCSD2`: mAP `0.9332 [0.9037, 0.9573]`, dist `0.3075 [0.2874, 0.3310]`, LCA `1.015 [0.754, 1.282]`, AUC `0.9726 [0.9646, 0.9818]`; `SB5-Dual12-AnisoShift`: mAP `0.9230 [0.8977, 0.9440]`, dist `0.3103 [0.2832, 0.3408]`, AUC `0.9700 [0.9607, 0.9802]`; `SB5-Dual10-AnisoCSD2`: mAP `0.9156 [0.8820, 0.9450]`, AUC `0.9724 [0.9644, 0.9812]`.
- **Wilcoxon pareado vs `Static-v9`:** mAP maior nos 3 modelos (`ΔmAP +0.1587/+0.1661/+0.1762`, $p=0.00049$–$0.00098$), distorção maior (`+0.0976–0.1034`, $p\le0.00098$), LCA maior (`+0.544–0.567`, $p\le0.00098$), AUC menor (`−0.024–0.026`, $p\le0.00098$).
- **Wilcoxon pareado vs `Euc-FP32 d=64` (12 execuções da `run_02`):** mAP maior `+0.0503` ($p=0.151$, n.s.) no `SB5-Dual10`, `+0.0577` ($p=0.092$, n.s.) no `SB5-Dual12-AnisoShift` e `+0.0678` ($p=0.052$, n.s.) no `SB7-Dual12-AnisoCSD2`; distorção maior (`+0.159–0.165`, $p=0.00049$); LCA maior (`+0.36–0.38`, $p=0.092–0.176$); AUC menor (`−0.027–0.030`, $p=0.00049$).
- **Análise formal:** $\tilde r$ médio `0.744/0.782/0.744` (CV `18–21%`, fração na casca `[0.72,0.96]` `50%/75%/50%`; `Static-v9` `0.822`, CV `7,4%`, `100%` na casca); $\hat\lambda$ todos negativos `12/12` (`−0.164/−0.162/−0.165`), $\Delta h_{128}$ médio `2,7–4,6e-9`, convergência `12/12` cada.

## 8. Diagnóstico e próximos passos

1. **O que a v9 resolveu:** o C9 — a leitura anisotrópica CSD-2 cortou o custo fixo do readout (`64 → ≤32` ADDs, média 24) e os ADDs efetivos cairam para `1166–1319 < Static-v9 1359`, com economia `72,6–75,8%`, raiz `1–3` e Zero-Delta `36/36`; a ancestralidade melhorou muito vs `run_08` (`red80` de `15–22%` para `37–43%`, erro base de `11–13%` para `8–8,7%`), mantendo mAP `≥0.915` e std `≤0.055` nos 3 modelos.
2. **O que travou A9/D9:** o `LCA` piorou nas árvores balanceadas (`bal_b3_L6`/`bal_b4_L5` LCA `1.28–1.64`) e a distorção estacionou em `0.307–0.313 >0.23`. A perda v9 com `λ_anc=1.15` ancora a ancestralidade global e a anisotropia melhorou a separação, mas não simultaneamente a geometria de distância/LCA; o `Static-v9` (leitura de duas camadas, `mAP 0.757`, `dist 0.210`, `LCA 0.448`, `red80 85,6%`) indica que falta contraste radial por profundidade/arquitetura, não apenas escala por coordenada.
3. **Próximo passo:** `run_10`/`EXP-004` com leitura radial híbrida (por profundidade ou segunda escala radial) e rebalanceio fino de `λ_anc`/`λ_rad_anc`/`λ_gromad` para baixar distorção/LCA sem perder o ganho de ancestralidade; o `run_09` já entrega `B9+C9` e é a base do campeão `SB7-Dual12-AnisoCSD2` para as Fases 2–3 seguintes.

## 9. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run09 --workers 10 --budget-seconds 1800` (a partir de `experimentos/EXP-002-atrator-hiperbolico-laco/`).
- **JSON oficial:** `resultados/run_09/resultado_exp002_run_09.json` (inclui `auditoria_estatistica`).
- **CSVs:** 15 CSVs da grade + `auditoria_estatistica_bootstrap.csv` + `auditoria_estatistica_wilcoxon.csv` + `criterios_run09.csv`.
- **Gráficos (5):** `grafico_01_precisao_e_variancia_run09.png`, `grafico_02_extrapolacao_16x_aniso.png`, `grafico_03_parada_coordfreeze_ops_run09.png`, `grafico_04_ood_ultrahard_risco_run09.png`, `grafico_05_auditoria_estatistica_run09.png`.
- **Código:** `src/layers_run09.py`, `src/train_run09.py`, `src/post_run09.py`, `src/plot_run09.py`, `src/run_experiment_exp002_run09.py`; testes em `src/test_exp002.py` (`32/32`).
- **Teoria:** Adendo v9 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run09.md`.
- **Imutabilidade:** `209/209` arquivos de resultados anteriores inalterados (SHA-256 externo + JSON interno).
