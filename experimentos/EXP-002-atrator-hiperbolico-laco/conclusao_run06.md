# Conclusão — `EXP-002` `run_06`: `FWHT-16` + `Sparse-CSD-Banach` + `IsoCSD-16` (4 bits) + `CoordFreeze` + Perda v6

- **Rodada:** `resultados/run_06/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **23/23 aprovados** (19 anteriores + 4 novos): `FWHT-16` ortogonal/`MUL=0`; certificado de Banach $\ell_2$ via `g_spec` ($\sigma_{\max}$ contração em $R=128$, `0 NaN`, `MUL=0`); `IsoCSD-16` 4 bits isotrópico e `bits_pct_euc64 < 3,0%`; `CoordFreeze` determinístico com redução de ops e Zero-Delta.
- **Estabilidade numérica:** `0` execuções com `nan_detected=True` em **144** treinos; `total_layer_muls=0` em **144/144**; certificado de Banach **96/96** execuções em laço (`banach_cert_ok=True`); reprodutibilidade pós-treino com diferença máxima `0.0` em mAP/distorção nas 36 execuções.
- **Tempo:** `808.7s` (~13,5 min) em 10 workers (`589.5s` treino + `219.0s` pós-treino).
- **Integridade:** snapshot externo `124/124` arquivos anteriores inalterado (`missing=[]`, `changed=[]`), snapshot antigo `56/56` ok, `git diff` vazio para `EXP-001/resultados` e `EXP-002/resultados/run_01..05`; JSON interno `124/124` arquivos anteriores com `inalterado=True`.
- **Escopo:** **144 treinos** (96 novos: `Hyp-T3-FWHT-SparseBanach5-Iso16-R8` e `Hyp-T3-FWHT-SparseBanach7-Iso16-R8` × 4 árvores × 1 dim ($d=32$) × 4 curvaturas × 3 seeds; 48 do controle `Hyp-T3-Shift-Static-v6` em $d=32$) + **36 pós-treinos** em $c^*_J$ (12 por modelo, incluindo o controle).
- **Veredito do Portão 1:** **NÃO FECHADO (1/4)** — `A6=False`, `B6=True`, `C6=False`, `D6=False`, `PORTAO_1_4_4=False`.

---

## 1. Implementação (Adendo v6)

- **`FWHT-16` + permutação:** 2 blocos de 16 em $d=32$; 4 estágios borboleta + `>>2`; `MUL=0`; isometria $\ell_2$ exata; permutação fixa de intercalação nos passos pares do laço (mistura global em 2 passos, custo zero).
- **Certificado de Banach $\ell_2$:** $g_{\text{spec}}\ge0$ mínimo com $2^{-g_{\text{spec}}}\|\Gamma\widehat W_{\text{core}}\|_2\le0{,}9375$; nos 96 treinos em laço, `g_spec=0` em 40 e `g_spec=1` em 56; $\sigma_{\max,\ell_2}\in[0.5788, 1.8000]$ (média `1.0262`); $\rho_{2}=0.5(1+2^{-g_{\text{spec}}}\sigma)\in[0.7379, 0.9642]$ (média `0.8377`) — todos $<1$; certificado `96/96`.
- **`IsoCSD-16`:** tabela fixa de 16 escalas CSD-2 exatas, **4 bits totais**, máx. 2 bit-shifts + 1 add/sub por coordenada, `MUL=0`, escala escalar positiva (isotropia exata). `alpha_soft` contínuo com guarda de positividade `[0.05, 2.5]`, init `1.0`, `weight_decay=0`; projeção STE para o valor mais próximo da tabela após o passo 250. Distribuição de `alpha` duro nos 48 treinos em laço de cada modelo: `S5` — `0.25` (12), `0.3125` (9), `0.4375` (8), `0.375` (7), `0.1875` (5), `0.5` (3), `0.5625` (3), `0.625` (1); `S7` — `0.3125` (13), `0.25` (12), `0.375` (7), `0.1875` (5), `0.4375` (5), `0.5` (3), `0.5625` (2), `0.625` (1).
- **Memória:** `5696.16 bits = 0.6953 KB = 2.838%` de `Euc-FP32 d=64` (`24.5 KB`), `MUL=0` (`core_nnz` `160` para $K=5$ e `224` para $K=7$ vs. denso `732`; `nnz_in` médio `604`).
- **Perda v6:** 400 passos, `AdamW lr=0.04`, warmup 20, cosseno até `lr_min=0.005`, `grad_clip=2.0`, `quant_warmup=50`, `weight_decay=1e-4` só nas matrizes $W$; batch 2048 = **60% uniformes + 20% locais ($d_T\le2$) + 20% ancestrais**; $\lambda_{\text{dist}}=1.15$, $\lambda_{\text{anc}}=0.90$, $\lambda_{\text{rad\_anc}}=0.25$ com $m_{\text{rad}}=0.10$ (valor operacional adotado e documentado no Adendo v6), $\lambda_{\text{gromov}}=0.15$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{eq}}=0.25$, $\lambda_{\text{rad}}=0.15$ (casca $[0.70; 0.96]$); multi-passo `0.35/0.65`. Controle `Hyp-T3-Shift-Static-v6` sob a mesma perda/cronograma/amostragem aplicável.
- **Operações auditadas ($R=8$, d=32):** `FWHT` `4d` adds + `d` shifts por aplicação; `adds_subs_R8` médios `S5 4827.7`, `S7 5340.4` vs. `Static-v6 1337.6`; `shifts_R8` médios `1829.3`/`1797.3` vs. `Static 64`.

## 2. Resultados Principais — $d=32$ (selecionados em $c^*_J$, inferência dura)

| Modelo | mAP_hard | Distorção (val) | MAE LCA | ROC-AUC (val) | $\tilde r$ | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `FWHT-SparseBanach5-Iso16-R8` | 0.8631 ± 0.1505 | 0.4481 ± 0.1863 | 0.665 ± 0.183 | 0.9483 ± 0.0408 | 0.523 | 0.6953 / 2.838% | **0** |
| `FWHT-SparseBanach7-Iso16-R8` | 0.8471 ± 0.2170 | 0.4641 ± 0.1445 | 0.805 ± 0.225 | 0.9627 ± 0.0264 | 0.513 | 0.6953 / 2.838% | **0** |
| `Hyp-T3-Shift-Static-v6` (controle) | 0.7815 ± 0.0530 | **0.2651 ± 0.0717** | 0.741 ± 0.368 | **0.9956 ± 0.0022** | 0.806 | 0.7066 / 2.884% | **0** |
| `Sparse7-IsoCSD` (`run_05`, ref.) | **0.9120 ± 0.0453** | **0.2157 ± 0.0446** | **0.627 ± 0.225** | 0.9074 | 0.757 | 0.6961 / 2.841% | 0 |
| `SparseBanach7` (`run_04`, ref.) | 0.8882 ± 0.0739 | 0.3353 ± 0.0528 | **0.562 ± 0.103** | 0.9917 | 0.616 | 0.7222 / 2.948% | 0 |
| `Euc-FP32 d=64` (`run_02`, ref.) | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | 0.631 ± 0.037 | 0.9997 | — | 24.5 / 100% | 6144 |

**Por árvore (`c*_J` escolhido por $J=\text{mAP}-0.5\,\text{Dist}$):**

| Modelo | `bal_b2_L8` | `bal_b3_L6` | `bal_b4_L5` | `irregular_n600` |
| --- | --- | --- | --- | --- |
| `FWHT-S5-Iso16` | $c^*=0.1$: mAP `0.9801`, dist `0.6598`, LCA `0.824` | $c^*=0.05$: `0.6224`/`0.2845`/`0.408` | $c^*=0.25$: `0.9409`/`0.5994`/`0.684` | $c^*=0.05$: **`0.9089`/`0.2489`/`0.743`** |
| `FWHT-S7-Iso16` | $c^*=0.05$: mAP `0.9135`, dist `0.5628`, LCA `0.647` | $c^*=0.1$: `0.8253`/`0.5517`/`0.940` | $c^*=0.25$: `0.7434`/`0.5182`/`0.912` | $c^*=0.05$: **`0.9063`/`0.2238`/`0.721`** |
| `Static-v6` (controle) | $c^*=0.05$: `0.8373`/`0.2578`/`0.551` | $c^*=0.5$: `0.7781`/`0.3555`/`1.092` | $c^*=0.5$: `0.7241`/`0.2855`/`0.963` | $c^*=0.1$: `0.7865`/**`0.1615`**/`0.358` |

- **Leitura:** o `FWHT-16` + `IsoCSD-16` atinge `2.838%` dos bits (`5696.16 bits = 0.6953 KB`, o menor consumo até agora, economizando `6 bits` vs. `run_05` e `220 bits` vs. `run_04`), `MUL=0`, `96/96` certificados de Banach $\ell_2$ e boa geometria em `irregular_n600` (`S7`: mAP `0.9063`, dist `0.2238`, LCA `0.721`) — mas a média selecionada em $c^*_J$ é puxada para baixo por colapsos parciais: `S7 bal_b4 seed 2026` mAP `0.2741`; `S5 bal_b3` mAP `0.555–0.748`; `α` duro em `0.1875` em 5/48 treinos de cada modelo; $\tilde r$ médio `0.513–0.523` (muito abaixo da casca alvo `[0.70; 0.96]`). Em 12 execuções selecionadas por modelo, `S5` tem `0/12` com dist $\le0.22$, `4/12` com LCA $\le0.65$ e `7/12` com mAP $\ge0.92$; `S7` tem `1/12` com dist $\le0.22$ (só `irregular_n600 seed 137`, `0.1950`), `2/12` com LCA $\le0.65$ e `7/12` com mAP $\ge0.92$. O controle `Static-v6` é mais estável em distorção (`0.2651`) e AUC (`0.9956`), mas tem mAP médio `0.7815`.

## 3. Critério A6 (Vitória Geométrica $d=32$) — **REFUTADO**

| Modelo ($d=32$) | bits | `MUL=0` | mAP $\ge0.92$ | std $\le0.06$ | Dist. $\le0.22$ | LCA $\le0.65$ | Erro base $\le0.05$ | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `FWHT-S5-Iso16` | 2.838% ✓ | Sim ✓ | 0.8631 ✗ | 0.1505 ✗ | 0.4481 ✗ | 0.665 ✗ | 10.16% ✗ | **Não** |
| `FWHT-S7-Iso16` | 2.838% ✓ | Sim ✓ | 0.8471 ✗ | 0.2170 ✗ | 0.4641 ✗ | 0.805 ✗ | 8.14% ✗ | **Não** |

- **Veredito:** **A6 refutado.** Apenas `bits < 3,0%` e `MUL=0` são cumpridos. Todos os alvos geométricos falham na média selecionada: mAP `0.863/0.847 < 0.92`, `std 0.151/0.217 > 0.06`, distorção `0.448/0.464 > 0.22`, LCA `0.665/0.805 > 0.65` (S5 fica a `0.015` do alvo) e erro base de ancestralidade `10.16%/8.14% > 5%`. O controle `Static-v6` também não passa em mAP (0.7815) e LCA (0.741), embora atinja distorção `0.2651` e erro base `2.99%`.

## 4. Critério B6 (Banach 16× Inquebrável) — **CONFIRMADO (24/24)**

| Modelo | $\hat\lambda$ médio ± desvio | Faixa | $\hat\lambda<0$ | $\max\|h_{128}\|_\infty$ (máx.) | Norma ok $t=32/128$ | Queda mAP $t8\to32/128$ | Passam ambos |
| --- | ---: | --- | ---: | --- | :---: | ---: | ---: |
| `FWHT-S5-Iso16` | **−0.01329 ± 0.00238** | — | 12/12 | 3.1245 ± 0.5622 (máx. `4.0000`) | 12/12 / 12/12 | −0.00024 / −0.00024 | **12/12** |
| `FWHT-S7-Iso16` | **−0.01487 ± 0.00275** | — | 12/12 | 2.9460 ± 0.3981 (máx. `3.4643`) | 12/12 / 12/12 | +0.00006 / +0.00006 | **12/12** |

- `96/96` treinos em laço com certificado `banach_cert_ok=True` ($\sigma_{\max,\ell_2}\le1.80$, $g_{\text{spec}}\in\{0,1\}$, $\rho_2\le0.9642<1$). Extrapolação plana em mAP (`S5` `0.8631→0.8633→0.8633`; `S7` `0.8471→0.8471→0.8471`) e distorção (`0.4481→0.4477`; `0.4641→0.4639`) com `0 NaN`. **B6 confirmado.**

## 5. Critério C6 (Economia $\Delta$, `CoordFreeze` e Ops Competitivos) — **REFUTADO**

| Modelo (d32) | $\varepsilon=0.05$ | $\varepsilon=0.10$ | $\varepsilon=0.15$ | Raiz (prof. 0) máx. | Zero-delta | Melhor `CoordFreeze` | ADDs/SUBs efetivos | `Static-v6` |
| --- | ---: | ---: | ---: | ---: | :---: | --- | ---: | ---: |
| `FWHT-S5-Iso16` | sav `37.8%`, drop `−0.0002`, adds `3285` | `61.6%`, `+0.0026`, `2308` | **`72.6%`, `+0.0052`, `1856`** | 8 em todos os $\varepsilon$ | 12/12 | `ε=0.15, η=0.05`: sav `73.8%`, drop `+0.0044`, congelado final `16.0%`, linhas salvas `8.5%`, adds `1769` | 1769 | 1343 |
| `FWHT-S7-Iso16` | sav `39.1%`, drop `−0.0005`, adds `3555` | `64.4%`, `−0.0007`, `2393` | **`72.9%`, `−0.0009`, `1998`** | 8 em todos os $\varepsilon$ | 12/12 | `ε=0.15, η=0.05`: sav `74.0%`, drop `−0.0013`, congelado final `18.3%`, linhas salvas `9.3%`, adds `1894` | 1894 | 1343 |

- **Economia e zero-delta OK:** em $\varepsilon=0.15$, economia `72.6–72.9%` com queda média de mAP `≤0.015` (`+0.0052`/`−0.0009`); Zero-Delta `24/24` (`0` passos, `0` ops de núcleo, `y` idêntico ao cache); `CoordFreeze` é determinístico e reduz ops (`adds_eff 1856→1769/1998→1894` em `ε=0.15, η=0.05`), com fração congelada final `16.0%/18.3%` e linhas de núcleo poupadas `8.5%/9.3%`.
- **Falha do critério:** (i) a raiz **satura em 8 passos em todos os $\varepsilon$** (`0.01–0.15`) para ambos os modelos — nenhum $\varepsilon$ satisfaz `raiz < 8`; (ii) os `ADDs/SUBs` adaptativos efetivos (`1769/1894` com `CoordFreeze`) ainda são **maiores que o `Static-v6` (`1343`)**; (iii) o custo fixo do `FWHT-16` + `IsoCSD-16` + K=5/7 permanece acima do controle estático (`adds_subs_R8` `4828/5340` vs. `1338`). O corte de núcleo continua forte (`core_nnz` `160/224` vs. denso `732`), mas não basta para bater o estático em ops por consulta. **C6 refutado.**
- **Latência CPU (agregado, 12 execuções por modelo, µs/consulta):** `S5` laço `140.08`, adaptativa `108.70`, zero-delta `0.169`, `CoordFreeze (ε=0.10, η=0.03)` `83.61`; `S7` `139.64`/`107.37`/`0.186`/`86.63`; `Static-v6` `22.59`. Os laços `FWHT` ficam ~6× mais lentos que o controle estático em PyTorch eager (overhead de máscaras/iterações), e ~60–90× acima do `Euc-FP32 d=64` (`~0.2 µs` na `EXP-002c`).

## 6. Critério D6 (Anti-Alucinação + Portão Relacional) — **REFUTADO**

| Modelo | AUROC Padrão | AUROC Hard | AUROC UltraHard (subtle/chimera/cross) | Erro base anc. (100%) | Redução anc. 80% | Redução LCA 80% | Passam (AUC $\ge0.85$ e red. $\ge45\%$) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| `FWHT-S5-Iso16` | 1.0000 | 1.0000 | **1.0000** (1.0/1.0/1.0) | 10.16% | **22.75%** | 1.66% | 2/12 (falha red.) |
| `FWHT-S7-Iso16` | 1.0000 | 1.0000 | **1.0000** (1.0/1.0/1.0) | 8.14% | **26.56%** | 1.29% | 1/12 (falha red.) |
| `Hyp-T3-Shift-Static-v6` (controle) | 1.0000 | 1.0000 | 1.0000 | **2.99%** | **76.46%** | 7.31% | 11/12 (passa) |

- **AUROC:** permanece **`1.0000`** em Padrão, Hard e UltraHard (todos os 7 tipos, incluindo `ood_subtle_noise`, `ood_chimera_interp` e `ood_cross_tree`) para os dois modelos novos e o controle; o baseline FP32 salvo da `EXP-002c`/`run_02` fica em `0.9762/0.9843/0.9624`.
- **Portão relacional:** com erro base de ancestralidade `10.16%` (`S5`) e `8.14%` (`S7`) — uma melhora frente aos `14,3–15,4%` da `run_05`, mas ainda acima de `5%` — a abstenção em 80% de cobertura reduz o erro para `~7.85%/5.98%` (`22.75%/26.56%` de redução, muito abaixo de `45%`); o MAE LCA cai apenas `1.3–1.7%`. Apenas `2/12` e `1/12` execuções individuais superam 45%. O `Static-v6` sob a mesma perda v6 atinge erro base `2.99%` e redução `76.46%` (`11/12`).
- **Veredito:** **D6 refutado.** O portão relacional funciona (AUC `1.0`), mas a seletividade continua limitada pelo erro base de ancestralidade dos laços; a perda v6 reduziu o erro base de `15,4%` para `8,1–10,2%`, porém não o suficiente para atingir `≤5%`/`≥45%`.

## 7. Diagnóstico: por que a `run_06` não fechou o Portão 1

Os resultados oficiais mostram dois regimes de falha dos modelos `FWHT` sob a perda v6:

1. **Compressão radial** (ex.: `bal_b2_L8`, `c=0.25`, `S7`): $\alpha$ duro desce para `0.1875–0.25` (piso da tabela `IsoCSD-16`), $\tilde r\approx0.38–0.50$ (abaixo da casca alvo `[0.70; 0.96]`), distorção `0.50–0.72`, LCA `0.6–1.2`, enquanto mAP e AUC ficam altos. O termo de ancestralidade (`λ_anc=0.90` + `λ_rad_anc=0.25`) recompensa reduzir distâncias (score $r_v-r_u-d$ cresce quando $d$ encolhe) e o `loss_dist` relativo não impede a compressão global; o hinge radial ($\lambda_{\text{rad}}=0.15$) é fraco demais para ancorar a escala.
2. **Colapso de mAP com boa geometria** (ex.: `S7 bal_b4 seed 2026` mAP `0.2741`, dist `0.5161`, LCA `1.197`; `S5 bal_b3` mAP `0.555–0.748`) — o modelo preserva distorção/LCA/cone de profundidade, mas perde a ordenação de vizinhança (mAP), indicando competição entre o sinal de ancestralidade/Gromov e a métrica local.

**Controles diagnósticos (executados fora da grade oficial, em `bal_b2_L8`, `c=0.25`, seed 42, 400 passos, mesma semente/otimizador):**

| Variante | mAP final | Dist. final | LCA final | $\tilde r$ final | $\alpha$ final |
| --- | ---: | ---: | ---: | ---: | ---: |
| `run_06` (`FWHT` + `g_spec` + `IsoCSD-16`) + **perda v6** | 0.810 | 0.712 | 1.21 | 0.50 | 0.1875 |
| `run_06` **sem FWHT** (`fwht_permute_blocks = identidade`) + perda v6 | 0.986 | 0.685 | 0.94 | 0.54 | 0.1875 |
| `run_06` **sem `λ_rad_anc`** (`λ_rad_anc=0`) + perda v6 | 0.978 | 0.717 | 1.27 | 0.49 | 0.1875 |
| Modelo da **`run_05`** (sem FWHT, sem `g_spec`, `IsoCSD` 3 termos) + **perda v6** | 0.886 | 0.665 | 0.74 | 0.59 | 0.1875 |
| `run_06` + **perda v5** (`λ_dist=1.5`, `λ_anc=0.55`, `λ_rad_anc=0`, batch 70/15/15) | 0.979 | 0.486–0.512 | 0.47 | 0.71–0.75 | 0.25 |
| `run_05` oficial, mesmo config (`Sparse7-IsoCSD`, `c=0.25`, seed 42) | 0.963 | 0.505 | 0.385 | 0.752 | 0.1875 |
| `run_06` + perda v6, `shift_in_log2_init=-2` | 0.213 | 0.630 | 2.08 | 0.59 | 0.875 |
| `run_06` + perda v6 + α parametrizado em log (`α=exp(log α)`), `bal_b4 c=0.05` | 0.404 | 0.225 | 0.36 | 0.55 | 0.4375–0.625 |
| `run_06` + perda v6 em `irregular_n600 c=0.05` | 0.894/0.921 | 0.218–0.317 | 0.70–0.86 | 0.54–0.58 | 0.50–0.625 |

**Conclusão do diagnóstico:**
- O colapso **não é causado por `FWHT-16`, `g_spec` nem `IsoCSD-16`**: o mesmo colapso ocorre com FWHT desligado, sem `λ_rad_anc`, com o modelo completo da `run_05` e com parametrização logarítmica de α; e desaparece quando se usa a perda v5 (`λ_dist=1.5`, `λ_anc=0.55`), cenário em que o modelo `FWHT` reproduz exatamente o comportamento da `run_05` no mesmo config (`dist 0.49–0.51`, `LCA 0.47`, `mAP 0.98`).
- A causa dominante é o **conjunto de pesos da perda v6** (`λ_anc=0.90`, `λ_rad_anc=0.25`, batch 60/20/20, `λ_dist=1.15`) sobre os modelos em laço: o termo de ancestralidade domina a geometria, comprimindo a escala radial (piso de α/$\tilde r$) ou colapsando o mAP em parte das seeds/árvores. O controle `Static-v6` sofre menos porque não tem o laço/`g_spec`/`L_eq`/`IsoCSD-16`, mas também paga mAP baixo (`0.7815`).
- Em `irregular_n600` com $c=0.05$ e `g_spec=0`, a perda v6 funciona melhor (`S7`: mAP `0.9063`, dist `0.2238`, LCA `0.721`, AUC `0.988`), sugerindo que a instabilidade é sensível à curvatura e ao regime de saturação do laço.

## 8. Lições e próximos passos

1. **B6 é sólido:** o certificado espectral $\ell_2$ (`FWHT-16` + `g_spec`) funciona como projetado — `96/96` certificados, $\rho_2\le0.9642$, $\hat\lambda\approx-0.013$ a $-0.015$, norma $\le4$ e extrapolação plana até $16\times$ (`24/24`). O `g_spec` foi `0` em 40 e `1` em 56 dos 96 treinos, mostrando que a trava é realmente necessária.
2. **`IsoCSD-16` e memória:** `5696.16 bits = 0.6953 KB = 2.838%` de `Euc-FP32 d=64` (`MUL=0`, 4 bits, ≤2 shifts + 1 add/sub) — o modelo mais econômico da série; a tabela de 16 escalas cobre bem $\alpha\in[0.1875; 0.625]$ nos treinos, mas o piso `0.1875` coincide com a região de colapso radial.
3. **`CoordFreeze` e Zero-Delta:** funcionam (zero-delta `24/24` com `0` ops; `CoordFreeze` reduz ops e corta ~9–18% das linhas em `ε=0.15, η=0.05`), mas o custo fixo do `FWHT` + `IsoCSD-16` + núcleo K=5/7 mantém os ADDs/SUBs acima do `Static-v6` (`1769/1894` vs. `1343`) e a raiz satura em 8 passos.
4. **Perda v6:** precisa ser reformulada em nova rodada imutável (`run_07` ou `EXP-004`), **sem tocar `run_06`**: manter os ganhos de B6/memória, restaurar o equilíbrio da v5 (`λ_dist≥1.5`, `λ_anc≤0.55–0.60`), substituir a pressão global de ancestralidade por um termo calibrado (ex.: margem apenas em arestas pai-filho diretas com $m_{\text{rad}}$ calibrado em unidades de $\tilde r$ ou raio euclidiano, não de $r_{\text{hyp}}$), ponderar o hinge radial ou ancorar a casca $\tilde r\in[0.70;0.96]$ com força suficiente, e selecionar checkpoints por $J$ com early stopping/regularização para evitar o colapso de mAP (`bal_b4 seed 2026`).
5. **Portão 1:** permanece **aberto** (`1/4`: apenas B6 confirmado). A `run_06` é um resultado negativo honesto e informativo: melhorou a ancestralidade base frente à `run_05` (`15,4% → 8,1–10,2%`) e preservou a estabilidade 16× com o readout mais barato, mas a perda v6 sacrificou mAP/distorção/LCA e não fechou A6/C6/D6.

## 9. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run06 --workers 10 --budget-seconds 900` (a partir de `experimentos/EXP-002-atrator-hiperbolico-laco/`).
- **JSON oficial:** `resultados/run_06/resultado_exp002_run_06.json` (`2.29 MB`; `git_commit_inicio/fim = 32e50fc`).
- **CSVs (16):** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `coord_freeze_resumo.csv`, `zero_delta.csv`, `ood_ultrahard_por_execucao.csv`, `ood_ultrahard_resumo.csv`, `latencia_cpu.csv`, `criterios_run06.csv`.
- **Gráficos (4):** `grafico_01_precisao_e_variancia_run06.png`, `grafico_02_extrapolacao_16x_fwht.png`, `grafico_03_parada_coordfreeze_ops_run06.png`, `grafico_04_ood_ultrahard_risco_run06.png`.
- **Código:** `src/layers_run06.py`, `src/train_run06.py`, `src/post_run06.py`, `src/plot_run06.py`, `src/run_experiment_exp002_run06.py`; testes em `src/test_exp002.py` (`23/23`).
- **Teoria:** Adendo v6 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run06.md`.
- **Imutabilidade:** `EXP-001/resultados/*` e `EXP-002/resultados/run_01..05` inalterados (snapshot externo `124/124` + `56/56` antigo + `git diff` limpo; JSON interno `124/124` `inalterado=True`).
