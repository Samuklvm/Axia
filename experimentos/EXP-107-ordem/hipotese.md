# EXP-107 · Ordenação completa e exata

Para k = n e n ≥ 256, a inserção direta pode deslocar n(n−1)/2 pares de distância e ID. O novo caminho usa até cinco distribuições estáveis por byte. Cada registro tem largura fixa. A hipótese é uma redução de pelo menos 50% no tempo da busca de 4.096 linhas permutadas em relação à 0.23 em ambos os sistemas x64, preservando a área de trabalho e a ordem de todos os IDs. Publicar os resultados de ARM64 e os casos que piorarem, inclusive com 256 linhas.

O programa mede a consulta em lote com o índice preparado, uma consulta por chamada. As ordens são crescente, inversa, permutada, permutada com empates e quase ordenada. Descartar apenas o aquecimento de cada processo. Comparar as medianas dos quatro processos por versão, usando três consultas medidas por processo e a mediana de cada processo. Executar na ordem ABBABAAB.

O piloto funcional já verificou 208.468 IDs. Repetir a comparação com o binário final antes de interpretar os tempos. O algoritmo usa a representação inteira das distâncias e não estabelece um novo limite de ordenação por comparação.

## Revisão após o primeiro ensaio de tempo

Na primeira versão, o perfil quase ordenado de 4.096 linhas chegou a 8,42 vezes o tempo de referência no Windows x64. Preservamos essa medição. A revisão verifica nove distâncias sobre a base antes de decidir e acrescenta um sexto controle, uma escada de blocos invertidos que engana a amostra. Para n = 4.096, testar se a regressão nas entradas ordenadas e quase ordenadas fica abaixo de 20% nas duas máquinas x64. Manter os limites da hipótese original sobre permutações e correção.

## Revisão para listas curtas em ARM64

Em ARM64, 256 linhas permutadas levaram de 100% a 117,39% mais tempo na segunda rodada. A terceira versão mantém o SIMD em i27 até 767 linhas nesses dois alvos, incluindo as inversas. O objetivo é limitar a regressão de 256 linhas permutadas a 20% nos dois sistemas ARM64. Os casos 767, 768 e 769 entram no teste diferencial. Os tempos de 512 e 768 linhas passam a integrar a comparação para avaliar a escolha do limiar. Os demais critérios continuam iguais.
