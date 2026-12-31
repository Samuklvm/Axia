# EXP-113 · Crescimento de listas no fim da arena

Quando a tabela de uma lista cheia termina no cursor e a nova capacidade cabe no bloco atual, o espaço adicional pode ser reservado sem mudar o endereço dos dados. A capacidade continua crescendo para `4 + 2n`. A previsão é que uma lista isolada de 4.092 inteiros dispense as nove trocas de tabela e deixe de reservar 32.416 bytes de tabelas antigas. Duas listas que crescem intercaladas devem manter os mesmos pedidos da referência.

Os critérios abaixo foram registrados após o protótipo local Windows x64, antes da replicação nas outras plataformas.

* Conferir dados, aliases, lista de listas, argumento que aloca texto, concatenação, resultado de soma em componentes e IDs de busca L1 com área de trabalho posterior.
* Verificar os nove cenários de [reserva.ax](src/reserva.ax) em duas cópias do runtime, uma com o algoritmo da 0.25 e outra com o crescimento local. Comparar os avanços do cursor com os valores calculados a partir das capacidades.
* Repetir a formação de um token com 256 escapes consecutivos, como no [EXP-110](../EXP-110-literais/conclusao.md), incluindo os bytes da lista e do texto final.
* Para a passagem de 4 para 12 posições, testar um bloco com exatamente 64 bytes livres e outro com 56. No primeiro caso a nova lista deve manter o endereço, no segundo deve mudar de bloco.
* Na cópia com limite reduzido de 1 GiB para 224 bytes, aceitar uma capacidade de 28 inteiros e recusar a próxima expansão com código 70. O ensaio avalia a regra em escala reduzida.

A reserva medida é a porção ocupada da arena. O teste não tem critério de tempo nem objetivo de medir RAM residente.
