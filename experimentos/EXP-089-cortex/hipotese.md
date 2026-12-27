# EXP-089 · Protocolo

O Core 0.7 rejeita o programa original `axia_lang/examples/cortex_indice_l1.ax`. O objetivo é compilar e executar esse arquivo sem editar o fonte. O recorte é o modelo Q16 v5 com oito passos, as entradas sintéticas do exemplo e a busca L1 inteira. A referência de controle roda separadamente do Core.

Antes de medir, ficam definidos os critérios.

1. Reproduzir os 512 vetores de entrada de 32 coordenadas, a codificação e os dez vizinhos de cada uma das 64 consultas da semente 2026. Exigir igualdade inteira, inclusive na ordem dos empates, com uma referência externa. Conferir também entradas diferentes e casos de erro.
2. Agrupar vetores codificados idênticos sem perder suas posições. Recuperar as 512 linhas na ordem original e reduzir em pelo menos 15% os bytes de dados mais metadados persistentes do índice em comparação com uma matriz contígua de i64. Medir o custo também sem duplicatas.
3. Comparar o tempo da busca direta e da preparada em seis rodadas alternadas, com um aquecimento. Medir o preparo à parte. Registrar derrotas e distinguir custo inicial de custo por lote. Nenhum ganho mínimo de velocidade é condição para aceitar compatibilidade.
4. Preservar a bancada anterior, a autocompilação e as verificações dos quatro alvos. O tamanho do índice e a reversibilidade lógica não medem energia elétrica ou dissipação térmica.
