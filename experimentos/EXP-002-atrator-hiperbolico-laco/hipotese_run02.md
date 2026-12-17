# Hipótese Científica — `EXP-002 run_02`: Banach, Equilíbrio e Portão Anti-Alucinação

- **ID do Experimento:** `EXP-002-atrator-hiperbolico-laco` (`run_02`)
- **Teoria Formal:** [`docs/teoria/02_atrator_hiperbolico_ternario_delta.md`](../../docs/teoria/02_atrator_hiperbolico_ternario_delta.md) (Adendo v2)
- **Dependências Imutáveis:** `EXP-001/resultados/run_01/`, `EXP-001/resultados/run_02/`, `EXP-002/resultados/run_01/`
- **Seeds Fixas:** `[42, 137, 2026]`
- **Orçamento CPU Alvo:** ~10–14 min em 8 workers, 1 thread BLAS por worker.
- **Data de Registro:** 2026-12-17

---

## 1. Pergunta Científica

> *É possível corrigir simultaneamente a deriva até o teto $\Lambda=4$ e a singularidade do critério de parada na origem — mantendo iso-memória exata e `MUL=0` — com (A) uma trava de Banach diádica por linha, (B) regularização de ponto fixo com supervisão multi-passo, (C) um denominador de parada não singular $\tau_0=1{,}0$ e (D) um portão epistêmico de abstenção seletiva, sustentando precisão geométrica, estabilidade de atrator até $R=128$, economia adaptativa real e detecção de consultas OOD/contraditórias?*

---

## 2. Formulações Operacionais

### 2.1 `Hyp-T3-Banach`

- Projeção de entrada: mesma `Hyp-T3-Shift` tangente $32\to d$ com $h_0=\operatorname{clip}(\cdot,-\Lambda,\Lambda)$, $\Lambda=4.0$.
- Núcleo compartilhado único `Hyp-T3-Shift` com trava exata em $\ell_\infty$:
  - $n_i=\sum_j|\widehat W_{ij}|$ (contagem inteira, `popcount`/`abs`);
  - $k_i^{\max}=-(\lfloor\log_2(\max(n_i,1))\rfloor+1)$;
  - $k_i^{\text{eff}}=\min(k_i,k_i^{\max})$ com $k_i=\operatorname{clip}(\operatorname{round}(s_i),-12,4)$;
  - garantia $2^{k_i^{\text{eff}}}n_i<1$ em toda linha $i$.
- Fluxo com $p=1$:
  $$u_t=\operatorname{HypT3Shift}_{\text{core}}^{\text{Banach}}(h_{t-1})+h_0,\qquad
  h_t=h_{t-1}+2^{-1}\big(\operatorname{clip}(u_t,-\Lambda,\Lambda)-h_{t-1}\big).$$
- Constante de Lipschitz do passo: $\rho=(1+L_{\max})/2<1$, com $L_{\max}=\max_i(2^{k_i^{\text{eff}}}n_i)<1$.

### 2.2 `Hyp-T3-Eq`

- Mesma arquitetura, $p=1$, núcleo sem trava dura, $s_i^{(0)}=-\tfrac{1}{2}\log_2(d)-1$.
- Perda total:
  $$\mathcal{L}=0.35\,\mathcal{L}_{\text{geom}}(h_{R/2})+0.65\,\mathcal{L}_{\text{geom}}(h_R)
  +0.25\,\frac{1}{d}\|h_R-h_{R-1}\|_1
  +0.1\,\operatorname{mean}\big[\operatorname{ReLU}(|h_R|-3.0)^2\big].$$
- $\mathcal{L}_{\text{geom}}$ = distorção relativa geodésica + ancestralidade ($\lambda_{\text{anc}}=0.5$) + raiz ($\lambda_{\text{root}}=0.1$) + saturação suave $\max(0,\tilde r-0.94)^2$ ($\lambda_{\text{sat}}=0.1$).
- A mesma perda é aplicada ao `Hyp-T3-Banach`.

### 2.3 Parada adaptativa corrigida

$$\delta_t=\frac{\|h_t-h_{t-1}\|_1}{\max(\|h_{t-1}\|_1,\tau_0)},\qquad \tau_0=1.0,\qquad
\varepsilon\in\{0.01,0.03,0.05,0.10,0.15\}.$$
Invariância Zero-Delta: $\Delta x=0\Rightarrow t^\star=0$ e `0` operações de núcleo.

### 2.4 Portão Epistêmico Anti-Alucinação

- **ID:** pares held-out reais do split de validação (256 positivos + 256 negativos de ancestralidade por seed/árvore, quando disponíveis), com rótulo de ancestralidade e LCA verdadeiro.
- **OOD:** `ood_noise` (ruído gaussiano $1.5\times$–$3.0\times$ o desvio das entradas), `ood_perm` (permutação de coordenadas, mesma norma) e `ood_contradict` (interpolação convexa de nós de ramos opostos com LCA na raiz).
- **Incerteza:** média padronizada (calibração em ID) de (i) energia residual/`t*` do atrator (para laços; $s_{\text{conv}}=\log(1+\delta_R/0.01)+t^*/R$), (ii) distância geodésica mínima ao banco de protótipos do split de treino e (iii) margem de ancestralidade $4p(1-p)$, com $p=\sigma(a\,s_{\text{anc}}+b)$ calibrado por regressão logística de Platt no split de treino.
- **Métricas:** AUROC ID vs. OOD (por tipo e combinado, positivo = OOD); curva risco-cobertura (erro de ancestralidade e MAE de LCA em 100%, 90%, 80%, 70%); latência mediana em CPU 1 thread ($\mu$s/query) para modelo estático, laço completo $R=8$, parada adaptativa e Zero-Delta. O portão é avaliado nos 48 modelos pós-treino selecionados (24 `Hyp-T3-Banach-R8` + 24 `Hyp-T3-Eq-R8`) e nos baselines estáticos retreinados.

---

## 3. Protocolo Experimental

### 3.1 Grade de treino (`run_02`)

- **Modelos novos:** `Hyp-T3-Banach-R4`, `Hyp-T3-Banach-R8`, `Hyp-T3-Eq-R4`, `Hyp-T3-Eq-R8`.
- 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 2 dimensões $\{16,32\}$ × 4 curvaturas $\{0.05,0.1,0.25,0.5\}$ × 3 seeds $[42,137,2026]$ = **384 execuções**.
- Treino: 300 passos, Adam $lr=0.05$ para os modelos novos (ajuste documentado: com a init $s_i^{(0)}=-\tfrac12\log_2 d-1$ e a trava de Banach, $lr=0.02$ estagna em bacia de mAP baixo; ver Adendo v2 §11.4), recozimento cosseno, lotes 2048 distância / 512 ancestralidade, $\tau:1.0\to0.05$, mesma perda para Banach e Eq. Baselines retreinados com o $lr=0.02$ da `run_01`.
- Seleção de $c^*_J$ por $J=\text{mAP}_{\text{hard}}-0.5\cdot\text{Distorção}_{\text{val,hard}}$ (média sobre seeds); $c^*_{\text{mAP}}$ registrado separadamente.

### 3.2 Baselines

- `Euc-FP32-Static` ($d=64$, 24.5 KB): 12 execuções (4 árvores × 3 seeds).
- `Hyp-T3-Shift-Static` ($R=1$, $d\in\{16,32\}$): 24 execuções selecionadas em $c^*_J$ da `run_01`.
- `Hyp-T3-Loop-R8` (`run_01`, $d\in\{16,32\}$): 24 execuções selecionadas em $c^*_J$ da `run_01`.
- Métricas oficiais de qualidade dos baselines vêm da `run_01` (diretório imutável). Para avaliação OOD/latência no mesmo código, os checkpoints dos baselines selecionados são retreinados deterministicamente no mesmo protocolo e a reprodução é auditada contra a `run_01`.

### 3.3 Pós-treino (selecionados em $c^*_J$)

Sobre os 24 selecionados de `Hyp-T3-Banach-R8` e os 24 de `Hyp-T3-Eq-R8`:
1. Extrapolação $R=8\to32$ e $R=8\to128$: $\max\|h_t\|_\infty$, $\|\Delta h_t\|_1$, $\hat\lambda$, mAP e distorção por passo.
2. Parada adaptativa corrigida: passos médios, economia, queda de mAP, Spearman com profundidade, passos na raiz (profundidade 0) e `0` ops em zero-delta.
3. Portão Anti-Alucinação (AUROC OOD e risco-cobertura).
4. Micro-benchmark de latência em CPU (1 thread).

---

## 4. Smoke Tests Obrigatórios (`pytest src/test_exp002.py`)

1. Certificado de Banach: para entradas extremas e matrizes ternárias aleatórias, $\max_i(2^{k_i^{\text{eff}}}n_i)<1$ e $\|h_t(x)-h_t(y)\|_\infty<\|h_{t-1}(x)-h_{t-1}(y)\|_\infty$ (mesmo $h_0$, estados iniciais distintos) até $R=128$, com `MUL=0`.
2. Não-singularidade na origem: com $\|h_{t-1}\|_1=10^{-5}$, $\delta_t$ corrigido não explode ($\le \|h_t-h_{t-1}\|_1$).
3. `0 NaN` em forward/backward, iso-memória exata (`0.3011 KB` em $d=16$, `0.7066 KB` em $d=32$), gradiente para pesos em `0` e para $k_i$, e zero-delta com `0` ops.

---

## 5. Critérios Falsificáveis

| Critério | Condição de Validação | Condição de Refutação |
| --- | --- | --- |
| **A2 — Precisão Total Iso-Memória** | `Hyp-T3-Eq` ou `Hyp-T3-Banach` em $d=32$ ($<3\%$ bits de `Euc-FP32 d=64`, `MUL=0`) com mAP $\ge0.90$, distorção $\le0.22$ e melhoria no MAE de LCA vs. `run_01` | Nenhum modelo satisfaz mAP, distorção e LCA simultaneamente |
| **B2 — Atrator Inquebrável até $16\times$** | Em $R=8\to32$ e $R=8\to128$: 24/24 execuções com $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$ e queda média de mAP $\le0.02$ | Qualquer violação de norma/sinal ou queda média $>0.02$ em algum horizonte |
| **C2 — Economia Real por $\Delta$** | Com $\tau_0=1.0$, algum $\varepsilon$ com economia média $\ge30\%$, queda de mAP $\le0.015$, raiz (profundidade 0) convergindo antes de 8 passos e `0` ops em zero-delta | Nenhum $\varepsilon$ atinge economia/perda, ou raiz não corrigida, ou zero-delta executa ops |
| **D — Portão Anti-Alucinação** | AUROC OOD $\ge0.85$ e redução de erro $\ge40\%$ em 80% de cobertura seletiva | AUROC $<0.85$ ou redução $<40\%$ |

Os vereditos serão registrados honestamente em `conclusao_run02.md`, com os números reais de `resultados/run_02/`.
