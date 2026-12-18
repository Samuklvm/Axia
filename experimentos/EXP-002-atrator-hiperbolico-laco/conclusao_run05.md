# Conclusão — `EXP-002` `run_05`: `SparseBanach-IsoCSD` (Fusão Isotrópica Definitiva)

- **Rodada:** `resultados/run_05/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **19/19 aprovados** (16 anteriores + 3 novos obrigatórios): `IsoCSD` global estritamente isotrópico (cosseno preservado exatamente, $\alpha_{\text{iso}}>0$), 3 shifts + 2 add/sub por coordenada, `MUL=0` e `10 bits <= 12`; `Sparse-CSD-Banach` K=5/7 com `popcount<=K`, $L_i\le0.9375<1$, contração estrita até $R=128$ em FP64, `0 NaN` e `MUL=0`; `bits_pct_vs_euc64 < 3.0%` em $d=32$; amostragem v5 70/15/15 estritamente no split de treino (zero vazamento).
- **Estabilidade numérica:** `0` execuções com `nan_detected=True` em **240** treinos; `total_layer_muls=0` em **240/240**; certificado de Banach `192/192` nos modelos novos; reprodutibilidade pós-treino com diferença máxima `0.0` em mAP/distorção nas 60 execuções.
- **Tempo:** `986.5s` (~16,4 min) em 8 workers (`726.3s` treino + `259.7s` pós-treino), acima do orçamento nominal de ~9–11 min — registrado honestamente.
- **Integridade:** snapshot antigo 56/56 inalterado (`missing=[]`, `changed=[]`), `git diff` vazio para `EXP-001/resultados` e `EXP-002/resultados/run_01/02/03/04`; JSON interno `101/101` arquivos anteriores com `inalterado=True`.
- **Escopo:** 192 treinos novos (`SparseBanach5-IsoCSD-R8` e `SparseBanach7-IsoCSD-R8` × 4 árvores × 2 dims × 4 curvaturas × 3 seeds) + 48 do controle `Hyp-T3-Shift-Static-v5`; 60 pós-treinos em $c^*_J$ (24 por modelo novo + 12 controle); comparações com `SparseBanach7 run_04`, `NL-Rad run_03`, `Banach run_02`, `Static run_02` e `Euc-FP32 d=64` carregadas dos JSONs imutáveis (sem retreino de baselines).

---

## 1. Implementação (Adendo v5)

- **Núcleo:** `Sparse-CSD-Banach` Top-$K$ com $K=5$ e $K=7$, `Shift-Sat` ímpar e tabela CSD de Banach ($L_i\le15/16$, $m_i\in\{0,1,2,3\}$); $k_{\text{in}}$ inicializado em $+1$ como no núcleo vencedor da `run_04`.
- **Leitura `IsoCSD` global (3 termos diádicos):** $\alpha_{\text{iso}}=2^{k_1}+s_1 2^{k_1-\delta_1}+s_2 2^{k_1-\delta_1-2}$, $k_1\in\{-2,\dots,2\}$, $\delta_1\in\{1,2\}$, $s_{1,2}\in\{-1,0,1\}$; **10 bits totais**, **3 bit-shifts + 2 add/sub por coordenada**, `MUL=0`, $\alpha_{\text{iso}}\ge\frac38 2^{k_1}>0$ (escala escalar positiva: isotropia exata). Inicialização neutra $\alpha=1{,}0$ ($k_1=0,\delta_1=1,s_1=s_2=0$), relaxação contínua nos primeiros 250 passos e annealing QAT `smoothstep` até o passo 400; avaliação final 100% dura.
- **Memória:** $d=32$: `5702,16 bits = 0,6961 KB = 2,841%` de `Euc-FP32 d=64` (`<3,0%`, economiza `214` bits vs `CSD-2` da `run_04`); $d=16$: `2428,56 bits = 0,2965 KB` (`1,210%`). `popcount` médio `5,0`/`7,0`; `core_nnz` d32 `160`/`224` vs denso `732`.
- **Perda/otimizador:** 400 passos, `AdamW lr=0,04`, warmup 20, cosseno até `lr_min=0,005`, `grad_clip=2,0`, `quant_warmup=50`; `weight_decay=0` em escalas/expoentes/bias/leitura e `1e-4` apenas nas matrizes $W$; batch 2048 = **70% uniformes + 15% locais ($d\le2$) + 15% ancestrais**; $\lambda_{\text{dist}}=1,5$ (L1 relativa), $\lambda_{\text{anc}}=0,55$, $\lambda_{\text{gromov}}=0,12$, $\lambda_{\text{root}}=0,1$, $\lambda_{\text{eq}}=0,25$, $\lambda_{\text{rad}}=0,15$ (casca $[0,70;0,96]$); multi-passo `0,35/0,65`. Controle `Static-v5` em $d=32$ sob a mesma perda/cronograma/amostragem.

## 2. Resultados Principais — $d=32$ (selecionados em $c^*_J$, inferência dura)

| Modelo | mAP_hard | Distorção (val) | MAE LCA | ROC-AUC (val) | $\tilde r$ | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SparseBanach5-IsoCSD-R8` | 0.9052 ± 0.0435 | 0.2417 ± 0.0487 | 0.659 ± 0.308 | 0.9327 | 0.669 | 0.6961 / 2.841% | **0** |
| `SparseBanach7-IsoCSD-R8` | **0.9120 ± 0.0453** | **0.2157 ± 0.0446** | **0.627 ± 0.225** | 0.9074 | 0.757 | 0.6961 / 2.841% | **0** |
| `Hyp-T3-Shift-Static-v5` (controle) | 0.8318 ± 0.0499 | **0.1708 ± 0.0228** | **0.429 ± 0.052** | **0.9854** | 0.745 | 0.7066 / 2.884% | **0** |
| `SparseBanach7` (`run_04`) | 0.8882 ± 0.0739 | 0.3353 ± 0.0528 | 0.562 ± 0.103 | 0.9917 | 0.616 | 0.7222 / 2.948% | 0 |
| `NL-Rad` (`run_03`) | 0.9197 ± 0.1778 | 0.2555 ± 0.0764 | 1.223 ± 0.365 | 0.9470 | 0.850 | 0.7072 / 2.89% | 0 |
| `Banach-R8` (`run_02`) | 0.9521 ± 0.0514 | 0.3739 ± 0.0506 | 1.284 ± 0.305 | 0.9384 | 0.777 | 0.7066 / 2.88% | 0 |
| `Static` (`run_02`) | 0.8897 ± 0.0576 | 0.2469 ± 0.0802 | 1.048 ± 0.248 | 0.9931 | 0.865 | 0.7066 / 2.88% | 0 |
| `Euc-FP32 d=64` (`run_02`) | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | **0.631 ± 0.037** | 0.9997 | — | 24.5 / 100% | 6144 |

- Em $d=16$: `Sparse5` mAP `0.8526 ± 0.0796`, dist `0.2716`, LCA `0.745`, AUC `0.9031`; `Sparse7` `0.8543 ± 0.0932`, dist `0.2841`, LCA `0.803`, AUC `0.8981`.
- **Por árvore (`Sparse7-IsoCSD d=32`):** `bal_b2_L8` ($c^*=0.05$) `0.9538/0.2797/0.422`; `bal_b3_L6` ($0.5$) `0.9462/0.2198/0.883`; `bal_b4_L5` ($0.25$) `0.8772/0.1709/0.527`; `irregular_n600` ($0.05$) `0.8708/0.1926/0.673`. Três das quatro árvores têm distorção `<=0.22`; `bal_b2` puxa a média para `0.2157` (ainda dentro do alvo `<=0.22`).
- **O que a v5 entregou:** `Sparse7` atinge distorção `0.2157 <= 0.22` (vs `0.3353` na `run_04`, `-35,7%`), LCA `0.627 < 0.70`, `std(mAP)=0.0453 <= 0.06` (fim da bimodalidade) e `2.841%` dos bits (`<3,0%`, `MUL=0`), com mAP `0.9120` (acima de `0.8882` da `run_04` e do controle `Static-v5` `0.8318`, mas abaixo de `0.93`). A leitura isotrópica funcionou exatamente como previsto para a geometria global.
- **Ablação contra o controle justo `Static-v5`:** o controle v5 recuperou a distorção e melhorou bastante `Static run_02` (`0.2469→0.1708`; LCA `1.048→0.429`), mas **não** recuperou o mAP (`0.8897→0.8318`). `Sparse7` ganha do controle em mAP (`+9,6%` relativo), empata em LCA/erro base (`0.627` vs `0.429` e `15,4%` vs `5,5%` — na verdade perde em ancestralidade) e perde em distorção (`0.2157` vs `0.1708`) e ops adaptativas d32 (`1989` vs `1369` em $\varepsilon=0.10$). A fronteira de Pareto não é fechada.

## 3. Critério A5 (Vitória Completa Iso-Memória) — **REFUTADO**

| Modelo ($d=32$) | bits | MUL=0 | mAP $\ge0.93$ | std $\le0.06$ | Dist. $\le0.22$ | LCA $<0.70$ | Erro base $\le0.045$ | Pareto $\ge$ Static-v5 | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `Sparse5-IsoCSD` | 2.841% | Sim | 0.9052 ✗ | 0.0435 ✓ | 0.2417 ✗ | 0.659 ✓ | 0.1429 ✗ | Não (dist/err/ops) | Não |
| `Sparse7-IsoCSD` | 2.841% | Sim | 0.9120 ✗ | 0.0453 ✓ | **0.2157 ✓** | **0.627 ✓** | 0.1540 ✗ | Não (dist/err/ops) | Não |

- **Veredito:** **A5 refutado.** `Sparse7` cumpre `bits<3,0%`, `MUL=0`, `std<=0.06`, `dist<=0.22` e `LCA<0.70`, mas falha **mAP `0.9120 < 0.93`** e **erro base de ancestralidade `15,4% >> 4,5%`**; `Sparse5` também falha mAP/distorção/erro base. Contra `Static-v5`, os novos modelos perdem em distorção (`0.242/0.216` vs `0.171`), ancestralidade (`14–15%` vs `5,5%`) e ops (`1870/1989` vs `1369`), vencendo apenas em mAP.
- **Diagnóstico:** a v5 curou o achatamento anisotrópico e a distorção (o `IsoCSD` global preserva os ângulos; `Sparse7` caiu de `0.335` para `0.216` e `std` de `0.074` para `0.045`), mas o rebalanceamento da perda (`λ_anc` `1,0→0,55`, `λ_gromov` `0,25→0,12`, 70% de pares uniformes) degradou severamente a calibração do cone de ancestralidade dos laços esparsos: o erro base subiu de `4,4%` (`run_04`) para `15,4%` e a AUC de validação de ancestralidade caiu de `0,99` para `0,91`. O `Static-v5` sob a mesma perda mantém AUC `0,985` e erro base `5,5%`, mostrando que o problema é específico da geometria/aprendizado dos laços `Shift-Sat`+`Sparse-CSD-Banach` com a perda rebalanceada (provavelmente a escala global `IsoCSD` não fornece a flexibilidade radial que o cone dos laços usava, e/ou `λ_anc` baixo não compensa). Restaurar `λ_anc≈1,0`/`λ_gromov≈0,25` ou adicionar uma margem relacional de ancestralidade ao treino é o caminho natural para a `run_06`.

## 4. Critério B5 (Banach 16× Inquebrável) — **CONFIRMADO (48/48)**

| Modelo | $\hat\lambda$ médio ± desvio | Faixa | $\hat\lambda<0$ | $\max\|h_{128}\|_\infty$ (máx.) | Norma ok $t=32/128$ | Queda mAP $t8\to32/128$ | Passam ambos |
| --- | ---: | --- | ---: | --- | :---: | ---: | ---: |
| `Sparse5-IsoCSD` | **−0.1585 ± 0.0054** | `[-0.1670, -0.1498]` | 24/24 | 3.5629 ± 0.3819 (máx. `4.0000`) | 24/24 / 24/24 | −0.00050 ± 0.00167 | **24/24** |
| `Sparse7-IsoCSD` | **−0.1608 ± 0.0054** | `[-0.1707, -0.1519]` | 24/24 | 3.6054 ± 0.3013 (máx. `4.0000`) | 24/24 / 24/24 | −0.00006 ± 0.00093 | **24/24** |

- `192/192` treinos novos com `banach_cert_ok=True`; $L_{\max}=0.9375$ ($K=5$, `popcount=5`) e `0.875` ($K=7$, `popcount=7`) em $d=32$; $\rho_{\max}=0.96875/0.9375<1$; extrapolação plana em mAP/distorção (`Sparse5` mAP `0.8789→0.8794`; `Sparse7` `0.8832→0.8832`) com `0 NaN`. **B5 confirmado.**

## 5. Critério C5 (Economia $\Delta$ + Ops Competitivos com Static) — **REFUTADO**

| Modelo (d32) | $\varepsilon=0.05$ | $\varepsilon=0.10$ | $\varepsilon=0.15$ | Raiz (prof. 0) máx. | Zero-delta | ADDs/SUBs adapt. d32 | Static-v5 |
| --- | ---: | ---: | ---: | ---: | :---: | ---: | ---: |
| `Sparse5-IsoCSD` | sav 50.5%, drop −0.0008, adds 2315 | 65.0%, −0.0010, adds 1870 | **71.6%, −0.0021, adds 1665** | `.05/.10`: 8; `.15`: **7** | 24/24 | 1665 ($\varepsilon=0.15$) | 1369 |
| `Sparse7-IsoCSD` | sav 53.1%, drop −0.0003, adds 2477 | 66.7%, −0.0003, adds 1989 | **73.2%, +0.0030, adds 1754** | `.05/.10`: 8; `.15`: **7** | 24/24 | 1754 ($\varepsilon=0.15$) | 1369 |

- **Economia e zero-delta OK:** em $\varepsilon=0.15$ ambos têm economia `71,6–73,2%`, queda média `≤0,015` (`−0,0021/+0,0030`; queda máx. individual `0,0064/0,0132`), raiz corrigida (`5,17/5,42`, máx. `7<8`) e zero-delta `48/48` (`0` ops, `y` idêntico). Em $\varepsilon\le0.10$ a raiz ainda satura em `8` passos para todos os modelos, como na `run_04`.
- **Falha do critério:** (i) a raiz sem bug só ocorre em $\varepsilon=0.15$; (ii) nesse ponto os `ADDs/SUBs` adaptativos d32 (`1665/1754`) ainda são **maiores que o `Static-v5` (`1369`)** — o `IsoCSD` global de 3 shifts + 2 add/sub por coordenada adiciona custo frente ao `run_04` (`CSD-2` 2 shifts + 1 add/sub) e o núcleo K=5/7 tem mais nnz (`160/224` vs `96` do K=3); o corte de núcleo ainda é forte (`-78,1%/-69,4%` vs denso `732`) e `adds_subs_R8` `3865/4379` vs `Banach run_02` `7493`, mas o adaptativo não bate o estático `Static-v5` `1369`. **C5 refutado.**
- **Ops/latência (agregado 24 execuções):** `Sparse5` laço `66,33 µs`, adaptativa `48,04`, zero-delta `0,154`; `Sparse7` `71,68`/`50,01`/`0,159`; `Static-v5` `19,28` (estático); baselines `Euc 0,25`, `Static run_02 16,16`, `Banach 64,60/38,39/0,10`, `NL-Rad 66,55/22,60/0,10`.

## 6. Critério D5 (Anti-Alucinação + Portão Relacional) — **REFUTADO**

| Modelo | AUROC Padrão | AUROC Hard | AUROC UltraHard (subtle/chimera/cross) | Erro base anc. (100%) | Redução anc. 80% | Redução LCA 80% | Passam (AUC $\ge0.85$ e red. $\ge45\%$) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| `Sparse5-IsoCSD` | 1.0000 | 1.0000 | **1.0000** (1.0/1.0/1.0) | 14.29% | **14.27%** | 1.5% | 0/24 (falha red.) |
| `Sparse7-IsoCSD` | 1.0000 | 1.0000 | **1.0000** (1.0/1.0/1.0) | 15.40% | **12.25%** | 2.2% | 1/24 (falha red.) |
| `Hyp-T3-Shift-Static-v5` (controle) | 1.0000 | 1.0000 | 1.0000 | 5.50% | **63.55%** | 13.4% | 11/12 (passa) |
| `Banach-R8 (run_02)` (salvo) | 1.0000 | 1.0000 | 1.0000 | 14.45% | 25.75% | — | — |
| `NL-Rad-R8 (run_03)` (salvo) | 1.0000 | 1.0000 | 1.0000 | 15.23% | 7.14% | — | — |
| `SparseBanach7 (run_04)` (salvo) | 1.0000 | 1.0000 | 1.0000 | 4.36% | 49.83% | — | — |
| `Euc-FP32 d=64` (salvo) | 0.9762 | 0.9843 | 0.9624 (0.930/0.975/0.982) | 0.00% | 0.00% | — | — |

- **AUROC:** permanece **`1.0000`** em Padrão, Hard e UltraHard para todos os modelos ternários (o baseline FP32 fica em `0.9762/0.9843/0.9624`); o `OOD-UltraHard` continua saturado.
- **Portão relacional:** com o erro base de ancestralidade `14,3–15,4%`, em 80% de cobertura o erro cai apenas para `12,38%`/`13,76%` (redução `14,3%`/`12,3%` << `45%`); `MAE LCA` cai apenas `1,5–2,2%`. Apenas `0/24` e `1/24` execuções individuais superam `45%`. O `Static-v5` (mesma perda) atinge `63,6%` de redução com erro base `5,5%`.
- **Veredito:** **D5 refutado.** A regressão de ancestralidade da `run_04` (`4,4%`) para a `run_05` (`15,4%`) é consequência direta do rebalanceamento da perda (menos `λ_anc`/`λ_gromov` e 70% de pares uniformes) sobre os laços esparsos, e derruba tanto A5 quanto D5.

## 7. Diagnóstico e lições

1. **A hipótese geométrica do `IsoCSD` foi confirmada:** o readout global de 3 termos ($\alpha>0$, isotropia exata, 10 bits, 3 shifts + 2 add/sub) reduziu a distorção da `run_04` para `0.2157 <= 0.22` (com LCA `0.627 < 0.70` e `std 0.0453 <= 0.06`) usando só `2.841%` dos bits e `MUL=0`, e o `K=7` superou o `K=5` em mAP/distorção/LCA. Quase todos os alvos geométricos de A5 foram atingidos — exceto o mAP (`0.912` vs `0.93`) e a ancestralidade (`15,4%` vs `4,5%`).
2. **O rebalanceamento da perda custou a ancestralidade:** baixar `λ_anc` para `0,55`, `λ_gromov` para `0,12` e subir os pares uniformes para `70%` melhorou distorção/mAP relativa à `run_04`, mas fez o erro base de ancestralidade dos laços saltar de `4,4%` para `15,4%` (AUC de validação `0,99→0,91`). O controle `Static-v5` não sofreu isso (AUC `0,985`, erro `5,5%`, redução `63,6%`), indicando que a arquitetura estática compensa o `λ_anc` menor, enquanto o laço `Shift-Sat`+`Sparse-CSD-Banach` precisa de sinal de ancestralidade mais forte (ou de uma margem relacional no treino).
3. **Controle `Static-v5` parcial:** melhorou distorção (`0.2469→0.1708`) e LCA (`1.048→0.429`) frente ao `Static run_02`, mas caiu em mAP (`0.8897→0.8318`) — a perda v5 ainda não recupera o mAP do estático da `run_02`.
4. **C5:** a economia e o zero-delta funcionam, mas a raiz só corrige em $\varepsilon=0.15$ e o custo por consulta do `IsoCSD` (3 shifts+2 adds) + K=5/7 deixa o adaptativo acima do `Static-v5`; o corte de núcleo continua massivo (`-78%/-69%` nnz).
5. **Próximo passo (`run_06`, sem tocar `run_05`):** manter `IsoCSD` global/isotrópico e a amostragem 70% uniformes (que resolveram distorção/LCA/estabilidade), restaurar `λ_anc≈1,0` e `λ_gromov≈0.25` (ou adicionar margem relacional de cone no treino) e reduzir o custo do readout (ex.: 2 termos/`IsoCSD` com resolução fina) para fechar A5/D5/C5 simultaneamente.

## 8. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run05 --workers 8 --budget-seconds 780`
- **JSON oficial:** `resultados/run_05/resultado_exp002_run_05.json`
- **CSVs (18):** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `comparacao_baselines.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `parada_adaptativa_por_execucao.csv`, `parada_adaptativa_por_profundidade.csv`, `zero_delta.csv`, `ood_ultrahard_por_execucao.csv`, `ood_ultrahard_resumo.csv`, `latencia_cpu.csv`, `ops_por_consulta.csv`, `criterios_run05.csv`.
- **Gráficos (4):** `grafico_01_precisao_e_variancia_run05.png`, `grafico_02_extrapolacao_16x_isocsd.png`, `grafico_03_parada_delta_e_ops_run05.png`, `grafico_04_ood_ultrahard_e_risco_cobertura_run05.png`.
- **Teoria:** Adendo v5 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run05.md`.
- **Imutabilidade:** `EXP-001/resultados/*` e `EXP-002/resultados/run_01/run_02/run_03/run_04` inalterados (snapshot antigo 56/56 + `git diff` limpo; JSON interno `101/101` `inalterado=True`).
