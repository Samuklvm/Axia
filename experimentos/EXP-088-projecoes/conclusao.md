# EXP-088 · Resultados

Em Linux x64, as duas metas de tempo do [protocolo](hipotese.md) foram atingidas na carga especificada. O maior ganho veio de evitar a releitura de toda a grade. Ao comparar duas implementações da **mesma fórmula**, o ganho foi menor e mensurável.

## Quanto custa acompanhar 1.024 alterações?

A grade de 128 × 96 começa com 1 a 12.288. Cada ajuste cobre 64 × 48 células. A célula de índice `i` recebe peso `(13*i+7)%31-15`. Usamos uma thread, um aquecimento e as seis ordens dos três métodos em cada sessão. A tabela reúne 18 tempos por método e intervalo, em três sessões. Os fatores dividem as medianas em microssegundos.

| Intervalo | Leituras pedidas | Reler | Fórmula manual | `projetar_em` | Reler / função | Manual / função |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1.025 | 19.450,5 | 107 | 70,5 | 275,89× | 1,52× |
| 8 | 129 | 2.934 | 104 | 69 | 42,52× | 1,51× |
| 64 | 17 | 718,5 | 105 | 67,5 | 10,64× | 1,56× |
| 1.024 | 2 | 66 | 109 | 65,5 | 1,01× | 1,66× |

Para a série completa, `projetar_em` venceu os dois controles nas 18 rodadas. Só a leitura inicial e a final deram praticamente empate com a releitura. A função venceu 10 das 18 rodadas nesse caso e perdeu no [piloto](resultados/run_01/piloto_leituras.csv) por 68,5 a 64,5 µs. Os valores individuais oscilam, especialmente no controle manual. Para poucas observações, vale medir a alternativa mais simples.

As três grades iniciais, os grupos da releitura e as duas listas reutilizáveis da função são preparados fora do cronômetro. A cópia e o cálculo dos prefixos dos pesos entram no tempo de ambos os métodos incrementais. O controle manual cria a própria cópia e expande sua lista de resultados, assim como a releitura expande a lista dela. **O fator de 1,52× inclui essas diferenças de memória.** Com intervalo maior que 1, só a releitura evita calcular os resultados intermediários dispensáveis. O custo de preparar os grupos fica de fora, favorecendo esse controle.

A cada sessão, a bancada compara 8.211 leituras da referência, 28.700 valores do controle manual e 344.064 células finais por método, incluindo aquecimentos. A assinatura da série é 6.674.425.993 e a soma da grade final é 78.569.472. Os testes também cobrem pesos negativos, regiões vazias, sobreposições, extremos de i64 e reutilização das listas.

## O mesmo programa nas versões 0.6 e 0.7

Compilamos a [bancada 0.6](https://github.com/Samuklvm/Axia/tree/38dd767fcc241cb86d41da59de3a01ffea3da183/axia/matematica) com A (0.6) e B (0.7). Na sequência A, B, B, A, cada execução alternou os cinco métodos por dez rodadas medidas. Cada célula de tempo abaixo é a mediana de 20 medições em µs. Compare dentro da linha, pois a quantidade de lotes de 1.024 operações muda.

| Região | Lotes | Direto A | Direto B | Auto A | Auto B | Auto A / B | Melhor fixo B |
|---|---:|---:|---:|---:|---:|---:|---|
| 1 × 1 | 16 | 100 | 97 | 101 | 97 | 1,04× | Direto · 97 |
| 64 × 1 | 4 | 333 | 74,5 | 221 | 67,5 | 3,27× | X · 64 |
| 1 × 48 | 4 | 792,5 | 618 | 233,5 | 79 | 2,96× | Y · 67 |
| 64 × 48 | 1 | 3.644 | 473 | 94 | 28 | 3,36× | XY · 23,5 |

Nos blocos grandes, o tempo automático caiu **70,2%**. O direto também acelerou, de 3.644 para 473 µs. Por isso a razão entre direto e automático dentro da mesma versão caiu de 38,77× para 16,89×. A comparação entre versões usa os tempos absolutos do mesmo método.

No [piloto de grades](resultados/run_01/piloto_grades.csv), a faixa horizontal levou 93 µs no automático contra 75,5 µs no direto. O seletor avaliava inclusive as alternativas em Y sem possibilidade de reduzir escritas. O caminho para linhas passou a comparar diretamente os dois candidatos úteis. Ainda há custo de decisão, sobretudo nas faixas verticais. O seletor minimiza escritas previstas, sem garantir o menor tempo.

## Compatibilidade e alcance

Na verificação local de 57 programas antigos para quatro alvos, os 41 sem dependência das operações de grade geraram 164 arquivos idênticos. Os outros 16 mudaram nos quatro alvos e mantiveram os relatórios de auditoria. Em uma cópia de controle com apenas `rt/incidencia.ax` revertido para o arquivo anterior, os 228 voltaram a ser idênticos. No Linux x64, os 16 programas preservaram as saídas determinísticas, os diagnósticos de erro ou, no caso da bancada, os controles numéricos. A comparação de bytes entre versões serve para localizar a mudança de código.

Os ensaios A/B e de leituras ocorreram separadamente. Os números descrevem lotes conhecidos e uma soma linear de pesos fixos. Eles não estimam o desempenho de programas arbitrários, medições físicas de energia ou decisões interativas sobre grades intermediárias. Um teste futuro pode separar o custo das alocações oferecendo também ao controle manual duas listas reutilizáveis.

[Como reproduzir](README.md#como-reproduzir) · [Tempos de grade](resultados/run_01/grades.csv) · [Tempos das leituras](resultados/run_01/leituras.csv) · [Metadados](resultados/run_01/metadados.json)

## Medições nativas no GitHub

Os dois eventos da [mesma revisão](https://github.com/Samuklvm/Axia/commit/45b9aeaa1bc8f2fba5a8c6da91f15f4aeb1ddd20) rodaram a bancada em quatro plataformas. Cada linha traz as medianas de seis rodadas em µs. As quatro primeiras colunas de resultados cobrem a série completa. As duas últimas comparam o custo quando só se pede o início e o fim.

| Sistema e evento | Reler · 1.025 | Manual · 1.025 | Função · 1.025 | Manual / função | Reler · 2 | Função · 2 |
|---|---:|---:|---:|---:|---:|---:|
| [Linux ARM64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52033862268/job/160886501483) | 44074 | 238,5 | 177,5 | 1,344× | 152 | 176,5 |
| [Linux x64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52033862268/job/160886501730) | 35353,5 | 193 | 119,5 | 1,615× | 119 | 115,5 |
| [Windows ARM64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52033862268/job/160886502025) | 44854,5 | 196 | 159,5 | 1,229× | 141 | 158 |
| [Windows x64 · PR](https://github.com/Samuklvm/Axia/actions/runs/52033862268/job/160886501686) | 17362 | 111 | 62 | 1,79× | 60,5 | 59,5 |
| [Linux ARM64 · push](https://github.com/Samuklvm/Axia/actions/runs/52033854750/job/160886476042) | 44577 | 245,5 | 180 | 1,364× | 151 | 176 |
| [Linux x64 · push](https://github.com/Samuklvm/Axia/actions/runs/52033854750/job/160886476005) | 22141,5 | 143 | 81,5 | 1,755× | 77 | 76,5 |
| [Windows ARM64 · push](https://github.com/Samuklvm/Axia/actions/runs/52033854750/job/160886476014) | 44607,5 | 237 | 178,5 | 1,328× | 150,5 | 175,5 |
| [Windows x64 · push](https://github.com/Samuklvm/Axia/actions/runs/52033854750/job/160886475872) | 36870 | 235 | 135 | 1,741× | 118 | 114 |

Com 1.025 leituras, a função superou a versão manual nas oito comparações de medianas. Com duas leituras, a releitura foi mais rápida nas quatro execuções ARM64. Nos executores x64, os tempos das duas alternativas ficaram próximos. Os executores podem mudar entre eventos. Compare os métodos dentro de cada linha.

[192 rodadas de leituras](resultados/run_02/leituras.csv) · [320 rodadas de grades](resultados/run_02/grades.csv) · [Metadados e registros da CI](resultados/run_02/metadados.json)
