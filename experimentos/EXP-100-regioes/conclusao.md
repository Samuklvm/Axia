# EXP-100 · Quando guardar classificações compensa

[Método](README.md) · [Critérios e revisão do piloto](hipotese.md)

Em Linux x64, a referência independente conferiu 221.352 IDs em 438 lotes sobre 14 bases. Foram incluídos índices com uma única linha, duplicatas, empates, colunas constantes, limites de i32 e k igual ao tamanho do índice. A bancada acrescentou sete ciclos com 168 lotes e 107.520 IDs por método.

## Faltas em quatro vagas

| Padrão de acesso | LRU | Política de retorno com proteção | Ótimo com acesso ao futuro |
|---|---:|---:|---:|
| 00123401 | 7 | 6 | 5 |
| 00123404 | 6 | 7 | 5 |
| Ciclo 01234, 24 pedidos | 24 | 10 | 9 |
| Ciclo 01234, 1.536 pedidos | 1.536 | 388 | 387 |
| 01234 seguido de 0 e 4 alternados, 1.536 pedidos | 6 | 7 | 5 |

Quando o quinto símbolo entra após 00123, as duas políticas descartam o 0. No pedido seguinte pelo 0, LRU descarta o 1. A variante descarta o 4. O último pedido decide qual delas ganha. Em 3.845 padrões de oito pedidos com até cinco chaves, a variante final reduziu as faltas em 21, aumentou em 22 e empatou em 3.802. Cada política igualou o ótimo em 3.629 padrões. Cada padrão de igualdade conta uma vez, sem ponderação por frequência de produção.

## Como a alternância mudou o algoritmo

O piloto sem proteção ganhou em 21 sequências, perdeu em 21 e empatou em 3.803. Mas, depois de 01234, alternar 0 e 4 fazia a variante expulsar exatamente a chave que voltaria em seguida. O piloto fez 1.536 buscas em 1.536 pedidos. A revisão passou a exigir quatro chaves distintas desde o último desvio de LRU, contando o pedido que provocou aquele desvio. No mesmo teste, o total caiu para sete, uma busca acima de LRU. No rodízio de cinco, o total continuou em 388. A projeção preservou os IDs nas duas versões.

## Um limite para as faltas da regra protegida

Considere quatro vagas, cache inicialmente vazio, pedidos unitários, inserção apenas da chave solicitada na falta e nenhuma antecipação. Em qualquer trecho com até quatro chaves distintas ocorre no máximo um desvio da regra LRU. De fato, depois de um desvio, as quatro primeiras chaves distintas desde aquele pedido passam a ocupar as quatro vagas, pois só há LRU nesse intervalo. Para desviar de novo é preciso uma falta que peça uma quinta chave.

Em um trecho assim, LRU conserva as chaves já pedidas no trecho enquanto houver alguma entrada anterior ao trecho que ainda não foi consultada. O único desvio possível pode retirar uma dessas chaves já pedidas. Ao voltar, ela causa no máximo uma falta adicional. Até o fim do trecho, as chaves pedidas voltam a ter prioridade sobre as externas pela recência. Portanto o custo é de até cinco faltas por trecho.

Divida a sequência nos intervalos que começam em cada falta do ótimo com conhecimento do futuro e terminam antes da falta seguinte. Cada intervalo contém no máximo as quatro chaves que ficaram no cache do ótimo. Logo a estratégia protegida tem no máximo cinco vezes o número ótimo de faltas neste modelo. A estimativa não afirma que o fator cinco seja justo. Também não limita o tempo, que depende do custo de preparar o índice e classificar cada pergunta. O experimento não estabelece uma melhoria do limite geral de paginação.
