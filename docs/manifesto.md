# Manifesto Científico da Axia

## 1. Propósito Fundamental

A inteligência artificial moderna atingiu resultados extraordinários apoiada em um único paradigma computacional herdado da computação gráfica e da álgebra linear clássica: **multiplicações densas de matrizes em ponto flutuante (GEMM FP16/FP32) sobre espaços euclidianos planos ($\mathbb{R}^d$), com profundidade fixa e atualização síncrona global**.

A pesquisa **Axia** nasce de uma pergunta de primeiros princípios:

> *Qual fração do custo energético, de memória e de dimensão dos modelos atuais decorre de leis fundamentais da física e da teoria da informação — e qual fração decorre apenas da escolha inadequada de geometria, aritmética e abstração de linguagem?*

Nosso objetivo não é "otimizar marginalmente" a pilha atual, mas validar matematicamente e empiricamente uma **nova pilha unificada** (que dará origem ao **Cálculo $\Delta\Phi$** e à linguagem **Axia**, `.ax`), onde geometria, quantização extrema, esparsidade por deltas e dinâmica de atratores são cidadãos de primeira classe — não remendos pós-treino.

---

## 2. Fronteira Rigorosa: Limites Absolutos vs. Limites de Engenharia

Toda afirmação científica neste repositório deve respeitar uma separação estrita entre o que **não pode ser violado** e o que **pode e deve ser superado**.

### 2.1 Limites Físicos e Matemáticos Absolutos (Invioláveis)

Estes limites são teoremas ou leis da natureza. Nenhuma geometria ou linguagem os "quebra"; qualquer arquitetura que prometa violá-los está matematicamente incorreta:

| Limite | Formulação / Significado | Implicação para a Axia |
| --- | --- | --- |
| **Entropia de Shannon** | Um canal ou representação não pode transmitir/armazenar sem perda mais informação que $H(X)$ bits. | Comprimir pesos para $\{-1, 0, +1\}$ ($\log_2 3 \approx 1{,}585$ bits/peso) limita a capacidade bruta por parâmetro; ganhos reais precisam vir de **alinhamento estrutural** (inductive bias geométrico), não de mágica informacional. |
| **Desigualdade de Fano** | Impõe um limite inferior à probabilidade de erro em função da entropia condicional $H(Y \mid \hat{Y})$. | Nenhuma arquitetura reduz o erro abaixo da incerteza intrínseca dos dados ou da informação mutuamente preservada pelas camadas. |
| **Princípio da Casa dos Pombos** | Não existe bijeção sem perda de um conjunto finito maior para um menor sem estrutura prévia. | Hierarquias só podem ser comprimidas em baixa dimensão porque árvores têm estrutura de baixo grau de liberdade métrica, não porque um espaço finito armazene infinitos estados arbitrários. |
| **Limite de Landauer & Física do Transporte (Memory Wall Físico)** | Apagar 1 bit dissipa ao menos $k_B T \ln 2$ de energia; mover bits a distância $L$ em silício custa ordens de grandeza mais energia que uma soma local. | Reduzir tráfego de memória (menos bits/peso + zero recomputação quando $\Delta x = 0$) ataca o gargalo físico real mais próximo do limite termodinâmico do que apenas reduzir FLOPs nominais. |
| **Complexidade de Comunicação e Precisão Finita** | Na Bola de Poincaré em ponto flutuante finito (FP32/FP64), pontos próximos à borda $\|x\| \to 1/\sqrt{c}$ sofrem perda catastrófica de precisão. | O ganho exponencial de volume hiperbólico tem teto prático imposto pela mantissa do hardware; estabilidade numérica e controle de curvatura $c$ são requisitos físicos, não detalhes cosméticos. |

### 2.2 Limites das Abstrações Atuais (Alvos de Ataque da Axia)

Estes **não** são leis da natureza — são artefatos históricos da pilha atual que pretendemos substituir ou contornar:

| Abstração Atual | Por que é Ineficiente | Hipótese de Contorno da Axia |
| --- | --- | --- |
| **Espaço Euclidiano Plano ($\mathbb{R}^d$)** | O volume cresce polinomialmente ($r^d$), enquanto árvores e grafos hierárquicos crescem exponencialmente ($b^L$). Embutir hierarquias sem distorção exige $d$ elevado. | **Geometria Hiperbólica ($\mathbb{B}_c^d$):** o volume cresce exponencialmente com o raio, permitindo representar hierarquias profundas em $d \le 16$. |
| **GEMM Denso FP16/FP32** | Multiplicadores de ponto flutuante consomem grande área de silício, energia e largura de banda de memória (16–32 bits/peso). | **Aritmética Tropical-Ternária ($\mathbb{T}_3$):** pesos em $\{-1, 0, +1\}$ (1,585 bits teóricos / 1,67 bits empacotados em 5 trits/byte) + operadores `max`/`add`/`sub` com **zero multiplicações matriciais**. |
| **Computação Síncrona Densa** | Mesmo quando uma subestrutura não muda ($\Delta x = 0$), todas as camadas recomputam produtos escalares completos. | **Cálculo Orientado a Deltas ($\Delta\Phi$):** propagação estritamente condicional a variações não-nulas de estado. |
| **Profundidade Estática Uniforme** | Tokens triviais e raciocínios complexos percorrem exatamente o mesmo número de camadas. | **Dinâmica de Atratores:** iteração em operador contratante até atingir critério de convergência $\epsilon$, alocando computação proporcional à dificuldade. |
| **Separação Von Neumann / Python + Kernels C++/CUDA** | Pesquisadores escrevem semântica em linguagem dinâmica descolada do layout de bits, perdendo controle de empacotamento ternário e esparsidade fina. | **Linguagem Axia (`.ax`):** complexidade progressiva — abstração matemática limpa por padrão com exposição direta a memória empacotada e kernels sem multiplicação. |

---

## 3. Método Científico Obrigatório

1. **Teoria antes de código:** toda camada ou algoritmo nasce de uma derivação matemática explícita em `docs/teoria/`, incluindo análise de gradiente, limites assintóticos e estabilidade numérica.
2. **Critérios falsificáveis prévios:** todo experimento define em `hipotese.md` números objetivos que caracterizam sucesso ou refutação **antes** de rodar a primeira seed.
3. **Auditoria de bits efetivos reais:** comparações de compressão jamais escondem o custo de escalas, vieses, vetores auxiliares ou empacotamento físico em memória.
4. **Inferência dura obrigatória:** nenhum modelo quantizado/tropical é avaliado apenas na sua relaxação diferenciável suave; a métrica oficial é sempre obtida no operador discreto real, acompanhada do *Gap Soft vs. Hard*.
5. **Honestidade radical sobre falhas:** se uma hipótese falhar, o resultado negativo é preservado, analisado e usado para refinar ou descartar a teoria.
