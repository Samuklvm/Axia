# Conclusão — `EXP-002` `run_08`: `DualSparse` + `IsoCSD-16` v8 + Amortecimento `p_i` + `tau0=4.0`

- **Rodada:** `resultados/run_08/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **29/29 aprovados** (26 anteriores + 3 novos): tabela v8 com gap máximo `0.125`, `|alpha_hard-alpha_soft|≤0.0625` em varredura contínua, init `0.50`; `DualSparse` Top-$K_{\text{in}}$/Top-$K_{\text{core}}$ exatos por linha; `p_i∈{1,2}` com STE forward `p_hard` e `ldexp` MUL=0; memória `5728.16 bits`; convergência 16× e `CoordFreeze`/Zero-Delta com `tau0=4.0`.
- **Estabilidade numérica:** `0` NaN em **192** treinos; `total_layer_muls=0` em **192/192** (144 em laço + 48 controle); `144/144` certificados de Banach em laço; reprodutibilidade pós-treino `mAP_diff_max=0.0` e `distortion_diff_max=0.0` em **48/48**.
- **Tempo:** `1104.8s` (~18,4 min) em 8 workers (`805.8s` treino + `298.6s` pós-treino).
- **Integridade:** snapshot SHA-256 externo `180/180` arquivos anteriores inalterados (inclui `run_01..07`, `EXP-002b run_01..02`, `EXP-002c run_01..02`); JSON interno `180/180` `inalterado=True`.
- **Escopo:** **192 treinos** (144 novos `Hyp-T3-SB5-Dual10-Iso16-R8`, `Hyp-T3-SB5-Dual12-Iso16-R8`, `Hyp-T3-SB7-Dual12-Iso16-R8` + 48 controle `Hyp-T3-Shift-Static-v8`, $d=32$) + **48 pós-treinos** em $c^*_J$.
- **Veredito do Portão 1:** **NÃO FECHADO (1/4)** — `A8=False`, `B8=True`, `C8=False`, `D8=False`, `PORTAO_1_4_4=False`. Avanços reais: **mAP e variância fecham o alvo em todos os 3 modelos novos** (`0.9521±0.0346`, `0.9499±0.0392`, `0.9344±0.0274`), a distorção cai de `0.42–0.47` (`run_07`) para `0.315–0.328`, `B8` confirma **36/36** convergência `<1e-6`, a raiz deixa de saturar (`root_max ≤3` em $\varepsilon=0.10,0.15$) e o Zero-Delta é `48/48`. Porém distorção (`>0.23`), LCA (`>0.65`), erro base de ancestralidade (`>11%`), ADDs/SUBs adaptativos (`1333.8/1354.0/1394.1` vs `Static-v8 1332.7`) e redução seletiva a 80% (`15.0–22.0% <45%`) continuam fora dos alvos.

---

## 1. Implementação (Adendo v8)

- **`IsoCSD-16` v8 unimodular (4 bits, `MUL=0`):** tabela `[0.25, 0.3125, 0.34375, 0.375, 0.40625, 0.4375, 0.5, 0.5625, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.375, 1.5]` (gap máximo `0.125`); `alpha_soft = 0.25 + 1.25*sigmoid(u)`, init `0.50`, `wd=0`, STE a partir do passo `80`; erro de quantização observado nos selecionados `0.0016–0.0242 ≤0.0625` (limite analítico). O choque de projeção da `run_07` (α colapsando a `0.08–0.11`) desapareceu: `alpha_hard` final ficou em `0.375–0.5` (todos os 12 selecionados novos).
- **`DualSparse`:** `W_in` Top-$K_{\text{in}}$ exato por linha (`10/12`) + `W_core` Top-$K_{\text{core}}$ (`5/7`); `fixed_adds` `480/544`, `per_step_adds` `384/448`, `adds_subs_R8` `3552/3616/4128`; `weight_zero_fraction` `0.766/0.734/0.703`.
- **Amortecimento diádico `p_i∈{1,2}`:** `p_used` corrigido para STE com valor forward `p_hard` (`p_soft + stopgrad(p_hard - p_soft)`); `1 bit/coord = 32 bits`; nos modelos treinados, parte das coordenadas converge para `p_i=2` (ex.: `n2=1,9,2,14` nos 4 selecionados de `S5-Dual10`; `0,8,6,17` em `S5-Dual12`; `1,7,6,14` em `S7-Dual12`).
- **Parada `tau0=4.0` e equilíbrio extra na raiz:** `0.05*||h1(root)-h0(root)||_1`; efeito direto: `root_max` cai de `8` em todos os $\varepsilon$ para `1–3` em $\varepsilon=0.10$ e `1` em $\varepsilon=0.15$.
- **Memória:** `5728.16 bits = 0.69923828125 KB = 2.854%` de `Euc-FP32 d=64` (`35.04×` menos bits), `MUL=0`.
- **Perda v8:** `450` passos, `lr=0.04`, warmup `25`, cosseno `0.004`, `wd=1e-4` só em $W$, `quant_warmup=80`, batch `2048` (65% uniformes / 15% locais / 20% ancestrais); `λ_dist=1.50`, `λ_anc=0.90`, `λ_rad_anc=0.15` (`m_rad=0.08`), `λ_gromov=0.18`, `λ_root=0.12`, `λ_rad=0.15` (casca `[0.74,0.96]`), `λ_eq=0.25`, multi-passo `0.35/0.65`.

## 2. Resultados Principais — $d=32$ (selecionados em $c^*_J$, inferência dura)

| Modelo | mAP_hard | Distorção (val) | MAE LCA | ROC-AUC (val) | $\tilde r$ | KB / % bits | `adds_R8` | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10-Iso16-R8` | **0.9521 ± 0.0346** | 0.3189 ± 0.0348 | 0.975 ± 0.393 | 0.9509 ± 0.0110 | 0.717 | 0.6992 / 2.854% | **3552** | **0** |
| `SB5-Dual12-Iso16-R8` | 0.9499 ± 0.0392 | **0.3151 ± 0.0465** | **0.853 ± 0.375** | 0.9354 ± 0.0189 | 0.692 | 0.6992 / 2.854% | 3616 | **0** |
| `SB7-Dual12-Iso16-R8` | 0.9344 ± 0.0274 | 0.3283 ± 0.0518 | 0.920 ± 0.457 | 0.9393 ± 0.0189 | 0.701 | 0.6992 / 2.854% | 4128 | **0** |
| `Hyp-T3-Shift-Static-v8` (controle) | 0.7909 ± 0.0578 | **0.2392 ± 0.0613** | **0.682 ± 0.337** | **0.9896 ± 0.0050** | 0.905 | 0.7066 / 2.884% | 1332.7 | **0** |
| `S5-Iso16` (`run_07`, ref.) | 0.9179 ± 0.0401 | 0.4229 ± 0.1174 | 0.745 ± 0.145 | 0.9647 ± 0.0140 | 0.660 | 0.6953 / 2.838% | 3914 | 0 |
| `S7-Iso16` (`run_07`, ref.) | 0.9024 ± 0.1092 | 0.4729 ± 0.1178 | 0.797 ± 0.177 | 0.9616 ± 0.0235 | 0.687 | 0.6953 / 2.838% | 4407 | 0 |

**Por árvore (`c*_J` médio por seed; mAP / distorção / LCA):**

| Modelo | `bal_b2_L8` | `bal_b3_L6` | `bal_b4_L5` | `irregular_n600` |
| --- | --- | --- | --- | --- |
| `SB5-Dual10` | $c=0.05$: `0.9554/0.3563/0.550` | $c=0.25$: `0.9783/0.3454/1.456` | $c=0.5$: `0.9637/0.2944/1.267` | $c=0.05$: `0.9110/0.2795/0.627` |
| `SB5-Dual12` | $c=0.05$: `0.9576/0.3609/0.550` | $c=0.25$: `0.9799/0.3525/1.466` | $c=0.25$: `0.9609/0.2577/0.849` | $c=0.05$: `0.9012/0.2895/0.546` |
| `SB7-Dual12` | $c=0.05$: `0.9398/0.3771/0.522` | $c=0.5$: `0.9559/0.3659/1.612` | $c=0.25$: `0.9511/0.2758/1.009` | $c=0.05$: `0.8909/0.2944/0.534` |
| `Static-v8` | $c=0.25$: `0.8738/0.2251/0.598` | $c=0.5$: `0.7895/0.3160/1.053` | $c=0.5$: `0.7385/0.2436/0.774` | $c=0.25$: `0.7617/0.1721/0.305` |

- **Campeão da `run_08`:** `Hyp-T3-SB5-Dual10-Iso16-R8` — maior mAP médio (`0.9521`), melhor composto `J = mAP − 0.5·dist` (`0.7927` vs `0.7923` de `S5-Dual12` e `0.7702` de `S7-Dual12`), menor custo `adds_R8` (`3552`) e `0.6992 KB`; usado como campeão nas `EXP-002b run_03` e `EXP-002c run_03`.
- **Ganhos vs `run_07`:** mAP sobe de `0.9179→0.9521` (`S5`) e `0.9024→0.9344` (`S7`); desvio cai para `≤0.039` em todos; distorção cai ~25% (`0.4229→0.3189`, `0.4729→0.3283`); LCA médio misto (`S5-Dual12 0.853` é o melhor novo, mas `bal_b3/b4` ainda `0.85–1.6`); ancestralidade piora (`erro base 11.3–13.1%` vs `7.7–8.0%`; AUC val `0.935–0.951` vs `0.962–0.965`).

## 3. Critério A8 (Vitória Geométrica) — **REFUTADO**

| Modelo ($d=32$) | bits | `MUL=0` | mAP $\ge0.91$ | std $\le0.06$ | Dist. $\le0.23$ | LCA $\le0.65$ | Erro base $\le0.05$ | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `SB5-Dual10` | 2.854% ✓ | Sim ✓ | **0.9521 ✓** | **0.0346 ✓** | 0.3189 ✗ | 0.975 ✗ | 11.30% ✗ | **Não** |
| `SB5-Dual12` | 2.854% ✓ | Sim ✓ | **0.9499 ✓** | **0.0392 ✓** | 0.3151 ✗ | 0.853 ✗ | 13.05% ✗ | **Não** |
| `SB7-Dual12` | 2.854% ✓ | Sim ✓ | **0.9344 ✓** | **0.0274 ✓** | 0.3283 ✗ | 0.920 ✗ | 12.83% ✗ | **Não** |

- **Veredito:** **A8 refutado.** Todos os 3 modelos novos fecham `mAP≥0.91`, `std≤0.06`, `bits<3%` e `MUL=0` — avanço direto sobre a `run_07` (onde só o `S5` fechava mAP/std) —, e a distorção caiu de `0.42–0.47` para `0.315–0.328`, mas ainda falha `dist≤0.23`, `LCA≤0.65` e erro base (`11.3–13.1% > 5%`). O `Static-v8` sob a mesma perda atinge `dist 0.2392`, `LCA 0.682` e erro base `5.18%`, confirmando que a leitura isotrópica do laço ainda limita a geometria/ancestralidade.

## 4. Critério B8 (Convergência 16× até `<1e-6`) — **CONFIRMADO (36/36)**

| Modelo | $\hat\lambda$ médio ± desvio | $\hat\lambda<0$ | $\max\|h_{128}\|_\infty$ | Queda mAP $t8\to32/128$ | $\Delta h_{128}$ médio (máx.) | $\Delta h_{128}<10^{-6}$ | Passam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10` | **−0.16272 ± 0.00835** | 12/12 | `4.0000` | `0.00184 / 0.00187` | `8.08e-9` (`5.15e-8`) | 12/12 | **12/12** |
| `SB5-Dual12` | **−0.16779 ± 0.00541** | 12/12 | `4.0000` | `0.00095 / 0.00097` | `2.76e-9` (`7.77e-9`) | 12/12 | **12/12** |
| `SB7-Dual12` | **−0.16658 ± 0.00585** | 12/12 | `3.6145` | `0.00119 / 0.00125` | `2.67e-9` (`5.42e-9`) | 12/12 | **12/12** |

- `36/36` execuções em ambos os horizontes, `36/36` com $\Delta h_{128}<10^{-6}$ (`\le5.15e-8`), `36/36` com $\hat\lambda<0$, norma $\le\Lambda=4$ e queda de mAP $\le0.02$. O certificado de Banach permanece válido com `p_i=2` (fator extra $\le2^{-2}$). **B8 confirmado.**

## 5. Critério C8 (Economia $\Delta$, `CoordFreeze` e Ops) — **REFUTADO (por margem estreita)**

| Modelo | $\varepsilon=0.10$ (sav / drop / adds) | $\varepsilon=0.15$ (sav / drop / adds) | `root_max` (ε=.01/.03/.05/.10/.15) | Zero-delta | Melhor `CoordFreeze` (`ε=.15, η=.05`) | ADDs efetivos | `Static-v8` | Competitivo? |
| --- | --- | --- | --- | :---: | --- | ---: | ---: | :---: |
| `SB5-Dual10` | `59.8% / −0.0025 / 1715` | **`69.3% / −0.0044 / 1422`** | `8/8/8/3/1` | 12/12 | sav `70.0%`, drop `−0.0031`, congelado `24.0%`, linhas salvas `13.6%` | **1333.83** | **1332.67** | ✗ (+1.16) |
| `SB5-Dual12` | `61.9% / +0.0014 / 1713` | **`70.3% / +0.0020 / 1456`** | `8/8/8/2/1` | 12/12 | sav `71.7%`, drop `+0.0047`, congelado `23.4%`, linhas salvas `13.0%` | 1354.04 | 1332.67 | ✗ (+21.4) |
| `SB7-Dual12` | `64.7% / −0.0031 / 1809` | **`73.4% / −0.0033 / 1497`** | `8/8/4/1/1` | 12/12 | sav `74.4%`, drop `−0.0032`, congelado `21.4%`, linhas salvas `12.6%` | 1394.08 | 1332.67 | ✗ (+61.4) |

- **O que melhorou:** a raiz **destravou** — `root_max` cai de `8` para `1–3` em $\varepsilon=0.10$ e `1` em $\varepsilon=0.15$ (em `SB7-Dual12`, `root_max=4` já em $\varepsilon=0.05$), com `eps_elegiveis=[0.10,0.15]` (`SB5`) e `[0.05,0.10,0.15]` (`SB7`); economia `69.3–74.4%` com queda de mAP negativa/nula; Zero-Delta `36/36` (`0` passos, `0` ops, `y` idêntico); `CoordFreeze` final congela `21–24%` das coordenadas e poupa `12.6–13.6%` das linhas.
- **Falha:** ADDs/SUBs efetivos mínimos `1333.83 / 1354.04 / 1394.08` ficam acima do `Static-v8` **`1332.67`** (`fixed_adds` do controle com `core_nnz` médio `1268.7`). O `SB5-Dual10` perde por apenas **`+1.16` ADDs/SUBs (~0.09%)**; ainda assim o critério `≤ Static-v8` é estrito e não se cumpre. A referência do controle agora foi lida corretamente de `ops_agregado["adds_subs_R8_mean"]` (correção de agregador). **C8 refutado por margem estreita.**

## 6. Critério D8 (Anti-Alucinação + Portão Relacional) — **REFUTADO**

| Modelo | AUROC UltraHard | Erro base anc. (100%) | Redução anc. 80% | Redução LCA 80% | Passam (indiv.) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `SB5-Dual10` | **1.0000** | 11.30% | **18.93%** | 5.97% | 0/12 |
| `SB5-Dual12` | **1.0000** | 13.05% | **14.95%** | 3.57% | 0/12 |
| `SB7-Dual12` | **1.0000** | 12.83% | **21.998%** | 5.81% | 1/12 |
| `Hyp-T3-Shift-Static-v8` (controle) | 1.0000 | **5.18%** | **58.07%** | 7.67% | 9/12 |

- **Veredito:** **D8 refutado.** AUROC `OOD-UltraHard` segue saturada em `1.0000` (Padrão/Hard/UltraHard), mas a redução de erro de ancestralidade a 80% de cobertura é `18.93%/14.95%/22.00%`, longe de `≥45%`, com erro base `11.3–13.1%` (pior que os `7.7–8.0%` da `run_07`). O controle `Static-v8` atinge `5.18%` e `58.07%`, confirmando que o gargalo é a leitura isotrópica do laço.

## 7. Diagnóstico e próximos passos

1. **O que a v8 resolveu:** (i) o choque de projeção de `alpha` — a parametrização sigmoide limitada a `[0.25,1.5]` + tabela de gap `≤0.125` manteve `alpha_hard∈[0.375,0.5]` e erro de quantização `≤0.024`, sem colapso; (ii) a raiz — `tau0=4.0` + `0.05*||h1(root)-h0(root)||_1` levou `root_max` a `1–3` nos $\varepsilon$ elegíveis; (iii) mAP/variância — todos os 3 modelos novos passam `mAP≥0.91` e `std≤0.06`; (iv) o custo fixo — `DualSparse` cortou `adds_R8` de `3914/4407` para `3552/3616/4128` e `weight_zero_fraction` subiu para `0.70–0.77`.
2. **O que a v8 não resolveu:** a assinatura geométrica do laço isotrópico continua deslocando o compromisso para o lado errado — a distorção caiu para `0.315–0.328`, mas o erro de ancestralidade subiu para `11–13%` (o contrário da `run_07`, onde `dist 0.42–0.47` convivia com `7.7–8.0%`); `LCA` piorou nas árvores balanceadas (`bal_b3/b4` `0.85–1.61`). O `Static-v8` (`dist 0.239`, `erro base 5.18%`, `red80 58.07%`) mostra que uma leitura **anisotrópica/radial calibrada** (duas camadas) resolve simultaneamente distorção e ancestralidade dentro de `0.7066 KB`; o `IsoCSD-16` global de 4 bits não fornece contraste radial por profundidade.
3. **Caminho recomendado (`run_09`/`EXP-004`):** (i) leitura híbrida `IsoCSD-16` (geometria isotrópica) + escala radial por profundidade/coordenada calibrada em bits restantes (`<3%` ainda permite ~`+0.16 KB` até 3% de 24.5 KB ≈ 2.94 KB; orçamento atual 0.699 KB → ~0.03 KB para 3%? na verdade 3% de 24.5KB = 0.735KB; restam ~0.036 KB = 288 bits), inspirada no `Static-v8`; (ii) rebaixar `λ_anc` para `≈0.55–0.65` e concentrar ancestralidade em margem radial (como o `Static-v8`), pois o deslocamento atual `λ_anc=0.90 + λ_rad_anc=0.15` sacrifica ancestralidade por distorção; (iii) corrigir a competição C8 no orçamento: com `fixed_adds=480` o `SB5-Dual10` já está a `+1.16` do controle; reduzir `per_step_adds` (p.ex. `K_core=4` ou fusão de passos) ou aumentar a economia de passos nas folhas fecha a margem; (iv) adotar `J` de seleção que penalize também `erro base`/ancestralidade para não escolher curvaturas que pioram LCA.
4. **Campeão para os blocos seguintes:** `Hyp-T3-SB5-Dual10-Iso16-R8` (melhor mAP/J, `2.854%` bits, `MUL=0`) segue para `EXP-002b run_03` e `EXP-002c run_03`.

## 8. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run08 --workers 8 --budget-seconds 1500` (a partir de `experimentos/EXP-002-atrator-hiperbolico-laco/`).
- **JSON oficial:** `resultados/run_08/resultado_exp002_run_08.json`.
- **CSVs (15):** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `coord_freeze_resumo.csv`, `zero_delta.csv`, `ood_ultrahard_por_execucao.csv`, `ood_ultrahard_resumo.csv`, `latencia_cpu.csv`, `criterios_run08.csv`.
- **Gráficos (4):** `grafico_01_precisao_e_variancia_run08.png`, `grafico_02_extrapolacao_16x_dualsparse.png`, `grafico_03_parada_coordfreeze_ops_run08.png`, `grafico_04_ood_ultrahard_risco_run08.png`.
- **Código:** `src/layers_run08.py`, `src/train_run08.py`, `src/post_run08.py`, `src/plot_run08.py`, `src/run_experiment_exp002_run08.py`; testes em `src/test_exp002.py` (`29/29`).
- **Teoria:** Adendo v8 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run08.md`.
- **Imutabilidade:** `180/180` arquivos de resultados anteriores inalterados (SHA-256 externo + JSON interno `inalterado=True`).
