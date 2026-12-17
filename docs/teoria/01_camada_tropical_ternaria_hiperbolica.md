# 01 — Camada Tropical-Ternária Bipolar Hiperbólica ($\mathbb{T}_3\text{-}\mathbb{H}^n$)

- **Documento:** `docs/teoria/01_camada_tropical_ternaria_hiperbolica.md`
- **Experimento Associado:** `EXP-001-tropical-ternario-hiperbolico`
- **Versão:** 1.0 (Formalização Pré-Experimental)

---

## 1. Motivação Matemática

Árvores com fator de ramificação $b \ge 2$ e profundidade $L$ possuem $\Theta(b^L)$ nós, mas o volume de uma bola de raio $R$ no espaço euclidiano $\mathbb{R}^d$ cresce apenas polinomialmente como $O(R^d)$. Em contraste, no espaço hiperbólico de curvatura negativa constante $\kappa = -c$ ($c > 0$), o volume cresce exponencialmente como $\Theta(e^{(d-1)\sqrt{c}R})$, permitindo embutir hierarquias profundas com distorção baixa mesmo em dimensões diminutas ($d \le 16$).

Por outro lado, a execução de redes neurais clássicas é dominada por multiplicações matriciais em ponto flutuante (GEMM FP16/FP32). Buscamos combinar duas ideias ortogonais em um único operador primitivo:

1. **Geometria Hiperbólica ($\mathbb{B}_c^d$):** compressão geométrica da dimensão $d$ para dados hierárquicos.
2. **Aritmética Tropical-Ternária Bipolar ($\mathbb{T}_3$):** pesos estritamente em $\{-1, 0, +1\}$ atuando no espaço tangente na origem $T_0\mathbb{B}_c^d$ via máximos tropicais, eliminando **100% das multiplicações matriciais (`MUL = 0`)** na inferência real.

---

## 2. Geometria da Bola de Poincaré ($\mathbb{B}_c^d$)

Consideramos o modelo da **Bola de Poincaré** de dimensão $d \ge 2$ e curvatura seccional constante $\kappa = -c$, com $c > 0$.

### 2.1 Domínio e Tensor Métrico
O domínio é a bola aberta de raio $1/\sqrt{c}$:

$$\mathbb{B}_c^d = \left\{ x \in \mathbb{R}^d \;\middle|\; c\|x\|_2^2 < 1 \right\}$$

com fator conforme $\lambda_x^c = \dfrac{2}{1 - c\|x\|_2^2}$ e tensor métrico $g_x^c = (\lambda_x^c)^2 I_d$.

### 2.2 Distância Geodésica
A distância geodésica entre $x, y \in \mathbb{B}_c^d$ é dada por:

$$d_c(x, y) = \frac{1}{\sqrt{c}} \operatorname{arcosh}\!\left( 1 + 2c\,\frac{\|x - y\|_2^2}{\left(1 - c\|x\|_2^2\right)\left(1 - c\|y\|_2^2\right)} \right)$$

Em particular, para $y = 0$ (origem), sendo $r = \|x\|_2 < 1/\sqrt{c}$, temos:

$$d_c(0, x) = \frac{1}{\sqrt{c}}\operatorname{arcosh}\!\left(\frac{1 + c r^2}{1 - c r^2}\right) = \frac{2}{\sqrt{c}}\operatorname{artanh}\!\left(\sqrt{c}\, r\right)$$

Definimos este escalar como o **raio hiperbólico geodésico** $R_{\text{hyp}}(x) = d_c(0, x)$.

### 2.3 Mapas Tangentes na Origem
O espaço tangente na origem $T_0\mathbb{B}_c^d \cong \mathbb{R}^d$ conecta-se à variedade através dos mapas logarítmico e exponencial:

$$\log_0^c(x) = \frac{\operatorname{artanh}\!\left(\sqrt{c}\,\|x\|_2\right)}{\sqrt{c}\,\|x\|_2}\,x, \qquad \exp_0^c(v) = \frac{\tanh\!\left(\sqrt{c}\,\|v\|_2\right)}{\sqrt{c}\,\|v\|_2}\,v$$

Note-se que:
- $\exp_0^c(\log_0^c(x)) = x$ para todo $x \in \mathbb{B}_c^d$, e $\log_0^c(\exp_0^c(v)) = v$ para todo $v \in \mathbb{R}^d$.
- Quando $x \to 0$ ou $v \to 0$, os fatores escalares tendem suavemente a $1$, pois $\lim_{z \to 0} \frac{\operatorname{artanh}(z)}{z} = \lim_{z \to 0} \frac{\tanh(z)}{z} = 1$.

### 2.4 Garantias Obrigatórias de Estabilidade Numérica (FP32)
Para evitar `NaN`s ou explosão de gradiente na fronteira da bola e na origem:
1. **Projeção Radial Estrita:** antes de qualquer chamada a $\log_0^c(x)$ ou $d_c(x, y)$, projeta-se $x$ para garantir:
   $$\sqrt{c}\,\|x\|_2 \le 1 - \varepsilon_{\text{proj}}, \qquad \varepsilon_{\text{proj}} = 10^{-5}$$
   via $x \leftarrow x \cdot \min\!\left(1,\, \dfrac{1 - 10^{-5}}{\sqrt{c}\,\|x\|_2}\right)$.
2. **Clamping de Norma:** toda norma usada em denominadores é limitada inferiormente por $\max(\|x\|_2, 10^{-7})$.
3. **Clamping do Argumento de $\operatorname{arcosh}$:** o argumento $z$ de $\operatorname{arcosh}(z)$ é limitado inferiormente por $z \ge 1 + 10^{-7}$, uma vez que $\frac{d}{dz}\operatorname{arcosh}(z) = (z^2 - 1)^{-1/2} \to \infty$ quando $z \to 1^+$.

---

## 3. Operador Inédito: Camada Tropical-Ternária Bipolar ($\mathbb{T}_3\text{-}\mathbb{H}^n$)

Sejam $d$ a dimensão de entrada e $m$ a dimensão de saída. A camada possui:
- Uma matriz de pesos estritamente ternária $\widehat{W} \in \{-1, 0, +1\}^{m \times d}$;
- Um vetor de deslocamento compartilhado (offset tropical) $\theta \in \mathbb{R}^d$;
- Um vetor de viés de saída $b \in \mathbb{R}^m$.

Para cada neurônio de saída $i \in \{1, \dots, m\}$, definimos os conjuntos de conexões excitatórias e inibitórias:

$$S_i^+ = \left\{ j \in \{1, \dots, d\} \;\middle|\; \widehat{W}_{ij} = +1 \right\}, \qquad S_i^- = \left\{ j \in \{1, \dots, d\} \;\middle|\; \widehat{W}_{ij} = -1 \right\}$$

### 3.1 Modo de Inferência Real (Zero Multiplicações de Matriz)
Dado $x \in \mathbb{B}_c^d$, projetamos para o espaço tangente $v = \log_0^c(x) \in \mathbb{R}^d$, computamos o vetor deslocado $z = v + \theta$, e aplicamos o operador tropical-ternário bipolar:

$$u_i = \operatorname{ReLU}\!\left(\max_{j \in S_i^+} (v_j + \theta_j)\right) - \operatorname{ReLU}\!\left(\max_{j \in S_i^-} (v_j + \theta_j)\right) + b_i, \qquad y = \exp_0^c(u)$$

**Convenção de conjunto vazio:** se $S_i^+ = \emptyset$ (resp. $S_i^- = \emptyset$), o termo correspondente vale exatamente $0$. Equivalentemente, usando o elemento neutro aditivo $0$ acoplado à $\operatorname{ReLU}$:

$$\operatorname{ReLU}\!\left(\max_{j \in S} z_j\right) = \max\left(\{0\} \cup \{z_j \mid j \in S\}\right)$$

**Custo aritmético da camada de transformação ($v \mapsto u$):**
- **Multiplicações matriciais (`MUL`):** exatamente **$0$**;
- **Adições/Subtrações (`ADD/SUB`):** $d$ adições para $z = v + \theta$ + $2m$ operações para subtrair os canais bipolarizados e somar $b_i$;
- **Comparações (`MAX/CMP`):** $\sum_{i=1}^m (|S_i^+| + |S_i^-|)$ comparações com a referência $0$ (ou máximo sobre o suporte ativo).

### 3.2 Modo de Treinamento Diferenciável (Sem Zona Morta)

Para treinar $\widehat{W} \in \{-1, 0, +1\}^{m \times d}$ via descida de gradiente sem que pesos quantizados em $0$ fiquem presos em uma zona morta:

1. **Quantização Ternária com Escala Média:**
   Mantemos pesos latentes contínuos $W \in \mathbb{R}^{m \times d}$ e calculamos a escala média absoluta:
   $$\alpha = \frac{1}{md} \sum_{i=1}^m \sum_{j=1}^d |W_{ij}| + 10^{-8}$$
   $$\widehat{W}_{ij} = \operatorname{clip}\!\left(\operatorname{round}\!\left(\frac{W_{ij}}{\alpha}\right),\, -1,\, 1\right)$$

2. **Portões Binários Disjuntos:**
   $$P_{ij} = \mathbb{I}\!\left[\widehat{W}_{ij} = +1\right] \in \{0, 1\}, \qquad N_{ij} = \mathbb{I}\!\left[\widehat{W}_{ij} = -1\right] \in \{0, 1\}$$
   Note que $P_{ij} N_{ij} = 0$ e $\widehat{W}_{ij} = P_{ij} - N_{ij}$.

3. **Máximo Tropical Suavizado (LogSumExp Estabilizado):**
   Com temperatura $\tau > 0$ submetida a recozimento exponencial $\tau(t) = \tau_0 (\tau_f / \tau_0)^{t/T}$ de $\tau_0 = 1{,}0 \to \tau_f = 0{,}05$:
   $$u_i^{(\tau)} = \tau \ln\!\left(1 + \sum_{j=1}^d P_{ij} e^{(v_j + \theta_j)/\tau}\right) - \tau \ln\!\left(1 + \sum_{j=1}^d N_{ij} e^{(v_j + \theta_j)/\tau}\right) + b_i$$

   **Estabilização numérica (shift pelo máximo):** definindo $z_j = v_j + \theta_j$ e $M_i^+ = \max\left(0, \max_{j: P_{ij}=1} z_j\right)$ (ou $M = \max(0, \max_j z_j)$ por amostra):
   $$\tau \ln\!\left(1 + \sum_{j=1}^d P_{ij} e^{z_j/\tau}\right) = M_i^+ + \tau \ln\!\left(e^{-M_i^+/\tau} + \sum_{j=1}^d P_{ij} e^{(z_j - M_i^+)/\tau}\right)$$
   Como $z_j - M_i^+ \le 0$ para todo $j$ com $P_{ij} = 1$ e $-M_i^+ \le 0$, todas as exponenciais ficam em $(0, 1]$, eliminando overflow mesmo em $\tau = 0{,}05$.

   **Proposição (Convergência Assintótica para Inferência Dura):**
   Para qualquer $z \in \mathbb{R}^d$ e $P_i \in \{0,1\}^d$ com $S_i^+ = \{j \mid P_{ij} = 1\}$:
   $$\lim_{\tau \to 0^+} \tau \ln\!\left(1 + \sum_{j=1}^d P_{ij} e^{z_j/\tau}\right) = \operatorname{ReLU}\!\left(\max_{j \in S_i^+} z_j\right)$$
   *Prova:* Seja $M = \max(\{0\} \cup \{z_j \mid j \in S_i^+\}) \ge 0$. Fatorando $e^{M/\tau}$:
   $$\tau \ln\!\left(e^{0/\tau} + \sum_{j \in S_i^+} e^{z_j/\tau}\right) = M + \tau \ln\!\left(e^{-M/\tau} + \sum_{j \in S_i^+} e^{(z_j - M)/\tau}\right)$$
   O argumento do logaritmo pertence ao intervalo $[1,\, 1 + |S_i^+|]$, pois ao menos um termo atinge $0$ no expoente e nenhum o excede. Logo:
   $$M \le \tau \ln\!\left(1 + \sum_{j=1}^d P_{ij} e^{z_j/\tau}\right) \le M + \tau \ln(1 + |S_i^+|) \xrightarrow{\tau \to 0^+} M$$
   Se $S_i^+ = \emptyset$, a soma é $0$ e $\tau \ln(1) = 0$ identicamente para todo $\tau > 0$. $\blacksquare$

4. **Regra de Gradiente — STE Monotônico sem Zona Morta:**
   As derivadas parciais da saída suave em relação aos portões $P_{ij}$ e $N_{ij}$ são bem definidas **mesmo quando $P_{ij} = N_{ij} = 0$** (i.e. $\widehat{W}_{ij} = 0$):
   $$\frac{\partial u_i^{(\tau)}}{\partial P_{ij}} = \frac{\tau\, e^{z_j/\tau}}{1 + \sum_k P_{ik} e^{z_k/\tau}} > 0, \qquad \frac{\partial u_i^{(\tau)}}{\partial N_{ij}} = -\frac{\tau\, e^{z_j/\tau}}{1 + \sum_k N_{ik} e^{z_k/\tau}} < 0$$
   Implementamos via `torch.autograd.Function` customizada o Straight-Through Estimator (STE) monotônico:
   $$\frac{\partial \mathcal{L}}{\partial W_{ij}} = \frac{\partial \mathcal{L}}{\partial P_{ij}} - \frac{\partial \mathcal{L}}{\partial N_{ij}}$$
   Consequentemente, para um peso em estado nulo ($\widehat{W}_{ij} = 0$), se aumentar $u_i$ reduz a perda ($\frac{\partial \mathcal{L}}{\partial u_i} < 0$), então $\frac{\partial \mathcal{L}}{\partial P_{ij}} < 0$ e $\frac{\partial \mathcal{L}}{\partial N_{ij}} > 0$, gerando $\frac{\partial \mathcal{L}}{\partial W_{ij}} < 0$ — um sinal unânime e não-nulo que empurra $W_{ij}$ positivamente rumo a $+1$ (e analogamente rumo a $-1$ se $\frac{\partial \mathcal{L}}{\partial u_i} > 0$). Não existe zona morta!

---

## 4. Competidor Aditivo Ternário Hiperbólico ($\mathbb{T}_3\text{-Lin-}\mathbb{H}^n$)

Para isolar o efeito da **geometria hiperbólica + quantização ternária** do efeito específico do **operador tropical ($\max$ vs. $\sum$)**, definimos o competidor irmão `Hyp-T3-Lin`:

- Mesma quantização $\widehat{W}_{ij} \in \{-1, 0, +1\}$ com STE padrão $\frac{\partial \widehat{W}}{\partial W} = I$ (ou com clipping suave);
- Inferência dura sem multiplicações matriciais:
  $$u_i = \sum_{j \in S_i^+} v_j - \sum_{j \in S_i^-} v_j + b_i, \qquad y = \exp_0^c(u)$$
- Note que, para permitir controle de escala sem multiplicar a matriz por escalares na inferência, testamos estritamente a forma pura acima (`MUL = 0`) com normalização ou viés $b_i$ apenas somado.

---

## 5. Auditoria de Memória (Bits Efetivos Reais)

Para impedir ilusões de compressão, distinguimos rigorosamente:

1. **Bits Teóricos de Matriz ($B_{\text{teor}}$):**
   - Matriz FP32 $m \times d$: $32\, m d$ bits.
   - Matriz ternária $\widehat{W} \in \{-1, 0, +1\}^{m \times d}$: $m d \log_2(3) \approx 1{,}58496\, m d$ bits.
2. **Bits Efetivos Reais Empacotados ($B_{\text{efet}}$):**
   - Matriz ternária empacotada (5 trits por byte com margem conservadora de alinhamento de $1{,}67$ bpw): $1{,}67\, m d$ bits.
   - Mais **todos** os parâmetros contínuos auxiliares em FP32:
     - `Euc-FP32` / `Hyp-FP32`: $32(md + m)$ bits por camada.
     - `Euc-T3`: $1{,}67\, md + 32 m + 32$ bits por camada (incluindo escala $\alpha$ se usada na inferência; ou $1{,}67\, md + 32 m$ sem escala multiplicativa).
     - `Hyp-T3-Lin`: $1{,}67\, md + 32 m$ bits por camada.
     - `Hyp-T3-Trop`: $1{,}67\, md + 32 d + 32 m$ bits por camada (incluindo explicitamente $\theta \in \mathbb{R}^d$ e $b \in \mathbb{R}^m$ em FP32!).
3. **Eficiência por Bit:**
   $$\eta_{\text{bit}} = \frac{\text{mAP}}{\text{KB}_{\text{efet}}}, \qquad \text{KB}_{\text{efet}} = \frac{B_{\text{efet}}}{8 \times 1024}$$

---

## 6. Candidato a Invariante Adimensional ($\chi^*$)

Em uma árvore regular de fator de ramificação $b$ e profundidade $L$, o número de nós no nível $\ell$ cresce como $b^\ell = e^{\ell \ln b}$. Em um espaço hiperbólico de curvatura $-c$, a circunferência/área na casca de raio hiperbólico $R$ cresce como $\sinh^{d-1}(\sqrt{c}R) \sim e^{(d-1)\sqrt{c}R}$.

Para evitar simultaneamente o sub-aproveitamento da curvatura ($c$ pequeno demais $\implies$ comportamento quase euclidiano) e a saturação numérica na borda da bola ($c$ grande demais $\implies$ colapso de precisão próximo a $\|x\| \to 1/\sqrt{c}$), investigamos se a curvatura ótima $c^*$ e o raio euclidiano médio $r_{\text{med}} = \frac{1}{N}\sum_{k=1}^N \|y_k\|_2$ das representações finais satisfazem uma lei de escala universal através do número adimensional:

$$\chi^* = \frac{\sqrt{c^*}\, r_{\text{med}}}{\ln(b)}$$

junto ao raio hiperbólico médio correspondente:

$$R_{\text{hyp}}^* = \frac{2}{\sqrt{c^*}}\operatorname{artanh}\!\left(\sqrt{c^*}\, r_{\text{med}}\right)$$

A hipótese de invariância será testada empiricamente no `EXP-001` sob o critério falsificável de coeficiente de variação $\text{CV}(\chi^*) = \frac{\sigma(\chi^*)}{\mu(\chi^*)} < 15\%$ ao variar $(b, L, d)$.
