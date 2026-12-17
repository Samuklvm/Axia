# 02 — Atrator Hiperbólico Ternário em Laço com Parada por Delta ($\text{Hyp-T3-Loop}$)

- **Documento:** `docs/teoria/02_atrator_hiperbolico_ternario_delta.md`
- **Experimento Associado:** `EXP-002-atrator-hiperbolico-laco`
- **Versão:** 1.0 (Formalização Pré-Experimental)
- **Dependência:** `docs/teoria/01_camada_tropical_ternaria_hiperbolica.md`, `EXP-001` (`Hyp-T3-Shift`, Primitiva #1 validada na `run_02`)

---

## 1. Motivação

A `EXP-001 run_02` validou a camada `Hyp-T3-Shift` como **Primitiva #1**: pesos ternários $\widehat W\in\{-1,0,+1\}^{m\times d}$ com escala diádica aprendível por neurônio $2^{k_i}$ e projeção final na Bola de Poincaré. Em $d=32$, `Hyp-T3-Shift` atingiu mAP `0,8864` com `2,88%` dos bits efetivos de `Euc-FP32 d=64` e `MUL=0`. Contudo, a seleção de $c^*$ apenas por mAP empurrou a curvatura para $c\in\{2,4\}$ e inflou a distorção geodésica para `~0,49`.

A `EXP-002` investiga uma nova primitiva: transformar uma única camada `Hyp-T3-Shift` em um **núcleo recorrente compartilhado** iterado $R$ vezes com amortecimento diádico e parada adaptativa por $\Delta$, mantendo **memória idêntica** à de uma camada estática ($R=1$) e **zero multiplicações** (`MUL=0`). A hipótese é que profundidade computacional sem custo de memória, combinada com uma perda balanceada e seleção por escore composto, produza um **atrator contrativo** dentro de $[-\Lambda,\Lambda]^d$ que resolve simultaneamente o colapso de distorção da `EXP-001` e o custo de raciocínio adaptativo.

---

## 2. Camada `Hyp-T3-Loop`

### 2.1 Projeção de entrada

Seja $x\in\mathbb{R}^{32}$ o vetor de entrada estrutural congelado e $\Lambda = 4 = 2^2$ o limite tangente. A projeção de entrada é uma camada `Hyp-T3-Shift` $32\to d$ (operando no espaço tangente, isto é, sem $\log_0^c$/$\exp_0^c$ internos):

$$h_0 = \operatorname{clip}\!\left(\text{HypT3Shift}_{\text{in}}(x),\,-\Lambda,\,+\Lambda\right),$$

onde, para pesos ternários $\widehat W_{\text{in}}\in\{-1,0,+1\}^{d\times 32}$, expoentes inteiros $k_i = \operatorname{clip}(\operatorname{round}(s_i), -12, 4)$ e viés $b_i$:

$$\left[\text{HypT3Shift}_{\text{in}}(x)\right]_i = 2^{k_i}\left(\sum_{j\in S_i^+} x_j - \sum_{j\in S_i^-} x_j\right) + b_i.$$

### 2.2 Núcleo recorrente compartilhado

Uma **única** camada `Hyp-T3-Shift` $d\to d$, denotada $\Phi_{\text{core}}$, é iterada $R$ vezes sem adicionar qualquer peso extra. Para $t=1,\dots,R$:

$$u_t = \Phi_{\text{core}}(h_{t-1}) + h_0,$$

$$h_t = h_{t-1} + 2^{-p}\Big(\operatorname{clip}(u_t,\,-\Lambda,\,+\Lambda) - h_{t-1}\Big), \qquad p\in\{1,2,3\}.$$

Equivalentemente, definindo $\alpha = 2^{-p}$ e $\tilde u_t = \operatorname{clip}(u_t,-\Lambda,\Lambda)$:

$$h_t = (1-\alpha)\,h_{t-1} + \alpha\,\tilde u_t.$$

O passo de amortecimento é implementado por deslocamento de expoente (`ldexp(·,-p)`), executando apenas `SUB`, `SHIFT` e `ADD`; **nenhuma multiplicação é emitida** (`MUL=0` estrito). Na `EXP-002`, usa-se $p=2$ ($\alpha=1/4$).

### 2.3 Projeção final na variedade

$$y = \exp_0^c(h_R) = \frac{\tanh\!\left(\sqrt{c}\,\|h_R\|_2\right)}{\sqrt{c}\,\|h_R\|_2}\,h_R.$$

### 2.4 Proposição 1 (Estabilidade Formal do Atrator)

**Enunciado.** Para todo $t\ge 0$ e todo $x\in\mathbb{R}^{32}$,
$$\|h_t\|_\infty \le \Lambda = 4.$$
Além disso, se $\tilde u_t$ converge para um ponto fixo $\tilde u^\star$ ou se $\|\tilde u_t - \tilde u_{t-1}\|_\infty \to 0$, então a sequência $\{h_t\}$ é de Cauchy e converge, pois o mapa de atualização é uma contração de fator $1-\alpha = 3/4$ em relação à entrada $\tilde u_t$:
$$\|h_t - h_{t-1}\|_\infty = \alpha \|\tilde u_t - h_{t-1}\|_\infty \le \alpha \cdot 2\Lambda.$$

**Prova.** Por indução: $\|h_0\|_\infty \le \Lambda$ por construção. Se $\|h_{t-1}\|_\infty\le \Lambda$, então $\tilde u_t\in[-\Lambda,\Lambda]^d$, logo $\|h_t\|_\infty = \|(1-\alpha)h_{t-1}+\alpha\tilde u_t\|_\infty \le (1-\alpha)\Lambda+\alpha\Lambda=\Lambda$. A convergência segue do fato de $h_t$ ser combinação convexa iterada com memória decrescente $(1-\alpha)^t$: escrevendo $h_t = (1-\alpha)^t h_0 + \alpha\sum_{j=1}^t (1-\alpha)^{t-j}\tilde u_j$, se $\|\tilde u_t-\tilde u^\star\|_\infty\to 0$ então $\|h_t-\tilde u^\star\|_\infty\le (1-\alpha)^t\|h_0-\tilde u^\star\|_\infty + \alpha\sum_{j=1}^t(1-\alpha)^{t-j}\|\tilde u_j-\tilde u^\star\|_\infty \to 0$. $\blacksquare$

**Corolário (proteção contra explosão em extrapolação).** Como $\|h_t\|_\infty\le\Lambda$ para todo $t$, mesmo executando $R_{\text{test}}=32\gg R=8$ iterações, a norma tangente nunca explode; a saturação em $\tanh(\sqrt c\|h\|_2)$ é limitada por $\Lambda\sqrt d$ de forma determinística, sem depender de inicialização.

### 2.5 Critério de Parada Adaptativa por $\Delta$

Na inferência, define-se o delta relativo em norma $L_1$:

$$\delta_t = \frac{\|h_t - h_{t-1}\|_1}{\|h_{t-1}\|_1 + 10^{-6}}.$$

Para um limiar $\varepsilon>0$ e orçamento máximo $R_{\max}$:

$$t^\star = \min\Big(\{t\le R_{\max} : \delta_t < \varepsilon\}\cup\{R_{\max}\}\Big), \qquad y = \exp_0^c(h_{t^\star}).$$

Todas as operações do critério são `abs`, somas/subtrações, uma divisão e comparação — **zero multiplicações**. Amostras já convergidas têm estado congelado ($h_t = h_{t-1}$) e não executam mais o núcleo.

### 2.6 Invariância Zero-Delta

Se a entrada é idêntica ao cache da chamada anterior, $\Delta x = x - x_{\text{cache}} = 0$, o passo retorna imediatamente o estado cacheado com:

$$t^\star = 0, \qquad \text{operações de núcleo} = 0.$$

Essa é a materialização do Fundamento 1 do Cálculo $\Delta\Phi$: quiescência com custo estruturalmente nulo.

### 2.7 Iso-Memória e Auditoria de Operações

Para $d_{\text{in}}=32$ e dimensão oculta $d$:

- Pesos ternários: $N_W = 32d + d^2$ (entrada $32\times d$ + núcleo compartilhado $d\times d$), empacotados a $1{,}67$ bpw.
- Vieses: $2d\cdot 32$ bits.
- Expoentes diádicos: $2d\cdot 5$ bits (5 bits para $k\in[-12,4]$).

$$\text{bits}_{\text{efet}} = 1{,}67(32d+d^2) + 32(2d) + 5(2d).$$

Como o núcleo é **compartilhado** entre todas as iterações, $\text{bits}_{\text{efet}}$ é independente de $R$: `Hyp-T3-Shift-Static` ($R=1$) e `Hyp-T3-Loop-R8` ($R=8$) têm exatamente os mesmos bits efetivos. Para $d=16$: $2466{,}56$ bits $=0{,}3011$ KB; para $d=32$: $5788{,}16$ bits $=0{,}7066$ KB — os mesmos valores da `EXP-001 run_02`.

Auditoria de operações por forward completo (hard inference):

- `MUL` (matriciais + escalares): exatamente $0$.
- Shifts de pesos: $d$ na projeção + $dR$ no núcleo = $d(1+R)$.
- Shifts de amortecimento: $dR$ (um por coordenada e iteração).
- Shifts totais: $d(1+2R)$.
- `ADD/SUB`: somas/ subtrações ternárias + adições de viés + subtração/adição do amortecimento.

---

## 3. Treinamento e Regularização Geométrica

### 3.1 Perda Balanceada

Seja $\mathcal{B}$ um lote de pares do split de treino 80/20 (pares locais com $d_T\le2$ + pares globais). A perda é:

$$\mathcal{L} = \underbrace{\frac{1}{|\mathcal{B}|}\sum_{(u,v)\in\mathcal{B}}\left(\frac{\hat d(u,v)-d_T(u,v)}{\max(d_T(u,v),1)}\right)^2}_{\text{distorção relativa}} + \lambda_{\text{anc}}\,\underbrace{\text{BCE}\big(2(s_{\text{anc}}(u\to v)+1),\,y_{\text{anc}}\big)}_{\text{ancestralidade multi-salto}} + \lambda_{\text{root}}\,\underbrace{R(y_{\text{root}})^2}_{\text{ancoragem da raiz}} + \lambda_{\text{sat}}\,\underbrace{\big[\max(0,\tilde r(y)-0{,}96)\big]^2}_{\text{saturação radial suave}}$$

com $\tilde r(y)=\sqrt{c}\,\|y\|_2$ apenas para modelos hiperbólicos e $y_{\text{anc}}=1$ se $u$ é ancestral próprio de $v$ (0 caso contrário), usando o escore geodésico $s_{\text{anc}}(u\to v)=R(y_v)-R(y_u)-d_c(y_u,y_v)$. Valores: $\lambda_{\text{anc}}=0{,}5$, $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{sat}}=0{,}1$; Adam com $lr=0{,}02$, 300 passos, recozimento cosseno, lotes 2048 distância / 512 ancestralidade. A penalidade radial é **pequena e suave**, ativa somente se $\tilde r>0{,}96$, para preservar o raio sem esmagar os pontos contra a borda (ao contrário do colapso observado com normalização RMS na `EXP-001`).

### 3.2 Seleção de Curvatura por Escore Composto

Para cada `(modelo, árvore, dimensão)` e cada $c$ candidato, agrega-se sobre as 3 seeds e seleciona-se:

$$c^*_{J} = \arg\max_c\, J(c), \qquad J = \text{mAP}_{\text{hard}} - 0{,}5\cdot \text{Distorção}_{\text{val,hard}}.$$

Por transparência, registra-se separadamente $c^*_{\text{mAP}} = \arg\max_c \text{mAP}_{\text{hard}}$ e suas métricas em todo JSON/CSV.

---

## 4. Avaliação de Raciocínio Composicional (LCA)

Para pares held-out $\mathcal{P}_{\text{val}}$ (20%), define-se a profundidade exata do Ancestral Comum Mais Baixo (LCA):

$$\ell_T(u,v) = \frac{\text{depth}(u)+\text{depth}(v)-d_T(u,v)}{2}.$$

A partir das coordenadas finais na bola, calcula-se o produto de Gromov geodésico:

$$g(u,v) = \frac{R(y_u)+R(y_v)-d(y_u,y_v)}{2}.$$

Um único escalar de leitura $\gamma$ é calibrado por mínimos quadrados **apenas nos pares de treino** ($\gamma = \sum g\,\ell_T / \sum \ell_T^2$), e a predição held-out é $\hat\ell(u,v) = g(u,v)/\gamma$. Reporta-se o erro absoluto médio $\text{MAE}_{\text{LCA}} = \frac{1}{|\mathcal{P}_{\text{val}}|}\sum|\hat\ell-\ell_T|$. De forma análoga, reporta-se o MAE da distância exata da árvore com um único fator de escala calibrado no treino.

---

## 5. Dinâmica, Expoente de Lyapunov e Parada

### 5.1 Expoente de Lyapunov Empírico

Dada a trajetória $\{h_t\}_{t=0}^{T}$ com incrementos $\Delta h_t = h_t - h_{t-1}$ e $\|\Delta h_t\|_1$ médio sobre os nós, define-se:

$$\hat\lambda = \frac{1}{T-1}\sum_{t=2}^{T}\ln\!\left(\frac{\|\Delta h_t\|_1+10^{-9}}{\|\Delta h_{t-1}\|_1+10^{-9}}\right), \qquad \rho_t = \frac{\|\Delta h_t\|_1}{\|\Delta h_{t-1}\|_1}.$$

$\hat\lambda<0$ indica contração assintótica (atrator estável). Testa-se a extrapolação de $R=8$ para $R_{\text{test}}=32$: espera-se $\max_t\|h_t\|_\infty\le\Lambda$, queda de mAP $\le0{,}02$ e $\hat\lambda<0$.

### 5.2 Economia por Parada Adaptativa

Para $\varepsilon\in\{0{,}01,0{,}03,0{,}05,0{,}10\}$, mede-se a fração de passos economizados $1-\mathbb{E}[t^\star]/R$, a queda de mAP em relação a $R=8$ sem parada e a correlação de Spearman entre a profundidade do nó na árvore e $t^\star$. Nós mais profundos/ambíguos devem consumir mais passos se a profundidade adaptativa for funcional.

---

## 6. Critérios Falsificáveis

- **Critério A (Profundidade sem RAM extra + Fim da Distorção):** algum `Hyp-T3-Loop` em $d=16$ ($<1{,}5\%$ dos bits de `Euc-FP32 d=64`) ou $d=32$ ($<3\%$), com `MUL=0`, supera `Hyp-T3-Shift-Static` ($R=1$) na mesma dimensão em mAP **e** reduz a distorção de validação em $\ge35\%$ (ou atinge distorção $\le0{,}22$ com mAP $\ge0{,}8654$).
- **Critério B (Estabilidade de Atrator em Extrapolação 4×):** ao extrapolar $R=8\to32$, $\max\|h_{32}\|_\infty\le\Lambda$, queda de mAP $\le0{,}02$ e $\hat\lambda<0$.
- **Critério C (Economia por $\Delta$):** existe $\varepsilon$ tal que a parada antecipada reduz as iterações médias em $\ge30\%$ com perda de mAP $\le0{,}015$, e $\Delta x=0$ executa exatamente $0$ operações de núcleo.
