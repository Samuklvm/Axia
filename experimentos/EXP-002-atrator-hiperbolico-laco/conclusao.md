# Conclusão — `EXP-002` `run_01`: Atrator Hiperbólico Ternário em Laço com Parada por Delta (`Hyp-T3-Loop`)

- **Rodada:** `resultados/run_01/`
- **Data de Execução:** 2026-12-17
- **Commit-base registrado no JSON:** `de1cfdd` (código do `EXP-002` commitado em `feat(exp-002)` na sequência)
- **Seeds:** `[42, 137, 2026]`
- **Testes:** `pytest src/test_exp002.py` — **5/5 aprovados** (cobrem os 6 smoke tests obrigatórios: `0 NaN` até $R=32$, $\|h_{32}\|_\infty\le\Lambda$, `MUL=0` estrito, bits efetivos idênticos `Static` vs. `Loop-R8`, gradiente não-nulo em pesos `0`, zero-delta com `0` ops)
- **Estabilidade numérica:** `0` execuções com `nan_detected=True` em 408 execuções de treino e `0` campos não-finitos; validação de reprodutibilidade do pós-treino com diferença `0.0` em mAP, distorção e LCA nas 24 execuções
- **Integridade `EXP-001`:** `git status` limpo e snapshots SHA-256 de `resultados/run_01/` e `resultados/run_02/` idênticos antes e depois (`inalterado=True`)

---

## 1. Escopo Executado

- **Grade completa de treino:** **408** execuções, sem política de corte por orçamento:
  - `Hyp-T3-Loop-R2/R4/R8`: $3 \times 4\text{ árvores} \times 2\text{ dims} \times 4\text{ curvaturas} \times 3\text{ seeds} = 288$
  - `Hyp-T3-Shift-Static` ($R=1$): $4 \times 2 \times 4 \times 3 = 96$
  - `Euc-FP32-Loop-R4` ($d=16$): $4 \times 3 = 12$
  - `Euc-FP32-Static` ($d=64$): $4 \times 3 = 12$
- **Pós-treino obrigatório:** **24** execuções do `Hyp-T3-Loop-R8` selecionado em $c^*_J$ por `(árvore, dimensão)` (4 árvores × 2 dimensões × 3 seeds): extrapolação $R=8\to32$, parada adaptativa em $\varepsilon\in\{0.01,0.03,0.05,0.10\}$, Spearman por profundidade e zero-delta.
- **Orçamento e tempo:** orçamento alvo `1200s`; tempo total `768.4s` (~12,8 min) em 8 workers (`662.6s` treino + `104.9s` pós-treino), dentro do orçamento.
- **Determinismo:** CPU com 1 thread BLAS por worker, `torch.set_num_threads(1)`, `torch.use_deterministic_algorithms(True)` e seeds fixas. O `Euc-FP32-Static d=64` retreinado reproduziu exatamente a referência da `EXP-001 run_02` (mAP `0.8654`, distorção `0.1485`), validando o protocolo.
- **Diferença de protocolo em relação à `EXP-001 run_02`:** além da perda balanceada com $\lambda_{\text{sat}}=0.1$ (penalidade suave para $\tilde r>0.96$), a seleção de curvatura usa o escore composto $J=\text{mAP}-0.5\cdot\text{Distorção}_{\text{val}}$, e não mAP puro. Por isso `Hyp-T3-Shift-Static` aqui tem números melhores de distorção (`0.2759`/`0.2469`) que os da `run_02` (`0.3520`/`0.4909`), sem contradizer a `run_02`.

## 2. Resultados Principais (`run_01`, inferência dura real)

Médias sobre as 12 execuções selecionadas em $c^*_J$ por `(modelo, árvore, dimensão)` (4 árvores × 3 seeds; para cada árvore/dimensão usa-se o mesmo $c^*_J$ nas 3 seeds):

| Modelo | $d$ | mAP_hard | Distorção (val) | ROC-AUC (val) | MAE LCA | $\tilde r$ médio | KB efetivo | % bits vs. Euc64 | MULs | SHIFTs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Euc-FP32-Static` (ref.) | 64 | 0.8654 ± 0.0719 | **0.1485 ± 0.0188** | **0.9997** | **0.631** | — | 24.5000 | 100.00% | 6.144 | 0 |
| `Euc-FP32-Loop-R4` | 16 | 0.5124 ± 0.2994 | 0.3713 ± 0.0788 | 0.9601 | 1.200 | — | 3.1250 | 12.76% | 1.536 | 64 |
| `Hyp-T3-Shift-Static` ($R=1$) | 16 | 0.8027 ± 0.0673 | 0.2759 ± 0.0611 | 0.9845 | 1.072 | 0.915 | 0.3011 | 1.23% | **0** | 32 |
| `Hyp-T3-Shift-Static` ($R=1$) | 32 | 0.8897 ± 0.0576 | 0.2469 ± 0.0802 | 0.9931 | 1.048 | 0.865 | 0.7066 | 2.88% | **0** | 64 |
| `Hyp-T3-Loop-R2` | 16 | 0.6330 ± 0.2574 | 0.3991 ± 0.0911 | 0.9551 | 1.308 | 0.589 | 0.3011 | 1.23% | **0** | 80 |
| `Hyp-T3-Loop-R2` | 32 | 0.7992 ± 0.2071 | 0.4235 ± 0.1047 | 0.9607 | 1.418 | 0.721 | 0.7066 | 2.88% | **0** | 160 |
| `Hyp-T3-Loop-R4` | 16 | 0.7155 ± 0.2919 | 0.4096 ± 0.0966 | 0.9516 | 1.404 | 0.773 | 0.3011 | 1.23% | **0** | 144 |
| `Hyp-T3-Loop-R4` | 32 | 0.9302 ± 0.0850 | 0.3857 ± 0.0906 | 0.9519 | 1.384 | 0.721 | 0.7066 | 2.88% | **0** | 288 |
| `Hyp-T3-Loop-R8` | 16 | 0.7921 ± 0.2569 | 0.4124 ± 0.0937 | 0.9515 | 1.384 | 0.774 | 0.3011 | 1.23% | **0** | 272 |
| `Hyp-T3-Loop-R8` | 32 | **0.9690 ± 0.0299** | 0.3730 ± 0.0832 | 0.9472 | 1.357 | 0.783 | 0.7066 | 2.88% | **0** | 544 |

- **Iso-memória e `MUL=0` confirmados:** `Hyp-T3-Shift-Static` e `Hyp-T3-Loop-R8` têm exatamente os mesmos bits efetivos em cada $d$ (`2466.56 bits = 0.3011 KB` em $d=16$; `5788.16 bits = 0.7066 KB` em $d=32$), com `matrix_muls = scalar_muls = total_layer_muls = 0` em todos os modelos ternários. Os SHIFTs crescem conforme a teoria: $d(1+2R)$ (projeção $d$, núcleo $dR$, amortecimento $dR$).
- **Profundidade em laço ajuda mAP apenas em $d=32$:** `Loop-R4 d=32` (`0.9302`) e `Loop-R8 d=32` (`0.9690`) superam `Static d=32` (`0.8897`) e a referência FP32 (`0.8654`). Em $d=16$, todos os laços ficam abaixo do estático (`0.6330–0.7921` vs. `0.8027`).
- **Instabilidade por seed/tree:** em $d=16$, o `Loop-R8` tem 3/12 execuções selecionadas com mAP `<0,6` (mínimo `0.2493`) e 6/12 com mAP $\ge0{,}9$; em $d=32$, todas as 12 execuções selecionadas têm mAP $\ge0.8952$ (11/12 $\ge0,9$; mínimo `0.8952`, máximo `0.9954`), mas a distorção continua alta.
- **Geometria não é corrigida:** a distorção dos laços (`0.3730–0.4235`) é pior que a do estático ternário (`0.2469–0.2759`) e muito acima da referência FP32 (`0.1485`). O MAE de LCA dos laços (`1.308–1.418`) é pior que o do estático (`1.048–1.072`) e quase o dobro do FP32 (`0.631`); a AUC também cai (`0.947–0.961` vs. `0.984–0.993`).
- **Ablação euclidiana:** `Euc-FP32-Loop-R4 d=16` colapsa em várias seeds (mAP `0.5124 ± 0.2994`), mostrando que iterar um laço compartilhado em baixa dimensão não é trivialmente estável nem em FP32.
- **Seleção de curvatura:** para o `Hyp-T3-Loop-R8`, $c^*_J$ foi `0.25 / 0.5 / 0.5 / 0.1` em $d=16$ e `0.5 / 0.5 / 0.25 / 0.05` em $d=32$ para `bal_b2_L8 / bal_b3_L6 / bal_b4_L5 / irregular_n600`. Nesses 8 pares `(árvore, dimensão)`, $c^*_{\text{mAP}} = c^*_J$; na grade completa dos 40 pares de seleção, houve 7 divergências entre $c^*_J$ e $c^*_{\text{mAP}}$ (registradas em `selecao_curvatura.csv`).

### 2.1 Detalhe por árvore do `Hyp-T3-Loop-R8` vs. `Hyp-T3-Shift-Static` (em $c^*_J$)

| Árvore | $d$ | $c^*_J$ | mAP Loop-R8 | Dist. Loop-R8 | mAP Static | Dist. Static |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bal_b2_L8` | 16 | 0.25 | 0.5707 | 0.5476 | 0.8916 | 0.3006 |
| `bal_b3_L6` | 16 | 0.50 | 0.9818 | 0.3732 | 0.8326 | 0.3061 |
| `bal_b4_L5` | 16 | 0.50 | 0.7509 | 0.3498 | 0.7391 | 0.2796 |
| `irregular_n600` | 16 | 0.10 | 0.8648 | 0.3789 | 0.7473 | 0.2175 |
| `bal_b2_L8` | 32 | 0.50 | 0.9732 | 0.5082 | 0.9555 | 0.2194 |
| `bal_b3_L6` | 32 | 0.50 | 0.9856 | 0.3588 | 0.9030 | 0.2373 |
| `bal_b4_L5` | 32 | 0.25 | **0.9954** | **0.2846** | 0.8917 | 0.3651 |
| `irregular_n600` | 32 | 0.05 | 0.9218 | 0.3405 | 0.8088 | **0.1657** |

## 3. Critério A (Profundidade sem RAM extra + Fim da Distorção) — **REFUTADO**

Regra: algum `Hyp-T3-Loop` em $d=16$ (`<1.5%` dos bits de `Euc-FP32 d=64`) ou $d=32$ (`<3%`), `MUL=0`, supera `Hyp-T3-Shift-Static` na mesma $d$ em mAP **e** reduz a distorção val em $\ge35\%$ (ou atinge distorção $\le0.22$ com mAP $\ge0.8654$).

| Loop | $d$ | % bits | mAP Loop | mAP Static | Dist. Loop | Dist. Static | Redução dist. | Passa? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `Hyp-T3-Loop-R2` | 16 | 1.23% | 0.6330 | 0.8027 | 0.3991 | 0.2759 | −44.65% | Não |
| `Hyp-T3-Loop-R2` | 32 | 2.88% | 0.7992 | 0.8897 | 0.4235 | 0.2469 | −71.52% | Não |
| `Hyp-T3-Loop-R4` | 16 | 1.23% | 0.7155 | 0.8027 | 0.4096 | 0.2759 | −48.44% | Não |
| `Hyp-T3-Loop-R4` | 32 | 2.88% | **0.9302** | 0.8897 | 0.3857 | 0.2469 | −56.21% | Não |
| `Hyp-T3-Loop-R8` | 16 | 1.23% | 0.7921 | 0.8027 | 0.4124 | 0.2759 | −49.45% | Não |
| `Hyp-T3-Loop-R8` | 32 | 2.88% | **0.9690** | 0.8897 | 0.3730 | 0.2469 | −51.08% | Não |

- **Nenhum** `(modelo, dimensão)` e **nenhuma** das 4 árvores isoladamente satisfazem o critério (`confirmado=False`, `confirmado_em_alguma_arvore=False`, `0/4` árvores em todos os casos).
- Em $d=32$, `Loop-R4` e `Loop-R8` de fato superam o estático em mAP, mas **pioram** a distorção em ~51–56%. O melhor caso isolado foi `bal_b4_L5 d=32 Loop-R8`, com redução de apenas `22.1%` ante o estático daquela árvore (`0.2846` vs. `0.3651`), ainda longe de `35%` e acima de `0.22`.
- Portanto, a hipótese de que o laço compartilhado resolveria a distorção geodésica excessiva da `EXP-001` é **refutada** nesta formulação.

## 4. Critério B (Estabilidade de Atrator em Extrapolação 4×) — **REFUTADO** (estabilidade parcial de norma)

Avaliação sobre os 24 treinos selecionados de `Hyp-T3-Loop-R8` ($c^*_J$), extrapolando de $R=8$ para $R_{\text{test}}=32$:

| Métrica | Média ± desvio | Faixa / observação |
| --- | ---: | --- |
| $\max_t \|h_t\|_\infty$ em $t=32$ | 2.6655 ± 1.0587 | máx. `3.9988` $\le\Lambda=4.0$ em **24/24** execuções |
| $\hat\lambda$ empírico | **−0.0478 ± 0.0365** | faixa `[−0.1377, +0.0092]`; negativo em **23/24** (95.83%) |
| mAP em $t=8$ | 0.8805 ± 0.2031 | — |
| mAP em $t=32$ | 0.7549 ± 0.2520 | — |
| Queda de mAP $t=8\to32$ | **0.1256 ± 0.1927** | mín. `−0.0456`, máx. `0.7750`; $\le0.02$ em apenas 12/24 |
| Distorção em $t=8$ / $t=32$ | 0.3927 / 0.7941 | máx. em $t=32$: `2.3111` |

- **Limitação de norma: confirmada.** $\|h_t\|_\infty\le\Lambda=4$ em todos os passos e todas as execuções, como garantido pela Proposição 1; a saturação ocorre exatamente no teto (`3.9988`) em algumas execuções.
- **Contração local dos incrementos, mas não estabilidade funcional:** a taxa média $\rho_t$ fica em `0.896` ($t=2$), `0.949` ($t=4$), `0.961` ($t=8$), `0.960` ($t=16$) e `0.949` ($t=32$), isto é, os incrementos decrescem; porém a norma média cresce de `0.962` ($t=2$) para `2.666` ($t=32$) e a mAP média cai de `0.8805` para `0.7549`.
- **Regime estável parcial:** nas 3 árvores balanceadas em $d=32$ (9 execuções), a queda média de mAP é `0.0013 ± 0.0033` (máx. `0.0107`), com $\hat\lambda$ negativo em 9/9 (`[−0.1053, −0.0444]`, média `−0.0654`) e norma máxima $\le2.791$. Já em `irregular_n600 d=32` a norma satura em `3.998–3.999` e a queda de mAP é `0.0875–0.2097`; em $d=16$ a queda média é `0.2119 ± 0.2332`.
- **Falha estrita:** uma execução (`bal_b4_L5 d=16 seed=42`) tem $\hat\lambda=+0.0092$ e queda de mAP `0.7750`; a média de queda (`0.1256`) excede em muito `0.02`. O Critério B, que exige as três condições em $R=8\to32$, é **refutado** (`confirmado_agregado=False`, `confirmado_todas_execucoes=False`). A formulação "atrator universalmente contrativo que preserva mAP em 4×" não se sustenta; apenas o limite determinístico de norma e um regime restrito $d=32$ balanceado se sustentam.

## 5. Critério C (Economia por $\Delta$) — **REFUTADO** (zero-delta confirmado)

Parada adaptativa em `Hyp-T3-Loop-R8` selecionado, $R_{\max}=8$, 24 execuções:

| $\varepsilon$ | Passos médios | Economia média | mAP_hard | Queda mAP vs. $R=8$ (média / máx.) | Spearman $\rho(\text{profundidade}, t^\star)$ | Execuções que passam ($\ge30\%$ e queda $\le0.015$) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.01 | 8.000 ± 0.000 | 0.00% | 0.8805 | 0.0000 / 0.0000 | n/d (0 valores finitos; passos constantes) | 0/24 |
| 0.03 | 7.995 ± 0.008 | 0.06% | 0.8805 | 0.0000 / 0.0010 | 0.134 ($n=13$) | 0/24 |
| 0.05 | 7.956 ± 0.079 | 0.55% | 0.8802 | 0.0004 / 0.0050 | 0.161 ($n=24$) | 0/24 |
| 0.10 | **6.330 ± 1.034** | **20.88%** | 0.8688 | 0.0117 / 0.0410 | 0.072 ($n=24$) | 5/24 |

- Nenhum $\varepsilon$ atinge economia média de $\ge30\%$; o melhor caso, $\varepsilon=0.10$, economiza `20.88%` em média (5/24 execuções individuais passam nos dois limiares) com queda média de mAP `0.0117`, dentro de `0.015`, mas queda máxima `0.041`. Para $\varepsilon\le0.05$, a parada praticamente não dispara antes de $t=8$.
- A correlação de Spearman média é fraca (`0.072–0.161` em $\varepsilon\ge0.03$), indicando que o número de passos não cresce de forma monotônica com a profundidade do nó; o comportamento por profundidade é não-monotônico (em $\varepsilon=0.10$, profundidade 1 tem média ~`4.6` passos, enquanto profundidades 3–8 ficam ~`5.6–6.6`).
- **Zero-delta confirmado em 24/24 execuções:** entrada idêntica ao cache retorna `steps_executed_mean=0`, `steps_executed_sum=0`, `core_ops=0`, `core_calls=0` e `y` idêntico ao cache. O critério de economia, porém, falha; logo o Critério C é **refutado** (`confirmado=False`, `eps_elegiveis=[]`, `zero_delta_ok=True`).

## 6. Auditoria de bits/operações e do invariante $\tilde r^*$

- **Memória e operações:** `Hyp-T3-Shift-Static` e `Hyp-T3-Loop-R8` mantêm exatamente os mesmos bits efetivos; `Hyp-T3-Loop-R8` adiciona `0` bits e `0` multiplicações, apenas shifts (`d(1+2R)`: `272` em $d=16$, `544` em $d=32$) e operações aditivas. O critério $L_1$ de parada também tem `multiplications=0` (uma divisão por passo).
- **$\tilde r^*=\sqrt{c^*}\,r_{\text{med}}$ na `EXP-002` (selecionados em $c^*_J$, 4 árvores × 3 seeds):**

| Modelo | $d$ | Média $\tilde r$ | CV($\tilde r$) todas as árvores | CV($\tilde r$) balanceadas |
| --- | ---: | ---: | ---: | ---: |
| `Hyp-T3-Shift-Static` | 16 | 0.9155 | 3.15% | 2.35% |
| `Hyp-T3-Shift-Static` | 32 | 0.8649 | 15.16% | 1.65% |
| `Hyp-T3-Loop-R2` | 16 | 0.5890 | 28.05% | 29.72% |
| `Hyp-T3-Loop-R2` | 32 | 0.7213 | 19.37% | 13.08% |
| `Hyp-T3-Loop-R4` | 16 | 0.7732 | 13.80% | 12.02% |
| `Hyp-T3-Loop-R4` | 32 | 0.7213 | 21.53% | 18.33% |
| `Hyp-T3-Loop-R8` | 16 | 0.7741 | 15.42% | 12.76% |
| `Hyp-T3-Loop-R8` | 32 | 0.7830 | 16.78% | 6.07% |

- A inclusão da penalidade de saturação radial suave e a seleção por $J$ estabilizam $\tilde r$ do `Hyp-T3-Shift-Static d=16` (CV `3.15%`, dentro do limiar de 15%) e de alguns laços em $d=32$ balanceado, mas o quadro continua **misto**: há CV de `19–28%` em configurações de laço, e o `Static d=32` fica em `15.16%` quando `irregular_n600` entra. O status permanece `em_teste` (não é invariante universal).
- O `Hyp-T3-Shift-Static d=32` em `irregular_n600` fica com $\tilde r=0.636$ (vs. ~`0.93–0.96` nas balanceadas), explicando o CV maior em $d=32$.

## 7. Diagnóstico e Próximos Passos

1. **O laço adiciona capacidade de ranking em $d=32$, mas não melhora a geometria.** `Hyp-T3-Loop-R8 d=32` atinge o melhor mAP do experimento (`0.9690`, superando `0.8897` do estático e `0.8654` do FP32) com iso-memória exata e `MUL=0`, porém com distorção `0.3730` (vs. `0.2469` do estático e `0.1485` do FP32) e MAE LCA `1.357` (vs. `1.048`/`0.631`). Em $d=16$ o laço nem sequer supera o estático em mAP.
2. **A recorrência é sensível a seed/árvore e satura no teto.** A contração de norma é garantida, mas não implica convergência funcional: em $R_{\text{test}}=32$ os incrementos decrescem ($\rho_t<1$) enquanto o estado acumula e satura em $\Lambda$, degradando mAP e distorção em `irregular_n600` e em parte de $d=16$.
3. **A parada por delta com os limiares testados é conservadora demais.** $\varepsilon\le0.05$ quase não economiza passos; $\varepsilon=0.10$ economiza ~21% com perda média de mAP ~0.012, abaixo dos 30% exigidos. A fraca correlação com profundidade indica que $\delta_t$ não está alinhado à dificuldade hierárquica do nó. A invariância zero-delta, por outro lado, funciona perfeitamente (0 ops em 24/24).
4. **O que não repetir:** buscar fim da distorção apenas iterando o mesmo núcleo ternário com amortecimento fixo $p=2$; contar com estabilidade de mAP em extrapolação 4× fora do regime balanceado $d=32$; usar $\varepsilon\le0.05$ como economia adaptativa.
5. **Hipóteses candidatas para uma próxima rodada (`run_02` ou `EXP-003`, sem tocar na `run_01`):** (i) regularização explícita de distorção local por passo ou penalty de norma $\|h_t\|_2$ que evite a saturação em coordenada; (ii) amortecimento $p$ aprendível/por neurônio ou contração contrativa explícita no núcleo compartilhado; (iii) limiares de parada calibrados na escala real de $\delta_t$ (ex.: $\varepsilon\ge0.10$ ou delta normalizado por passo) e avaliação de Spearman por nó; (iv) currículo de profundidade durante treino. Antes de qualquer nova rodada, `resultados/run_01/` é imutável.
