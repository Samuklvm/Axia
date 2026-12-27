# EXP-094 · Encerrar distâncias L1 antes da última coordenada

A referência A é o [Core 0.11.0-dev](https://github.com/Samuklvm/Axia/commit/9d60e424efa5e52a5ebf9a8d191557347b6ae7d2). A candidata B é a 0.12.0-dev. Critérios definidos antes de cronometrar a candidata.

1. Verificar a distância e os IDs contra busca direta e ordenação estável independente, nos dois planos, inclusive em empates, duplicatas intercaladas, índices pequenos, k igual a n e extremos de i32. Preservar os bytes do índice e a reutilização das listas de saída e trabalho.
2. Verificar o número de cortes por um cálculo independente. Na carga de 64 consultas distintas com k igual a 10, eliminar pelo menos 5% das coordenadas que a 0.11 examinaria. Medir também um controle sem cortes possíveis. Uma consulta com resultado reaproveitado por igualdade não conta como poda.
3. Comparar oito processos por ensaio, na ordem A B B A B A A B, com um único alvo por ensaio. Usar a mediana das primeiras tentativas, sem excluir oscilações. A meta é reduzir o tempo do lote de 64 consultas distintas em pelo menos 10% no Linux x64 da CI. Controlar os dois perfis de lote, preparo, buscas preparadas e grades automáticas de 64 × 1 e 64 × 48. Se alguma mediana da CI piorar mais de 10%, repetir o ensaio completo e investigar antes de integrar.
4. Preservar o comparativo mesmo se a meta de tempo falhar. Separar contagem de trabalho, tempo, memória e energia. A execução padrão não mede energia.
