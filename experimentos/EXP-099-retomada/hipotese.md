# EXP-099 · Quanto custa confirmar a retomada?

No [EXP-098](../EXP-098-fluxo/conclusao.md), o fluxo perdeu para o plano fixo no retorno nas quatro máquinas de integração. Em um lote sem candidatos a excluir, a sondagem por blocos também podia executar uma busca completa que não entregaria IDs ao programa.

1. Contar as linhas excluídas pelo diretório sem classificar vizinhos durante as sondagens do fluxo. Comparar os cortes com a busca completa, incluindo caudas, colunas, empates e extremos.
2. Após dois lotes provisórios consecutivos por blocos, ambos sem recuos e com ao menos 75% de cortes na primeira consulta, medir quatro pares de duas consultas, usando uma dupla diferente em cada par. Aceitar apenas com ao menos três vitórias, todos os tempos válidos e redução de pelo menos 25% na mediana. Em caso de dúvida, realizar a comparação normal. Conservar a decisão inicial e os recuos dentro do lote.
3. Comparar a 0.16 e a 0.17 em processos A B B A B A A B. Medir o custo total dos sete ciclos anteriores e o tempo do lote 16 em retorno e engano. Buscar ao menos 40% de redução na mediana desse lote nas máquinas x64. Medir separadamente se o fluxo superou o plano fixo no ciclo completo.
4. Acrescentar o perfil distante persistente de 32 lotes do EXP-097 e uma volta parcial com recuos tardios. Esses casos devem manter a classificação exata e impedir confirmações curtas indevidas. Verificar ainda os 23 controles históricos e investigar pioras acima de 10%. Uma máquina lenta ou um relógio impreciso não deve causar divergência de IDs.
