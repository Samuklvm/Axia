# EXP-087 · Hipóteses antes da medição

Um lote de adições retangulares pode custar menos se a grade passar temporariamente à representação por diferenças em um subconjunto dos eixos. O objetivo é entregar a grade final inteira. A medição inclui a escolha do plano, a conversão inicial e a reconstrução.

1. **Exatidão.** Exigir zero divergências entre os quatro planos e a soma direta por célula, inclusive em grades não quadradas, intervalos vazios, bordas e estouro modular de i64. Exigir que Möbius inverta zeta e que zeta coincida com a soma explícita dos predecessores em produtos de cadeias.
2. **Trabalho.** Entre os quatro planos, o seletor deve sempre escolher um com o menor número previsto de escritas nos elementos da grade. A estimativa conta as duas conversões. Empates favorecem o menor código.
3. **Tempo.** Em Linux x64, esperamos que o modo automático reduza a mediana em pelo menos 2× contra o plano direto para blocos de 64 × 48. Em 1 × 1, esperamos que escolha o plano direto. Não se exige vantagem de tempo em todas as formas. Comparar também com os planos manuais para localizar decisões subótimas.

Usar grades não nulas de 128 × 96 e lotes determinísticos de 1.024 retângulos com deltas positivos e negativos. Incluir faixas de 64 × 1 e 1 × 48. Alternar a posição de cada método na ordem de medição. Manter os dados de cada rodada e conferir cada célula fora do relógio. A hipótese de tempo se aplica a esta carga local, sem impor limiar aos demais processadores.
