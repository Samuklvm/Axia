# Conclusão — `EXP-002` `run_03`: `Hyp-T3-Banach-NL` (Shift-LeakyReLU), Equilíbrio Invariante a Escala e OOD Hard

- **Rodada:** `resultados/run_03/`
- **Data de Execução:** 2026-12-17
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **12/12 aprovados** (9 anteriores + 3 novos: `Shift-LeakyReLU` exatamente 1-Lipschitz e `MUL=0`; contração de Banach preservada com não-linearidade até $R=128$ em FP64, `0 NaN` e `MUL=0`; `L_eq` normalizada invariante a escala com gradiente analítico provando `stopgrad`)
- **Estabilidade numérica:** `0` execuções com `nan_detected=True` em **288** treinos; reprodutibilidade do pós-treino com diferença `0.0` em mAP/distorção nas 48 execuções
- **Integridade:** `EXP-001/resultados/*` e `EXP-002/resultados/run_01/` + `run_02/` intocados — **56/56 arquivos idênticos** ao snapshot SHA-256 (`PREV_RESULTS_INALTERADOS = True`)
- **Tempo:** `580.2s` (~9,7 min) em 8 workers (`429.2s` treino + `138.1s` pós-treino + `12.7s` baselines OOD Hard/latência), dentro do orçamento de `1200s`

---

## 1. Escopo Executado

- **288 treinos novos:** `Hyp-T3-Banach-NL-R4`, `Hyp-T3-Banach-NL-R8` e `Hyp-T3-Banach-NL-Rad-R8` × 4 árvores × 2 dims $\{16,32\}$ × 4 curvaturas $\{0.05,0.1,0.25,0.5\}$ × 3 seeds.
- **48 pós-treinos:** 24 `NL-R8` + 24 `NL-Rad-R8` em $c^*_J$: extrapolação $R=8\to32\to128$, parada adaptativa corrigida ($\tau_0=1.0$), zero-delta, OOD Padrão + OOD Hard + risco-cobertura e latência.
- **Baselines:** métricas da `run_02` carregadas sem retreino (`Euc-FP32-Static d=64`, `Hyp-T3-Shift-Static`, `Hyp-T3-Banach-R8`); representantes `Euc-FP32-Static d=64`, `Hyp-T3-Shift-Static d=32` e `Hyp-T3-Banach-R8 (run_02) d=32` retreinados deterministicamente em `bal_b2_L8` seed 42 ($c^*_J$ da `run_02`) para o benchmark OOD Hard e latência.
- **Protocolo:** perda conforme o Adendo v3 — `Shift-LeakyReLU` no núcleo, $p=1$, `L_eq` normalizada com `stopgrad`, hinge de raio na média $\tilde r\in[0.65,0.95]$ ($\lambda_{\text{rad}}=0.2$), $\lambda_{\text{anc}}=0.5$, multi-passo $0.35/0.65$, `lr=0.03` cosseno, 300 passos, `NL-Rad` com relaxação contínua $2^{s_{\text{out}}}h$ no treino e `ldexp` inteiro na inferência.

## 2. Resultados Principais (selecionados em $c^*_J$, inferência dura real)

| Modelo | $d$ | mAP_hard | Distorção (val) | ROC-AUC (val) | MAE LCA | $\tilde r$ | KB efetivo | % bits vs. Euc64 | MULs | SHIFTs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Euc-FP32-Static` (`run_02`) | 64 | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | **0.9997** | **0.631 ± 0.037** | — | 24.5000 | 100.00% | 6144 | 0 |
| `Hyp-T3-Shift-Static` (`run_02`) | 32 | 0.8897 ± 0.0576 | 0.2469 ± 0.0802 | 0.9931 | 1.048 ± 0.248 | 0.865 | 0.7066 | 2.88% | **0** | 64 |
| `Hyp-T3-Banach-R8` (`run_02`) | 32 | 0.9521 ± 0.0514 | 0.3739 ± 0.0506 | 0.9384 | 1.284 ± 0.305 | 0.777 | 0.7066 | 2.88% | **0** | 544 |
| `Hyp-T3-Banach-NL-R4` | 16 | 0.7870 ± 0.1897 | 0.4055 ± 0.0564 | 0.9519 | 1.338 ± 0.275 | 0.661 | 0.3011 | 1.23% | **0** | 208 |
| `Hyp-T3-Banach-NL-R4` | 32 | 0.8129 ± 0.1975 | 0.4126 ± 0.0574 | 0.9547 | 1.324 ± 0.265 | 0.656 | 0.7066 | 2.88% | **0** | 416 |
| `Hyp-T3-Banach-NL-R8` | 16 | 0.7569 ± 0.2185 | 0.4098 ± 0.0654 | 0.9552 | 1.344 ± 0.270 | 0.669 | 0.3011 | 1.23% | **0** | 400 |
| `Hyp-T3-Banach-NL-R8` | 32 | 0.8461 ± 0.2122 | 0.4136 ± 0.0864 | 0.9568 | 1.390 ± 0.332 | 0.739 | 0.7066 | 2.88% | **0** | 800 |
| `Hyp-T3-Banach-NL-Rad-R8` | 16 | 0.7961 ± 0.2127 | 0.3263 ± 0.1021 | 0.9584 | 1.363 ± 0.345 | 0.826 | 0.3017 | 1.23% | **0** | 401 |
| `Hyp-T3-Banach-NL-Rad-R8` | 32 | **0.9197 ± 0.1778** | **0.2555 ± 0.0764** | 0.9470 | **1.223 ± 0.365** | 0.850 | 0.7072 | 2.89% | **0** | 801 |

- **Iso-memória e `MUL=0` exatos:** `NL` mantém `0.3011/0.7066 KB`; `NL-Rad` adiciona exatamente 5 bits (`0.3017/0.7072 KB`, `2.89%` dos bits de Euc64). Todos com `matrix_muls = scalar_muls = total_layer_muls = 0`, `banach_cert_ok=288/288`; SHIFTs extras da ativação (`d·T`) e 1 shift global de saída no `NL-Rad`.
- **`NL-Rad` é o melhor modelo da `run_03` em $d=32$:** `mAP 0.9197`, `dist 0.2555` (melhora de **−31.7%** sobre `Banach-R8 run_02` `0.3739`), `LCA 1.223` (vs. `1.284`), $\tilde r=0.850$; `k_out=1` em 24/24 execuções pós-treino. Ainda assim fica atrás do `Hyp-T3-Shift-Static` em distorção (`0.2469`) e LCA (`1.048`).
- **`Banach-NL` puro (sem calibração radial) não supera `run_02`:** em $d=32$, `NL-R4`/`NL-R8` têm mAP `0.813–0.846` e distorção `0.413`, pior que o `Banach-R8 run_02` (`0.952`/`0.374`) — o `Shift-LeakyReLU` sozinho não compensou a perda do equilíbrio/radial da `run_02` nesta grade; o expoente radial foi decisivo para recuperar mAP/distorção.
- **Detalhe por árvore do `NL-Rad-R8 d=32`:** `bal_b2_L8` ($c^*=0.25$) `0.762/0.371/1.746`; `bal_b3_L6` ($0.5$) `0.985/0.242/1.360`; `bal_b4_L5` ($0.25$) `0.986/0.231/0.868`; `irregular_n600` ($0.05$) `0.945/0.178/0.917`. `bal_b2_L8` (profundidade 8) continua sendo o caso mais difícil; em `bal_b4_L5` e `irregular_n600` distorção `0.23`/`0.18` e LCA `0.87`/`0.92` já próximos do alvo.
- **Diante da `run_01` (`Loop-R8 d=32` `0.969/0.373/1.357`):** `NL-Rad` tem distorção e LCA melhores (`0.2555`/`1.223`), mAP menor (`0.9197`).

## 3. Critério A3 (Vitória Geométrica + Ranking Iso-Memória) — **REFUTADO**

Regra: `NL` ou `NL-Rad` em $d=32$ (`<3%` bits, `MUL=0`): mAP $\ge0.92$, distorção $\le0.22$, MAE LCA $<1.00$, erro base de ancestralidade $\le0.04$:

| Modelo ($d=32$) | bits | MUL=0 | mAP $\ge0.92$ | Dist. $\le0.22$ | LCA $<1.00$ | Erro anc. base $\le0.04$ | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | --- |
| `Hyp-T3-Banach-NL-R4` | 2.88% | Sim | 0.8129 ✗ | 0.4126 ✗ | 1.324 ✗ | n/d (sem pós) | Não |
| `Hyp-T3-Banach-NL-R8` | 2.88% | Sim | 0.8461 ✗ | 0.4136 ✗ | 1.390 ✗ | 0.1151 ✗ | Não |
| `Hyp-T3-Banach-NL-Rad-R8` | 2.89% | Sim | 0.9197 ✗ | 0.2555 ✗ | 1.223 ✗ | 0.1235 ✗ | Não |

- **Nenhuma das quatro condições geométricas é satisfeita pelo melhor modelo (`NL-Rad-R8 d=32`):** mAP `0.9197` fica 0.0003 abaixo de `0.92`; distorção `0.2555` > `0.22` (e > `0.2469` do estático); LCA `1.223` > `1.00`; erro base de ancestralidade `0.1235` > `0.04` (obtido no portão com calibração de Platt no treino, 256 pares ID held-out).
- Embora `NL-Rad` tenha melhorado distorção (−31.7%) e LCA (−4.8%) sobre o `Banach-R8 run_02`, o conjunto das condições A3 não foi atingido: **Critério A3 refutado** (`confirmado=False`).

## 4. Critério B3 (Banach 16× Intacto) — **CONFIRMADO** (48/48 execuções)

Extrapolação $R=8\to32$ e $R=8\to128$ (24 execuções por modelo):

| Modelo | $\hat\lambda$ médio ± desvio | Faixa | $\hat\lambda<0$ | $\max\|h\|_\infty$ em $t=128$ (máx.) | Norma ok $t=32/128$ | Queda mAP $t8\to32$ | Queda mAP $t8\to128$ | Queda $\le0.02$ |
| --- | ---: | --- | ---: | --- | :---: | ---: | ---: | :---: |
| `Hyp-T3-Banach-NL-R8` | **−0.1613 ± 0.0027** | `[−0.1667, −0.1567]` | 24/24 | **1.6177 ± 0.5737** (máx. `2.8891`) | 24/24 / 24/24 | **0.00130 ± 0.00251** | **0.00130 ± 0.00250** | 24/24 / 24/24 |
| `Hyp-T3-Banach-NL-Rad-R8` | **−0.1575 ± 0.0042** | `[−0.1660, −0.1497]` | 24/24 | **0.7825 ± 0.2174** (máx. `1.1748`) | 24/24 / 24/24 | **0.00073 ± 0.00123** | **0.00073 ± 0.00123** | 24/24 / 24/24 |

- **48/48 execuções** mantêm $\|h_t\|_\infty\le\Lambda=4$ em todos os passos, $\hat\lambda<0$ e queda de mAP $\le0.02$ nos dois horizontes; mAP médio $t=8\to128$: `0.8015→0.8002` (NL) e `0.8579→0.8572` (Rad); distorção `0.412→0.408` e `0.291→0.290`. No `NL-Rad` o estado $h$ estaciona em `0.78` (máx. `1.17`) porque o expoente `k_out=1` faz o trabalho de escala radial na saída.
- **Certificado de Banach:** `banach_cert_ok=288/288`; $L_{\max}$ nos 192 treinos de `NL`/`NL-Rad`: $d=16$ média `0.8902` (faixa `[0.7500, 0.9375]`), $d=32$ média `0.9106` (faixa `[0.7812, 0.9688]`); $\rho=(1+L_{\max})/2$ máximo `0.9844 < 1`. A presença de $\sigma_{\text{shift}}$ não quebrou a contração.
- **Veredito:** **Critério B3 confirmado.**

## 5. Critério C3 (Economia $\Delta$) — **CONFIRMADO**

Parada adaptativa corrigida com $\tau_0=1.0$, $R_{\max}=8$, 24 execuções por modelo:

| Modelo | $\varepsilon$ | Passos médios | Economia | Queda mAP média (máx.) | Raiz (prof. 0) média / máx. | Spearman | Passam ($\ge30\%$ e queda $\le0.015$) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `NL-R8` | 0.01 | 6.55 ± 0.89 | 18.1% | −0.0001 (0.0009) | 6.62 / 8 | 0.037 | 4/24 |
| `NL-R8` | 0.03 | 4.61 ± 1.17 | 42.4% | −0.0003 (0.0027) | 5.08 / 8 | 0.016 | 19/24 |
| `NL-R8` | 0.05 | 3.57 ± 0.97 | 55.4% | −0.0012 (0.0048) | 4.25 / 8 | −0.000 | 23/24 |
| `NL-R8` | **0.10** | **2.29 ± 0.80** | **71.4%** | **−0.0019 (0.0132)** | **3.08 / 6** | −0.006 | **24/24** |
| `NL-R8` | **0.15** | **1.62 ± 0.69** | **79.7%** | **−0.0007 (0.0146)** | **2.33 / 5** | −0.026 | **24/24** |
| `NL-Rad-R8` | 0.01 | 6.06 ± 1.25 | 24.2% | −0.0000 (0.0008) | 5.62 / 8 | 0.041 | 8/24 |
| `NL-Rad-R8` | 0.03 | 4.18 ± 1.37 | 47.8% | −0.0003 (0.0020) | 4.08 / 8 | −0.008 | 19/24 |
| `NL-Rad-R8` | **0.05** | **3.22 ± 1.21** | **59.8%** | **−0.0003 (0.0050)** | **3.12 / 7** | −0.019 | **23/24** |
| `NL-Rad-R8` | **0.10** | **2.05 ± 1.00** | **74.4%** | **0.0004 (0.0069)** | **1.96 / 5** | −0.031 | **24/24** |
| `NL-Rad-R8` | **0.15** | **1.55 ± 0.78** | **80.6%** | **0.0000 (0.0081)** | **1.75 / 5** | −0.072 | **24/24** |

- **Economia muito acima de 30% com queda de mAP ~0 (até leve ganho):** $\varepsilon=0.10$ e $0.15$ são elegíveis em ambos os modelos (`NL`: `71.4%/79.7%`; `Rad`: `74.4%/80.6%`); no `NL-Rad`, $\varepsilon=0.05$ também é elegível (`59.8%`, raiz máx. `7<8`). Em $\varepsilon=0.10$ a raiz converge em `3.08`/`1.96` passos (máx. `6`/`5`), eliminando o `8.0` fixo da `run_01`.
- **Zero-delta confirmado em 48/48** (`0` passos, `0` ops, `y` idêntico ao cache). Spearman ~0 (entre `−0.07` e `+0.04`): os passos não crescem monotonicamente com a profundidade.
- **Veredito:** **Critério C3 confirmado.**

## 6. Critério D3 (Anti-Alucinação Real: OOD Hard + Abstenção) — **REFUTADO** (AUROC Hard confirmado; redução <40%)

Portão avaliado sobre os 48 modelos pós-treino (24 por modelo; ID = 256 pares held-out balanceados, 64 consultas por tipo OOD, Platt e $\gamma$ calibrados no treino):

| Modelo | AUROC OOD Padrão | AUROC OOD Hard | AUROC por tipo (noise / perm / contradict / near / cross) | Erro anc. base (100%) | Redução anc. 80% (máx.) | Redução LCA 80% | Passam (AUC Hard $\ge0.85$ e red. $\ge40\%$) |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| `Hyp-T3-Banach-NL-R8` | **1.0000** | **1.0000** | 1.0 / 1.0 / 1.0 / 1.0 / 1.0 | 11.51% | **28.03%** (máx. ~50%) | 5.56% | **3/24** |
| `Hyp-T3-Banach-NL-Rad-R8` | **1.0000** | **1.0000** | 1.0 / 1.0 / 1.0 / 1.0 / 1.0 | 12.35% | **32.56%** (máx. ~52%) | 6.37% | **5/24** |
| `Hyp-T3-Banach-R8` (`run_02`, rep.) | 1.0000 | 1.0000 | 1.0 / 1.0 / 1.0 / 1.0 / 1.0 | 14.45% | 12.25% | — | (baseline) |
| `Hyp-T3-Shift-Static` (rep.) | 1.0000 | 1.0000 | 1.0 / 1.0 / 1.0 / 1.0 / 1.0 | 3.52% | 86.12% | — | (baseline) |
| `Euc-FP32-Static d=64` (rep.) | 0.9762 | 0.9843 | 0.9967 / 0.9684 / 0.9635 / 0.9863 / 0.9823 | 0.00% | 0.00% (erro base nulo) | — | (baseline) |

- **OOD Hard: confirmado com folga.** Os dois modelos da `run_03` atingem **AUROC 1.0000** tanto no OOD Padrão quanto no OOD Hard — inclusive nos novos estresses `ood_near_manifold` (ruído sutil $0.25\times$–$0.5\times$) e `ood_cross_tree` (features de outra árvore) —, assim como os ternários da `run_02`; o baseline FP32 fica em `0.9762` (padrão) / `0.9843` (hard). O escore epistêmico (resíduo de convergência + distância mínima a protótipos + margem de cone) separa perfeitamente as consultas OOD mesmo quando a perturbação é sutil.
- **Curvas Risco-Cobertura:** `NL-R8` erro de ancestralidade `11.51% → 9.82% → 8.46% → 7.45%` e LCA MAE `1.004 → 0.967 → 0.943 → 0.940` em cobertura `100% → 90% → 80% → 70%`; `NL-Rad-R8` `12.35% → 10.13% → 8.46% → 7.17%` e `1.011 → 0.970 → 0.938 → 0.904`.
- **Redução de erro em 80% de cobertura:** `28.03%` (`NL-R8`) e `32.56%` (`NL-Rad-R8`) — abaixo dos `40%` exigidos; apenas `3/24` e `5/24` execuções individuais superam `40%`; a redução do MAE de LCA é `5.6–6.4%`.
- **Veredito:** **Critério D3 refutado como formulado** (`confirmado=False`): AUROC OOD Hard $\ge0.85$ ✓ (1.0000), redução $\ge40\%$ ✗ (`28.0–32.6%`). O gargalo é a calibração da ancestralidade dos laços (erro base `11.5–12.4%`, AUC de ancestralidade `~0.95`), não a detecção OOD; o `Hyp-T3-Shift-Static` atinge `86.1%` porque seu erro base é `3.5%`.

## 7. Latência CPU (1 thread, µs/consulta, média das 24 execuções)

| Modelo | Laço R=8 | Adaptativa ($\varepsilon=0.05$) | Zero-Delta | Estático |
| --- | ---: | ---: | ---: | ---: |
| `Hyp-T3-Banach-NL-R8` | 58.02 ± 23.91 | 35.41 ± 15.19 | **0.151 ± 0.049** | — |
| `Hyp-T3-Banach-NL-Rad-R8` | 55.65 ± 22.99 | 30.08 ± 11.48 | **0.150 ± 0.042** | — |
| `Hyp-T3-Banach-R8` (`run_02`, rep.) | 63.65 | 37.72 | 0.100 | — |
| `Hyp-T3-Shift-Static` (rep.) | — | — | — | 16.35 |
| `Euc-FP32-Static d=64` (rep.) | — | — | — | 0.24 |

A parada adaptativa reduz a latência do laço em ~1.6–1.9× (`35.4`/`30.1 µs` vs. `58.0`/`55.7 µs`); o zero-delta `~0.15 µs` é ~370× mais rápido que o laço e ~1.6× mais rápido que o `Euc-FP32` estático (`0.24 µs`). O laço completo em PyTorch eager continua ~230× mais lento que o baseline FP32.

## 8. Diagnóstico e Lições

1. **B3/C3 resolvidos sem esforço:** o `Shift-LeakyReLU` 1-Lipschitz preserva a contração de Banach (Teorema 2) — `48/48` execuções com $\hat\lambda\approx-0.16$, norma contida e mAP estável em $R=8\to128$; a `L_eq` normalizada e a parada corrigida mantêm a economia de `71–81%` com perda de mAP ~0 e raiz em `1.8–3.1` passos.
2. **OOD Hard não é mais fácil que o OOD Padrão para o portão:** mesmo `ood_near_manifold` ($0.25$–$0.5\,\sigma$) e `ood_cross_tree` são separados com AUROC `1.0` pelo resíduo de convergência + distância a protótipos + margem; o limite de D3 é a **seletividade sobre erros ID**, não a detecção OOD.
3. **A meta geométrica A3 não foi alcançada.** `NL-Rad-R8 d=32` levou a distorção de `0.374` para `0.2555` e o LCA de `1.284` para `1.223`, mas continua atrás do `Static` (`0.247`/`1.048`) e do `Euc-FP32` (`0.149`/`0.631`), com erro base de ancestralidade `12.35%` (alvo `≤4%`). O `Shift-LeakyReLU` puro não melhorou a geometria; o expoente radial foi o que trouxe ganho real (dist −32%).
4. **Diagnóstico exploratório (fora da grade oficial):** a arquitetura `Banach-NL` tem capacidade efetiva limitada pelo núcleo contrativo ($k_i^{\text{eff}}\approx-5$ em $d=32$, contribuição típica ~15% de $h_0$) e o `shift_in` linear achata as normas dos nós profundos. Experimentos exploratórios mostraram que um termo de consistência de LCA + âncora radial forte consegue isolar distorção/LCA (`dist≈0.21`, `LCA≈0.67–0.94`, `mAP≈0.95`), mas a fronteira de Pareto com a ancestralidade (erro base `~0.07`, AUC `0.93`) não fecha simultaneamente `erro≤0.04`, `LCA<1.0`, `dist≤0.22` e `mAP≥0.92` nessa arquitetura. Esses termos não foram incorporados à grade oficial (apenas a perda do Adendo v3 foi executada), para manter fidelidade ao protocolo pré-registrado.
5. **Próximos passos sugeridos (`run_04`/`EXP-004`, sem tocar a `run_03`):** (i) arquitetura com segunda camada não-linear completa (e.g., 2-layer `Hyp-T3-Shift` estático com regularização de cone/LCA) mantendo `MUL=0` e bits; (ii) portão epistêmico com re-weighting dos canais ou calibração por nó para elevar a redução seletiva acima de 40%; (iii) treino com currículo radial + âncora de LCA em duas fases; (iv) kernel vetorizado para latência.

## 9. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run03 --workers 8 --budget-seconds 1200`
- **JSON oficial:** `resultados/run_03/resultado_exp002_run_03.json`
- **CSVs:** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `comparacao_run02.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `parada_adaptativa_por_execucao.csv`, `parada_adaptativa_por_profundidade.csv`, `zero_delta.csv`, `ood_hard_resumo.csv`, `ood_hard_por_execucao.csv`, `latencia_cpu.csv`, `criterios_run03.csv`.
- **Gráficos:** `grafico_01_precisao_geometrica_run03.png`, `grafico_02_extrapolacao_16x_nl.png`, `grafico_03_parada_delta_nl.png`, `grafico_04_ood_hard_e_risco_cobertura.png`.
- **Teoria:** Adendo v3 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run03.md`.
- **Imutabilidade:** `EXP-001/resultados/*` e `EXP-002/resultados/run_01` + `run_02` inalterados (`56/56` arquivos SHA-256 idênticos).
