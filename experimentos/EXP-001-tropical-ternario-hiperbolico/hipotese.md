# Hipótese Científica — `EXP-001`: Camada Tropical-Ternária Bipolar Hiperbólica ($\mathbb{T}_3\text{-}\mathbb{H}^n$)

- **ID do Experimento:** `EXP-001-tropical-ternario-hiperbolico`
- **Teoria Formal:** [`docs/teoria/01_camada_tropical_ternaria_hiperbolica.md`](../../docs/teoria/01_camada_tropical_ternaria_hiperbolica.md)
- **Seeds Fixas Obrigatórias:** `[42, 137, 2026]`
- **Data de Registro:** 2026-12-17

---

## 1. Pergunta Científica

> *Camadas de transformação estritamente ternárias com **zero multiplicações matriciais** operando sobre a Bola de Poincaré ($\mathbb{B}_c^d$) conseguem preservar hierarquias profundas e generalizar relações de ancestralidade em baixa dimensão ($d \le 16$) com acurácia comparável ou superior a camadas lineares euclidianas FP32 em alta dimensão ($d = 64$), utilizando menos de 5% dos bits efetivos? E existe uma constante adimensional invariante $\chi^*$ governando o regime ótimo de curvatura $c^*$?*

---

## 2. Desenho Experimental (Testando CAMADAS, não Embeddings Livres)

Para evitar que a capacidade representacional fique mascarada em uma tabela de embeddings livres por nó:

1. **Entrada Estrutural Congelada ($d_{\text{in}} = 32$):**
   Todos os 5 modelos recebem **exatamente os mesmos vetores de entrada congelados** $X \in \mathbb{R}^{N \times 32}$ (codificação espectral/posicional determinística da árvore normalizada com norma controlada, sem nenhum parâmetro treinável na entrada).
2. **Arquitetura Padronizada de 2 Camadas ($32 \to d \to d$):**
   Toda a capacidade de projeção hierárquica e preservação métrica recai exclusivamente sobre as 2 camadas de transformação sob teste:
   - `Euc-FP32`: 2 camadas `Linear(32→d) + ReLU + Linear(d→d)` em FP32 (32 bpw).
   - `Euc-T3`: 2 camadas lineares euclidianas ternárias com STE (1,585 bpw teóricos / 1,67 bpw empacotados) + ReLU.
   - `Hyp-FP32`: 2 camadas hiperbólicas no espaço tangente na origem ($\log_0^c \to W v + b \to \exp_0^c$, FP32, com não-linearidade tangente entre camadas).
   - `Hyp-T3-Lin`: 2 camadas hiperbólicas com operador **aditivo ternário** ($u_i = \sum_{j \in S_i^+} v_j - \sum_{j \in S_i^-} v_j + b_i$, **0 multiplicações matriciais** na inferência).
   - `Hyp-T3-Trop`: 2 camadas **Tropical-Ternária Bipolar Hiperbólica** ($\mathbb{T}_3\text{-}\mathbb{H}^n$, **0 multiplicações matriciais** na inferência, treinada com LogSumExp suavizado $\tau: 1.0 \to 0.05$ e STE monotônico sem zona morta).

3. **Conjunto de Árvores Controladas + Robustez Fora de Simetria:**
   - Árvores sintéticas balanceadas $(b, L) \in \{(2, 8), (3, 6), (4, 5)\}$ ($N = 511$, $1.093$ e $1.365$ nós).
   - 1 árvore irregular/desbalanceada (`irregular`, fator de ramificação médio $\bar{b} \approx 2{,}5$, $N \approx 600$ nós) para testar robustez fora de simetria perfeita.

4. **Tarefa Dual com Generalização Real (Split 80/20 sobre Pares):**
   - **Perda de Distorção Métrica:** minimização da distorção relativa entre distâncias na variedade ($d_c$ ou $\| \cdot \|_2$) e distâncias geodésicas exatas na árvore sobre pares de treino.
   - **Ancestralidade Multi-Salto (Held-Out 20%):** classificação direcional de ancestralidade $(u \text{ é ancestral de } v)$ usando escore geométrico intrínseco (combinação de distância geodésica e diferença de norma/profundidade radial), avaliada por **ROC-AUC** no split de validação 20% nunca visto no treino.

5. **Grade de Dimensões e Curvaturas:**
   - Dimensões: $d \in \{4, 8, 16, 32, 64\}$.
   - Curvaturas (modelos hiperbólicos): $c \in \{0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0\}$.
   - *Política de gestão de orçamento em CPU:* caso a execução em CPU sem GPU exceda ~20 minutos para a grade completa, executa-se a varredura completa de $c$ em $d \in \{4, 8, 16\}$ (região crítica do regime hiperbólico) e avalia-se $d \in \{32, 64\}$ nos melhores valores $c^*$ encontrados, documentando explicitamente o escopo no JSON.

---

## 3. Verificações Pré-Execução Obrigatórias (Smoke Tests)

Antes de qualquer rodada experimental, a suíte automatizada (`pytest`) deve aprovar 100%:
1. **Estabilidade Numérica (`NaN`-free):** forward e backward livres de `NaN`/`Inf` mesmo para vetores na fronteira da bola ($\sqrt{c}\|x\| \approx 1$) e na origem ($x = 0$).
2. **Ausência de Zona Morta:** pesos inicializados ou quantizados em $\widehat{W}_{ij} = 0$ recebem gradiente $\frac{\partial \mathcal{L}}{\partial W_{ij}} \neq 0$ com sinal coerente com a direção de descida da perda.
3. **Convergência Soft $\to$ Hard:** a saída do operador suavizado $u^{(\tau)}$ converge numericamente para a inferência dura exata (`max`/`add`/`sub`, zero `MUL`) quando $\tau \to 0^+$.
4. **Auditoria de Operações:** contagem explícita confirmando `MUL = 0` nas camadas de transformação de `Hyp-T3-Lin` e `Hyp-T3-Trop`.

---

## 4. Métricas Obrigatórias (Sempre em Inferência Dura Real)

1. **mAP Hierárquico** (reconstrução exata da vizinhança de grafo da árvore).
2. **Distorção Média Relativa ($\mathcal{D}$)** das distâncias par-a-par.
3. **ROC-AUC de Ancestralidade Multi-Salto** no conjunto held-out (20%).
4. **Gap Soft vs. Hard:** $\Delta_{\text{mAP}} = \text{mAP}_{\text{soft}}(\tau=0.05) - \text{mAP}_{\text{hard}}$ e $\Delta_{\mathcal{D}}$.
5. **Auditoria Real de Memória:** bits teóricos, bits efetivos empacotados (incluindo $\theta$, escalas e $b$ em FP32) e eficiência por bit $\eta_{\text{bit}} = \text{mAP} / \text{KB}_{\text{efet}}$.
6. **Contagem Explícita de Operações:** `MULs`, `ADDs/SUBs`, `MAX/CMPs` nas 2 camadas de transformação.
7. **Análise de Constante Crítica ($\chi^*$):** $c^*$, $r_{\text{med}}$, $R_{\text{hyp}}^*$ e $\chi^* = \frac{\sqrt{c^*} r_{\text{med}}}{\ln(b)}$ com coeficiente de variação $\text{CV} = \text{std}/\text{mean}$.

---

## 5. Critérios Falsificáveis de Sucesso

| Critério | Definição Formal | Condição de Validação | Condição de Refutação |
| --- | --- | --- | --- |
| **Critério 1 (Eficiência Extrema)** | Comparação entre `Hyp-T3-Lin` ou `Hyp-T3-Trop` ($d \le 16$) e `Euc-FP32` ($d = 64$) | Em modo de inferência dura real, iguala ou supera `Euc-FP32 (d=64)` em mAP (ou distorção + AUC) usando **$< 5\%$ dos bits efetivos** e **`0` multiplicações matriciais** | Não atinge desempenho igual ou superior com $< 5\%$ dos bits efetivos e `MUL = 0` |
| **Critério 2 (Constante Invariante $\chi^*$)** | Coeficiente de variação $\text{CV}(\chi^*) = \frac{\sigma(\chi^*)}{\mu(\chi^*)}$ através de $(b, L, d)$ | $\text{CV}(\chi^*) < 15\%$ | $\text{CV}(\chi^*) \ge 15\%$ |
