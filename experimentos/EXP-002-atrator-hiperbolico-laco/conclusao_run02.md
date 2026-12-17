# Conclusão — `EXP-002` `run_02`: Contração Diádica de Banach, Regularização de Ponto Fixo e Portão Epistêmico Anti-Alucinação

- **Rodada:** `resultados/run_02/`
- **Data de Execução:** 2026-12-17
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **9/9 aprovados** (5 da `run_01` + 4 novos: certificado de Banach com entradas extremas/matrizes aleatórias, contração estrita até $R=128$ com $\rho=(1+L_{\max})/2<1$ e `MUL=0`, não-singularidade na origem com $\|h_{t-1}\|_1=10^{-5}$, `0 NaN`/iso-memória/gradientes vivos em pesos `0` e $k_i$/zero-delta `0` ops para Banach/Eq R4/R8 em $d\in\{16,32\}$)
- **Estabilidade numérica:** `0` execuções com `nan_detected=True` em **420** treinos e `0` campos não-finitos em treinos e pós-treinos (48); validação de reprodutibilidade do pós-treino com diferença `0.0` em mAP e distorção nas 48 execuções
- **Integridade:** `EXP-001/resultados/run_01/` e `run_02/` intocados (`git status` sem alterações); `EXP-002/resultados/run_01/` verificado por SHA-256 — **18/18 arquivos idênticos** ao snapshot inicial (`RUN01_INALTERADO = True`)
- **Tempo:** `792.8s` (~13,2 min) em 8 workers (`633.8s` treino + `151.3s` pós-treino + `7.3s` OOD/latência dos baselines), dentro do orçamento de `1200s`

---

## 1. Escopo Executado

- **384 treinos novos:** `Hyp-T3-Banach-R4`, `Hyp-T3-Banach-R8`, `Hyp-T3-Eq-R4`, `Hyp-T3-Eq-R8` $\times$ 4 árvores $\times$ 2 dims $\{16,32\}$ $\times$ 4 curvaturas $\{0.05,0.1,0.25,0.5\}$ $\times$ 3 seeds.
- **36 treinos de baseline:** `Euc-FP32-Static d=64` (12) e `Hyp-T3-Shift-Static d=16/32` (24, nos $c^*_J$ da `run_01`), retreinados no mesmo código. **Reprodução exata:** `Euc-FP32-Static` mAP `0.8654` / distorção `0.1485` e `Hyp-T3-Shift-Static` d=16 `0.8027`/`0.2759`, d=32 `0.8897`/`0.2469` — diferença `0.0` vs. `run_01`. `Hyp-T3-Loop-R8` (`run_01`) reutilizado como referência de métricas sem retreino.
- **48 pós-treinos** (24 `Hyp-T3-Banach-R8` + 24 `Hyp-T3-Eq-R8` selecionados em $c^*_J$): extrapolação $R=8\to32$ **e** $R=8\to128$, parada adaptativa corrigida ($\tau_0=1.0$, $\varepsilon\in\{0.01,0.03,0.05,0.10,0.15\}$), zero-delta, portão anti-alucinação e latência CPU (1 thread).
- **Ajuste de protocolo documentado (Adendo v2 §11.4):** os 384 modelos novos usaram `Adam lr=0.05` (mesmos 300 passos, recozimento cosseno, lotes 2048/512, $\tau:1.0\to0.05$). Com a init prescrita $s_i^{(0)}=-\tfrac12\log_2 d-1$ e a trava de Banach ($k_i^{\text{eff}}\approx-5$ em $d=32$), o `lr=0.02` da `run_01` estagna em uma bacia de mAP ~`0.3` (diagnóstico por varredura de lr registrado no diário); `lr=0.05` torna o treino estável. Os baselines mantiveram `lr=0.02` para reproduzir a `run_01`.

## 2. Resultados Principais (selecionados em $c^*_J$, inferência dura real)

Médias sobre 12 execuções selecionadas (4 árvores × 3 seeds) para modelos novos/baselines; `Loop-R8 (run_01)` é a referência histórica ($d=32$):

| Modelo | $d$ | mAP_hard | Distorção (val) | ROC-AUC (val) | MAE LCA | $\tilde r$ | KB efetivo | % bits vs. Euc64 | MULs | SHIFTs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Euc-FP32-Static` (baseline) | 64 | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | **0.9997** | **0.631 ± 0.037** | — | 24.5000 | 100.00% | 6144 | 0 |
| `Hyp-T3-Shift-Static` (baseline) | 16 | 0.8027 ± 0.0673 | 0.2759 ± 0.0611 | 0.9845 | 1.072 ± 0.303 | 0.915 | 0.3011 | 1.23% | **0** | 32 |
| `Hyp-T3-Shift-Static` (baseline) | 32 | 0.8897 ± 0.0576 | 0.2469 ± 0.0802 | 0.9931 | 1.048 ± 0.248 | 0.865 | 0.7066 | 2.88% | **0** | 64 |
| `Hyp-T3-Loop-R8` (`run_01`) | 32 | 0.9690 ± 0.0299 | 0.3730 ± 0.0832 | 0.9472 | 1.357 | 0.783 | 0.7066 | 2.88% | **0** | 544 |
| `Hyp-T3-Banach-R4` | 16 | 0.7455 ± 0.2773 | 0.4276 ± 0.0875 | 0.9519 | 1.408 ± 0.394 | 0.744 | 0.3011 | 1.23% | **0** | 144 |
| `Hyp-T3-Banach-R4` | 32 | 0.9189 ± 0.1515 | 0.3835 ± 0.0611 | 0.9433 | 1.289 ± 0.341 | 0.754 | 0.7066 | 2.88% | **0** | 288 |
| `Hyp-T3-Banach-R8` | 16 | 0.7394 ± 0.2613 | 0.4075 ± 0.0918 | 0.9534 | 1.414 ± 0.372 | 0.760 | 0.3011 | 1.23% | **0** | 272 |
| `Hyp-T3-Banach-R8` | 32 | **0.9521 ± 0.0514** | 0.3739 ± 0.0506 | 0.9384 | **1.284 ± 0.305** | 0.777 | 0.7066 | 2.88% | **0** | 544 |
| `Hyp-T3-Eq-R4` | 16 | 0.7557 ± 0.2340 | 0.4209 ± 0.0732 | 0.9572 | 1.361 ± 0.259 | 0.647 | 0.3011 | 1.23% | **0** | 144 |
| `Hyp-T3-Eq-R4` | 32 | 0.9103 ± 0.1947 | 0.3815 ± 0.0683 | 0.9470 | 1.345 ± 0.382 | 0.766 | 0.7066 | 2.88% | **0** | 288 |
| `Hyp-T3-Eq-R8` | 16 | 0.7428 ± 0.3051 | 0.4216 ± 0.0911 | 0.9544 | 1.428 ± 0.451 | 0.769 | 0.3011 | 1.23% | **0** | 272 |
| `Hyp-T3-Eq-R8` | 32 | 0.9059 ± 0.1929 | **0.3595 ± 0.0575** | 0.9449 | 1.282 ± 0.332 | 0.830 | 0.7066 | 2.88% | **0** | 544 |

- **Iso-memória e `MUL=0` exatos:** todos os `Hyp-T3-*` têm `0.3011 KB` ($d=16$) e `0.7066 KB` ($d=32$) — `2466.56`/`5788.16 bits`, `1.23%`/`2.88%` dos bits de `Euc-FP32 d=64` — com `matrix_muls = scalar_muls = total_layer_muls = 0`; SHIFTs $=d(1+2R)$ (`144/288` para R=4; `272/544` para R=8). O `Banach` adiciona `0` bits à trava (contagem inteira + bit-shift).
- **mAP em $d=32$:** os quatro modelos novos superam `Euc-FP32 d=64` (`0.8654`) e `Hyp-T3-Shift-Static d=32` (`0.8897`), com destaque para `Banach-R8 d=32` (`0.9521 ± 0.0514`), ainda abaixo do `Loop-R8 (run_01)` (`0.9690`).
- **LCA e distorção:** `Banach-R8` e `Eq-R8 d=32` melhoram o MAE de LCA vs. `run_01` (`1.284`/`1.282` vs. `1.357`), mas a distorção permanece em `0.3595–0.3835` — muito acima do alvo `≤0.22` e do estático `0.2469`. Apenas `Eq-R8` (`0.3595`) melhora levemente a distorção da `run_01` (`0.3730`, −3,6%); `Banach-R8` empata (`0.3739`).
- **Instabilidade em $d=16$:** os modelos novos ficam abaixo do estático em mAP (`0.739–0.756` vs. `0.8027`), puxados por `bal_b2_L8` e `bal_b4_L5`; em $d=32$ a variância cai (`banach_r8` $\sigma=0.051$).

### 2.1 Detalhe por árvore em $d=32$ (selecionados em $c^*_J$)

| Árvore | $c^*_J$ Banach-R8 | mAP | Dist. | LCA | $c^*_J$ Eq-R8 | mAP | Dist. | LCA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bal_b2_L8` | 0.25 | 0.9858 | 0.4464 | 1.691 | 0.50 | 0.9830 | 0.4301 | 1.708 |
| `bal_b3_L6` | 0.50 | 0.9830 | 0.3703 | 1.410 | 0.50 | 0.9856 | 0.3665 | 1.406 |
| `bal_b4_L5` | 0.50 | 0.9303 | 0.3230 | 0.989 | 0.25 | 0.7565 | 0.3214 | 1.022 |
| `irregular_n600` | 0.05 | 0.9094 | 0.3559 | 1.045 | 0.10 | 0.8985 | 0.3197 | 0.990 |

## 3. Critério A2 (Precisão Total Iso-Memória) — **REFUTADO** (parcial: 4 de 5 condições satisfeitas)

Regra: `Hyp-T3-Eq` ou `Hyp-T3-Banach` em $d=32$ (`<3%` bits, `MUL=0`) com mAP $\ge0.90$, distorção $\le0.22$ (melhor que o estático `0.2469`) e melhoria de LCA vs. `Loop-R8 d=32` (`1.357`):

| Modelo ($d=32$) | bits vs. Euc64 | MUL=0 | mAP $\ge0.90$ | Dist. $\le0.22$ | LCA $<1.357$ | Passa? |
| --- | ---: | :---: | :---: | :---: | :---: | --- |
| `Hyp-T3-Banach-R4` | 2.88% | Sim | 0.9189 ✓ | 0.3835 ✗ | 1.289 ✓ | Não |
| `Hyp-T3-Banach-R8` | 2.88% | Sim | 0.9521 ✓ | 0.3739 ✗ | 1.284 ✓ | Não |
| `Hyp-T3-Eq-R4` | 2.88% | Sim | 0.9103 ✓ | 0.3815 ✗ | 1.345 ✓ | Não |
| `Hyp-T3-Eq-R8` | 2.88% | Sim | 0.9059 ✓ | 0.3595 ✗ | 1.282 ✓ | Não |

- **Falha exclusivamente na distorção:** os quatro modelos cumprem bits, `MUL=0`, mAP $\ge0.90$ e melhoria de LCA; nenhum atinge distorção $\le0.22$. A redução de distorção vs. `run_01` (`0.3730`) é de apenas `3.6%` no melhor caso (`Eq-R8`: `0.3595`) e `Banach-R4/R8`/`Eq-R4` ficam em `0.3739–0.3835` (pior ou igual).
- **Veredito:** **Critério A2 refutado** (`confirmado=False`). O ganho de mAP/LCA com iso-memória e `MUL=0` foi obtido, mas a regularização de ponto fixo com $p=1$ não corrigiu a geometria radial (ver §7).

## 4. Critério B2 (Atrator Inquebrável até $16\times$) — **CONFIRMADO** (24/24 nos dois modelos e nos dois horizontes)

Extrapolação $R=8\to32$ e $R=8\to128$ sobre os 24 selecionados de cada modelo:

| Modelo | $\hat\lambda$ médio ± desvio | Faixa de $\hat\lambda$ | $\hat\lambda<0$ | $\max\|h\|_\infty$ em $t=128$ (faixa) | Norma $<\Lambda$ em $t=32$ / $t=128$ | Queda mAP $t8\to32$ | Queda mAP $t8\to128$ | Queda $\le0.02$ |
| --- | ---: | --- | ---: | --- | :---: | ---: | ---: | :---: |
| `Hyp-T3-Banach-R8` | **−0.1603 ± 0.0027** | `[−0.1641, −0.1542]` | 24/24 | **1.5479 ± 0.5004** (máx. `2.8375`) | 24/24 / 24/24 | **−0.00162 ± 0.00395** | **−0.00163 ± 0.00396** | 24/24 / 24/24 |
| `Hyp-T3-Eq-R8` | **−0.1487 ± 0.0037** | `[−0.1555, −0.1425]` | 24/24 | **1.6520 ± 0.6430** (máx. `2.9241`) | 24/24 / 24/24 | **−0.00106 ± 0.00248** | **−0.00107 ± 0.00249** | 24/24 / 24/24 |

- **48/48 execuções** (Banach-R8 + Eq-R8) mantêm $\|h_t\|_\infty\le\Lambda=4$ em todos os passos, $\hat\lambda<0$ e queda de mAP $\le0.02$ em ambos os horizontes; a mAP média em $t=128$ é ligeiramente **maior** que em $t=8$ (`0.8458 → 0.8441` Banach; `0.8243 → 0.8233` Eq; queda negativa = ganho), e a distorção até melhora (`0.3907 → 0.3806`; `0.3905 → 0.3853`).
- **Contraste com a `run_01`** (mesmo horizonte $4\times$): $\hat\lambda=-0.0478\pm0.0365$, norma crescendo até `3.9988` e queda de mAP `0.1256±0.1927`; em $16\times$ a `run_01` degradava ainda mais. Agora o estado estaciona em $\|h\|_\infty\approx1.5$–$1.7$ (muito abaixo do teto), com incrementos $\|\Delta h_t\|_1$ decaindo geometricamente até o piso de FP32 ($\sim10^{-8}$–$10^{-10}$) — ver `grafico_02_extrapolacao_16x.png`.
- **Certificado de Banach empírico:** `banach_cert_ok=True` em **192/192** treinos com trava; $L_{\max}$ em $d=16$: média `0.8815`, faixa `[0.8125, 0.9375]`; em $d=32$: média `0.8883`, faixa `[0.7812, 0.9688]`; $\rho=(1+L_{\max})/2$ máximo `0.9844 < 1` (sempre $2^{k_i^{\text{eff}}}n_i<1$ por linha).
- **Veredito:** **Critério B2 confirmado** (`confirmado=True`; 24/24 por modelo em $R\to32$ e $R\to128$).

## 5. Critério C2 (Economia Real por $\Delta$ com $\tau_0=1.0$) — **CONFIRMADO**

Parada adaptativa corrigida $\delta_t=\|h_t-h_{t-1}\|_1/\max(\|h_{t-1}\|_1,1.0)$, $R_{\max}=8$, 24 execuções por modelo:

| Modelo | $\varepsilon$ | Passos médios | Economia | Queda mAP média (máx.) | Passos raiz (prof. 0) média / máx. | Spearman $\rho$ | Passam ($\ge30\%$ e queda $\le0.015$) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Banach-R8` | 0.01 | 7.78 ± 0.35 | 2.7% | 0.0001 (0.0018) | 4.42 / 8.0 | 0.182 | 0/24 |
| `Banach-R8` | 0.03 | 5.61 ± 0.69 | 29.9% | 0.0002 (0.0061) | 3.33 / 8.0 | 0.118 | 10/24 |
| `Banach-R8` | 0.05 | 4.33 ± 0.53 | 45.9% | −0.0009 (0.0132) | 2.88 / 8.0 | 0.112 | **24/24** |
| `Banach-R8` | **0.10** | **2.78 ± 0.39** | **65.2%** | **−0.0017 (0.0204)** | **2.25 / 7.0** | 0.140 | **23/24** |
| `Banach-R8` | **0.15** | **1.94 ± 0.25** | **75.7%** | **−0.0028 (0.0295)** | **1.92 / 6.0** | 0.131 | **22/24** |
| `Eq-R8` | 0.01 | 7.70 ± 0.36 | 3.7% | 0.0000 (0.0009) | 5.25 / 8.0 | 0.105 | 0/24 |
| `Eq-R8` | 0.03 | 6.02 ± 0.70 | 24.8% | 0.0002 (0.0026) | 3.83 / 8.0 | 0.084 | 8/24 |
| `Eq-R8` | 0.05 | 4.92 ± 0.60 | 38.5% | −0.0002 (0.0024) | 3.12 / 8.0 | 0.119 | 20/24 |
| `Eq-R8` | **0.10** | **3.45 ± 0.52** | **56.8%** | **−0.0002 (0.0065)** | **2.00 / 6.0** | 0.096 | **24/24** |
| `Eq-R8` | **0.15** | **2.66 ± 0.49** | **66.7%** | **0.0008 (0.0230)** | **1.71 / 4.0** | 0.112 | **23/24** |

- **Economia muito acima de 30% com perda de mAP praticamente nula:** $\varepsilon=0.10$ e $\varepsilon=0.15$ são elegíveis em ambos os modelos; em $\varepsilon=0.10$, a economia é `65.2%` (Banach) / `56.8%` (Eq) com queda média de mAP até **negativa** (`−0.0017`/`−0.0002`, ou seja, leve ganho), `23–24/24` execuções individuais aprovadas. A hipótese de que o critério de parada da `run_01` era conservador demais por causa do denominador é **confirmada**.
- **Bug da raiz eliminado:** na `run_01`, a profundidade 0 gastava sempre `8.0` passos (divisão por $\|h\|_1+10^{-6}$ na origem). Com $\tau_0=1.0$, nos $\varepsilon$ elegíveis ($0.10$/$0.15$) a raiz converge em média em `2.25`/`1.92` passos (Banach) e `2.00`/`1.71` (Eq), com máximo `7.0`/`6.0` e `6.0`/`4.0` — **sempre $<8$**. Em $\varepsilon\le0.05$ alguns nós-raiz ainda usam 8 passos (média `2.9–5.3`), por tolerância estrita legítima, não por singularidade (a média é muito inferior a 8).
- **Zero-delta confirmado em 48/48 execuções:** `delta_x_zero=True`, `steps_executed_sum=0`, `core_ops=0`, `core_calls=0`, `y` idêntico ao cache.
- **Spearman fraco** (`0.084–0.182`): o número de passos não cresce monotonicamente com a profundidade (a raiz agora converge mais rápido, como esperado; folhas profundas ainda usam mais passos, mas a relação é não linear).
- **Veredito:** **Critério C2 confirmado** (`confirmado=True`; zero-delta ok 48/48).

## 6. Critério D (Portão Anti-Alucinação) — **REFUTADO** (AUROC OOD confirmado; redução seletiva <40%)

Portão avaliado sobre os 48 modelos pós-treino (24 por modelo; ID = 256 pares held-out balanceados, OOD = 64 consultas por tipo), com calibração de Platt da ancestralidade e $\gamma$ de LCA apenas no split de treino:

| Modelo | AUROC pooled | AUROC noise / perm / contradict | Erro anc. 100% → 80% → 70% | Redução anc. em 80% (média ± desvio; máx.) | MAE LCA 100% → 80% | Redução LCA em 80% | Execuções que passam (AUC $\ge0.85$ e red. $\ge40\%$) |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| `Hyp-T3-Banach-R8` | **1.0000** | 1.0 / 1.0 / 1.0 | 12.35% → 9.11% → 8.01% | **26.66% ± 10.59%** (máx. 50.05%) | 1.028 → 0.952 | 6.86% | **3/24** (12.5%) |
| `Hyp-T3-Eq-R8` | **1.0000** | 1.0 / 1.0 / 1.0 | 11.87% → 8.29% → 6.80% | **30.94% ± 11.22%** (máx. 54.59%) | 1.005 → 0.946 | 5.84% | **5/24** (20.8%) |
| `Hyp-T3-Shift-Static` (baseline) | 1.0000 | 1.0 / 1.0 / 1.0 | 3.52% → 0.49% → 0.00% | 86.12% | 1.038 → 0.904 | 12.87% | (baseline) |
| `Euc-FP32-Static` (baseline) | 0.9762 | 0.9967 / 0.9684 / 0.9635 | 0.00% → 0.00% → 0.00% | 0.00% (erro base nulo) | 1.046 → 0.931 | 10.98% | (baseline) |

- **AUROC OOD: confirmado com folga.** Todos os modelos ternários (Banach-R8, Eq-R8 e Shift-Static) atingem **AUROC 1.0000** nos três estresses (`ood_noise`, `ood_perm`, `ood_contradict`), acima do limiar `0.85`; o baseline FP32 fica em `0.9762`. A incerteza combinada (resíduo/convergência + distância mínima a protótipos + margem de ancestralidade) separa perfeitamente consultas fora do manifold.
- **Redução de erro em 80% de cobertura: refutada.** A redução média do erro de ancestralidade é `26.7%` (Banach-R8) e `30.9%` (Eq-R8) — abaixo dos `40%` exigidos —, e a redução do MAE de LCA é ainda menor (`5.8–6.9%`). Apenas `3/24` e `5/24` execuções individuais superam `40%` (máximos `50.1%`/`54.6%`). O erro base dos laços em 100% de cobertura é `11.9–12.4%` (AUC de ancestralidade `~0.94`), contra `3.5%` do `Hyp-T3-Shift-Static` — que, por ter erro base menor e mais concentrado na fronteira, atinge `86.1%` de redução. O gargalo da abstenção seletiva é a **calibração da ancestralidade nos laços**, não a detecção OOD.
- **Veredito:** **Critério D refutado como formulado** (`confirmado=False`): AUROC $\ge0.85$ ✓, redução $\ge40\%$ ✗ (26.7%/30.9% em média).

## 7. Latência CPU (1 thread, µs/consulta, mediana)

| Modelo | Estático | Laço R=8 | Adaptativa ($\varepsilon=0.05$) | Zero-Delta (cache hit) | Speedups vs. Euc-FP32 static |
| --- | ---: | ---: | ---: | ---: | --- |
| `Euc-FP32-Static d=64` | **0.25 µs** | — | — | — | 1.00× (referência) |
| `Hyp-T3-Shift-Static d=32` | 17.28 µs | — | — | — | 0.014× |
| `Hyp-T3-Banach-R8 d=32` | — | 59.57 µs | 40.69 µs | **0.17 µs** | laço 0.0042×; adapt. 0.0061×; zero-delta **1.44×** |
| `Hyp-T3-Eq-R8 d=32` | — | 55.32 µs | 42.05 µs | **0.16 µs** | laço 0.0045×; adapt. 0.0059×; zero-delta **1.51×** |

- **Parada adaptativa:** reduz a latência do laço em `~1.3–1.5×` (40.7–42.1 µs vs. 55.3–59.6 µs), consistente com a economia de 38–46% de passos.
- **Zero-Delta:** o acerto de cache é o modo mais rápido (`0.16–0.17 µs/consulta`, ~350× mais rápido que o laço completo e ~1.4–1.5× mais rápido que o `Euc-FP32` estático).
- **Honestidade sobre o laço em PyTorch eager:** o laço ternário completo é ~230× mais lento que o baseline FP32 em `us/query`; o ganho teórico `MUL=0` não se traduz em velocidade nesta implementação (o custo dominante é o overhead Python/máscaras booleanas em 8 passos). O `zero_delta` e a parada adaptativa são os mecanismos que efetivamente economizam tempo.

## 8. Auditoria de bits/MUL, constante de Banach e $\tilde r^*$

- **Memória/operações:** iso-memória exata (`0.3011 KB` em $d=16$, `0.7066 KB` em $d=32$) e `MUL=0` em todos os 384 modelos novos; `banach_cert_ok=True` em 192/192. A trava de Banach não adiciona bits (usa `popcount` inteiro + tabela/bit-shift).
- **Constante empírica de Banach ($L_{\max}$ e $\rho$):** $L_{\max}=\max_i(2^{k_i^{\text{eff}}}n_i)$ medido nos 192 treinos Banach: $d=16$ média `0.8815`, faixa `[0.8125, 0.9375]`; $d=32$ média `0.8883`, faixa `[0.7812, 0.9688]`; $\rho=(1+L_{\max})/2$ médio `0.941–0.944`, máximo `0.9844 < 1`. Registrado em `docs/constantes_invariantes.md`.
- **$\tilde r^*=\sqrt{c^*}\,r_{\text{med}}$:** Banach-R4/R8 CV `20.4–23.0%`; Eq-R4 CV `20.8–32.5%`; **Eq-R8 CV `12.5%` ($d=16$) e `11.0%` ($d=32$)** — único modelo novo com CV $\le15\%$. Permanece `em_teste` (não universal).

## 9. Diagnóstico e Lições

1. **B2 e C2 resolvidos de forma limpa.** A contração certificada em $\ell_\infty$ (Banach) e o amortecimento $p=1$ eliminam a deriva até $\Lambda$ da `run_01`: o estado estaciona com $\|h\|_\infty\approx1.5$–$1.7$, $\hat\lambda\approx-0.15$ a $-0.16$, e a extrapolação até $16\times$ ($t=128$) preserva mAP e distorção em 48/48 execuções. O denominador $\max(\|h\|_1,1.0)$ elimina a singularidade na origem: a raiz converge em ~2 passos nos $\varepsilon$ úteis e a economia chega a 57–76% com perda de mAP ~0.
2. **A distorção geodésica (A2) continua sendo o gargalo.** A perda de equilíbrio com $p=1$ torna a velocidade de ponto fixo $\|h_R-h_{R-1}\|_1$ muito pequena já no início (~`1e-4`), de modo que $\lambda_{\text{eq}}$ e a parede $\lambda_{\text{wall}}$ quase não atuam; os modelos convergem para uma concha de raio hiperbólico ~`5.2–5.6` ($\tilde r\approx0.78$–$0.83$) com pouca estrutura radial. Resultado: distorção `0.36–0.38` (vs. `0.3730` da `run_01`), apesar de mAP `0.906–0.952` e LCA `1.282–1.345` (melhores que a `run_01`).
3. **`lr` importa devido à escala efetiva do núcleo.** A init $-\tfrac12\log_2 d-1$ (inteiro $k=-4$ em $d=32$) e a trava de Banach ($k^{\text{eff}}=-5$) reduzem a escala típica do núcleo; com `lr=0.02` o treino estagna em mAP ~`0.3` (bacia de colapso); `lr=0.05` estabiliza todos os seeds testados. Isso está documentado como ajuste de protocolo (não altera bits nem `MUL=0`).
4. **Portão anti-alucinação:** detecção OOD é trivial para os modelos ternários (AUROC 1.0 nos três estresses), mas a abstenção seletiva é limitada pela qualidade/calibração da ancestralidade dos laços (erro base 12%; AUC ~0.94). Para atingir 40% de redução seria necessário um sinal de incerteza mais informativo que a margem local — p.ex., violação de cone usando profundidade prevista ou recalibração por nó — e/ou melhorar a própria ancestralidade (menor erro base).
5. **Latência:** o laço ternário em PyTorch eager não é competitivo com o baseline FP32 (overhead de máscaras/Python); `zero_delta` (cache) supera o FP32 estático e a parada adaptativa economiza ~30–35%. Uma implementação vetorizada/compilada (C/NumPy/TorchScript) seria necessária para explorar o ganho teórico de `MUL=0`.
6. **O que não repetir:** esperar que a perda de equilíbrio sozinha (com $p=1$) force boa geometria radial; medir latência de laço em eager sem vetorização; avaliar abstenção seletiva com margem local em modelos de ancestralidade descalibrada.
7. **Próximos passos sugeridos (`run_03`/`EXP-003`, sem tocar a `run_02`):** (i) perda que ancore explicitamente a estrutura radial (raio crescente com profundidade, ex.: regressão do raio geodésico à profundidade normalizada) para reduzir distorção; (ii) portão epistêmico com violação de cone calibrável + abstenção combinada com profundidade prevista; (iii) kernel ternário vetorizado com `ldexp` em lote e máscaras pré-computadas para latência.

## 10. Reprodutibilidade e Arquivos

- **Comando:** `python -m src.run_experiment_exp002_run02 --workers 8 --budget-seconds 1200`
- **JSON oficial:** `resultados/run_02/resultado_exp002_run_02.json`
- **CSVs:** `resultados_por_execucao.csv`, `resultados_selecionados.csv`, `selecao_curvatura.csv`, `resumo_por_modelo_dim_arvore.csv`, `resumo_por_modelo_dim.csv`, `extrapolacao_r8_para_r32.csv`, `extrapolacao_r8_para_r128.csv`, `extrapolacao_curvas.csv`, `parada_adaptativa_resumo.csv`, `parada_adaptativa_por_execucao.csv`, `parada_adaptativa_por_profundidade.csv`, `zero_delta.csv`, `anti_alucinacao.csv`, `anti_alucinacao_por_execucao.csv`, `latencia_cpu.csv`, `latencia_cpu_por_execucao.csv`, `criterios_run02.csv`.
- **Gráficos:** `grafico_01_precisao_banach_vs_eq.png`, `grafico_02_extrapolacao_16x.png`, `grafico_03_parada_delta_corrigida.png`, `grafico_04_anti_alucinacao_e_latencia.png`.
- **Teoria:** Adendo v2 em `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`; hipótese em `hipotese_run02.md`.
- **Imutabilidade:** `EXP-001/resultados/run_01/`, `EXP-001/resultados/run_02/` e `EXP-002/resultados/run_01/` inalterados (SHA-256 18/18).
