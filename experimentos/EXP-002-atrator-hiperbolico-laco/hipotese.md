# Hipótese Científica — `EXP-002`: Atrator Hiperbólico Ternário em Laço com Parada por Delta (`Hyp-T3-Loop`)

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco`
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md)
- **Dependência:** `EXP-001` `run_02` (`Hyp-T3-Shift`, Primitiva #1) — diretórios `EXP-001/resultados/run_01/` e `run_02/` são imutáveis.
- **Seeds Fixas:** `[42, 137, 2026]`
- **Orçamento CPU Alvo:** ~10–15 min em 8 workers, 1 thread BLAS por worker.
- **Data de Registro:** 2026-12-17

---

## 1. Pergunta Científica

> *Iterar uma única camada `Hyp-T3-Shift` compartilhada em um laço amortecido com limite tangente $[-\Lambda,\Lambda]$ (`Hyp-T3-Loop`) adiciona profundidade computacional com zero bits extras de memória e `MUL=0`, e ao mesmo tempo estabiliza a dinâmica em extrapolação 4× e permite parada adaptativa por delta com economia $\ge30\%$ — resolvendo a distorção geodésica excessiva da `EXP-001`?*

---

## 2. Formulação operacional

- Limite tangente $\Lambda = 4{,}0 = 2^2$; amortecimento $2^{-p}$ com $p=2$.
- Projeção de entrada $32\to d$: uma camada `Hyp-T3-Shift` no espaço tangente, seguida de `clip(·, -Λ, +Λ)` → $h_0$.
- Núcleo recorrente compartilhado $d\to d$: uma única camada `Hyp-T3-Shift` iterada $R$ vezes:
  $$u_t = \Phi_{\text{core}}(h_{t-1}) + h_0, \qquad h_t = h_{t-1} + 2^{-p}\big(\operatorname{clip}(u_t,-\Lambda,\Lambda)-h_{t-1}\big).$$
- Saída final: $y = \exp_0^c(h_T)$.
- Parada adaptativa na inferência: $\delta_t = \|h_t-h_{t-1}\|_1/(\|h_{t-1}\|_1+10^{-6}) < \varepsilon$.
- Invariância Zero-Delta: entrada idêntica ao cache retorna com $0$ passos e $0$ operações de núcleo.
- `MUL = 0` estrito na projeção, no laço diádico e no critério de parada (deslocamentos de expoente via `ldexp`, sem multiplicações).

---

## 3. Protocolo Experimental

### 3.1 Datasets

As mesmas 4 árvores da `EXP-001`: `bal_b2_L8` (511 nós), `bal_b3_L6` (1.093), `bal_b4_L5` (1.365) e `irregular_n600` (600), com as mesmas features estruturais congeladas $\mathbb{R}^{32}$ e splits 80/20 por seed.

Avaliação adicional obrigatória em pares held-out: **MAE na profundidade do LCA** predita pelo produto de Gromov geodésico calibrado por um escalar no split de treino, e MAE da distância exata da árvore com calibração análoga.

### 3.2 Grade

- Dimensões: $d\in\{16,32\}$ (iso-memória: `0,3011 KB` e `0,7066 KB`).
- Curvaturas: $c\in\{0.05, 0.1, 0.25, 0.5\}$.
- Seeds: `[42, 137, 2026]`.
- Treino: 300 passos, Adam $lr=0{,}02$, recozimento cosseno, lotes 2048/512, perda balanceada com $\lambda_{\text{anc}}=0{,}5$, $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{sat}}=0{,}1$ (penalidade suave $\max(0,\tilde r-0{,}96)^2$).
- Seleção de $c^*$ por escore composto $J=\text{mAP}_{\text{hard}}-0{,}5\cdot\text{Distorção}_{\text{val,hard}}$; registro separado do melhor mAP puro.

### 3.3 Competidores

1. `Euc-FP32-Static` ($d=64$): referência de 24,5 KB da `EXP-001`, retreinada de forma determinística para avaliação no mesmo split LCA.
2. `Euc-FP32-Loop-R4` ($d=16$): 4 iterações compartilhadas em espaço euclidiano FP32 (ablação laço vs. geometria hiperbólica ternária).
3. `Hyp-T3-Shift-Static` ($R=1$, 2 camadas estáticas): exatamente a arquitetura campeã da `EXP-001 run_02`.
4. `Hyp-T3-Loop-R2`, `Hyp-T3-Loop-R4`, `Hyp-T3-Loop-R8`: laço compartilhado com $p=2$, mesmos KB de $R=1$, `MUL=0`.

### 3.4 Avaliações Pós-Treino (sobre `Hyp-T3-Loop-R8` selecionados em $c^*$)

1. **Extrapolação 4× ($R_{\text{test}}=32$):** registrar $\max\|h_t\|_\infty$, $\|\Delta h_t\|_1$, mAP por passo, expoente de Lyapunov $\hat\lambda$ e taxa de contração $\rho_t$.
2. **Parada adaptativa por delta:** $\varepsilon\in\{0{,}01,0{,}03,0{,}05,0{,}10\}$; passos médios, economia, queda de mAP, Spearman entre profundidade do nó e $t^\star$.
3. **Zero-Delta:** confirmar `0` operações de núcleo quando $\Delta x=0$.

---

## 4. Smoke Tests Obrigatórios (`pytest src/test_exp002.py`)

1. `0 NaN` em forward/backward até $R=32$.
2. Prova empírica de limitação de norma: $\|h_{32}\|_\infty\le\Lambda$ para entradas extremas.
3. Contagem estrita `MUL=0` em toda a camada `Hyp-T3-Loop` (projeção, laço diádico e critério de parada $L_1$).
4. Mesma contagem exata de bits efetivos entre `Hyp-T3-Shift-Static` ($R=1$) e `Hyp-T3-Loop-R8` ($R=8$) na mesma dimensão $d$.
5. Fluxo de gradiente não-nulo para pesos em $0$ no núcleo compartilhado.
6. Invariância Zero-Delta retornando `steps_executed == 0` e `core_ops == 0`.

---

## 5. Critérios Falsificáveis

| Critério | Condição de Validação | Condição de Refutação |
| --- | --- | --- |
| **A — Profundidade sem RAM extra + Fim da Distorção** | `Hyp-T3-Loop` em $d=16$ ($<1{,}5\%$ bits de `Euc-FP32 d=64`) ou $d=32$ ($<3\%$), `MUL=0`, supera `Hyp-T3-Shift-Static` ($R=1$) em mAP **e** reduz distorção val em $\ge35\%$ (ou atinge distorção $\le0{,}22$ com mAP $\ge0{,}8654$) | Nenhum Loop satisfaz ambas as condições dentro do orçamento de bits |
| **B — Estabilidade de Atrator em Extrapolação 4×** | Em $R=8\to32$: $\max\|h_{32}\|_\infty\le\Lambda$, queda de mAP $\le0{,}02$ e $\hat\lambda<0$ | Explosão de norma, degradação de mAP $>0{,}02$ ou $\hat\lambda\ge0$ |
| **C — Economia por $\Delta$** | Parada antecipada reduz iterações médias em $\ge30\%$ com perda de mAP $\le0{,}015$ e `0` ops em $\Delta x=0$ | Nenhum $\varepsilon$ atinge economia $\ge30\%$ com perda $\le0{,}015$, ou $\Delta x=0$ executa operações |

Os vereditos serão registrados de forma honesta em `conclusao.md`, com todos os números reais da `resultados/run_01/`.
