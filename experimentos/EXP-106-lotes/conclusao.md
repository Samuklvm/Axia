# EXP-106 · Quantas buscas a reserva evitou

No Windows x64, 61 dos 68 lotes testados passaram de 55 buscas para 17, redução de **69,09%** em cada um. A reserva acertou 38 vezes por lote. Nos outros sete lotes a contagem ficou igual. O ganho depende da seleção dos dados. Os 61 casos são variações de dois ciclos construídos para provocar conflitos na tabela principal.

O [programa](src/expulsoes.ax) executou os 68 lotes tanto com o índice quanto com o plano fixo. Em cada uma das duas vias, os 21.760 IDs coincidiram em ordem com a busca direta. A execução reutilizou a mesma área de trabalho de 85 inteiros para k = 5.

| Consultas por lote | 0.22 · total de buscas | 0.23 · total de buscas |
|---|---:|---:|
| 29 ciclos variando eixo fora da chave | 1.595 | 493 |
| 32 ciclos com passo −64 | 1.760 | 544 |
| 3 ciclos com passo 1 em eixo da chave | 48 | 48 |
| 4 controles de diversidade e escala | 133 | 133 |
| **68 lotes** | **3.536** | **1.218** |

A redução agregada de 65,55% vale para esta composição de lotes. O último controle escolhe uma diferença enorme entre dois valores da amostra. Com isso, os 16 valores seguintes concentram-se em uma única vaga de reserva. As duas versões precisam de 64 buscas apesar das repetições. Um acerto a mais é possível ao custo de cálculos a cada expulsão. Não houve medição de tempo específica para esses lotes.

[Critérios](hipotese.md) · [Dados da 0.22](resultados/run_01/core-022.txt) · [Dados da 0.23](resultados/run_01/core-023.txt) · [Metadados](resultados/run_01/metadados.json)
