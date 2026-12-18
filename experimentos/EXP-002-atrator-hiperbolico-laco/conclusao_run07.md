# Conclusão — `EXP-002` `run_07`: Atrator Autônomo no Tempo + `IsoCSD-16` v7 + `CoordFreeze`

- **Rodada:** `resultados/run_07/`
- **Data de Execução:** 2026-12-18
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **26/26 aprovados** (23 anteriores + 3 novos): convergência autônoma $\|\Delta h_{128}\|_1<10^{-6}$ sem ciclo de período 2, invariância temporal do passo, `IsoCSD-16` v7 isotrópico/4 bits/CSD-2/3 exato, `CoordFreeze` + Zero-Delta determinísticos; `EXP-002c`: `src/test_exp002c.py` 2/2 + `src/test_exp002c_run02.py` 2/2.
- **Estabilidade numérica:** `0` NaN em **144** treinos; `total_layer_muls=0` em **144/144**; certificado de Banach `96/96` em laço (`L_max<=0.9375`); reprodutibilidade pós-treino `0.0` nas 36 execuções.
- **Tempo:** `722.6s` (~12,0 min) em 10 workers (`514.2s` treino + `208.1s` pós-treino).
- **Integridade:** snapshot externo `151/151` arquivos anteriores inalterado (`EXP-001/resultados`, `EXP-002/resultados/run_01..06`, `EXP-002b/resultados/run_01`, `EXP-002c/resultados/run_01`); JSON interno `151/151` `inalterado=True`.
- **Escopo:** **144 treinos** (96 novos `Hyp-T3-SparseBanach5/7-Iso16-R8` + 48 controle `Hyp-T3-Shift-Static-v7`, $d=32$) + **36 pós-treinos** em $c^*_J$.
- **Veredito do Portão 1:** **NÃO FECHADO (1/4)** — `A7=False`, `B7=True`, `C7=False`, `D7=False`, `PORTAO_1_4_4=False`. O **ciclo de período 2 foi definitivamente eliminado** e o `B7` (convergência 16× até $<10^{-6}$) foi confirmado `24/24`; porém a compressão radial da perda v7 mantém distorção/LCA/ancestralidade fora dos alvos.

---

## 1. Implementação (Adendo v7)

- **Arquitetura campeã limpa:** `Hyp-T3-SparseBanach{5,7}-Iso16-R8` sem `FWHT-16` e sem `g_spec`; passo autônomo $h_t=F(h_{t-1})$ (motor $\ell_\infty$ da `run_05`: `Shift-Sat` + Top-$K$ CSD-Banach com $L_{\max}\le0.9375<1$, $\rho\le31/32$), `~1.024` ADDs/SUBs a menos que a `run_06` (`adds_subs_R8` `3832–3925` para $K=5$ e `4319–4407` para $K=7$ nos selecionados, vs. `4828/5340` na `run_06`).
- **`IsoCSD-16` v7:** tabela calibrada de 16 escalas `[0.25, 0.28125, …, 1.5]`, 4 bits, 3/16 valores com 1 termo, 11/16 com 2 e 2/16 com 3 termos CSD-2/3 exatos (`MUL=0`, pior caso 3 shifts + 2 add/sub por coordenada), isotropia exata; `alpha_soft` init `0.50`, `wd=0`, parametrização positiva suave CSD-3 com projeção STE para $\mathcal T_{16}^{v7}$ após o passo 250. Memória **`5696.16 bits = 0.6953 KB = 2.838%`** de `Euc-FP32 d=64`, `MUL=0`.
- **`CoordFreeze` + Zero-Delta:** congelamento por coordenada ($\eta\in\{0.01,0.03,0.05\}$, $t\ge2$) no ponto fixo real; Zero-Delta `24/24` (`0` passos, `0` ops, `y` idêntico ao cache).
- **Perda v7:** 400 passos, `AdamW lr=0.04`, warmup 20, cosseno `0.005`, `wd=1e-4` só em $W$, `quant_warmup=50`, batch 2048 = **65% uniformes + 15% locais + 20% ancestrais**; $\lambda_{\text{dist}}=1.35$, $\lambda_{\text{anc}}=0.85$, $\lambda_{\text{rad\_anc}}=0.25$ ($m_{\text{rad}}=0.12$ em arestas pai-filho diretas), $\lambda_{\text{gromov}}=0.12$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{eq}}=0.25$, $\lambda_{\text{rad}}=0.15$ (casca $[0.72;0.96]$); multi-passo `0.35/0.65`. Controle `Static-v7` sob a mesma perda.

## 2. Resultados Principais — $d=32$ (selecionados em $c^*_J$, inferência dura)

| Modelo | mAP_hard | Distorção (val) | MAE LCA | ROC-AUC (val) | $\tilde r$ | KB / % bits | MULs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `SparseBanach5-Iso16-R8` | **0.9179 ± 0.0401** | 0.4229 ± 0.1174 | 0.745 ± 0.145 | 0.9647 ± 0.0140 | 0.660 | 0.6953 / 2.838% | **0** |
| `SparseBanach7-Iso16-R8` | 0.9024 ± 0.1092 | 0.4729 ± 0.1178 | 0.797 ± 0.177 | 0.9616 ± 0.0235 | 0.687 | 0.6953 / 2.838% | **0** |
| `Hyp-T3-Shift-Static-v7` (controle) | 0.7979 ± 0.0631 | **0.2698 ± 0.0930** | 0.957 ± 0.450 | **0.9953 ± 0.0017** | 0.861 | 0.7066 / 2.884% | **0** |
| `Sparse7-IsoCSD` (`run_05`, ref.) | 0.9120 ± 0.0453 | **0.2157 ± 0.0446** | **0.627 ± 0.225** | 0.9074 | 0.757 | 0.6961 / 2.841% | 0 |
| `FWHT-S7-Iso16` (`run_06`, ref.) | 0.8471 ± 0.2170 | 0.4641 ± 0.1445 | 0.805 ± 0.225 | 0.9627 | 0.513 | 0.6953 / 2.838% | 0 |
| `Euc-FP32 d=64` (`run_02`, ref.) | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | 0.631 ± 0.037 | 0.9997 | — | 24.5 / 100% | 6144 |

**Por árvore (`c*_J`):**

| Modelo | `bal_b2_L8` | `bal_b3_L6` | `bal_b4_L5` | `irregular_n600` |
| --- | --- | --- | --- | --- |
| `S5-Iso16` | $c^*=0.1$: `0.9231/0.4395/0.527` | $c^*=0.25$: `0.9592/0.5444/0.886` | $c^*=0.5$: `0.9070/0.4721/0.782` | $c^*=0.05$: **`0.8823/0.2354/0.784`** |
| `S7-Iso16` | $c^*=0.25$: `0.9727/0.6243/0.854` | $c^*=0.25$: `0.9244/0.5425/0.930` | $c^*=0.25$: `0.8159/0.3796/0.616` | $c^*=0.25$: `0.8966/0.3450/0.790` |
| `Static-v7` | $c^*=0.25$: `0.8545/0.3255/1.432` | $c^*=0.5$: `0.8429/0.3756/1.261` | $c^*=0.25$: `0.7096/0.2302/0.759` | $c^*=0.1$: `0.7845/0.1478/0.375` |

- **Avanços reais frente à `run_06`:** o `S5-Iso16` atinge `mAP 0.9179±0.0401` (cumpre `mAP≥0.91` e `std≤0.06`, contra `0.8631±0.1505` da `run_06`), `λ̂=-0.1587±0.0059` (decaimento real; `Δh128=2.29e-8`) em vez de `-0.0133`/ciclo de período 2, e reduz `adds_subs_R8` em ~1.000. A `run_06` tinha `96` execuções com `λ̂≈-0.013`; a `run_07` confirma `24/24` com `λ̂≈-0.159` e convergência `<1e-6`.
- **O que travou:** a compressão radial persiste — `alpha` duro termina em `0.25` na maioria dos selecionados (só `irregular` em $c=0.05$ sobe a `0.375–0.40625`), $\tilde r$ médio `0.66–0.69` (abaixo da casca `[0.72;0.96]`), distorção `0.42–0.47 > 0.23` e LCA `0.745–0.797 > 0.65`. A ancestralidade melhorou em relação à `run_05` (erro base `7,7–8,0%` vs. `15,4%`; AUC val `0,96` vs. `0,91`), mas ainda não atinge `≤5%`/`redução≥45%`.

## 3. Critério A7 (Vitória Geométrica) — **REFUTADO**

| Modelo ($d=32$) | bits | `MUL=0` | mAP $\ge0.91$ | std $\le0.06$ | Dist. $\le0.23$ | LCA $\le0.65$ | Erro base $\le0.05$ | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| `S5-Iso16` | 2.838% ✓ | Sim ✓ | **0.9179 ✓** | **0.0401 ✓** | 0.4229 ✗ | 0.745 ✗ | 7.71% ✗ | **Não** |
| `S7-Iso16` | 2.838% ✓ | Sim ✓ | 0.9024 ✗ | 0.1092 ✗ | 0.4729 ✗ | 0.797 ✗ | 7.98% ✗ | **Não** |

- **Veredito:** **A7 refutado.** O `S5` fecha `bits`, `MUL=0`, `mAP` e `std`, mas falha distorção (`0.4229`), LCA (`0.745`) e erro base (`7.71%`). A melhor árvore (`irregular_n600`, `S5`, $c^*=0.05$) atinge distorção `0.2354` e erro base menor, ainda com LCA `0.784`. O controle `Static-v7` fica em distorção `0.2698` e erro base `2.90%`, mas com mAP `0.7979` e LCA `0.957`.

## 4. Critério B7 (Convergência 16× até $<10^{-6}$) — **CONFIRMADO (24/24)**

| Modelo | $\hat\lambda$ médio ± desvio | $\hat\lambda<0$ | $\max\|h_{128}\|_\infty$ (máx.) | Queda mAP $t8\to32/128$ | $\Delta h_{128}$ médio | $\Delta h_{128}<10^{-6}$ | Passam |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| `S5-Iso16` | **−0.15867 ± 0.00589** | 12/12 | 3.5300 ± 0.4705 (máx. `4.0000`) | 0.00024 / 0.00024 | **2.29e-8** | 12/12 | **12/12** |
| `S7-Iso16` | **−0.15934 ± 0.00366** | 12/12 | 3.4492 ± 0.5058 (máx. `4.0000`) | −0.00073 / −0.00073 | **1.85e-8** | 12/12 | **12/12** |

- `96/96` certificados de Banach (`L_max=0.9375` para $K=5$, `0.875` para $K=7$ em $d=32$). O **ciclo limite de período 2 desapareceu**: $\hat\lambda$ voltou ao regime da `run_05` (`~−0.159`), $\|\Delta h_{128}\|_1\sim2\times10^{-8}$ e o mAP é plano em $16\times$. **B7 confirmado.**

## 5. Critério C7 (Economia $\Delta$, `CoordFreeze` e Ops) — **REFUTADO**

| Modelo (d32) | $\varepsilon=0.05$ | $\varepsilon=0.10$ | $\varepsilon=0.15$ | Raiz máx. | Zero-delta | Melhor `CoordFreeze` | ADDs/SUBs efetivos | `Static-v7` |
| --- | ---: | ---: | ---: | ---: | :---: | --- | ---: | ---: |
| `S5-Iso16` | sav `50.0%`, drop `−0.0021`, adds `2319` | `63.3%`, `−0.0034`, `1913` | **`70.9%`, `−0.0029`, `1678`** | 8 em todos | 12/12 | `ε=0.15, η=0.05`: sav `71.4%`, drop `−0.0002`, congelado final `12.3%`, linhas salvas `6.2%`, adds `1632` | 1632 | ~1354 |
| `S7-Iso16` | sav `50.5%`, drop `−0.0008`, adds `2555` | `62.3%`, `−0.0002`, `2132` | **`69.6%`, `−0.0001`, `1872`** | 8 em todos | 12/12 | `ε=0.15, η=0.05`: sav `70.0%`, drop `+0.0019`, congelado final `12.6%`, linhas salvas `6.4%`, adds `1814` | 1814 | ~1354 |

- **Economia e zero-delta OK:** em $\varepsilon=0.15$ a economia é `69.6–70.9%` com queda de mAP `≤0.003`; Zero-Delta `24/24` (`0` passos, `0` ops de núcleo, `y` idêntico). `CoordFreeze` reduz os adds efetivos (`1678→1632`, `1872→1814`) com congelamento final `12–13%`.
- **Falha:** a raiz **satura em 8 passos em todos os $\varepsilon$** (`0.01–0.15`) — nenhum $\varepsilon$ cumpre `raiz<8`, logo `eps_elegiveis=[]`; e os ADDs/SUBs efetivos (`1632/1814`) ainda superam o `Static-v7` (`~1354`; a agregação de ops do controle ficou `None` no JSON por uma peculiaridade do agregador de estáticos, mas os 12 selecionados registram `1292–1418`, média `~1354`). **C7 refutado.**
- **Latência CPU (agregado, 12 execuções, µs/consulta):** `S5` laço `118.03`, adaptativa `79.40`, zero-delta `0.185`, `CoordFreeze (ε=0.10, η=0.03)` `75.56`; `S7` `117.91`/`80.82`/`0.200`/`80.29`; `Static-v7` `21.77`.

## 6. Critério D7 (Anti-Alucinação + Portão Relacional) — **REFUTADO**

| Modelo | AUROC Padrão | AUROC Hard | AUROC UltraHard | Erro base anc. (100%) | Redução anc. 80% | Redução LCA 80% | Passam |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `S5-Iso16` | 1.0000 | 1.0000 | **1.0000** | 7.71% | **26.02%** | −0.66% | 1/12 |
| `S7-Iso16` | 1.0000 | 1.0000 | **1.0000** | 7.98% | **19.79%** | −3.45% | 1/12 |
| `Hyp-T3-Shift-Static-v7` (controle) | 1.0000 | 1.0000 | 1.0000 | **2.90%** | **69.20%** | 6.29% | 11/12 |

- **Veredito:** **D7 refutado.** AUROC UltraHard permanece saturado em `1.0000`, mas a redução a 80% de cobertura é `26,0%`/`19,8%` (abaixo de `45%`) com erro base `7,7–8,0%`; o controle `Static-v7` sob a mesma perda atinge `2,90%` e `69,20%`, confirmando que o gargalo é a geometria radial do laço isotrópico, não o portão em si.

## 7. Diagnóstico: o ciclo acabou, mas a perda v7 ainda comprime o raio

1. **O Teorema da Invariância Temporal se confirmou na prática:** removendo `FWHT-16`/`g_spec`, $\|\Delta h_{128}\|_1$ caiu de `~1.0` (`run_06`) para `2×10^-8` (`run_07`), $\hat\lambda$ voltou a `-0.159` (mesmo regime da `run_05`, `-0.1608`) e o `mAP` ficou plano em $R=8\to128$ (`24/24`). O B7 está fechado.
2. **O que a perda v7 ainda não resolve:** com $\lambda_{\text{anc}}=0.85$ e $\lambda_{\text{rad\_anc}}=0.25$, o modelo isotrópico escolhe comprimir $\alpha$ para o piso da tabela (`0.25`) e $\tilde r$ para `0.66–0.69`, sacrificando distorção (`0.42–0.47`), LCA (`0.75–0.80`) e a separação de ancestrais (`erro base 7,7–8,0%`). Nos diagnósticos controlados de desenvolvimento (mesmo motor autônomo `S5/S7`, `bal_b3_L6 c=0.1`), a perda v5 (`λ_dist=1.5, λ_anc=0.55`, sem `λ_rad_anc`) produz `dist~0.18–0.23`, `LCA~0.33–0.46`, `rt~0.72–0.75`, `α~0.3–0.4`, mas AUC val `~0.86–0.87` (erro base maior); já a perda v7 sobe AUC para `~0.95–0.97` ao custo da compressão. O controle `Static-v7` resolve a ancestralidade (`2,90%`) porque sua leitura anisotrópica de duas camadas fornece contraste radial que o laço isotrópico `IsoCSD-16` não obtém com o mesmo orçamento.
3. **Onde estão os ganhos:** `S5` já cumpre `mAP 0.9179±0.0401`, `bits 2.838%`, `MUL=0`, B7 `24/24` e Zero-Delta `24/24`; `irregular_n600 c=0.05` chega a `dist 0.2354` e `AUC 0.980`. O caminho para fechar A7/D7 é ancorar a escala radial sem perder o cone: (i) hinge radial mais forte ou projeção de $\tilde r$ na casca `[0.72;0.96]` durante o treino; (ii) reduzir `λ_anc` global para `≈0.55–0.60` e concentrar a ancestralidade em uma margem radial calibrada (ex.: em $\tilde r$ ou em raio euclidiano, apenas arestas diretas, com $m_{\text{rad}}$ reajustado); (iii) **calibração híbrida de leitura** (manter `IsoCSD-16` 4 bits para geometria + pequena escala radial por profundidade dentro do orçamento restante de `~325 bits` até o teto de `3%`), inspirada no `Static-v7`, que atinge `2,90%` de erro base; (iv) corrigir o agregador de ops do controle estático para o critério C7. Em rodada imutável futura (`run_08`/`EXP-004`), sem tocar em `run_01..07`.

## 8. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run07 --workers 10 --budget-seconds 900` (a partir de `experimentos/EXP-002-atrator-hiperbolico-laco/`).
- **JSON oficial:** `resultados/run_07/resultado_exp002_run_07.json`.
- **CSVs (16):** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `coord_freeze_resumo.csv`, `zero_delta.csv`, `ood_ultrahard_por_execucao.csv`, `ood_ultrahard_resumo.csv`, `latencia_cpu.csv`, `criterios_run07.csv`.
- **Gráficos (4):** `grafico_01_precisao_e_variancia_run07.png`, `grafico_02_extrapolacao_16x_iso16.png`, `grafico_03_parada_coordfreeze_ops_run07.png`, `grafico_04_ood_ultrahard_risco_run07.png`.
- **Código:** `src/layers_run07.py`, `src/train_run07.py`, `src/post_run07.py`, `src/plot_run07.py`, `src/run_experiment_exp002_run07.py`; testes em `src/test_exp002.py` (`26/26`).
- **Teoria:** Adendo v7 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run07.md`.
- **Imutabilidade:** `151/151` arquivos de resultados anteriores inalterados (SHA-256 externo + JSON interno `inalterado=True`).
