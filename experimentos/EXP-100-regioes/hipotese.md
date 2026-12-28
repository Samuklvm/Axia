# EXP-100 · Quando duas perguntas diferentes têm a mesma resposta?

O [EXP-099](../EXP-099-retomada/conclusao.md) reduziu o custo da retomada, mas o plano fixo ainda venceu o ciclo de retorno. Muitas consultas distantes diferem em todas as coordenadas e ainda assim preservam a classificação inteira.

1. Testar a projeção coordenada a coordenada na caixa do índice. A consulta original deve produzir os mesmos IDs na mesma ordem de distância e desempate. Exigir concordância com uma referência independente em entradas pequenas, empates, valores extremos, vetores repetidos, coordenadas internas e lotes sucessivos.
2. Comparar o plano, um cache de quatro resultados com descarte LRU e uma variante que descarta o mais recente se a última chave expulsa voltar na próxima falta. Contabilizar o preparo. Procurar redução de pelo menos 30% no ciclo de retorno e na volta parcial frente ao plano em x64. Publicar também os custos sem reutilização e com cinco chaves em rodízio.
3. Separar faltas de tempo. Medir as duas políticas contra o mínimo de faltas com conhecimento do futuro para todas as sequências de oito pedidos de até cinco chaves, a menos de renomeação. Procurar contraexemplos à vantagem da variante.
4. Conservar o fluxo da 0.17 como controle, verificar os nove ciclos e as séries comuns em oito processos A B B A B A A B. Sinalizar aumentos de mediana acima de 10%. Não escolher um modo novo para todos a partir de um perfil favorável.

## Revisão após o piloto

A regra de retorno sem restrição pode repetir uma falta em cada pedido ao alternar 0 e 4 depois de 01234. Antes da nova rodada, acrescentamos a exigência de quatro chaves distintas desde o último descarte da entrada mais recente, contando a chave que entrou naquele passo. O objetivo é conservar as 388 faltas do rodízio de cinco em 1.536 pedidos e limitar o caso alternado a sete faltas no total. A nova rodada acrescenta o sétimo perfil, `dupla`, e mantém os seis anteriores. Registrar o piloto em separado.
