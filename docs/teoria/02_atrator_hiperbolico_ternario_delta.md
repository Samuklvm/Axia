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

---

## Adendo v2 (`run_02`): Contração Diádica de Banach, Regularização de Ponto Fixo e Portão Epistêmico Anti-Alucinação

- **Versão:** 2.0 (Adendo pré-registrado para a `EXP-002 run_02`)
- **Escopo:** corrige a causa raiz identificada na `run_01` — deriva do estado até o teto $\Lambda=4$ por ausência de contração/equilíbrio e singularidade do denominador de $\delta_t$ na origem — e adiciona um Portão Epistêmico Anti-Alucinação.

### 7. Diagnóstico Formal da `run_01`

Na `run_01`, o mapa de atualização $T_x(h)=h+2^{-p}(\operatorname{clip}(\Phi_{\text{core}}(h)+h_0,-\Lambda,\Lambda)-h)$ com $p=2$ tem constante de Lipschitz
$$\operatorname{Lip}(T_x)\le (1-2^{-p})+2^{-p}L_\Phi=\frac{3+L_\Phi}{4},$$
onde $L_\Phi$ é a constante de Lipschitz do núcleo ternário. Sem uma trava sobre $L_\Phi$, nada garante $\operatorname{Lip}(T_x)<1$; na prática, a trajetória pode manter incrementos não desprezíveis e saturar coordenadas em $\Lambda$. Além disso, o critério de parada
$$\delta_t^{\text{v1}}=\frac{\|h_t-h_{t-1}\|_1}{\|h_{t-1}\|_1+10^{-6}}$$
tem denominador $\to10^{-6}$ quando $h_{t-1}\to0$ (por exemplo, nós próximos à raiz), fazendo $\delta_t$ explodir artificialmente e impedindo a parada antecipada na profundidade 0.

### 8. `Hyp-T3-Banach`: Contração Certificada por `popcount` e Bit-Shift

A formulação `Hyp-T3-Banach` mantém exatamente a arquitetura, os bits efetivos e o custo `MUL=0` da `Hyp-T3-Loop` (`run_01`), alterando apenas a escala diádica do núcleo compartilhado e o amortecimento ($p=1$).

#### 8.1 Projeção de entrada

$$h_0=\operatorname{clip}\!\big(\operatorname{HypT3Shift}_{\text{in}}(x),\,-\Lambda,\,+\Lambda\big),\qquad \Lambda=4.0.$$

#### 8.2 Trava exata de Banach em norma $\ell_\infty$

Seja $\widehat W\in\{-1,0,+1\}^{d\times d}$ a matriz ternária quantizada do núcleo compartilhado. Para cada linha $i\in\{1,\dots,d\}$:

$$n_i=\sum_{j=1}^{d}|\widehat W_{ij}|=\operatorname{popcount}\big(|\widehat W_{i,\cdot}|\big),$$
$$k_i^{\max}=-\Big(\big\lfloor\log_2(\max(n_i,1))\big\rfloor+1\Big),$$
$$k_i^{\text{eff}}=\min\!\big(k_i,\,k_i^{\max}\big),\qquad k_i=\operatorname{clip}\big(\operatorname{round}(s_i),-12,4\big).$$

**Lema 1 (Contração de linha).** Para toda linha $i$,
$$2^{k_i^{\text{eff}}}n_i<1.$$
De fato, se $n_i=0$ o produto é $0$; se $n_i\ge1$, escrevendo $2^{m}\le n_i<2^{m+1}$ com $m=\lfloor\log_2 n_i\rfloor$, temos $k_i^{\max}=-(m+1)$ e $2^{k_i^{\max}}n_i=n_i/2^{m+1}<1$. Como $k_i^{\text{eff}}\le k_i^{\max}$, o produto só pode diminuir.

Definindo o escalonamento efetivo por linha $\alpha_i=2^{k_i^{\text{eff}}}$ e $L_{\max}=\max_i(\alpha_i n_i)<1$, o núcleo satisfaz, para quaisquer $u,v\in\mathbb{R}^d$,
$$\big\|\operatorname{HypT3Shift}_{\text{core}}^{\text{Banach}}(u)-\operatorname{HypT3Shift}_{\text{core}}^{\text{Banach}}(v)\big\|_\infty
=\max_i \alpha_i\Big|\sum_j\widehat W_{ij}(u_j-v_j)\Big|
\le L_{\max}\|u-v\|_\infty<\|u-v\|_\infty.$$
A contagem $n_i$ e o teto $k_i^{\max}$ usam apenas `abs`, somas inteiras e comparações — **zero multiplicações**.

#### 8.3 Fluxo iterativo com amortecimento ágil $p=1$

$$u_t=\operatorname{HypT3Shift}_{\text{core}}^{\text{Banach}}(h_{t-1})+h_0,$$
$$h_t=h_{t-1}+2^{-1}\Big(\operatorname{clip}(u_t,-\Lambda,+\Lambda)-h_{t-1}\Big),\qquad y=\exp_0^c(h_R).$$

**Teorema 1 (Contração de Banach do passo).** Para $x$ fixo (logo $h_0$ fixo), o mapa de passo
$$T_x(h)=\frac{1}{2}h+\frac{1}{2}\operatorname{clip}\!\big(\Phi_{\text{core}}^{\text{Banach}}(h)+h_0,-\Lambda,\Lambda\big)$$
tem constante de Lipschitz
$$\operatorname{Lip}(T_x)\le \rho:=\frac{1+L_{\max}}{2}<1.$$
Como $\operatorname{clip}(\cdot,-\Lambda,\Lambda)$ é $1$-Lipschitz e o núcleo tem Lipschitz $L_{\max}<1$ em $\ell_\infty$, o resultado segue por composição. O domínio $[-\Lambda,\Lambda]^d$ é invariante ($\|T_x(h)\|_\infty\le\Lambda$), logo pelo Teorema do Ponto Fixo de Banach existe um único ponto fixo $h^\star(x)\in[-\Lambda,\Lambda]^d$ e, para todo $t\ge0$,
$$\|h_t-h^\star\|_\infty\le \rho^t\|h_0-h^\star\|_\infty,\qquad
\|h_t-h_{t-1}\|_\infty\le 2\Lambda\,\rho^{t-1}.$$
Em particular, o atrator é exponencialmente estável e a extrapolação para qualquer horizonte $R$ permanece limitada por $\Lambda$, sem explosão de norma.

#### 8.4 Implementação treinável

No treino, $k_i^{\text{eff}}$ é aplicado por `DyadicShiftCapSTE`: o forward usa exatamente $\operatorname{ldexp}(u,k_i^{\text{eff}})$ e o backward aplica STE sobre $s_i$ (e sobre $k_i^{\max}$ tratado como constante derivada de $\widehat W$), preservando fluxo de gradiente não nulo para `log2_scale` mesmo quando a trava está ativa. A inicialização do núcleo é $s_i^{(0)}=-\frac{1}{2}\log_2(d)-1$.

### 9. `Hyp-T3-Eq`: Regularização de Ponto Fixo e Supervisão Multi-Passo

`Hyp-T3-Eq` usa a mesma arquitetura e $p=1$, mas mantém $k_i$ livre (sem trava dura), inicializado em $s_i^{(0)}=-\frac{1}{2}\log_2(d)-1$, e busca o equilíbrio pela função de perda.

#### 9.1 Perda geométrica balanceada

Para um estado $h$ (com $y=\exp_0^c(h)$) e um lote $\mathcal{B}$ de pares de treino, define-se
$$\mathcal{L}_{\text{geom}}(h)=
\underbrace{\frac{1}{|\mathcal{B}|}\sum_{(u,v)\in\mathcal{B}}\Big(\frac{\hat d_y(u,v)-d_T(u,v)}{\max(d_T(u,v),1)}\Big)^2}_{\text{distorção relativa}}
+\lambda_{\text{anc}}\underbrace{\operatorname{BCE}\big(2(s_{\text{anc}}(u\to v)+1),y_{\text{anc}}\big)}_{\text{ancestralidade}}
+\lambda_{\text{root}}\underbrace{R(y_{\text{root}})^2}_{\text{raiz}}
+\lambda_{\text{sat}}\underbrace{\big[\max(0,\tilde r(y)-0{,}94)\big]^2}_{\text{saturação suave}},$$
com $\lambda_{\text{anc}}=0{,}5$, $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{sat}}=0{,}1$ e $\tilde r(y)=\sqrt{c}\,\|y\|_2$. O limiar de saturação passa de $0{,}96$ (`run_01`) para $0{,}94$.

#### 9.2 Supervisão multi-passo e velocidade zero

A perda total combina dois instantes da trajetória ($h_{R/2}$ e $h_R$), a penalidade de velocidade zero no equilíbrio e uma barreira suave na parede do cubo:
$$\mathcal{L}_{\text{total}}=
0{,}35\,\mathcal{L}_{\text{geom}}(h_{R/2})
+0{,}65\,\mathcal{L}_{\text{geom}}(h_R)
+\lambda_{\text{eq}}\frac{1}{d}\|h_R-h_{R-1}\|_1
+\lambda_{\text{wall}}\operatorname{mean}\!\Big[\operatorname{ReLU}\big(|h_R|-3{,}0\big)^2\Big],$$
com $\lambda_{\text{eq}}=0{,}25$ e $\lambda_{\text{wall}}=0{,}1$. O primeiro termo treina a representação intermediária; o segundo treina a representação final; a penalidade de velocidade zero força $\|h_R-h_{R-1}\|_1\to0$ (ponto fixo aprendido); a barreira $\lambda_{\text{wall}}$ desencoraja a saturação na parede $\pm\Lambda=\pm4$ antes do teto. A mesma perda é aplicada ao `Hyp-T3-Banach` para comparação justa.

### 10. Critério de Parada Corrigido (Não-Singularidade na Origem)

Substitui-se o denominador por
$$\delta_t=\frac{\|h_t-h_{t-1}\|_1}{\max\big(\|h_{t-1}\|_1,\,\tau_0\big)},\qquad \tau_0=1{,}0,$$
com limiares $\varepsilon\in\{0{,}01,0{,}03,0{,}05,0{,}10,0{,}15\}$.

**Proposição 2 (Não-singularidade).** Para todo $h_{t-1}\in\mathbb{R}^d$,
$$0\le\delta_t\le\|h_t-h_{t-1}\|_1\le 2\Lambda d,$$
pois o denominador é $\ge\tau_0=1$. Em particular, se $\|h_{t-1}\|_1=10^{-5}$ e $\|h_t-h_{t-1}\|_1\le10^{-4}$, então $\delta_t\le10^{-4}$ (em vez de $\approx10^{1}$ na `run_01`). O cálculo continua `MUL=0`: `abs`, somas, um `max`/clamp com constante, uma divisão e uma comparação. A invariância Zero-Delta ($\Delta x=0\Rightarrow t^\star=0$, `0` operações de núcleo) permanece inalterada.

### 11. Portão Epistêmico Anti-Alucinação

Avalia-se um portão de abstenção seletiva sobre os modelos treinados em $R=8$, comparando modelos ternários com `Euc-FP32-Static d=64` e `Hyp-T3-Shift-Static`.

#### 11.1 Conjuntos de consultas

- **ID (válido):** pares held-out reais do split de validação (amostrados balanceadamente entre pares positivos e negativos de ancestralidade), com rótulo de ancestralidade e LCA verdadeiro.
- **OOD/Alucinação:** três estresses:
  1. `ood_noise`: $\tilde x=x+\sigma\xi$, com $\sigma$ uniforme em $[1{,}5,3{,}0]$ vezes o desvio-padrão global das entradas;
  2. `ood_perm`: permutação aleatória das coordenadas de $x$ (mesma norma, semântica quebrada);
  3. `ood_contradict`: interpolação convexa $x_{\text{mix}}=\lambda x_a+(1-\lambda)x_b$ de nós de ramos opostos (LCA = raiz), formando pares sintéticos contraditórios.

#### 11.2 Escore de incerteza epistêmica

Para cada consulta $(x_a,x_b)$:
1. **Energia residual / convergência (modelos em laço):**
   $$s_{\text{conv}}(x)=\log\!\Big(1+\frac{\delta_R(x)}{0{,}01}\Big)+\frac{t^\star(x)}{R},$$
   com $\delta_R$ corrigido e $t^\star$ obtido com $\varepsilon_{\text{gate}}=0{,}05$; para o par usa-se $\max(s_{\text{conv}}(x_a),s_{\text{conv}}(x_b))$. Valores maiores indicam maior incerteza (resíduo grande e/ou convergência lenta; $t^\star=R$ quando não converge antes de $R$).
2. **Distância mínima a protótipos de treino:** $d_{\min}(x)=\min_{p\in\mathcal{P}_{\text{train}}}d_c(y(x),y_p)$ (ou distância euclidiana no baseline FP32), com $\mathcal{P}_{\text{train}}$ o banco de embeddings dos nós do split de treino; para o par usa-se $\max(d_{\min}(x_a),d_{\min}(x_b))$.
3. **Margem de decisão de ancestralidade (cone hiperbólico):** com $s_{\text{anc}}(a\to b)=R(y_b)-R(y_a)-d_c(y_a,y_b)$ e probabilidade $p_{\text{anc}}(a,b)=\sigma(a_{\text{cal}}\,s_{\text{anc}}+b_{\text{cal}})$ calibrada por regressão logística de Platt **no split de treino** (pares `anc_pos_train`/`anc_neg_train`; sem vazamento no ID held-out), define-se
   $$s_{\text{margem}}(a,b)=4\,p_{\text{anc}}(a,b)\,\big(1-p_{\text{anc}}(a,b)\big)\in[0,1],$$
   máxima na fronteira de decisão $p_{\text{anc}}=0{,}5$ e nula quando a decisão é confiante.

Cada componente é padronizado por mediana e desvio-padrão do conjunto ID (calibração apenas em ID) e o escore final é a média dos componentes disponíveis (três para laços; dois para estáticos, sem $s_{\text{conv}}$). Reporta-se AUROC ID vs. OOD por tipo e combinado (positivo = OOD; escore de incerteza mais alto). O conjunto ID usa amostra balanceada de 256 pares held-out (128 positivos + 128 negativos) e cada estresse OOD usa 64 consultas.

#### 11.3 Curva Risco-Cobertura e latência

Ordenando as consultas ID por incerteza crescente, para cobertura $c\in\{1{,}0;0{,}9;0{,}8;0{,}7\}$ avaliam-se:
$$\text{ErroAnc}(c)=\mathbb{P}\big[\mathbb{1}(p_{\text{anc}}(a,b)>0{,}5)\ne y_{\text{anc}}\mid \text{top-}c\text{ mais certos}\big],\qquad
\text{MAE}_{\text{LCA}}(c)=\mathbb{E}\big[|\hat\ell(u,v)-\ell_T(u,v)|\mid \text{top-}c\big],$$
com $\hat\ell=g(u,v)/\gamma$, $g(u,v)=\tfrac12\big(R(y_u)+R(y_v)-d_c(y_u,y_v)\big)$ e $\gamma=\sum g\,\ell_T/\sum \ell_T^2$ calibrado em todos os pares de treino. A redução de erro em 80% de cobertura é $1-\text{Erro}(0{,}8)/\text{Erro}(1{,}0)$. O portão é avaliado em todos os 48 modelos pós-treino selecionados (24 `Hyp-T3-Banach-R8` + 24 `Hyp-T3-Eq-R8`, $c^*_J$ por árvore/dimensão) e nos baselines estáticos `Euc-FP32-Static d=64` e `Hyp-T3-Shift-Static d=32` retreinados no mesmo código. Em latência, mede-se em CPU de 1 thread o tempo mediano por consulta ($\mu$s/query) para inferência estática, laço completo $R=8$, parada adaptativa ($\varepsilon=0{,}05$) e acerto de cache Zero-Delta ($\Delta x=0$).

#### 11.4 Nota de ajuste de treino dos modelos novos

O protocolo da `run_01` usava `Adam lr=0.02`, mas na `run_02` a inicialização prescrita do núcleo $s_i^{(0)}=-\tfrac12\log_2 d-1$ (e a trava de Banach, que limita $k_i^{\text{eff}}\approx-5$ em $d=32$) coloca o núcleo numa escala efectiva menor, na qual `lr=0.02` estagna em uma bacia de mAP baixo (verificado por varredura de lr no diário de pesquisa). Por isso os 384 modelos novos foram treinados com `Adam lr=0.05` (mesmos 300 passos, recozimento cosseno, lotes 2048/512, $\tau:1{,}0\to0{,}05$), enquanto os baselines foram retreinados com o `lr=0.02` original da `run_01` para reprodutibilidade.

### 12. Critérios Falsificáveis da `run_02`

- **Critério A2 (Precisão Total Iso-Memória):** `Hyp-T3-Eq` ou `Hyp-T3-Banach` em $d=32$ ($<3\%$ dos bits de `Euc-FP32 d=64`, `MUL=0`) atinge mAP $\ge0{,}90$ (superando `Euc-FP32 d=64`) **e** reduz a distorção de `run_01` (`0,3730`) para $\le0{,}22$ (melhor que o estático `0,2469`) com melhoria no MAE de LCA.
- **Critério B2 (Atrator Inquebrável até $16\times$):** em extrapolação $R=8\to32$ **e** $R=8\to128$, 24/24 execuções mantêm $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$ e queda média de mAP $\le0{,}02$.
- **Critério C2 (Economia Real por $\Delta$):** com $\tau_0=1{,}0$, algum $\varepsilon$ atinge economia média $\ge30\%$ com queda de mAP $\le0{,}015$, eliminando o bug da raiz (profundidade 0 convergindo antes de 8 passos), com `0` operações de núcleo em $\Delta x=0$.
- **Critério D (Portão Anti-Alucinação):** AUROC OOD $\ge0{,}85$ e redução de erro $\ge40\%$ em 80% de cobertura seletiva.

---

## Adendo v3 (`run_03`): Não-Linearidade 1-Lipschitz Zero-MUL (`Shift-LeakyReLU`), Equilíbrio Invariante a Escala e Teste OOD Hard

- **Versão:** 3.0 (Adendo pré-registrado para a `EXP-002 run_03`)
- **Escopo:** corrige as duas causas matemáticas do fracasso parcial da `run_02` em A2 e D — (1) **Colapso Afim** do laço sem não-linearidade interna e (2) **Encolhimento Radial** induzido pela penalidade de equilíbrio não normalizada — mantendo iso-memória (`<3%` dos bits de `Euc-FP32 d=64`) e `MUL=0` estrito, e endurece o teste anti-alucinação com dois estresses OOD difíceis.

### 13. Diagnóstico Formal da `run_02`

Na `run_02`, o `Hyp-T3-Banach-R8` ($p=1$) validou B2 e C2, mas falhou em A2 (distorção `0.3595–0.3835` vs. alvo `≤0.22`) e D (erro base de ancestralidade `~0.12`; redução seletiva `26.7–30.9%`). Dois mecanismos explicam o fracasso:

1. **Colapso Afim.** Como $\|h_t\|_\infty \approx 1.55 < \Lambda = 4.0$, o $\operatorname{clip}$ quase nunca dispara e o passo $T_x(h)=\frac12 h+\frac12\operatorname{clip}(\Phi(h)+h_0)$ opera em regime essencialmente linear. Um laço linear compartilhado não consegue dobrar raios geodésicos (aumentar $R(v)-R(u)$ relativo a $d(u,v)$) e a geometria fica presa a uma concha pobre em estrutura radial.
2. **Encolhimento Radial.** A penalidade $\lambda_{\text{eq}}\|h_R-h_{R-1}\|_1$ da `run_02` é homogênea de grau 1 e **não normalizada**: reduzir a escala de $h$ reduz proporcionalmente o numerador, de modo que o otimizador pode "pagar" a penalidade encolhendo o raio $\tilde r$ (observado: $\tilde r$ caiu para `0.42–0.77`, longe da casca ótima `0.92–0.96`), degradando distorção e ancestralidade.

### 14. Não-Linearidade `Shift-LeakyReLU` (1-Lipschitz, `MUL=0`)

Define-se a ativação diádica
$$\sigma_{\text{shift}}(z)=\max\!\big(z,\;2^{-2}z\big),$$
isto é, $\sigma_{\text{shift}}(z)=z$ para $z\ge0$ e $\sigma_{\text{shift}}(z)=\tfrac14 z$ para $z<0$. A implementação usa exatamente **1 comparação** ($z\ge0$) e **1 bit-shift** ($\operatorname{ldexp}(z,-2)$) no ramo negativo: **zero multiplicações**.

**Proposição 3 (Lipschitz exato).** A função $\sigma_{\text{shift}}$ é contínua, linear por partes, com inclinações $1$ (para $z>0$) e $1/4$ (para $z<0$); logo $\operatorname{Lip}(\sigma_{\text{shift}})=1$ (estritamente igual a 1, não apenas $\le1$).

### 15. `Hyp-T3-Banach-NL`: Atrator Não-Linear Certificado

Mantém a mesma arquitetura e memória da `run_02` (`0.3011 KB` em $d=16$, `0.7066 KB` em $d=32$, `MUL=0`):

$$h_0=\operatorname{clip}\!\big(\operatorname{HypT3Shift}_{\text{in}}(x),\;-\Lambda,\;\Lambda\big),$$
$$u_t=\operatorname{HypT3Shift}_{\text{core}}^{\text{Banach}}\!\big(\sigma_{\text{shift}}(h_{t-1})\big)+h_0,$$
$$h_t=h_{t-1}+2^{-1}\!\big(\operatorname{clip}(u_t,-\Lambda,\Lambda)-h_{t-1}\big),\qquad y=\exp_0^c(h_R).$$

**Teorema 2 (Contração preservada).** Para $x$ fixo, $T_x(h)=\tfrac12 h+\tfrac12\operatorname{clip}(\Phi^{\text{Banach}}_{\text{core}}(\sigma_{\text{shift}}(h))+h_0,-\Lambda,\Lambda)$ satisfaz
$$\operatorname{Lip}(T_x)\le \rho:=\frac{1+L_{\max}}{2}<1,$$
pois $\operatorname{Lip}(\sigma_{\text{shift}})=1$, $\operatorname{Lip}(\operatorname{clip})=1$ e $\operatorname{Lip}(\Phi^{\text{Banach}}_{\text{core}})\le L_{\max}<1$ em $\ell_\infty$ (Lema 1). O cubo $[-\Lambda,\Lambda]^d$ segue invariante ($\|T_x(h)\|_\infty\le\Lambda$), logo existe ponto fixo único e $\|h_t-h^\star\|_\infty\le\rho^t\|h_0-h^\star\|_\infty$ para todo $t$, inclusive $R=128$ e além.

### 16. `Hyp-T3-Banach-NL-Rad`: Calibração Radial Diádica (`MUL=0`)

Acrescenta-se um único expoente inteiro global aprendível $k_{\text{out}}\in\{-2,-1,0,1,2\}$ (5 bits de memória adicional; `0.7072 KB` em $d=32$) aplicado à saída:
$$y=\exp_0^c\!\big(2^{k_{\text{out}}}h_{t^*}\big),\qquad 2^{k_{\text{out}}}h=\operatorname{ldexp}(h,k_{\text{out}})$$
(1 shift global por consulta, zero multiplicações). A dinâmica de $h_t$ e o certificado de Banach ficam **inalterados**; o expoente permite que o atrator trabalhe no interior estável ($\|h_t\|_\infty\approx1.5$) enquanto a casca radial final na Bola de Poincaré atinge a região ótima $\tilde r\approx0.92\text{–}0.96$ (ex.: $k_{\text{out}}=0\to\tilde r\approx0.78$; $k_{\text{out}}=1\to\tilde r\approx0.95\text{–}0.97$). No treino usa-se relaxação contínua diferenciável $2^{s_{\text{out}}}h$ com gradiente forte para $s_{\text{out}}$; na inferência dura arredonda-se $k_{\text{out}}=\operatorname{clip}(\operatorname{round}(s_{\text{out}}),-2,2)$ (verificado na auditoria de bits/MUL).

### 17. Perda de Equilíbrio Invariante a Escala e Preservação Radial

Substitui-se a penalidade de velocidade zero por sua forma normalizada com `stopgrad` no denominador:
$$\mathcal{L}_{\text{eq}}=\frac{1}{|\mathcal{N}|}\sum_{n\in\mathcal{N}}\frac{\big\|h_{R,n}-h_{R-1,n}\big\|_1}{\operatorname{stopgrad}\!\big(\|h_{R,n}\|_1\big)+1{,}0},$$
onde $n$ indexa os nós do lote e $\|h_{R,n}\|_1=\sum_j|h_{R,n,j}|$. **Propriedade anti-encolhimento:** como o denominador é `stopgrad`, encolher $h_R$ por um fator $\alpha<1$ reduz o numerador por $\alpha$ mas **não** reduz o denominador; em $\|h_R\|_1\gg1$ a razão é invariante a escala, fechando a "trapaça" de encolhimento radial da `run_02`.

A perda geométrica balanceada em cada instante $h$ (com $y$ decodificado por $2^{k_{\text{out}}}$ no `NL-Rad` e $y=\exp_0^c(h)$ no `NL`) é
$$\mathcal{L}_{\text{geom}}(h)=
\underbrace{\frac{1}{|\mathcal{B}|}\sum_{(u,v)}\Big(\frac{\hat d_y(u,v)-d_T(u,v)}{\max(d_T(u,v),1)}\Big)^2}_{\text{distorção}}
+\lambda_{\text{anc}}\underbrace{\operatorname{BCE}\big(2(s_{\text{anc}}+1),y_{\text{anc}}\big)}_{\text{ancestralidade}}
+\lambda_{\text{root}}R(y_{\text{root}})^2
+\lambda_{\text{rad}}\big[\operatorname{ReLU}(0{,}65-\tilde r)^2+\operatorname{ReLU}(\tilde r-0{,}95)^2\big],$$
com $\tilde r=\sqrt{c}\,r_{\text{med}}=\tfrac{\sqrt{c}}{|\mathcal{N}|}\sum_n\|y_n\|_2$ (média do lote, exatamente a métrica $\tilde r$ da `EXP-001/002`), $\lambda_{\text{anc}}=0{,}5$ (peso explícito à ancestralidade), $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{rad}}=0{,}2$. O hinge incide sobre a **média** $\tilde r$ (não por nó): isso mantém a média na faixa ótima $[0{,}65,0{,}95]$ sem empilhar todos os nós profundos no teto — a distribuição radial individual pode variar suavemente da raiz ($\approx0$) até as folhas ($\tilde r_n\approx0{,}95\text{–}0{,}97$), condição necessária para que o cone hiperbólico $s_{\text{anc}}=R(v)-R(u)-d_c(u,v)$ separe ancestrais. A perda total é
$$\mathcal{L}_{\text{total}}=0{,}35\,\mathcal{L}_{\text{geom}}(h_{R/2})+0{,}65\,\mathcal{L}_{\text{geom}}(h_R)+\lambda_{\text{eq}}\,\mathcal{L}_{\text{eq}},\qquad \lambda_{\text{eq}}=0{,}25,$$
treinada com 300 passos, Adam $lr=0{,}03$, recozimento cosseno, lotes 2048/512, $\tau:1{,}0\to0{,}05$ (mesma grade de árvores/dims/curvaturas/seeds da `run_02`; o menor $lr$ reduz a variância entre seeds). No `NL-Rad`, o expoente radial contínuo $s_{\text{out}}$ é inicializado em $1{,}0$ (casca inicial $\approx2\times$).

#### 17.1 Nota de implementação (trava de Banach e escala do núcleo)

O núcleo ternário é o mesmo `Hyp-T3-Shift` com trava de Banach da `run_02` ($n_i$ não-zeros por linha, $k_i^{\max}=-(\lfloor\log_2\max(n_i,1)\rfloor+1)$, $k_i^{\text{eff}}=\min(k_i,k_i^{\max})$). A quantização ternária segue a regra por escala média absoluta (`quantize_ternary`), de modo que os bits efetivos permanecem idênticos aos da `run_02` (`0.3011 KB` em $d=16$, `0.7066 KB` em $d=32$; `+5 bits` no `NL-Rad`).

### 18. Teste Anti-Alucinação Endurecido (`OOD Hard`)

Além dos três estresses OOD da `run_02` (`ood_noise`, `ood_perm`, `ood_contradict`), avaliam-se dois estresses difíceis:
1. **`ood_near_manifold`:** $\tilde x=x+\sigma\xi$ com $\sigma\in[0{,}25,0{,}50]\times\operatorname{std}(X)$ — perturbação sutil, quase indistinguível em norma euclidiana, que exige do escore epistêmico sensibilidade local.
2. **`ood_cross_tree`:** vetores estruturais $\tilde x$ amostrados de **outra árvore** (topologia estrangeira, mesma distribuição de norma/estatísticas), pareados com consultas sintéticas.

O Portão Epistêmico $\vdash$ segue a calibração da `run_02` (Platt no treino, limiar de cobertura, média de z-scores das componentes):
- margem de cone hiperbólico $4p_{\text{anc}}(1-p_{\text{anc}})$ (com $p_{\text{anc}}=\sigma(a\,s_{\text{anc}}+b)$),
- resíduo relativo de convergência $s_{\text{conv}}=\log(1+\delta_R/0{,}01)+t^\*/R$ (modelos em laço),
- distância hiperbólica mínima ao protótipo de treino $d_{\min}$.
Reporta-se AUROC `OOD Padrão` (os 3 estresses originais), AUROC `OOD Hard` (combinação de `ood_near_manifold` + `ood_cross_tree`) e curva Risco-Cobertura de erro de ancestralidade e MAE de LCA em 100%, 90%, 80% e 70% de cobertura.

### 19. Critérios Falsificáveis da `run_03`

- **Critério A3 (Vitória Geométrica + Ranking Iso-Memória):** em $d=32$ (`<3%` bits, `MUL=0`), `Hyp-T3-Banach-NL` ou `NL-Rad` atinge mAP $\ge0{,}92$ (superando `Static` `0.89` e `Euc-FP32 d=64` `0.87`) **e** reduz a distorção de `0.37` para $\le0{,}22$ (superando `Static` `0.25`) com MAE LCA $<1{,}00$ e erro base de ancestralidade $\le0{,}04$.
- **Critério B3 (Banach 16× Intacto):** `24/24` execuções com $\|h_{128}\|_\infty\le\Lambda$, $\hat\lambda<0$ e queda média de mAP $\le0{,}02$.
- **Critério C3 (Economia $\Delta$):** economia média $\ge30\%$ com queda de mAP $\le0{,}015$, raiz sem bug e `0` ops em zero-delta.
- **Critério D3 (Anti-Alucinação Real):** AUROC $\ge0{,}85$ no **OOD Hard** e redução de erro de ancestralidade $\ge40\%$ em 80% de cobertura seletiva.

Os vereditos honestos serão registrados em `conclusao_run03.md` com os números reais de `resultados/run_03/`.

---

## Adendo v4 (`run_04`): `Shift-Sat` ímpar, `Sparse-CSD-Banach` (K=3/7), Leitura `CSD-2` por Coordenada, Perda Gromov-LCA e `OOD-UltraHard`

### 20. Diagnóstico que motiva a v4

A auditoria da `run_03` isolou seis gargalos: (i) o núcleo Banach denso em $d=32$ tem $n_i\approx21$ pesos ativos por linha e trava $k_i\le-5$, deixando ganho recorrente típico $\sqrt{21}/32\approx0.14$ ($\approx0.16$ com o termo $\frac{L}{1-L}$) e reduzindo o laço a uma perturbação quase linear de $h_0$; (ii) a `Shift-LeakyReLU` esmaga coordenadas negativas em $4\times$, quebrando a simetria dos ortantes da Bola de Poincaré; (iii) o expoente radial global $2^{k_{\text{out}}}$ salta em passos grosseiros de $2\times$; (iv) `lr=0.03` com decaimento imediato e quantização dura precoce produz colapso bimodal de seeds; (v) a amostragem uniforme de pares não alinha o raio/Gromov à profundidade; (vi) o OOD satura em AUROC $1.000$ e o portão de ancestralidade não combina resíduo dos dois nós nem novidade relacional.

### 21. Ativação Ímpar Simétrica 1-Lipschitz Zero-MUL (`Shift-Sat`)

$$\sigma_{\text{sat}}(z)=\operatorname{clip}(z,-1,1)+2^{-2}\big(z-\operatorname{clip}(z,-1,1)\big).$$

- **Paridade estrita:** $\operatorname{clip}(-z,-1,1)=-\operatorname{clip}(z,-1,1)$ e o segundo termo é ímpar; logo $\sigma_{\text{sat}}(-z)=-\sigma_{\text{sat}}(z)$ e todos os $2^d$ ortantes de $\mathbb{B}_c^d$ são preservados (ao contrário da `Shift-LeakyReLU`).
- **1-Lipschitz exata:** para $|z|\le1$, $\sigma_{\text{sat}}(z)=z$ (inclinação 1); para $|z|>1$, $\sigma_{\text{sat}}(z)=\pm(1+\tfrac14(|z|-1))$ (inclinação $\tfrac14$). Logo $\sup|\sigma'_{\text{sat}}|=1$ e $|\sigma_{\text{sat}}(x)-\sigma_{\text{sat}}(y)|\le|x-y|$ para todo $x,y$.
- **Operações:** `clip` (comparações), `sub`, bit-shift $\gg2$, `add`; **`MUL=0`** e implementação por identidade ímpar.

### 22. Núcleo `Sparse-CSD-Banach` ($K\in\{3,7\}$) com Tabela CSD por `popcount`

Na quantização do núcleo recorrente $\widehat W_{\text{core}}\in\{-1,0,+1\}^{d\times d}$:

1. **Máscara Top-$K$ por linha:** mantenha os $K$ pesos de maior magnitude $|W_{ij}|$ e zere o restante com fluxo de gradiente via STE (o gradiente atravessa os pesos mascarados, permitindo troca de suporte durante o treino).
2. **Quantização ternária** $\{-1,0,+1\}$ sobre a matriz mascarada; $n_i=\operatorname{popcount}(\widehat W_i)\in\{0,1,\dots,K\}$.
3. **Escala diádica de 2 termos (`CSD`, 2 bit-shifts + 1 soma/subtração) por tabela determinística:**

| $n_i$ | $\gamma_{\text{banach}}(n_i)$ (CSD) | Valor | $L_i=n_i\gamma$ | Ganho típico $\sqrt{n_i}\gamma$ |
| ---: | --- | ---: | ---: | ---: |
| 0 | $0$ | 0 | 0 | 0 |
| 1 | $2^{0}-2^{-4}$ | $15/16$ | $15/16=0.9375$ | $0.9375$ |
| 2 | $2^{-1}-2^{-5}$ | $15/32$ | $15/16=0.9375$ | $0.6629$ |
| 3 | $2^{-2}+2^{-4}$ | $5/16$ | $15/16=0.9375$ | **$0.5413$** |
| 4 | $2^{-2}-2^{-6}$ | $15/64$ | $15/16=0.9375$ | $0.4688$ |
| 5 | $2^{-3}+2^{-4}$ | $3/16$ | $15/16=0.9375$ | $0.4193$ |
| 6 | $2^{-3}+2^{-5}$ | $5/32$ | $15/16=0.9375$ | $0.3827$ |
| 7 | $2^{-3}$ | $1/8$ | $7/8=0.875$ | $0.3307$ |

4. **Atenuação inteira aprendível por linha:** $m_i\in\{0,1,2,3\}$ (2 bits/linha), com $\gamma_i=2^{-m_i}\gamma_{\text{banach}}(n_i)$; implementa-se apenas subtraindo $m_i$ dos dois expoentes de shift. Como $m_i\ge0$ e $\gamma_{\text{banach}}$ já satisfaz $L_i\le15/16$, todo o núcleo permanece 100% certificado:
$$L_i=n_i\gamma_i\le\frac{15}{16}=0.9375<1,\qquad \rho\le\frac{1+L_{\max}}2\le\frac{31}{32}=0.96875<1.$$
O ganho típico do $K=3$ ($\sqrt3\cdot5/16\approx0.541$) é $\approx7\times$ o do núcleo denso da `run_02/03` ($\approx0.14$), e o número de somas ativas por linha cai $\approx85\%$ ($K=3$) ou $\approx65\%$ ($K=7$).

### 23. Arquitetura v4: `Hyp-T3-SparseBanach{K}-Sat-CSD-R8` e controle `Hyp-T3-Shift-Static-v4`

- **Projeção de entrada não-linear:**
  $$\tilde x_0=\sigma_{\text{sat}}\!\big(\operatorname{HypT3Shift}_{\text{in}}(x)\big),\qquad h_0=\operatorname{clip}(\tilde x_0,-\Lambda,+\Lambda),\qquad \Lambda=4.0.$$
- **Laço contrativo certificado** ($t=1,\dots,R$, $R=8$, $p=1$):
  $$u_t=\operatorname{SparseCSDBanach}_{\text{core}}\!\big(\sigma_{\text{sat}}(h_{t-1})\big)+\tilde x_0+b_{\text{core}},\qquad
  h_t=h_{t-1}+2^{-1}\big(\operatorname{clip}(u_t,-\Lambda,+\Lambda)-h_{t-1}\big).$$
  A contração segue do Teorema de Banach: $\sigma_{\text{sat}}$ é 1-Lipschitz, o núcleo tem $\operatorname{Lip}\le L_{\max}\le15/16$ e o passo $p=1$ tem fator $\frac{1+L_{\max}}2<1$; o `clip` é não-expansivo.
- **Leitura radial fina `CSD-2` por coordenada (7 bits/coord):** com $k_{1,j}\in\{-2,\dots,3\}$, $\delta_{k,j}\in\{1,2,3\}$ e $s_j\in\{-1,0,+1\}$,
  $$\alpha_{\text{csd},j}=2^{k_{1,j}}+s_j\,2^{k_{1,j}-\delta_{k,j}}\quad(\text{2 shifts + 1 add/sub}),\qquad
  y=\exp_0^c\!\big(\alpha_{\text{csd}}\odot h_{t^*}\big),$$
  com $t^*=R$ no treino/avaliação completa e $t^*$ adaptativo na parada. A inferência é sempre dura com `ldexp` + trit de sinal (`MUL=0`); no treino usa-se relaxação contínua $\alpha_{\text{soft}}=2^{k_{1,j}}+s_j2^{k_{1,j}-\delta_{k,j}}$ nos primeiros 200 passos e annealing QAT (`smoothstep` de $\beta=0\to1$ até o passo 400) misturando com o forward duro STE, de modo que a avaliação final coincide com o forward duro treinado. Inicialização estável: $k_{1,j}\leftarrow-2$, $\delta_{k,j}\leftarrow2$, $s_j\leftarrow+1$ (o $k_{\text{in}}$ da projeção é inicializado em $+1$ para manter a saturação do `Shift-Sat` ativa e evitar o colapso afim na região linear $|z|<1$).
- **Auditoria de memória em $d=32$** ($d_{\text{in}}=32$, `W_in` e `W_core` empacotados a $1{,}67$ bpw):
  - pesos: $(32\cdot32+32\cdot32)\times1.67=3420.16$ bits;
  - biases FP32: $(32+32)\times32=2048$ bits;
  - expoentes `k_in` (5 bits/saída): $32\times5=160$ bits;
  - atenuação $m_i$ (2 bits/linha): $32\times2=64$ bits;
  - leitura `CSD-2` (7 bits/coord): $32\times7=224$ bits.
  - **Total:** $5916.16$ bits $=0.7222$ KB $=2.948\%$ de `Euc-FP32 d=64` ($24.5$ KB), estritamente $<3.2\%$ e **`MUL=0`**. Em $d=16$: $2530.56$ bits $=0.3089$ KB.
- **Controle justo `Hyp-T3-Shift-Static-v4`:** baseline estático `Hyp-T3-Shift` em $d=32$ treinado sob exatamente a mesma perda aplicável e o mesmo cronograma/otimizador v4 (sem laço, sem `L_eq`, sem warmup de esparsidade), para separar o ganho da perda v4 do ganho da arquitetura `Sparse-CSD-Banach`.

### 24. Treino cirúrgico anti-bimodalidade e alinhamento Gromov-LCA

- **Otimizador:** 400 passos, `AdamW` com $lr=0.04$, warmup linear de 25 passos, decaimento cosseno suave com piso $lr_{\min}=0.008$, `grad_clip_norm=2.0`.
- **Warmup contínuo da quantização/esparsidade (60 primeiros passos):** interpolação suave (`smoothstep`, $w=3t^2-2t^3$) no espaço de pesos do núcleo: $W(w)=(1-w)W_{\text{cont}}+w(P-N)_{\text{STE}}$, onde $W_{\text{cont}}=W/\overline{|W|}\cdot\sqrt{K/d}$ é a matriz contínua densa normalizada com norma de linha típica $\sqrt K$ (igual aos $K$ pesos ternários $\pm1$), e $(P-N)_{\text{STE}}$ é a máscara Top-$K$ + ternário com STE. A escala CSD de 2 termos é aplicada em todo o caminho; em $w=1$ o núcleo é exatamente `Sparse-CSD-Banach` puro. A avaliação final é sempre 100% dura, `MUL=0`, com $\operatorname{popcount}\le K$.
- **Amostragem estratificada sem vazamento:** `batch_dist_pairs=2048` composto por **30% pares locais** ($d_{\text{tree}}\le2$), **30% pares ancestral-descendente** e **40% pares uniformes**, todos estritamente retirados de `dist_train_pairs` / `anc_pos_train` do split de treino; o lote de ancestralidade (512) usa `anc_pos_train`/`anc_neg_train`. Nenhum par do split de validação participa de perda ou amostragem.
- **Perda geométrica v4:**
  $$\mathcal L_{\text{geom}}(h)=\mathcal L_{\text{dist}}+\lambda_{\text{anc}}\,\mathrm{BCE}_{\text{anc}}+\lambda_{\text{root}}R(y_{\text{root}})^2+\lambda_{\text{rad}}\big[\operatorname{ReLU}(0.65-\tilde r)^2+\operatorname{ReLU}(\tilde r-0.95)^2\big],$$
  com $\mathcal L_{\text{dist}}=\operatorname{mean}_{(u,v)\in\mathcal B}\frac{|\hat d(u,v)-d_T(u,v)|}{\max(d_T(u,v),1)}$ (distorção relativa absoluta, alinhada à métrica oficial; sob a amostragem estratificada 30% local + 30% ancestral, o termo quadrático da `run_03` sobrepondera pares curtos e colapsa a escala radial), $\lambda_{\text{anc}}=1.0$, $\lambda_{\text{root}}=0.1$, $\lambda_{\text{rad}}=0.15$.
- **Alinhamento Radial/Gromov-LCA** ($\lambda_{\text{gromov}}=0.25$), somente treino, com escala positiva aprendível livre $s_g=e^{\log s_g}$ aplicada aos pares e nós do lote de treino:
  $$\mathcal L_{\text{gromov}}=\operatorname{mean}_{(u,v)}\!\left[\left(\frac{g(u,v)/s_g-\operatorname{LCA}_{\text{true}}(u,v)}{1+\operatorname{LCA}_{\text{true}}(u,v)}\right)^2\right]+\operatorname{mean}_{n}\!\left[\left(\frac{r_c(n)/s_g-d_{\text{tree}}(n)}{1+d_{\text{tree}}(n)}\right)^2\right],$$
  onde $g(u,v)=\tfrac12(r_c(u)+r_c(v)-d_c(u,v))$ é o produto de Gromov na origem e $r_c=\operatorname{dist}_c(0,\cdot)$.
- **Perda total:** $\mathcal L_{\text{total}}=0.35\,\mathcal L_{\text{geom}}(h_{R/2})+0.65\,\mathcal L_{\text{geom}}(h_R)+\lambda_{\text{eq}}\mathcal L_{\text{eq}}+\lambda_{\text{gromov}}\mathcal L_{\text{gromov}}(h_R)$, com $\mathcal L_{\text{eq}}$ normalizada e `stopgrad` da `run_03` e $\lambda_{\text{eq}}=0.25$.

### 25. `OOD-UltraHard` e Portão Epistêmico Relacional ($\vdash$)

- **OOD Padrão e OOD Hard** (mantidos idênticos à `run_03` para comparabilidade): `ood_noise`, `ood_perm`, `ood_contradict`; `ood_near_manifold` ($\sigma\in[0.25,0.50]\operatorname{std}(X)$), `ood_cross_tree`.
- **`OOD-UltraHard`** (novos estresses não saturados):
  1. `ood_subtle_noise`: perturbação gaussiana sutil com $\sigma=0.15\operatorname{std}(x)$ perto do manifold;
  2. `ood_chimera_interp`: interpolação convexa $0.5x_a+0.5x_b$ entre nós de **subárvores distintas** (mesmo envelope estatístico, conceitos quiméricos dentro da envoltória convexa);
  3. `ood_cross_tree`: vetores estruturais de outra topologia (reutilizado para compor o agregado UltraHard).
- **Portão Relacional ($\vdash$) para pares $(u,v)$:** o escore de incerteza do par combina, com padronização por mediana/desvio apenas do conjunto ID:
  (i) inverso da margem de decisão do cone/ancestralidade $u_{\text{margem}}=4p(1-p)$, com $p=\sigma(a\,s_{\text{anc}}+b)$ calibrado por Platt no treino;
  (ii) energia residual de convergência do par $\delta_R(u)+\delta_R(v)$ (modelos em laço; ausente em estáticos);
  (iii) novidade relacional $\max(d_{\min}(u),d_{\min}(v))$ aos protótipos do split de treino.
  Reporta-se AUROC `OOD Padrão`, `OOD Hard`, `OOD-UltraHard` (agregado e por tipo, incluindo `ood_chimera_interp`), e curva Risco-Cobertura de erro de ancestralidade e MAE de LCA em 100/90/80/70%, com redução em 80%.

### 26. Grade experimental da `run_04`

- **Novos modelos $R=8$:** `Hyp-T3-SparseBanach3-Sat-CSD-R8` ($K=3$) e `Hyp-T3-SparseBanach7-Sat-CSD-R8` ($K=7$), em 4 árvores $\times$ 2 dims $\{16,32\}$ $\times$ 4 curvaturas $\{0.05,0.1,0.25,0.5\}$ $\times$ 3 seeds $[42,137,2026]$ = **192 treinos**.
- **Controle justo:** `Hyp-T3-Shift-Static-v4` em $d=32$: 4 árvores $\times$ 4 curvaturas $\times$ 3 seeds = **48 treinos**.
- **Pós-treinos em $c^*_J$:** 24 por modelo novo + 12 do controle: extrapolação $4\times$ e $16\times$ ($R=8\to32\to128$), parada adaptativa ($\tau_0=1.0$, $\varepsilon\in\{0.01,0.03,0.05,0.10,0.15\}$) com contagem efetiva de ADDs/SUBs e SHIFTs, zero-delta, OOD Padrão + Hard + UltraHard + risco-cobertura relacional, latência CPU 1 thread.
- **Baselines:** métricas da `run_02`/`run_03` carregadas; representantes `Euc-FP32-Static d=64`, `Hyp-T3-Shift-Static (run_02) d=32`, `Hyp-T3-Banach-R8 (run_02) d=32` e `Hyp-T3-Banach-NL-Rad-R8 (run_03) d=32` retreinados deterministicamente em `bal_b2_L8` seed 42 ($c^*_J$ das respectivas rodadas) para OOD UltraHard, risco-cobertura relacional, latência e ops.

#### 26.1 Nota de implementação (auditoria e estabilidade numérica)

- A auditoria de memória em $d=32$ fecha em exatamente $5916{,}16$ bits $=0{,}7222$ KB $=2{,}948\%$ de `Euc-FP32 d=64` ($<3{,}2\%$); todos os `MUL` de camada são zero na inferência dura, e a `Shift-Sat` é contabilizada como `clip`+`sub`+`ldexp`+`add`.
- O contador de operações distingue por passo: `shifts_projection` ($d$), `shifts_input_sat` ($d$), `shifts_core` ($2dT$, CSD de 2 termos), `shifts_core_sat` ($dT$), `shifts_damping` ($dT$) e `shifts_output_scale` ($2d$, `CSD-2`); ADDs/SUBs fixos (projeção+`Shift-Sat` de entrada+leitura) e por passo (núcleo esparso+`Shift-Sat` do estado+combinação CSD+bias+adição de $\tilde x_0$+diferença+atualização) são auditados separadamente em `fixed_adds`, `per_step_adds`, `adds_subs_R8` e usados na parada adaptativa.
- O controle `Hyp-T3-Shift-Static-v4` usa a mesma $\mathcal L_{\text{geom}}$ (L1), o mesmo $\mathcal L_{\text{gromov}}$, o mesmo otimizador/cronograma e a mesma amostragem estratificada; por ser estático não possui $\mathcal L_{\text{eq}}$, warmup de esparsidade nem annealing de leitura.

### 27. Critérios falsificáveis da `run_04`

- **A4 (Vitória Geométrica + Ranking + Sem Bimodalidade):** em $d=32$ (`<3.2%` bits, `MUL=0`), um `Sparse-CSD-Banach` atinge mAP $\ge0.93$ com $\operatorname{std}(\text{mAP})\le0.06$, distorção $\le0.22$, MAE LCA $<0.95$, erro base de ancestralidade $\le0.05$, e supera ou empata em Pareto o controle justo `Static-v4` na fronteira (mAP, distorção, ancestralidade, ops efetivas).
- **B4 (Banach 16× Inquebrável):** 24/24 execuções por modelo novo com $\|h_{128}\|_\infty\le\Lambda$, $\hat\lambda<0$ e queda média de mAP $\le0.02$.
- **C4 (Economia $\Delta$ + Corte de Operações):** economia média de passos $\ge30\%$ com queda de mAP $\le0.015$, redução massiva de ADDs/SUBs ativos (núcleo esparso $K\in\{3,7\}$), raiz sem bug ($<8$ passos) e `0` ops em zero-delta.
- **D4 (Anti-Alucinação Real + Portão Relacional):** AUROC $\ge0.85$ no `OOD-UltraHard` (incluindo `ood_chimera_interp`) **e** redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva.

Os vereditos honestos serão registrados em `conclusao_run04.md` com os números reais de `resultados/run_04/`.

---

## Adendo v5 (`run_05`): `SparseBanach-IsoCSD` — Fusão Isotrópica Definitiva

### 28. Autópsia da `run_04` e motivação

A `run_04` confirmou B4 (`48/48` em 16×), C4 (economia `68–75%`, corte de núcleo `-86,9%`/`-69,4%` nnz) e D4 (`Sparse7`: redução seletiva `49,8%`; AUROC UltraHard `1,0000`), além de derrubar o erro base de ancestralidade de `12–15%` (`run_02/03`) para `4,4–5,7%` e o MAE LCA de `~1,25` para `0,55–0,56` (batendo `Euc-FP32 d=64` `0,63`). Contudo A4 foi refutado (`Sparse7 d=32`: mAP `0,8882`, `std 0,0739`, distorção `0,3353`; alvos `0,93 / 0,06 / 0,22`) por dois freios de mão:
1. **Achatamento anisotrópico do `CSD-2` por coordenada + init encolhido ($k_1=-2$):** ~26 de 32 coordenadas ficaram presas em $\alpha=0,125$–$0,25$ enquanto 2–4 abriram para `0,75–1,5`, esmagando o espaço 32D em ~4 eixos efetivos; na `run_03` uma escala global isotrópica preservou todas as direções e baixou a distorção para `0,26`.
2. **Desequilíbrio da perda v4 + `weight_decay`:** $\lambda_{\text{anc}}=1,0$, $\lambda_{\text{gromov}}=0,25$ e 60% de pares locais/ancestrais no batch superotimizaram profundidade/LCA em detrimento da distorção global e da separação de irmãos (mAP); `AdamW(weight_decay=0,01)` nos expoentes/escalas empurrou $k_1$ e $W$ para baixo (o controle `Static-v4` caiu de `mAP 0,89/dist 0,25` na `run_02` para `0,75/0,29`).

### 29. Arquitetura v5: `Hyp-T3-SparseBanach{K}-IsoCSD-R8` ($K\in\{5,7\}$)

1. **Núcleo vencedor da `run_04`:** `Sparse-CSD-Banach` com Top-$K$ por linha (STE), tabela CSD determinística de Banach ($L_i\le15/16=0,9375<1$, $\rho\le31/32=0,96875$), $m_i\in\{0,1,2,3\}$ e `Shift-Sat` ímpar 1-Lipschitz. Testam-se $K=5$ (ganho recorrente típico $\sqrt5\cdot3/16\approx0,419$, conectividade intermediária) e $K=7$ ($\sqrt7/8\approx0,331$, vencedor da `run_04`).
2. **Leitura `IsoCSD` Global (100% isotrópica):** uma única escala escalar de 3 termos diádicos aplicada igualmente a todas as coordenadas:
   $$\alpha_{\text{iso}}=2^{k_1}+s_1\,2^{k_1-\delta_1}+s_2\,2^{k_1-\delta_2},\quad k_1\in\{-2,\dots,2\},\ \delta_1\in\{1,2\},\ \delta_2=\delta_1+2,\ s_1,s_2\in\{-1,0,+1\},$$
   $$y=\exp_0^c\!\big(\alpha_{\text{iso}}\,h_{t^*}\big).$$
   Como $\alpha_{\text{iso}}\ge 2^{k_1}(1-\tfrac12-\tfrac18)=\tfrac38\,2^{k_1}>0$, a escala é um escalar positivo: preserva **exatamente** o cosseno de quaisquer dois vetores (distorção angular zero) e todos os $2^d$ ortantes. Custo: **10 bits totais** (codificação conservadora `3+1+3+3`: `3` para $k_1$, `1` para $\delta_1$, `3+3` para $s_1,s_2$), **3 bit-shifts + 2 somas/subtrações por coordenada**, `MUL=0`, resolução mínima $\approx 2^{-4}\approx6,25\%$.
3. **Memória em $d=32$:** pesos $2048\times1,67=3420,16$ + biases $2048$ + $k_{\text{in}}$ $160$ + $m_i$ $64$ + `IsoCSD` $10$ = **5702,16 bits = 0,6961 KB = 2,841%** de `Euc-FP32 d=64` (`<3,0%`, economiza `214` bits vs `CSD-2` da `run_04`). Em $d=16$: `2428,56 bits = 0,2965 KB`.
4. **Inicialização neutra e treino da leitura:** $\alpha_{\text{iso}}$ inicializado em `1.0` ($k_1=0, \delta_1=1, s_1=0, s_2=0$), mantendo a escala contínua nos primeiros 250 passos e annealing QAT suave (`smoothstep`) até o passo 400; a avaliação final é sempre dura e exata (`MUL=0`).

### 30. Perda e otimizador reequilibrados (v5)

- **Passos/otimizador:** 400 passos, `AdamW` com `lr=0,04`, warmup linear 20, cosseno até `lr_min=0,005`, `grad_clip_norm=2,0`, `quant_warmup_steps=50` (interpolação contínua→Top-$K$ STE no espaço de pesos). Zero `weight_decay` em todos os parâmetros de escala, expoentes, biases e leitura; `weight_decay=1e-4` apenas nas matrizes latentes $W$.
- **Amostragem estratificada (estritamente treino, zero vazamento):** `batch_dist_pairs=2048` = **70% uniformes** + **15% locais** ($d_{\text{tree}}\le2$) + **15% ancestrais**; lote de ancestralidade 512 (`anc_pos_train`/`anc_neg_train`).
- **Perda total balanceada:**
  $$\mathcal L_{\text{total}}=0,35\,\mathcal L_{\text{geom}}(h_{R/2})+0,65\,\mathcal L_{\text{geom}}(h_R)+\lambda_{\text{eq}}\mathcal L_{\text{eq}}+\lambda_{\text{gromov}}\mathcal L_{\text{gromov}}(h_R),$$
  $$\mathcal L_{\text{geom}}=\lambda_{\text{dist}}\,\mathcal L_{\text{dist}}+\lambda_{\text{anc}}\,\mathrm{BCE}_{\text{anc}}+\lambda_{\text{root}}R(y_{\text{root}})^2+\lambda_{\text{rad}}\big[\operatorname{ReLU}(0,70-\tilde r)^2+\operatorname{ReLU}(\tilde r-0,96)^2\big],$$
  com $\mathcal L_{\text{dist}}$ = distorção relativa absoluta (L1) sobre o batch, $\lambda_{\text{dist}}=1,5$, $\lambda_{\text{anc}}=0,55$, $\lambda_{\text{gromov}}=0,12$, $\lambda_{\text{root}}=0,1$, $\lambda_{\text{eq}}=0,25$ (`stopgrad`, invariante a escala), $\lambda_{\text{rad}}=0,15$. A supervisão multi-passo em $t=R/2$ e $t=R$ (pesos `0,35/0,65`) mantém $h_8$ como pico de mAP.
- **Controle justo `Hyp-T3-Shift-Static-v5`:** baseline estático `Hyp-T3-Shift` em $d=32$ treinado sob exatamente a mesma perda L1/Gromov, mesmo otimizador/cronograma (grupos de weight decay) e mesma amostragem estratificada (sem laço/`L_eq`/warmup de esparsidade/annealing de leitura).

### 31. Grade experimental e critérios falsificáveis da `run_05`

- **192 treinos novos:** `Hyp-T3-SparseBanach5-IsoCSD-R8` e `Hyp-T3-SparseBanach7-IsoCSD-R8` × 4 árvores × 2 dims $\{16,32\}$ × 4 curvaturas $\{0.05,0.1,0.25,0.5\}$ × 3 seeds `[42,137,2026]`.
- **48 treinos do controle:** `Hyp-T3-Shift-Static-v5` em $d=32$ × 4 árvores × 4 curvaturas × 3 seeds.
- **60 pós-treinos em $c^*_J$ ($J=\text{mAP}-0,5\,\text{Distorção}_{\text{val}}$):** 24 por modelo novo + 12 do controle: extrapolação $R=8\to32\to128$, parada adaptativa ($\tau_0=1,0$, $\varepsilon\in\{0,01,0,03,0,05,0,10,0,15\}$) com ADDs/SUBs efetivos, zero-delta, `OOD Padrão` + `OOD Hard` + `OOD-UltraHard` + risco-cobertura relacional, latência CPU 1 thread.
- **Critérios:**
  - **A5:** um `SparseBanach-IsoCSD` em $d=32$ (`<3,0%` bits, `MUL=0`) atinge simultaneamente mAP $\ge0,93$ com $\operatorname{std}(\text{mAP})\le0,06$, distorção $\le0,22$, MAE LCA $<0,70$, erro base de ancestralidade $\le0,045$ e domina ou supera em Pareto o controle `Static-v5`.
  - **B5:** 24/24 execuções por modelo novo com $\|h_{128}\|_\infty\le\Lambda$, $\hat\lambda<0$ e queda média de mAP $\le0,02$.
  - **C5:** economia média de passos $\ge30\%$ com queda de mAP $\le0,015$, `ADDs/SUBs` adaptativos competitivos com `Static`, raiz sem bug ($<8$ passos) e `0` ops em zero-delta.
  - **D5:** AUROC $\ge0,85$ no `OOD-UltraHard` e redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva.

Os vereditos honestos serão registrados em `conclusao_run05.md` com os números reais de `resultados/run_05/`.

---

## Adendo v6 (`run_06`): `FWHT-16`, Certificado Espectral $\ell_2$, `IsoCSD-16` (4 bits), `CoordFreeze` e Perda com Margem Radial de Ancestralidade

### 32. Autópsia da `run_05` e motivação

A `run_05` confirmou B5 (`48/48` em $16\times$) e validou a leitura isotrópica global (`IsoCSD`, 10 bits): `Sparse7-IsoCSD d=32` atingiu distorção `0,2157 <= 0,22`, MAE LCA `0,627 < 0,70` e `std(mAP)=0,0453 <= 0,06` com `2,841%` dos bits e `MUL=0`. Contudo A5, C5 e D5 foram refutados: (i) mAP `0,9120 < 0,93`; (ii) erro base de ancestralidade `15,40% >> 4,5%` e redução seletiva `12–14% << 45%`; (iii) ADDs/SUBs adaptativos `1665/1754 > Static-v5 1369` e raiz saturada em `8` para $\varepsilon\le0,10$.

A `run_06` ataca esses três pontos com cinco mudanças coordenadas:

1. **Mistura global sem multiplicação (`FWHT-16`):** transformada de Walsh–Hadamard normalizada por blocos de 16, isometria $\ell_2$ exata, `MUL=0`, com permutação fixa de intercalação nos passos pares do laço (mistura global em 2 passos).
2. **Contração certificada em norma espectral $\ell_2$:** trava por expoente inteiro $g_{\text{spec}}$ sobre o núcleo `Sparse-CSD-Banach`, garantindo $\rho_2 < 1$ sem SVD em tempo de inferência (o SVD é usado apenas na auditoria/treino).
3. **Leitura `IsoCSD-16` (4 bits):** tabela fixa de 16 escalas CSD-2 exatas, máx. 2 shifts + 1 add/sub por coordenada, `MUL=0`, escala escalar positiva (isotropia exata), reduzindo o custo do readout frente ao `IsoCSD` de 3 termos/10 bits.
4. **`CoordFreeze`:** congelamento adaptativo por coordenada na inferência ($t\ge2$) para pular linhas do núcleo e economizar ADDs/SUBs.
5. **Perda v6 com margem radial de ancestralidade:** reequilíbrio da perda (mais ancestrais, menos distorção relativa) + termo $\operatorname{ReLU}(m_{\text{rad}}-(r_{\text{hyp}}(\text{filho})-r_{\text{hyp}}(\text{pai})))$, visando recuperar a calibração do cone de ancestralidade sem perder a geometria global.

### 33. `FWHT-16` normalizada e permutação fixa

Para um bloco $z\in\mathbb R^{16}$ (ou cada bloco de 16 coordenadas de $z\in\mathbb R^d$, $d$ múltiplo de 16):
$$(\widehat H_{16} z)_k = \frac{1}{4}\sum_{j=0}^{15}(-1)^{\operatorname{popcount}(j\wedge k)} z_j = 2^{-2}\,H_{16}z,$$
implementada por 4 estágios borboleta ($a+b,\ a-b$) e um bit-shift aritmético `>>2` por bloco ao final. A matriz $H_{16}$ é simétrica, ortogonal e $H_{16}^\top H_{16}=16I$, logo $\widehat H_{16}^\top\widehat H_{16}=I$: **isometria $\ell_2$ exata** com `MUL=0` e custo de $4d$ ADDs/SUBs + $d$ shifts por aplicação (para $d=32$, dois blocos).

**Permutação fixa (`bit-swap`/intercalação):** nos passos pares do laço, antes da transformada, os dois blocos de 16 são intercalados ($z_{\text{inter}}[2i]=z^{(0)}_i,\ z_{\text{inter}}[2i+1]=z^{(1)}_i$) e o resultado é novamente reorganizado em dois blocos de 16; nos passos ímpares aplica-se apenas $\widehat H_{16}$ por bloco. A composição alternada $P\circ(\widehat H_{16}\oplus\widehat H_{16})$ mistura todas as coordenadas em 2 passos com custo zero de endereçamento (permutação fixa de fiação). A transformada preserva exatamente a norma $\ell_2$ de $z=\sigma_{\text{sat}}(h_{t-1})$; portanto a contração do passo depende apenas do núcleo escalado.

### 34. Certificado de Banach espectral $\ell_2$ com $g_{\text{spec}}$

Seja $W_{\text{core}}=P-N$ a matriz ternária Top-$K$ (com $\operatorname{popcount}$ por linha $n_i\le K$), $m_i\in\{0,1,2,3\}$ as atenuações inteiras e $\Gamma=\operatorname{diag}(\gamma_i)$ a escala CSD-2 determinística por linha da `run_04` (com $\gamma_i n_i\le15/16$). Define-se
$$\sigma_{\max,\ell_2}=\big\|\Gamma W_{\text{core}}\big\|_2=\sigma_{\max}\!\big(\Gamma W_{\text{core}}\big),$$
e $g_{\text{spec}}\in\mathbb Z_{\ge0}$ como o menor inteiro tal que
$$2^{-g_{\text{spec}}}\,\sigma_{\max,\ell_2}\le\frac{15}{16}=0{,}9375.$$
O passo do atrator é
$$z=H_{\text{perm}}\big(\sigma_{\text{sat}}(h_{t-1})\big),\qquad u_t=2^{-g_{\text{spec}}}\,\mathrm{Core}(z)+\tilde x_0+b_{\text{core}},$$
$$h_t=h_{t-1}+2^{-1}\big(\operatorname{clip}(u_t,-4,4)-h_{t-1}\big).$$
Como $\sigma_{\text{sat}}$ é 1-Lipschitz (ímpar), $\widehat H$ é isometria $\ell_2$ e $A_{\text{eff}}=2^{-g_{\text{spec}}}\Gamma W_{\text{core}}$ tem norma espectral $\le15/16$, a parte linear do passo tem constante de Lipschitz
$$\rho_2\le\frac12\big(1+2^{-g_{\text{spec}}}\sigma_{\max,\ell_2}\big)\le\frac{31}{32}<1.$$
A não-linearidade de saturação suave fora de $[-1,1]$ ($\sigma_{\text{sat}}(z)=\operatorname{clip}(z,-1,1)+2^{-2}(z-\operatorname{clip}(z,-1,1))$) é 1-Lipschitz e ímpar; logo o operador de passo é estritamente contrativo em $\ell_2$, o ponto fixo é único e a extrapolação $R\to\infty$ permanece limitada por $\Lambda=4$ (na verdade $\|h_t\|_\infty\le4$ por construção do `clip`). Em inferência dura, $2^{-g_{\text{spec}}}$ é um bit-shift de `g_spec` bits à direita (ou nenhum se $g_{\text{spec}}=0$), `MUL=0`. O JSON registra `banach_sigma_max_l2`, `g_spec`, `banach_sigma_scaled_l2` e `banach_rho_l2`.

### 35. Leitura `IsoCSD-16`: tabela CSD-2 exata, 4 bits

A leitura é uma única escala escalar positiva escolhida de uma tabela fixa de 16 valores:
$$\mathcal T_{16}=[0{,}1875,\,0{,}25,\,0{,}3125,\,0{,}375,\,0{,}4375,\,0{,}5,\,0{,}5625,\,0{,}625,\,0{,}75,\,0{,}875,\,1{,}0,\,1{,}125,\,1{,}25,\,1{,}5,\,1{,}75,\,2{,}0].$$
Cada valor é representado exatamente por no máximo 2 termos diádicos com sinais em $\{-1,0,+1\}$:
$$\alpha=2^{e_1}+s_2\,2^{e_2},\qquad e_1\in\{-2,-1,0,1\},\ s_2\in\{-1,0,1\},\ e_2\in\{-4,\dots,-1\},$$
por exemplo $0{,}1875=2^{-2}-2^{-4}$, $0{,}625=2^{-1}+2^{-3}$, $1{,}25=2^{0}+2^{-2}$. A aplicação é
$$y=\exp_0^c\big(\alpha\,h_{t^*}\big),$$
com $\alpha$ codificado em **4 bits** (índice na tabela), **no máximo 2 bit-shifts + 1 add/sub por coordenada** (`MUL=0`), e $\alpha>0$ garante **isotropia exata** (preserva ângulos e cossenos em $\mathbb R^d$). A memória total em $d=32$ ($d_{\text{in}}=32$) é:
- pesos: $2048\times1{,}67=3420{,}16$ bits;
- biases FP32: $64\times32=2048$ bits;
- $k_{\text{in}}$ (5 bits/saída): $160$ bits;
- $m_i$ (2 bits/linha): $64$ bits;
- `IsoCSD-16`: $4$ bits;
- **total:** $5696{,}16$ bits $=0{,}6953$ KB $=2{,}838\%$ de `Euc-FP32 d=64` ($24{,}5$ KB), `MUL=0` (economiza $6$ bits vs `run_05` e $220$ bits vs `run_04`).

**Parâmetro contínuo e projeção STE:** durante o treino mantém-se um escalar positivo $\alpha_{\text{soft}}>0$ (init `1.0`, `weight_decay=0`, guarda de positividade $\alpha_{\text{soft}}\in[0{,}05,2{,}5]$), usado como $\alpha_{\text{soft}}h$ nos primeiros 250 passos; a partir do passo 250 a projeção STE substitui o forward por $\alpha_{k^*}+\operatorname{stopgrad}(\alpha_{\text{soft}}-\alpha_{k^*})$, onde $k^*=\arg\min_k|\alpha_{\text{soft}}-\mathcal T_{16}[k]|$ (valor mais próximo), preservando o gradiente para $\alpha_{\text{soft}}$. A avaliação final usa sempre $\alpha_{k^*}$ duro.

### 36. `CoordFreeze` e Zero-Delta

Na inferência adaptativa ($\tau_0=1{,}0$, $\delta_t=\|h_t-h_{t-1}\|_1/\max(\|h_{t-1}\|_1,\tau_0)$), para $t\ge2$ congela-se a coordenada $i$ quando
$$|h_{t-1,i}-h_{t-2,i}|<\eta,\qquad \eta\in\{0{,}01;0{,}03;0{,}05\}.$$
Coordenadas congeladas mantêm $h_{t,i}=h_{t-1,i}$ e sua linha $i$ do núcleo é pulada, economizando os ADDs/SUBs dessa linha (reporta-se separadamente a fração de coordenadas congeladas por passo e no estado final, a redução de linhas efetivamente computadas e a queda de mAP frente a $R=8$). O congelamento é uma heurística de economia (não altera o certificado de contração, pois substitui a atualização por identidade, também 1-Lipschitz); a aproximação é medida explicitamente pela queda de mAP e distorção.

**Zero-Delta:** para consultas com $\Delta x=0$ (mesma entrada do cache), o runtime devolve $(y,h)$ do cache com `0` passos e `0` operações de núcleo; a igualdade bit-a-bit de `y` e o determinismo são auditados em 36/36 execuções (ou 48/48 quando aplicável).

### 37. Perda v6, grade experimental e critérios falsificáveis

- **Perda geométrica v6:**
$$\mathcal L_{\text{geom}}(y)=\lambda_{\text{dist}}\,\mathcal L_{\text{dist}}+\lambda_{\text{anc}}\,\mathrm{BCE}_{\text{anc}}+\lambda_{\text{rad\_anc}}\,\operatorname{mean}_{(u,v)\in\mathcal A^+}\operatorname{ReLU}\!\big(m_{\text{rad}}-(r_{\text{hyp}}(y_v)-r_{\text{hyp}}(y_u))\big)+\lambda_{\text{root}}R(y_{\text{root}})^2+\lambda_{\text{rad}}\big[\operatorname{ReLU}(0{,}70-\tilde r)^2+\operatorname{ReLU}(\tilde r-0{,}96)^2\big],$$
com $\lambda_{\text{dist}}=1{,}15$, $\lambda_{\text{anc}}=0{,}90$, $\lambda_{\text{rad\_anc}}=0{,}25$, $m_{\text{rad}}=0{,}10$ (valor operacional adotado nesta rodada — não especificado no protocolo original — em unidades do raio hiperbólico $r_{\text{hyp}}(y)=\frac{2}{\sqrt c}\operatorname{artanh}(\sqrt c\|y\|_2)$), $\lambda_{\text{gromov}}=0{,}15$, $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{eq}}=0{,}25$, $\lambda_{\text{rad}}=0{,}15$.
- **Perda total:** $\mathcal L=0{,}35\,\mathcal L_{\text{geom}}(h_{R/2})+0{,}65\,\mathcal L_{\text{geom}}(h_R)+\lambda_{\text{eq}}\mathcal L_{\text{eq}}+\lambda_{\text{gromov}}\mathcal L_{\text{gromov}}(h_R)$.
- **Amostragem:** batch 2048 = 60% uniformes + 20% locais ($d_T\le2$) + 20% ancestrais (pares de `anc_pos_train`), estritamente treino; lote de ancestralidade 512 (`anc_pos_train`/`anc_neg_train`).
- **Otimizador:** 400 passos, `AdamW lr=0,04`, warmup 20, cosseno até `lr_min=0,005`, `grad_clip=2,0`, `quant_warmup=50`; `weight_decay=1e-4` apenas nas matrizes $W$ e `0` em escalas/expoentes/bias/leitura (incluindo $\alpha_{\text{soft}}$).
- **Grade:** 2 modelos novos × 4 árvores × 1 dim ($d=32$) × 4 curvaturas × 3 seeds = 96 treinos + 48 do controle `Hyp-T3-Shift-Static-v6` = **144 treinos**; **36 pós-treinos** em $c^*_J$ com extrapolação $8\to32\to128$, parada adaptativa + `CoordFreeze`, Zero-Delta, OOD Padrão/Hard/UltraHard + risco-cobertura e latência.
- **Critérios (Portão 1 — 4/4):**
  - **A6:** modelo novo em $d=32$ (`<3,0%` bits, `MUL=0`) com mAP $\ge0{,}92$ (std $\le0{,}06$), distorção $\le0{,}22$, MAE LCA $\le0{,}65$ e erro base de ancestralidade $\le0{,}05$.
  - **B6:** 24/24 por modelo novo em $R=8\to32$ e $R=8\to128$ com $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$ e queda média de mAP $\le0{,}02$.
  - **C6:** economia média $\ge30\%$ com queda de mAP $\le0{,}015$, raiz $<8$ passos, `0` ops em zero-delta e ADDs/SUBs adaptativos (com ou sem `CoordFreeze`) competitivos com `Static-v6`.
  - **D6:** AUROC `OOD-UltraHard` $\ge0{,}85$ e redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva.

Os vereditos honestos serão registrados em `conclusao_run06.md` com os números reais de `resultados/run_06/`.

---

## Adendo v7 (`run_07`): Teorema da Invariância Temporal do Atrator, `IsoCSD-16` Calibrado e `CoordFreeze` no Ponto Fixo Real

### 38. Autópsia da `run_06`: o ciclo limite de período 2

A `run_06` propôs `FWHT-16` por blocos de 16 com permutação fixa de intercalação aplicada apenas nos passos **pares** do laço. Como a permutação $P$ não comuta com a transformada em bloco $\widehat H_{16}\oplus\widehat H_{16}$ e a composição resultante não é idempotente, o operador de passo passou a depender da paridade de $t$:
$$z_t = \begin{cases}(\widehat H_{16}\oplus\widehat H_{16})\,\sigma_{\text{sat}}(h_{t-1}), & t\ \text{ímpar},\\ P\,(\widehat H_{16}\oplus\widehat H_{16})\,\sigma_{\text{sat}}(h_{t-1}), & t\ \text{par}.\end{cases}$$
Na prática, isso transformou o atrator em um **ciclo limite de período 2**: $\|\Delta h_t\|_1$ estagnou em `~1.0` até $t=128$ (em vez de decair para `10^{-8}` como na `run_05`), como registrado no `grafico_02` da `run_06`. A perda de equilíbrio $\lambda_{\text{eq}}\|\Delta h_R\|_1$, que pressupõe um ponto fixo estacionário, reagiu esmagando `alpha` para `0.1875–0.25` e comprimindo o raio ($\tilde r\approx0.49$–$0.52$), com `dist=0.45–0.46` e `mAP=0.85–0.86`; além disso, a `FWHT-16` aumentou a norma espectral do núcleo de modo a forçar `g_spec=1` (corte de 50% do núcleo) em 56/96 treinos e somou `+1.024` ADDs/SUBs em $R=8$ (`4828/5340` vs. `4004/4521`).

O que a `run_06` confirmou e deve ser preservado: `IsoCSD-16` (4 bits, `0.6953 KB = 2.838%`, `MUL=0`), `CoordFreeze` (congelou até `31%` das coordenadas sem perda relevante de mAP), `OOD-UltraHard=1.0000`, o certificado de Banach $\ell_2$ (`96/96`, B6) e a **margem radial de ancestralidade** (`lambda_rad_anc`), que levou o controle `Static-v6` a erro base de ancestralidade `2,99%` e redução seletiva `76,46%`.

### 39. Teorema da Invariância Temporal do Atrator

**Definição.** Um operador de passo é *autônomo no tempo* se $h_t = F(h_{t-1})$ com um único mapa $F$ independente de $t$. É *não autônomo* se $h_t = F_t(h_{t-1})$ com $F_t$ variando com $t$ (por exemplo, periodicamente: $F_{t+2}=F_t$ com $F_{\text{par}}\ne F_{\text{ímpar}}$).

**Teorema (Invariância Temporal).** Seja $F$ um mapa $\rho$-contrativo em um espaço métrico completo $(X,d)$ ($\rho<1$). Então:
1. $F$ tem um único ponto fixo $h^*$ e, para toda órbita $h_t=F(h_{t-1})$,
   $$\|h_t-h^*\|\le\rho^t\|h_0-h^*\|,\qquad \|\Delta h_t\|=\|h_t-h_{t-1}\|\le\rho^{t-1}\|\Delta h_1\|\to0.$$
2. A parada $\Delta$ baseada em $\|\Delta h_t\|<\varepsilon$ e a perda de equilíbrio $\mathcal L_{\text{eq}}(h_R,h_{R-1})$ são monótonas e convergem para zero, independentemente de $R$.
3. Em contraste, se $F_{\text{par}}\ne F_{\text{ímpar}}$ são ambos $\rho$-contrativos, a órbita de período 2 satisfaz $h_{2k}=G^k(h_0)$ com $G=F_{\text{ímpar}}\circ F_{\text{par}}$; o ponto fixo do sistema aumentado $(h_t,t\bmod2)$ é o par $(h_{\text{par}}^*,h_{\text{ímpar}}^*)$ com $h_{\text{ímpar}}^*=F_{\text{par}}(h_{\text{par}}^*)$, $h_{\text{par}}^*=F_{\text{ímpar}}(h_{\text{ímpar}}^*)$. Se $h_{\text{par}}^*\ne h_{\text{ímpar}}^*$, então $\|\Delta h_t\|$ não converge para zero: $\|\Delta h_{2k}\|\to\|h_{\text{par}}^*-h_{\text{ímpar}}^*\|>0$ e $\|\Delta h_{2k+1}\|\to\|h_{\text{ímpar}}^*-h_{\text{par}}^*\|>0$. O limite é um **ciclo limite de período 2**.

**Prova.** (1) e (2) são o Teorema do Ponto Fixo de Banach e a desigualdade telescópica $\|h_t-h_{t-1}\|\le\rho^{t-1}\|h_1-h_0\|$. (3) O operador composto $G$ é $\rho^2$-contrativo e tem ponto fixo único $h_{\text{par}}^*$; definindo $h_{\text{ímpar}}^*=F_{\text{par}}(h_{\text{par}}^*)$, a órbita alterna entre os dois. Se coincidissem, teriam de ser o único ponto fixo de ambos, contrariando $F_{\text{par}}\ne F_{\text{ímpar}}$ em geral. $\square$

**Corolário (proibição de operadores alternados em laço com parada $\Delta$).** Um atrator Axia com parada $\Delta$ e perda de equilíbrio $\mathcal L_{\text{eq}}$ **não pode** usar operadores que dependam da paridade de $t$ (como a permutação alternada da `FWHT-16` da `run_06`), sob pena de violar a convergência a ponto fixo e induzir o colapso da escala radial. Qualquer mistura linear ortogonal deve ser absorvida em um único operador autônomo $H_{\text{perm}}=(\widehat H_{16}\oplus\widehat H_{16})$ ou aplicada de forma idempotente/comutante.

**Decisão para a `run_07`:** remover completamente a `FWHT-16` e o `g_spec`, retornando ao motor autônomo em $\ell_\infty$ da `run_05`, onde $h_t=F(h_{t-1})$ é estritamente invariante no tempo e a contração é certificada por `popcount + CSD` ($L_i\le15/16<1$, $\rho\le31/32$), com decaimento real até $\|\Delta h_{128}\|_1<10^{-6}$ (fim definitivo do ciclo de período 2) e `~1.024` somas a menos em $R=8$.

### 40. `IsoCSD-16` v7 calibrado (4 bits, `MUL=0`)

Tabela fixa de 16 escalas com passo fino na faixa ótima `[0.25, 0.625]`:
$$\mathcal T_{16}^{v7}=[0.25,\,0.28125,\,0.3125,\,0.34375,\,0.375,\,0.40625,\,0.4375,\,0.5,\,0.5625,\,0.625,\,0.75,\,0.875,\,1.0,\,1.125,\,1.25,\,1.5].$$
Todos os valores são representáveis exatamente em CSD-2/3 (`MUL=0`): 3/16 exigem 1 termo, 11/16 exigem 2 termos e 2/16 (`0.34375`, `0.40625`) exigem 3 termos; pior caso **3 bit-shifts + 2 add/sub por coordenada**, 4 bits totais (índice na tabela), leitura escalar positiva (isotropia exata). O parâmetro contínuo positivo $\alpha_{\text{soft}}>0$ é inicializado em `0.50` (`wd=0`), parametrizado suavemente como escala CSD-3 positiva $2^{k_1}+s_1 2^{k_1-d_1}+s_2 2^{k_1-d_1-2}$ com guarda $[0.05,1.6]$ e projeção STE para o valor mais próximo de $\mathcal T_{16}^{v7}$ após o passo 250; a avaliação final é sempre dura. A memória total em $d=32$ permanece $5696{,}16$ bits $=0{,}6953$ KB $=2{,}838\%$ de `Euc-FP32 d=64`, `MUL=0`.

### 41. `CoordFreeze` no ponto fixo real e Zero-Delta

Sem o ciclo de período 2, as coordenadas de $h_t$ convergem monotonicamente; na inferência adaptativa ($\tau_0=1{,}0$, $\delta_t=\|h_t-h_{t-1}\|_1/\max(\|h_{t-1}\|_1,\tau_0)$), para $t\ge2$ congela-se a coordenada $i$ quando $|h_{t-1,i}-h_{t-2,i}|<\eta$, $\eta\in\{0{,}01;0{,}03;0{,}05\}$, mantendo $h_{t,i}=h_{t-1,i}$ e pulando a linha $i$ do núcleo. Reportam-se a fração congelada final, a fração por passo, as linhas efetivamente computadas, os ADDs/SUBs efetivos estimados e a queda de mAP frente a $R=8$. Zero-Delta devolve $(y,h)$ do cache com `0` passos e `0` operações de núcleo quando $\Delta x=0$.

### 42. Perda v7 e otimizador

- **Otimizador:** 400 passos, `AdamW lr=0,04`, warmup 20, cosseno até `lr_min=0,005`, `grad_clip=2.0`, `quant_warmup=50`, `readout_quant_start=250`; `weight_decay=1e-4` apenas nas matrizes $W$ e `0` em escalas/expoentes/bias/leitura.
- **Batch:** 2048 = **65% uniformes + 15% locais ($d_T\le2$) + 20% ancestrais**, estritamente treino; lote de ancestralidade 512; lote de arestas pai-filho diretas 256 para a margem radial.
- **Perda geométrica v7:**
$$\mathcal L_{\text{geom}}(y)=\lambda_{\text{dist}}\mathcal L_{\text{dist}}+\lambda_{\text{anc}}\mathrm{BCE}_{\text{anc}}+\lambda_{\text{rad\_anc}}\operatorname{mean}_{(p,c)\in\mathcal E_{\text{train}}}\operatorname{ReLU}\!\big(m_{\text{rad}}-(r_{\text{hyp}}(y_c)-r_{\text{hyp}}(y_p))\big)+\lambda_{\text{root}}R(y_{\text{root}})^2+\lambda_{\text{rad}}\big[\operatorname{ReLU}(0{,}72-\tilde r)^2+\operatorname{ReLU}(\tilde r-0{,}96)^2\big],$$
com $\lambda_{\text{dist}}=1{,}35$, $\lambda_{\text{anc}}=0{,}85$, $\lambda_{\text{rad\_anc}}=0{,}25$, $m_{\text{rad}}=0{,}12$, $\lambda_{\text{gromov}}=0{,}12$, $\lambda_{\text{root}}=0{,}1$, $\lambda_{\text{eq}}=0{,}25$ (`stopgrad`), $\lambda_{\text{rad}}=0{,}15$; multi-passo `0,35` ($R/2$) + `0,65` ($R$). $\mathcal E_{\text{train}}$ restringe a margem radial às arestas diretas pai-filho presentes no split de treino.
- **Controle justo:** `Hyp-T3-Shift-Static-v7` em $d=32$ sob a mesma perda/cronograma/amostragem aplicável (sem laço/`L_eq`/warmup de esparsidade/projeção de leitura).

### 43. Grade experimental e critérios falsificáveis da `run_07`

- **Grade:** `Hyp-T3-SparseBanach5-Iso16-R8`, `Hyp-T3-SparseBanach7-Iso16-R8` e `Hyp-T3-Shift-Static-v7` × 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 1 dim ($d=32$) × 4 curvaturas (`0.05, 0.1, 0.25, 0.5`) × 3 seeds `[42,137,2026]` = **144 treinos** + **36 pós-treinos** em $c^*_J$ (extrapolação `16×` $R=8\to128$, parada $\Delta$ + `CoordFreeze`, Zero-Delta, `OOD-UltraHard` + risco-cobertura relacional, latência CPU 1 thread).
- **Critérios (Portão 1 — 4/4):**
  - **A7:** modelo novo $d=32$ (`<3%` bits, `MUL=0`) com mAP $\ge0{,}91$ (std $\le0{,}06$), distorção $\le0{,}23$, MAE LCA $\le0{,}65$ e erro base de ancestralidade $\le0{,}05$.
  - **B7:** 12/12 por modelo novo (24/24 total) em $R=8\to32$ e $R=8\to128$ com $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$, queda média de mAP $\le0{,}02$ e $\|\Delta h_{128}\|_1<10^{-6}$.
  - **C7:** economia média $\ge30\%$ com queda de mAP $\le0{,}015$, raiz $<8$ passos, `0` ops em zero-delta e ADDs/SUBs adaptativos + `CoordFreeze` competitivos ou menores que `Static-v7`.
  - **D7:** AUROC `OOD-UltraHard` $\ge0{,}85$ e redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva.

Os vereditos honestos serão registrados em `conclusao_run07.md` com os números reais de `resultados/run_07/`.

---

## Adendo v8 (`run_08`): `DualSparse`, `IsoCSD-16` v8 Unimodular, Amortecimento Diádico `p_i` e `tau0=4.0`

### 44. Autópsia da `run_07`: três gargalos entre B7 e o Portão 1

A `run_07` fechou **B7 (24/24)** e confirmou o Teorema da Invariância Temporal, mas refutou **A7, C7 e D7**. O diagnóstico isolou três causas operacionais:

1. **Colapso de `alpha` abaixo do piso da tabela:** a parametrização CSD-3 positiva com guarda `[0.05, 1.6]` deixou `alpha_soft` cair para `0.08–0.11` em vários selecionados; a projeção STE para $\mathcal T_{16}^{v7}$ (mínimo `0.25`) produzia então um choque de até ~3× entre o treino suave e a leitura dura, comprimindo o raio ($\tilde r\approx0.66$–$0.69$), elevando a distorção (`0.42–0.47`) e o MAE de LCA (`0.745–0.797`).
2. **Raiz travada em `root_max = 8`:** com $\tau_0=1{,}0$, o denominador $\max(\|h_{t-1}\|_1,\tau_0)$ da parada $\Delta$ ficava dominado por $\|h\|_1$ nas folhas (`~40–60` em norma $\ell_1$), mantendo $\delta_t$ acima de qualquer $\varepsilon\in\{0.01,\dots,0.15\}$ na raiz até o teto de 8 passos; nenhum $\varepsilon$ era elegível em C7.
3. **ADDs/SUBs adaptativos acima do controle estático:** a projeção de entrada densa (`W_in` ternária com ~624 não-zeros em `d=32`) somava ~`624` ADDs/SUBs fixos por consulta, de modo que mesmo a economia adaptativa deixava `1632/1814` ADDs/SUBs efetivos contra `~1354` do `Static-v7`.

Correções de implementação registradas nesta rodada: (i) o STE de `p_i` usa valor forward `p_hard` e gradiente via `p_soft` — `p_used = p_soft + stopgrad(p_hard - p_soft)`; (ii) o critério C8 lê a referência do controle diretamente de `pos_treino.agregado_por_modelo[STATIC]["ops_agregado"]["adds_subs_R8_mean"]`; (iii) o kernel Q16.16 v7 (`run_02`) é preservado em `kernel_axia_q16_v7_legacy.c` para reprodutibilidade bit-a-bit do build anterior.

### 45. `IsoCSD-16` v8 unimodular (4 bits, `MUL=0`)

A nova tabela cobre `[0.25, 1.5]` com 16 escalas e **gap máximo `0.125`**:
$$\mathcal T_{16}^{v8}=[0.25,\,0.3125,\,0.34375,\,0.375,\,0.40625,\,0.4375,\,0.5,\,0.5625,\,0.625,\,0.75,\,0.875,\,1.0,\,1.125,\,1.25,\,1.375,\,1.5].$$
Todas as 16 escalas são representáveis exatamente em CSD-2/3 (1 a 3 termos; pior caso 3 bit-shifts + 2 add/sub por coordenada, `MUL=0`) e a leitura continua estritamente isotrópica. O escalar único é parametrizado por
$$\alpha_{\text{soft}}(u)=0.25+1.25\,\sigma(u)\in(0.25,\,1.5),\qquad \alpha_{\text{soft}}(u_0)=0.50\ \ (u_0=\log\tfrac{0.2}{0.8}),$$
com `wd=0`, e a partir do passo **80** a leitura entra em modo quantizado por STE:
$$\alpha_{\text{STE}}=\alpha_{\text{soft}}(u)+\operatorname{stopgrad}\!\big(\alpha_{k^*}-\alpha_{\text{soft}}(u)\big),\qquad k^*=\arg\min_k|\alpha_{\text{soft}}(u)-\mathcal T_{16}^{v8}[k]|.$$
Como o maior gap da tabela é $0.125$, vale por construção
$$|\alpha_{k^*}-\alpha_{\text{soft}}(u)|\le \frac{0.125}{2}=0.0625,$$
eliminando o choque de projeção que existia na `run_07`. A memória em $d=32$ ($d_{\text{in}}=32$) passa a ser:
- pesos empacotados: $2048\times1.67=3420.16$ bits;
- biases FP32: $64\times32=2048$ bits;
- $k_{\text{in}}$ (5 bits/saída): $160$ bits;
- $m_i$ (2 bits/linha): $64$ bits;
- `IsoCSD-16` v8: $4$ bits;
- $\{p_i\}$ (1 bit/coordenada): $32$ bits;
- **total:** $5728.16$ bits $=0.69923828125$ KB $=2.854\%$ de `Euc-FP32 d=64` ($24.5$ KB), ainda `<3%`, `MUL=0`.

### 46. `DualSparse` e amortecimento diádico por coordenada `p_i`

**Projeção de entrada esparsa (`W_in`):** mantém-se o bit-shift diádico por linha $k_i\in\mathbb Z$ e o `Shift-Sat`, mas a matriz ternária é agora **Top-$K_{\text{in}}$ exata por linha** via STE (`K_in=10` em `SB5-Dual10`; `K_in=12` em `SB5-Dual12` e `SB7-Dual12`), de modo que cada linha tem exatamente $K_{\text{in}}$ entradas $\pm1$ e o núcleo mantém `W_core` Top-$K_{\text{core}}$ (`K_core=5/7`). A contagem auditada cai para:
- `fixed_adds` $=(K_{\text{in}}\cdot32+32)+64+2\cdot32=480$ (`K_in=10`) ou $544$ (`K_in=12`);
- `per_step_adds` $=(K_{\text{core}}\cdot32)+7\cdot32=384$ (`K_core=5`) ou $448$ (`K_core=7`);
- `adds_subs_R8` $=3552$ (`5/Dual10`), $3616$ (`5/Dual12`) e $4128$ (`7/Dual12`) — contra `3914/4407` da `run_07` e `1311` do controle `Static-v8` (referência de C8).

**Amortecimento diádico por coordenada:** cada passo do atrator autônomo usa
$$p_i\in\{1,2\},\qquad h_{t,i}=h_{t-1,i}+2^{-p_i}\big(\operatorname{clip}(\phi_i(z_{t-1})+\tilde x_i,-4,4)-h_{t-1,i}\big),$$
onde $\phi_i$ é a linha CSD esparsa do núcleo e $z=\sigma_{\text{sat}}(h)$. O parâmetro contínuo $p_{\text{soft},i}=1+\sigma(p_{\text{logits},i})$ é inicializado em `p_logits=-0.5` (logo $p_{\text{soft}}\approx1.378$, $p_{\text{hard}}=1$), com decisão dura $p_{\text{hard},i}=2$ se $p_{\text{soft},i}\ge1.5$ e $1$ caso contrário; o STE usa valor forward $p_{\text{hard}}$ e gradiente via $p_{\text{soft}}$:
$$p_{\text{used}}=p_{\text{soft}}+\operatorname{stopgrad}(p_{\text{hard}}-p_{\text{soft}}).$$
A aplicação usa `ldexp(diff,-p_i)` (treino) ou shift aritmético `>>p_i` (Q16.16), `MUL=0`, custo de armazenamento de $d=32$ bits (1 bit/coordenada). Como $2^{-p_i}\le\frac12$, o passo permanece uma combinação convexa estrita com o `clip`; se $L_i\le15/16$ é a constante de Lipschitz esparsa da linha $i$, o fator de contração por coordenada é $\le1-2^{-p_i}(1-L_i)\le1-2^{-2}(1/16)=63/64<1$ (para $p_i=1$ ou $2$), preservando o certificado de Banach, a unicidade do ponto fixo e $\|h_t\|_\infty\le\Lambda=4$.

### 47. Parada com `tau0=4.0`, equilíbrio extra na raiz e perda v8

- **Parada $\Delta$ corrigida:** $\delta_t=\|h_t-h_{t-1}\|_1/\max(\|h_{t-1}\|_1,\tau_0)$ com $\tau_0=4.0$ (potência de 2 exata; em Q16.16 `4<<16`). O piso maior evita que a raiz ($\|h\|_1$ pequeno) fique presa até 8 passos, sem alterar o critério nas folhas onde $\|h\|_1>4$.
- **Equilíbrio extra na raiz:** soma-se à perda $\mathcal L_{\text{eq}}$ normalizada (`stopgrad` no denominador) o termo $0.05\,\|h_1(\text{raiz})-h_0(\text{raiz})\|_1$, forçando o nó raiz a permanecer próximo do ponto fixo já no primeiro passo.
- **Perda v8:** `450` passos, `AdamW lr=0.04`, warmup `25`, cosseno até `lr_min=0.004`, `grad_clip=2.0`, `quant_warmup_steps=80`, `readout_quant_start=80`; `weight_decay=1e-4` apenas em $W$ (`0` em escalas, $u$, $p_{\text{logits}}$, biases); batch `2048` = **65% uniformes + 15% locais ($d_T\le2$) + 20% ancestrais** (lote anc 512, arestas diretas 256). Pesos:
$$\lambda_{\text{dist}}=1.50,\quad \lambda_{\text{anc}}=0.90,\quad \lambda_{\text{rad\_anc}}=0.15\ (m_{\text{rad}}=0.08),\quad \lambda_{\text{gromov}}=0.18,\quad \lambda_{\text{root}}=0.12,\quad \lambda_{\text{rad}}=0.15,$$
com casca radial $[0.74,\,0.96]$, $\lambda_{\text{eq}}=0.25$ (`stopgrad`) e multi-passo `0.35` ($R/2$) + `0.65` ($R$).
- **Controle justo:** `Hyp-T3-Shift-Static-v8` em $d=32$ sob a mesma perda/cronograma/amostragem aplicável (sem laço, `L_eq` ou warmup de esparsidade).

### 48. Grade experimental e critérios falsificáveis da `run_08`

- **Grade:** 3 modelos novos — `Hyp-T3-SB5-Dual10-Iso16-R8`, `Hyp-T3-SB5-Dual12-Iso16-R8`, `Hyp-T3-SB7-Dual12-Iso16-R8` — + controle `Hyp-T3-Shift-Static-v8` × 4 árvores (`bal_b2_L8`, `bal_b3_L6`, `bal_b4_L5`, `irregular_n600`) × 1 dim ($d=32$) × 4 curvaturas (`0.05, 0.1, 0.25, 0.5`) × 3 seeds `[42,137,2026]` = **192 treinos** + **48 pós-treinos** em $c^*_J$ (extrapolação `16×` $R=8\to128$, parada $\Delta$ + `CoordFreeze`, Zero-Delta, `OOD-UltraHard` + risco-cobertura relacional, latência CPU 1 thread).
- **Critérios (Portão 1 — 4/4):**
  - **A8:** ao menos um modelo novo em $d=32$ (`<3%` bits, `MUL=0`) com mAP $\ge0.91$ (std $\le0.06$), distorção $\le0.23$, MAE LCA $\le0.65$ e erro base de ancestralidade $\le0.05$.
  - **B8:** 100% de convergência por modelo novo (16×, $R=8\to32$ e $R=8\to128$) com $\|h_t\|_\infty\le\Lambda$, $\hat\lambda<0$, queda de mAP $\le0.02$ e $\|\Delta h_{128}\|_1<10^{-6}$.
  - **C8:** economia $\ge30\%$ com queda de mAP $\le0.015$, `0` ops em zero-delta, raiz $<8$ passos e ADDs/SUBs adaptativos + `CoordFreeze` $\le$ `Static-v8`.
  - **D8:** AUROC `OOD-UltraHard` $\ge0.85$ e redução de erro de ancestralidade $\ge45\%$ em 80% de cobertura seletiva.

### 49. Resultados da `run_08` e veredito

- **Execução:** 192 treinos + 48 pós-treinos, `1104.8s` (`805.8s` treino + `298.6s` pós), `0 NaN`, `MUL=0` em `192/192`, `144/144` certificados de Banach em laço, reprodutibilidade pós-treino `0.0` em 48/48, snapshot externo `180/180` arquivos anteriores inalterado.
- **Selecionados ($d=32$, $c^*_J$):** `SB5-Dual10`: mAP `0.9521±0.0346`, dist `0.3189`, LCA `0.975`, AUC `0.9509`, $\tilde r=0.717$; `SB5-Dual12`: `0.9499±0.0392`, `0.3151`, `0.853`, `0.9354`, `0.692`; `SB7-Dual12`: `0.9344±0.0274`, `0.3283`, `0.920`, `0.9393`, `0.701`; controle `Static-v8`: `0.7909±0.0578`, `0.2392`, `0.682`, `0.9896`, `0.905`. Memória `5728.16 bits = 0.6992 KB = 2.854%` (`35.04×` menos bits que `Euc-FP32 d=64`), `MUL=0`.
- **A8 — refutado:** os 3 modelos novos fecham `mAP≥0.91` e `std≤0.06` (avanço sobre a `run_07`), e a distorção cai de `0.42–0.47` para `0.315–0.328`; porém `dist>0.23`, `LCA>0.65` e erro base de ancestralidade `11.3–13.1% >5%` persistem. O `Static-v8` atinge `dist 0.2392`, `LCA 0.682`, erro base `5.18%`, indicando que o limite é a leitura isotrópica global.
- **B8 — confirmado (36/36):** $\hat\lambda=-0.16272\pm0.00835$ (`Dual10`), $-0.16779\pm0.00541$ (`Dual12`), $-0.16658\pm0.00585$ (`S7-Dual12`), `36/36` negativos, `36/36` com $\|\Delta h_{128}\|_1<10^{-6}$ (médias `8.08e-9 / 2.76e-9 / 2.67e-9`), norma máxima `≤4.0` e queda de mAP `≤0.0019` em $16\times$.
- **C8 — refutado por margem estreita:** a raiz destravou (`root_max` `1–3` em $\varepsilon=0.10$, `1` em $\varepsilon=0.15$; `eps_elegiveis=[0.10,0.15]` nos `SB5` e `[0.05,0.10,0.15]` no `SB7-Dual12`), economia `69.3–74.4%` com queda de mAP `≤0` e Zero-Delta `36/36`. Contudo os ADDs/SUBs efetivos mínimos (`1333.83 / 1354.04 / 1394.08`) ficam acima de `Static-v8` `1332.67` — o `SB5-Dual10` perde por apenas `+1.16` (~0,09%).
- **D8 — refutado:** AUROC `OOD-UltraHard=1.0000` saturada, mas redução de erro de ancestralidade a 80% de cobertura `18.93% / 14.95% / 22.00%` (`<45%`), com erro base `11.3–13.1%`; o controle `Static-v8` atinge `58.07%`.
- **Champion e legado:** `Hyp-T3-SB5-Dual10-Iso16-R8` é o campeão (maior mAP e melhor `J`) e segue para `EXP-002b run_03` e `EXP-002c run_03`; o kernel Q16.16 v7 da `run_02` é preservado em `kernel_axia_q16_v7_legacy.c`. Vereditos completos em `experimentos/EXP-002-atrator-hiperbolico-laco/conclusao_run08.md`. Caminho aberto: leitura híbrida isotrópica + escala radial por profundidade dentro do orçamento `<3%`, rebalanceamento de `λ_anc`/margem radial e corte de `per_step_adds` para fechar C8.

---

## Adendo v9 (`run_09`): Readout Anisotrópico CSD-2 Unimodular de Baixo Custo (`AnisoCSD2-16` / `AnisoShift-8`)

### 50. Autópsia da `run_08` e a hipótese da anisotropia de baixo custo

A `run_08` confirmou **B8 (36/36)**, elevou o mAP a `0.9521±0.0346` e reduziu a distorção a `0.315–0.328`, mas refutou A8/C8/D8. A comparação histórica mostra que o fator limitante é a **leitura isotrópica** (`IsoCSD-16` com um único $\alpha$ global): em `run_04` ($\alpha_i\in[0.125,1.5]$ por coordenada) e no controle `Static` (bit-shifts independentes por coordenada), o erro base de ancestralidade ficou em `0.02–0.044` e `red80 >=49.8%`, enquanto o `Iso16` da `run_08` o triplicou (`0.113–0.131`) e gastou `64` ADDs no pior caso. A hipótese v9 é que basta devolver **escala independente por coordenada** com uma tabela CSD-2 de **no máximo 2 termos** (`0` ou `1` ADD/SUB por coordenada) para (i) recuperar a anisotropia radial/angular que separa cones de ancestralidade e ASTs; (ii) cortar os ADDs do readout pela metade (`64 -> <=32`, média `24`), derrubando o `SB5-Dual10` abaixo do `Static-v9` no critério C9; e (iii) caber em `<3.0%` de bits (`128 bits` para `AnisoCSD2-16`, `96 bits` para `AnisoShift-8`).

### 51. `AnisoCSD2-16`: tabela CSD-2 exata e parametrização unimodular por coordenada

Tabela de 16 escalas em `[0.125, 1.5]`, todas com $\le 2$ termos CSD e erro relativo máximo de quantização `11.11%`:
$$\mathcal T_{16}^{\text{aniso}}=[0.125, 0.15625, 0.1875, 0.21875, 0.25, 0.3125, 0.375, 0.4375, 0.5, 0.625, 0.75, 0.875, 1.0, 1.125, 1.25, 1.5].$$
Decomposições exatas ($\le 2$ termos):
$$0.125=2^{-3},\ 0.15625=2^{-3}+2^{-5},\ 0.1875=2^{-3}+2^{-4},\ 0.21875=2^{-2}-2^{-5},\ 0.25=2^{-2},$$
$$0.3125=2^{-2}+2^{-4},\ 0.375=2^{-1}-2^{-3},\ 0.4375=2^{-1}-2^{-4},\ 0.5=2^{-1},\ 0.625=2^{-1}+2^{-3},$$
$$0.75=2^{-1}+2^{-2},\ 0.875=2^{0}-2^{-3},\ 1.0=2^{0},\ 1.125=2^{0}+2^{-3},\ 1.25=2^{0}+2^{-2},\ 1.5=2^{0}+2^{-1}.$$
4/16 entradas são potências puras (`0` ADDs) e 12/16 têm 2 termos (`1` ADD/SUB); custo médio `24` ADDs/SUBs e pior caso `32` (contra `64` no `IsoCSD-16` v7/v8), com no máximo 2 bit-shifts por coordenada (`MUL=0`). Cada coordenada $i$ tem seu próprio escalar livre $u_i\in\mathbb R$ (`wd=0`):
$$\alpha_{i,\text{soft}}=0.125+1.375\,\sigma(u_i),\qquad \alpha_{i,\text{soft}}(u_i^{(0)})=0.50,$$
e STE para o vizinho mais próximo a partir do passo `80`:
$$\alpha_{i,\text{STE}}=\alpha_{i,\text{soft}}+\operatorname{stopgrad}(\alpha_{i,k^*}-\alpha_{i,\text{soft}}),\qquad k^*=\arg\min_k|\alpha_{i,\text{soft}}-\mathcal T_{16}^{\text{aniso}}[k]|.$$
A inferência dura aplica `y_i=ldexp(h_i,e_{1,i}) + s_{2,i} ldexp(h_i,e_{2,i})` (`s_{2,i}\in\{-1,0,+1\}`; termo nulo quando $s_{2,i}=0$): no máximo `2` shifts e `1` add/sub por coordenada, todos em aritmética de potências de 2 (`MUL=0`). A memória total em $d=32$ passa a `5852.16 bits = 0.714375 KB = 2.9158%` de `Euc-FP32 d=64` (`fixed_adds = nnz_in + 128`: `448/512/512`; `adds_subs_R8 = 3520/3584/4096`).

### 52. `AnisoShift-8`: potências de 2 puras por coordenada (`0` ADDs no readout)

Como caso extremo de CSD-2, cada coordenada escolhe uma potência de 2 pura em
$$\mathcal T^{\text{shift}}=[0.125,0.25,0.5,1.0,2.0]=[2^{-3},2^{-2},2^{-1},2^{0},2^{1}]$$
(5 níveis utilizados codificados em `3 bits/coord = 96 bits`; nome de protocolo `AnisoShift-8`). A parametrização é $\alpha_{i,\text{soft}}=0.125+1.875\,\sigma(u_i)$, init `0.50`, `wd=0`, STE para o nível mais próximo após o passo `80`; a inferência dura é um único `ldexp(h_i,e_i)` por coordenada, **0 ADDs/SUBs** no readout (`fixed_adds = nnz_in + 96 = 480` em `SB5-Dual12`; memória `5820.16 bits = 0.710469 KB = 2.8999%`). Em compensação, a grade de níveis é mais grossa (erro relativo de quantização até `26%`), o que a grade experimental mede explicitamente.

### 53. Perda v9, treino de alta convergência e auditoria estatística

- **Núcleo:** `DualSparse` (`W_in` Top-$K_{\text{in}}$ `10/12`, `W_core` Top-$K_{\text{core}}$ `5/7`) + `p_i∈{1,2}` STE com forward `p_hard` (`32` bits) + `tau0=4.0` + equilíbrio extra na raiz `0.05*||h_1(root)-h_0(root)||_1`.
- **Treino:** `600` passos; `AdamW lr=0.04`, warmup `30`, cosseno até `0.002`, `grad_clip=2.0`, `quant_warmup_steps=80`, `wd=1e-4` apenas em $W$ (`0` em $u_i$, bias, $k_{\text{in}}$, $p_i$). Batch `2048` = **65% uniformes + 15% locais ($d_T\le2$) + 20% ancestrais**; `batch_anc_pairs=768`, `batch_edge_pairs=256`.
- **Perda v9:** $\lambda_{\text{dist}}=1.65$, $\lambda_{\text{anc}}=1.15$, $\lambda_{\text{rad\_anc}}=0.18$ ($m_{\text{rad}}=0.10$ em arestas diretas de treino), $\lambda_{\text{gromov}}=0.22$, $\lambda_{\text{root}}=0.12$, $\lambda_{\text{rad}}=0.15$ (casca $[0.72,0.96]$), $\lambda_{\text{eq}}=0.25$ (`stopgrad` + peso extra na raiz), multi-passo `0.35` ($R/2$) + `0.65` ($R$).
- **Grade:** `SB5-Dual10-AnisoCSD2-R8`, `SB5-Dual12-AnisoShift-R8`, `SB7-Dual12-AnisoCSD2-R8` + `Hyp-T3-Shift-Static-v9` × 4 árvores × 4 curvaturas × 3 seeds = **192 treinos** + **48 pós-treinos** em $c^*_J$ (`R=8→128`, parada Δ + `CoordFreeze`, Zero-Delta, `OOD-UltraHard`, latência CPU).
- **Auditoria estatística:** IC95% por bootstrap (`10.000` amostras) para mAP, distorção, LCA, AUC e $\tilde r$; Wilcoxon pareado (`n=12` pares árvore×seed) contra `Static-v9` e `Euc-FP32 d=64` (baseline histórico `EXP-002 run_02`); análise formal de $\tilde r$ (média, desvio, CV, fração na casca) e $\hat\lambda$ (média, desvio, negativos, $\Delta h_{128}$).
- **Critérios (Portão 1 — 4/4):** A9 (`mAP>=0.91`, std `<=0.06`, dist `<=0.23`, LCA `<=0.65`, erro base `<=0.05`, `<3%` bits, `MUL=0`); B9 (convergência 16× `100%`, `||Δh_128||_1<1e-6`, `||h||_∞<=4`, `λ̂<0`, queda mAP `<=0.02`); C9 (economia `>=30%`, queda `<=0.015`, Zero-Delta `0` ops, `root_max<8`, ADDs/SUBs adaptativos + `CoordFreeze` **estritamente `<= Static-v9`**); D9 (AUROC `OOD-UltraHard>=0.85` e redução de ancestralidade `>=45%` em 80% de cobertura).

### 54. Resultados da `run_09` e veredito

- **Execução:** 192 treinos + 48 pós-treinos, `1288.4s` (`960.3s` treino + `327.7s` pós, 10 workers), `0 NaN`, `MUL=0` em `192/192`, Banach `144/144`, reprodutibilidade `0.0` em 48/48, snapshot externo `209/209` arquivos anteriores inalterado.
- **Selecionados ($d=32$, $c^*_J$):** `SB5-Dual10-AnisoCSD2`: mAP `0.9156±0.0549`, dist `0.3133`, LCA `1.013`, AUC `0.9724`, $\tilde r=0.745$, `5852.16 bits = 0.714375 KB = 2.9158%`; `SB5-Dual12-AnisoShift`: mAP `0.9230±0.0412`, `0.3103`, `0.992`, `0.9700`, `0.782`, `5820.16 bits = 0.710469 KB = 2.8999%`; `SB7-Dual12-AnisoCSD2`: mAP `0.9332±0.0478`, `0.3075`, `1.015`, `0.9726`, `0.744`, `2.9158%`; controle `Static-v9`: `0.7570±0.0745`, `0.2099`, `0.448`, `0.9964`, `0.822`.
- **A9 — refutado:** os 3 modelos fecham mAP≥0.91, std≤0.06, bits<3% e `MUL=0`; a ancestralidade melhora (`erro base 8.01–8.72%` vs `11.3–13.1%` da `run_08`, `red80 37.37–42.77%` vs `15–22%`), mas `dist 0.307–0.313 >0.23`, LCA `0.99–1.02 >0.65` (puxado por `bal_b3_L6`/`bal_b4_L5` >1.6) e erro base `>5%`.
- **B9 — confirmado (36/36):** $\hat\lambda=-0.16384\pm0.00510 / -0.16185\pm0.00404 / -0.16495\pm0.00382$, `36/36` negativos, $\|\Delta h_{128}\|_1$ médio `3.84e-9/4.64e-9/2.72e-9` (`<1e-6`), norma máx. `≤3.95`, queda de mAP `≤0.0036`.
- **C9 — confirmado nos 3 modelos:** economia `72.6–75.8%` em $\varepsilon=0.15$ com queda de mAP negativa, `root_max 1–3`, Zero-Delta `36/36`, e ADDs/SUBs efetivos `1222.42 / 1165.68 / 1319.03`, todos estritamente abaixo de `Static-v9 1359.42` (a leitura CSD-2 cortou o custo fixo do readout de `64` para `≤32` ADDs, média `24`).
- **D9 — refutado:** AUROC UltraHard `1.0000`; redução de ancestralidade a 80% `37.37% / 42.77% / 41.65%` (próxima de `45%` no `AnisoShift`, mas abaixo) e erro base `8.01–8.72%`; `Static-v9` atinge `2.70%` e `85.60%`.
- **Auditoria estatística:** bootstrap 10k confirma mAP `0.9156 [0.8820,0.9450]`, `0.9230 [0.8977,0.9440]`, `0.9332 [0.9037,0.9573]`; Wilcoxon pareado vs `Static-v9`: mAP maior nos 3 (`+0.159/+0.166/+0.176`, `p=0.00049–0.00098`), dist/LCA maiores e AUC menor (`p≤0.00098`); vs `Euc-FP32 d=64` (12 execuções da `run_02`): mAP maior `+0.0503/+0.0577/+0.0678` (`p=0.151/0.092/0.052`, não significativo a 5%), distorção maior (`+0.159–0.165`, `p=0.00049`); $\tilde r$ CV `18–21%`, fração na casca `50%/75%/50%` (`Static-v9` `100%`); $\hat\lambda$ `36/36` negativos. Detalhes em `experimentos/EXP-002-atrator-hiperbolico-laco/conclusao_run09.md`.
- **Campeão:** `Hyp-T3-SB7-Dual12-AnisoCSD2-R8` (maior mAP e melhor `J=mAP−0.5·dist=0.7794`), usado na `EXP-002c run_04`. **Portão 1: 2/4** (`B9` e `C9` verdes; `A9` e `D9` refutados).
