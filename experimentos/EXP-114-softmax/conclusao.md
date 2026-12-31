# EXP-114 · Resultados da soma logarítmica e do softmax

No piloto Windows x64, **347 somas logarítmicas e 3.180 probabilidades** passaram pelos [critérios finais](hipotese.md). Nenhum resultado representável diferente de zero se perdeu para zero. As dez entradas inválidas foram rejeitadas como previsto. Os maiores desvios foram de 8 ULP na soma logarítmica e 2 ULP no softmax.

| Medida | Soma logarítmica | Softmax |
|---|---:|---:|
| Saídas a 0 ULP da referência arredondada | 291 de 347 | 2.517 de 3.180 |
| Referências subnormais a 0 ULP | 17 de 17 | 10 de 10 |
| Referências que arredondam para zero | 10 | 671 |
| Maior erro relativo com referência normal | 1,21123 × 10⁻¹⁵ | 2,82713 × 10⁻¹⁶ |
| Maior erro absoluto | 1,09861229 | 1,41601 × 10⁻¹⁶ |

A maior diferença entre a soma das probabilidades e 1 foi **1,41640 × 10⁻¹⁶** em `cancelamento_var17_0`. Nas entradas de cancelamento, o maior erro absoluto da soma logarítmica foi 2,57093 × 10⁻³² em `cancelamento31_0`.

Dois casos ajudam a interpretar os erros. Em `perfil7`, há três cópias do valor finito mais negativo. A correção `ln(3)` explica o erro absoluto de aproximadamente 1,0986. Ela é pequena demais para mudar o valor binary64 nesse extremo. Em `cauda745`, a soma logarítmica e a segunda probabilidade valem cerca de 0,57125 da menor unidade subnormal. Ambas arredondam para uma unidade. Mesmo com 0 ULP de diferença, o erro relativo em relação à referência decimal chega a **75,05%**.

## Falhas encontradas e correções

1. **Cancelamento para zero.** Entre os 145 vetores iniciais, quatro casos da família `cancelamento_cauda` perderam resultados representáveis, com diferenças de 1, 10, 20 e 50 entre as entradas. O primeiro devolveu zero em vez de aproximadamente 2,51587 × 10⁻¹⁷. A tolerância absoluta permitia esse erro. A segunda avaliação passou a calcular diretamente o resíduo da soma das exponenciais em relação a 1.
2. **Sinal errado.** Ao ampliar o conjunto, encontramos uma perda no próprio refinamento. Seja `U = 2⁻¹⁰⁷⁴`. Para `−U` seguido de 256 cópias de `−746`, cada exponencial pequena arredondava para zero antes da acumulação. O resultado era `−U`. A referência arredonda para `53U`, a 54 passos de distância. Manter a escala durante toda a soma recuperou o sinal e o valor.
3. **Divisão na faixa subnormal.** Ao exigir 0 ULP nessa faixa, `aleatorio30[12]` e `inverso30[3]` diferiram por um passo cada. São as duas ordens do mesmo vetor. A revisão recalcula o numerador e o denominador e compara o resto da divisão com meia unidade subnormal multiplicada pelo denominador. No empate, escolhe o valor de mantissa par.

Os [casos de regressão](src/referencia.py) permanecem no conjunto de 347 vetores. Os números das etapas anteriores descrevem o desenvolvimento local. Os comandos da [hipótese](hipotese.md) reproduzem a verificação da versão atual.

## Como o cálculo preserva as parcelas pequenas

A [implementação em Axia](../../axia/rt/softmax.ax) subtrai o máximo, conserva o resíduo dessa subtração e calcula pesos em escala 2⁶⁴. Para a diferença `d`, escolhe `k` próximo de `−d/ln(2)` e calcula `r = d + k × ln(2)` com a constante dividida em partes. Uma série de Taylor de grau 16 avaliada por Horner aproxima `exp(r)`. A escala final é `2^(64−k)`. Para `k > 1086`, duas multiplicações evitam construir uma potência fora da faixa normal.

As diferenças abaixo de −788 recebem peso zero. Mesmo com 2²⁷ termos, a massa correspondente na escala original fica abaixo de 2⁻¹¹⁰⁹. Esse limite cobre o descarte em aritmética ideal. A [soma do EXP-109](../EXP-109-soma/conclusao.md) acumula os pesos binários do softmax e arredonda o denominador uma vez. As próprias exponenciais e as divisões continuam sujeitas a erro.

Para o logaritmo, a Axia exclui uma única ocorrência do máximo e soma a cauda com compensação. Abaixo de 2⁻⁵³ usa `ln(1+c) ≈ c`, com erro de truncamento de até `c²/2` para `c ≥ 0`. Nos demais casos escolhe uma potência de dois `e = 2^k` e calcula

```text
r = (c − (e − 1)) / e
z = r / (2 + r)
ln(1 + c) ≈ k × ln(2) + 2 × (z + z³/3 + … + z²³/23)
```

Se o máximo está em [−20, 0) e a primeira estimativa tem módulo menor que 10⁻⁸, o refinamento acumula `y = Σ exp(x[i]) − 1` com duas palavras por valor. Subtrai a unidade no peso principal e preserva a escala até a soma terminar. A resposta usa `y − y²/2 + y³/3`. O refinamento de probabilidades na fronteira subnormal também usa duas palavras. Esses caminhos exigem uma passagem adicional pelos dados.

Os limites observados valem para este ensaio. O teste não estabelece arredondamento correto para todas as entradas, invariância a qualquer permutação ou garantia de erro relativo para valores próximos de zero. O piloto não mediu tempo de execução nem consumo de memória do processo.
