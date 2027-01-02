# B-0014 — Escassez de Dados Humanos de Alta Qualidade (Data Wall)

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 1):**

> Escassez de Dados Humanos de Alta Qualidade (Data Wall)

### Natureza da afirmação

Leis de escala compute-optimal (estilo Chinchilla) ligam custo de treino
\\(C\\) (FLOPs), parâmetros \\(N\\) e tokens \\(D\\):

\\[
C = 6ND,\\qquad D = kN,\\qquad k=20\\ \\text{tokens/parâmetro}.
\\]

Resolvendo para o ponto ótimo a custo fixo:

\\[
N^*(C)=\\sqrt{\\frac{C}{6k}}=\\sqrt{\\frac{C}{120}},\\qquad
D^*(C)=kN^*(C)=\\sqrt{\\frac{kC}{6}}=\\sqrt{\\frac{10C}{3}}.
\\]

O estoque de dados humanos de alta qualidade é finito: \\(H=3\\times10^{12}\\)
tokens. Com dados frescos (\\(D\\le H\\)), o custo máximo é atingido em
\\(D^*=H\\):

\\[
C_{\\text{wall}} = 6\\Big(\\frac{H}{k}\\Big)H = \\frac{6}{k}H^2
= 0{,}3\\,H^2 = 2{,}7\\times10^{24}\\ \\text{FLOPs}.
\\]

Acima disso, a demanda fresca excede o estoque:
\\(E_{\\text{req}}(C)=D^*(C)/H=\\sqrt{kC/(6H^2)}\\). Para
\\(C=10^{25}\\): \\(N^*=288.675.134.594{,}81287\\),
\\(D^*=5{,}773502691896258\\times10^{12}\\) tokens e
\\(E_{\\text{req}}=1{,}9245008972987525\\) — o baseline fresco cobre só
\\(C_{\\text{wall}}/C=0{,}27\\) (27%) do compute.

O mecanismo Axia é reuso curado em épocas (deduplicação/seleção de
qualidade) com teto explícito de \\(E_{\\max}=4\\) épocas:
\\(D_{\\text{ef}}=E\\,H\\). A viabilidade é \\(E_{\\text{req}}\\le E_{\\max}\\), isto é,

\\[
C \\le C_{\\max}(E)=6\\Big(\\frac{EH}{k}\\Big)(EH)=E^2\\,C_{\\text{wall}}.
\\]

Em \\(C=10^{25}\\): \\(E_{\\text{req}}\\le4\\) e o menor número inteiro de
épocas é \\(\\lceil E_{\\text{req}}\\rceil=2\\le4\\); a utilização sobe para
100% e o ganho sobre o teto fresco é \\(C/C_{\\text{wall}}=100/27\\approx
3{,}7037037037\\times\\). O teto com 4 épocas é
\\(C_{\\max}(4)=16\\,C_{\\text{wall}}=4{,}32\\times10^{25}\\) FLOPs.
Para \\(C=10^{26}\\), \\(D=1{,}825741858350554\\times10^{13}\\) e
\\(E_{\\text{req}}=6{,}0858061945018465>4\\): a parede de dados volta.

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \\(C\\) | orçamento de treino (FLOPs) | \\(\\mathbb{R}_{>0}\\) | FLOPs |
| \\(N\\) | parâmetros | \\(\\mathbb{R}_{>0}\\) | parâmetros |
| \\(D\\) | tokens de treino | \\(\\mathbb{R}_{>0}\\) | tokens |
| \\(k\\) | tokens por parâmetro | 20 | tokens/param |
| \\(\\alpha\\) | constante de FLOPs | 6 | FLOPs/(param·token) |
| \\(H\\) | estoque humano de alta qualidade | \\(3\\times10^{12}\\) | tokens |
| \\(E\\) | número de épocas de reuso curado | \\(\\{1,2,3,4\\}\\) | épocas |
| \\(C_{\\text{wall}}\\) | teto com dados frescos | \\(2{,}7\\times10^{24}\\) | FLOPs |
| \\(C_{\\max}(E)\\) | teto com \\(E\\) épocas | \\(E^2 C_{\\text{wall}}\\) | FLOPs |
| \\(E_{\\text{req}}\\) | épocas exigidas por \\(C\\) | \\(\\sqrt{kC/(6H^2)}\\) | épocas |

### Hipóteses

- **H1 (escala):** \\(C=6ND\\) com \\(D=kN\\), \\(k=20\\), sem custo de
  inferência nem de arquitetura; \\(N,D\\) contínuos no ótimo.
- **H2 (estoque):** \\(H=3\\times10^{12}\\) tokens humanos únicos de alta
  qualidade; dados sintéticos não contam como frescos.
- **H3 (reuso curado):** até \\(E_{\\max}=4\\) épocas sobre o mesmo acervo
  \\(H\\) com deduplicação/curadoria preservando a qualidade; acima de 4
  épocas o modelo de qualidade não é garantido.
- **H4 (escopo):** a classificação não afirma que reuso infinito elimina a
  escassez de dados; o teto \\(C_{\\max}(4)\\) é explícito e mensurável.

### Valores exatos da cena

- \\(C_{\\text{wall}}=\\frac{6}{20}H^2=2{,}7\\times10^{24}\\) FLOPs.
- \\(C_{\\max}(4)=16\\,C_{\\text{wall}}=4{,}32\\times10^{25}\\) FLOPs.
- \\(C=10^{25}\\): \\(N^*\\approx2{,}8867513459481287\\times10^{11}\\),
  \\(D^*\\approx5{,}773502691896258\\times10^{12}\\),
  \\(E_{\\text{req}}\\approx1{,}9245008972987525\\),
  \\(E_{\\text{req}}^2=100/27\\), \\(\\lceil E_{\\text{req}}\\rceil=2\\),
  utilização fresca \\(=0{,}27\\), ganho \\(=100/27\\approx3{,}7037037037\\).
- \\(C=10^{26}\\): \\(D\\approx1{,}825741858350554\\times10^{13}\\),
  \\(E\\approx6{,}0858061945018465>4\\) (inviável no teto de 4 épocas).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, leis de escala, tetos, hipóteses e custos |
| L2 | `verify_symbolic.py` | SymPy/Z3: \\(N^*,D^*,C_{\\text{wall}},C_{\\max}\\), \\(E^2=100/27\\), \\(\\lceil E\\rceil=2\\), \\(E_{\\text{far}}>4\\) |
| L3 | `verify_numeric.py` | mpmath 140 dps + `mpmath.iv` + dupla via; 13 bits Axia vs refs |
| L4 | `verify_adversarial.py` | ≥3.700 casos com seed: equivalência de viabilidade, épocas inteiras, fronteiras |
| L5 | `verify_axia.py` | `axia/testes/b0014_data_wall.ax` e `src/mecanismo.ax` reais |
| L6 | `benchmark_axia.py` | Tipo A determinístico: fresco 27% vs épocas 100%, ganho 3,7037× |
| L7 | `verify_regression.py` | Regressão global e auditoria independente (fora deste dossiê) |

## Mecanismo

`axia/testes/b0014_data_wall.ax` calcula em Axia real, com `pot10` e raiz
quadrada por Newton (100 iterações), \\(N^*\\), \\(D^*\\), \\(E_{\\text{req}}\\),
\\(C_{\\text{wall}}\\), \\(C_{\\max}(4)\\), a utilização fresca, o ganho de
compute viável, o menor número inteiro de épocas (2) e o horizonte de
\\(10^{26}\\) FLOPs (\\(E\\approx6{,}0858>4\\)). `src/mecanismo.ax` repete a
solução direta \\(D=\\sqrt{(k/\\alpha)C}\\) e afirma \\(D>H\\),
\\(E\\le4\\), \\(C\\le C_{\\max}(4)\\) e ganho \\(\\approx3{,}7037\\times\\).
O custo é honesto: o mecanismo depende de curadoria/deduplicação para manter
qualidade em até 4 épocas e não supera o teto \\(C_{\\max}(4)\\).

### Classificação honesta

`VERIFIED_BROKEN`: no orçamento \\(C=10^{25}\\) FLOPs, a parede de dados
frescos (teto \\(C_{\\text{wall}}=2{,}7\\times10^{24}\\), 27% de utilização)
é quebrada por reuso curado em épocas: \\(E_{\\text{req}}=1{,}9245\\le4\\),
viável com 2 épocas inteiras, liberando 100% do compute e um ganho de
\\(3{,}7037\\times\\) sobre o teto fresco. A classificação é honesta porque
o teto de 4 épocas é explícito: acima de \\(C_{\\max}(4)=4{,}32\\times10^{25}\\)
FLOPs (por exemplo \\(10^{26}\\), que exige \\(E\\approx6{,}086\\)) a parede
de dados volta a atuar.
