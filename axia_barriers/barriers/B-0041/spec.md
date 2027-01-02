# B-0041 — Gargalo de Instruções Gather em Lookup Tables para Aritmética 0-MUL / Quantização Vetorial

## L1 — Formalização exata

**Enunciado oficial (transcrição exata de `Barreiras_Axia_Filtradas.txt`, Seção 2):**

> Gargalo de Instruções Gather em Lookup Tables para Aritmética 0-MUL / Quantização Vetorial

### Natureza da afirmação

Em SIMD sem unidade de gather dedicada, cada leitura indexada `lut[c]` custa
vários ciclos e serializa o pipeline de carga. Quando a tabela é apenas a
materialização de uma função afim com escala potência de dois,

\[
v(c) = \frac{c - 128}{1024},\qquad c \in \{0,\ldots,255\},
\]

o gather pode ser substituído por aritmética sem multiplicação geral
(subtração de 128 e divisão exata por \(1024 = 2^{10}\)), mantendo o mesmo
resultado bit a bit. No modelo de custo do teste, um gather custa 8 ciclos e
uma operação aritmética custa 1 ciclo:

\[
C_{\text{base}} = n\,(8 + 1) = 9n,\qquad
C_{\text{mec}} = n\,(2) = 2n,\qquad
S = \frac{9n}{2n} = \frac{9}{2} = 4{,}5.
\]

### Variáveis, domínios e unidades

| Símbolo | Significado | Domínio | Unidade |
|---|---|---|---|
| \(c\) | código de entrada U8 | \(0 \le c \le 255\) | código |
| \(v(c)\) | valor dequantizado | \([-1/8,\,127/1024]\) | valor |
| \(n\) | elementos do lote | \(4096\) | elemento |
| \(C_{\text{gather}}\) | custo por gather | \(8\) | ciclo |
| \(C_{\text{arit}}\) | custo por operação aritmética | \(1\) | ciclo |
| \(C_{\text{base}}\) | ciclos do baseline | \(9n = 36864\) | ciclo |
| \(C_{\text{mec}}\) | ciclos do mecanismo | \(2n = 8192\) | ciclo |
| \(S\) | ganho aritmético | \(9/2 = 4{,}5\) | — |

### Hipóteses

- **H1:** a LUT representa exatamente a função afim acima, sem entradas arbitrárias.
- **H2:** o custo de gather é 8 e o de cada operação aritmética é 1 no modelo Tipo A.
- **H3:** o lote de códigos é determinístico, \(c_i = (73i + 19) \bmod 256\).

### Camadas de verificação

| Camada | Script | Prova |
|---|---|---|
| L1 | `spec.md` | Texto exato, identidade afim, custos e hipóteses |
| L2 | `verify_symbolic.py` | SymPy/Z3: igualdade LUT vs aritmética, soma dos 256 códigos \(=-1/8\), cotas e ganho \(9/2\) |
| L3 | `verify_numeric.py` | mpmath 100 dps + `mpmath.iv` + dupla via e bits f64 da Axia |
| L4 | `verify_adversarial.py` | ≥1.000 lotes e códigos de fronteira com igualdade exata diádica |
| L5 | `verify_axia.py` | `axia/testes/b0041_gather_lut.ax` e `src/mecanismo.ax` compilados e executados |
| L6 | `benchmark_axia.py` | Tipo A determinístico: 4096 gathers -> 0 gathers, 36864 -> 8192 ciclos, soma -2 |
| L7 | `verify_regression.py` | Regressão global do ledger e da suíte Axia |

## Mecanismo

`axia/testes/b0041_gather_lut.ax` constrói a LUT real de 256 valores f64,
confere igualdade contra a expressão aritmética em todos os códigos, e processa
4096 códigos determinísticos pelos dois caminhos: baseline com 4096 gathers na
LUT e mecanismo com zero gathers. As somas coincidem exatamente em `-2.0`; os
bits f64 de `4.5`, `0.125`, `127/1024` e `soma+10=8.0` são fixados. O
`src/mecanismo.ax` confere os 256 códigos, soma `-0.125` (assimetria
`[-128,127]`) e imprime o ganho `4.5`.

### Classificação honesta

`VERIFIED_PARADIGM_SHIFT`: a tabela deixa de ser armazenada e consultada por
gather; passa a ser uma expressão afim 0-MUL avaliada em registradores. A
saída é idêntica bit a bit e o ganho de 4,5x é medido no modelo de custo
explícito; a mudança só vale para LUTs que tenham estrutura afim.
