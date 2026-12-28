# EXP-097 · Escolher como buscar sem consultar o conjunto de avaliação

A [0.14](https://github.com/Samuklvm/Axia/tree/6c17e42c93bef26417829a0063e2889707496f0e) permite escolher entre índice, blocos e códigos. A nova hipótese é que o próprio Core pode tomar essa decisão medindo uma amostra anterior e contabilizando o custo de decidir.

1. Preservar todos os IDs, a ordem nos empates, a validação das entradas, o reuso de perguntas iguais e a restauração do índice. Manter disponíveis as três APIs anteriores. O preparo é explícito. Lotes posteriores não devem alocar no Core nem repetir o treinamento.
2. Contar como custo todo o preparo adicional, inclusive as alternativas descartadas e as medições. Exigir margem de pelo menos 10% na amostra e economia prevista maior que o preparo. Evitar a calibração cara em um lote isolado e em amostras com pouquíssimas consultas diferentes.
3. Separar consultas de calibração e de avaliação. Para 32 lotes de 64 perguntas com k igual a 10, buscar redução de pelo menos 10% no custo projetado com preparo em Q16 e em grupos separados, nos dois alvos x64. Medir também repetição, intercalamento, códigos colapsados e mudança de distribuição. Conferir um ciclo real de 32 lotes e recalcular as decisões fora do Core.
4. Preservar tempos desfavoráveis e testar a referência em oito processos alternados A B B A B A A B. Investigar variações acima de 10% nos controles. Publicar a diferença entre projeção e observação. O número de vizinhos, a dimensão e a distribuição limitam as conclusões.

## Ajuste após o piloto

O primeiro teste de mudança de distribuição deixou os blocos sem cortes. O ciclo completo passou de 24.244 para 25.006 µs. Testar uma proteção local ao lote. Depois de três buscas consecutivas sem descarte, usar o padrão no restante do lote e voltar a testar o plano no próximo. Medir quantas buscas foram redirecionadas. Não usar as consultas de avaliação para preparar o plano nem mudar a decisão persistida.
