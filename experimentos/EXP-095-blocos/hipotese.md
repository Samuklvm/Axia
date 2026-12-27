# EXP-095 · Excluir blocos inteiros na busca L1

Referência de versão [0.12.0-dev](https://github.com/Samuklvm/Axia/commit/4f905d096de860243d853d51dfce4e940d922c80). Critérios definidos antes da medição da candidata.

1. Exigir os mesmos IDs em ordem que a busca exaustiva. Conferir empates, duplicatas, cauda incompleta, extremos i32, k de 1 a n em bases pequenas, uso intercalado dos índices e reutilização de memória. Validar o perfil com código independente. Nenhuma alocação durante o lote.
2. Em 2.048 linhas sintéticas de 32 coordenadas, 64 grupos compactos e 64 consultas distintas, k = 10, omitir ao menos 90% das linhas da classificação e reduzir a mediana de busca por lote em pelo menos 20% no Linux x64. Comparar na mesma bancada com o lote padrão, alternando a ordem após aquecimento. Contar as distâncias aos centros à parte. Registrar tempo de construção adicional e bytes.
3. Medir também as mesmas linhas intercaladas e o exemplo Q16 de 512 linhas. Investigar diferença de mais de 10% nas medianas dos controles. O filtro é opcional. Conservar o caminho anterior para bases sem separação e para k grande.
4. Registrar todas as rodadas, repetir o grupo uma vez se houver alerta e conservar inclusive as medições inconclusivas. Comparar a 0.12 e a 0.13 nos lotes anteriores e nas grades de controle, investigar pioras repetidas acima de 10% antes de integrar. Exigir os testes da CI nas quatro plataformas. Não inferir energia ou tráfego de RAM a partir das contagens.

## Segunda etapa após o piloto

O piloto contíguo deixou todas as linhas intercaladas na busca. Antes de medir a segunda revisão, acrescentamos uma hipótese. Quando os blocos contíguos não oferecem separação e a base forma uma matriz de 32 linhas completas, testar também as colunas. Para 64 fontes intercaladas, a meta adicional é omitir ao menos 90% das linhas e reduzir a mediana de busca em 20%. Manter Q16 como controle, sem recompensar uma redução de tempo quando a busca padrão já foi selecionada. Os demais critérios permanecem.
