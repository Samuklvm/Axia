# EXP-090 · Resultados das faixas horizontais

## Linux x64

No ambiente virtualizado, a mediana de quatro lotes de 1.024 faixas 64 × 1 caiu de **73 para 47 µs** com seleção automática, uma redução de **35,6%**. O modo automático da 0.8.1 superou a soma direta da mesma versão nas 40 rodadas. A mediana do plano X forçado caiu de 69 para 43 µs. Isso localiza a maior parte da diferença observada na aplicação do plano. A regra de seleção ficou intacta.

| Retângulo | Lotes | Direto 0.8.0 | Direto 0.8.1 | Auto 0.8.0 | Auto 0.8.1 | Vitórias do auto sobre o direto na 0.8.1 |
|---|---:|---:|---:|---:|---:|---:|
| 1 × 1 | 16 | 112 | 108 | 132,5 | 107 | 21/40 |
| 64 × 1 | 4 | 80 | 79 | 73 | 47 | 40/40 |
| 1 × 48 | 4 | 724,5 | 686 | 85 | 83 | 40/40 |
| 64 × 48 | 1 | 575 | 517,5 | 33 | 29 | 40/40 |

Tempos em µs por conjunto de lotes. Cada mediana reúne as dez rodadas de quatro processos. As medianas por processo no automático horizontal ficaram entre 70,5 e 79,5 µs em A e entre 46 e 51 µs em B. As outras formas tomam caminhos diferentes. Houve variação mesmo no controle direto e, para pontos, a versão B quase empatou com ele. Os números dessas formas não demonstram uma aceleração causada pelo novo laço.

[320 registros brutos](resultados/run_01/grades.csv) · [Metadados](resultados/run_01/metadados.json)

## Controles e limites

Um piloto curto em Linux x64 mediu 78 µs de referência, 70 µs com o laço escrito em Axia e 53 µs com a emissão nativa. A primeira alternativa não atingiu a meta de 15%. Esses tempos exploratórios ficaram fora da comparação das bancadas completas. A avaliação final usa o mesmo fonte de grades nas duas versões.

A conferência local incluiu planos forçados e automáticos, entradas inválidas, reconstrução dos compiladores pela ponte Stage0, os controles de L1 e a paridade do subconjunto compartilhado. O ensaio não identifica a causa de toda variação entre a 0.7 e a 0.8.0. Não há leitura de temperatura ou energia.

[Critérios](hipotese.md) · [Reprodução](README.md)
